# Nạp, phát, dừng và lặp tài nguyên âm thanh

> **Trọng tâm bài học:** Quản lý riêng dữ liệu âm thanh và từng lần phát để nạp dùng chung, dừng đúng voice và thu hồi cảnh mà không sinh tiếng đến muộn. **Nguyên tắc cốt lõi:** mọi kết quả bất đồng bộ phải còn đúng chủ sở hữu trước khi được chấp nhận; ready, lệnh phát thành công và âm thực sự nghe được là ba kết luận cần bằng chứng khác nhau.

## Mục tiêu học tập

- Phân biệt asset, buffer, voice và audio context bằng vòng đời và phạm vi sở hữu của từng đối tượng.
- Thiết kế nạp dùng chung Promise, trạng thái lỗi và thử lại có chủ đích mà không cho callback cũ ghi đè entry mới.
- Tính ngân sách PCM và vị trí nguồn trong vòng lặp theo đơn vị giây, kiểm tra miền nửa mở và offset biên.
- Kiểm chứng hai voice dùng chung buffer vẫn dừng độc lập, cleanup một lần và không để số users âm.
- Xử lý unload, close và resume về muộn bằng identity cùng trạng thái sống của cảnh, không đóng context dùng chung.
- Tách các assertion vòng đời khỏi phép thử trình duyệt, nghe và đo thực để báo đúng phạm vi bằng chứng.

## 1. Bài toán không chỉ là gọi một hàm phát

Trong một nguyên mẫu trò chơi làm vườn, người chơi có thể mở bảng dụng cụ rất nhanh, nhấn chuông hai lần, bật tiếng nước chảy rồi rời khu vườn trước khi tệp âm thanh tải xong. Một lời gọi `play()` riêng lẻ không diễn tả được toàn bộ tình huống. Hệ thống còn phải trả lời: dữ liệu đã sẵn sàng chưa, lần phát nào thuộc cảnh nào, dừng một tiếng có ảnh hưởng tiếng khác không, và kết quả tải về muộn có được phép sống lại sau khi cảnh đã đóng không?

Bài này xây dựng một hợp đồng nhỏ cho tài nguyên âm thanh: nạp dữ liệu, dùng lại dữ liệu đã giải mã, tạo từng lần phát độc lập, dừng đúng lần phát, lặp bằng đồng hồ âm thanh và thu hồi quyền sở hữu một cách rõ ràng. Phần mã chạy được dùng bộ phát giả lập để kiểm tra vòng đời. Phần nối với Web Audio minh họa API thật nhưng không biến kết quả kiểm tra logic thành bằng chứng đã nghe được âm thanh trên thiết bị.

Kiến thức đầu vào: bạn nên biết `Promise`, `Map`, callback và khái niệm thời gian trôi qua. Không cần kiến thức xử lý tín hiệu nâng cao.

Phạm vi là các hiệu ứng và vòng môi trường đủ ngắn để giải mã vào bộ nhớ. Bài không xây bộ phát nhạc trực tuyến, bộ trộn nhiều bus, hệ thống âm thanh không gian, bộ nén, hay cơ chế đồng bộ nhạc theo nhịp. Những giới hạn này quan trọng vì một bộ đệm phù hợp với tiếng chuông ngắn chưa chắc phù hợp với nhạc dài hàng chục phút.

## 2. Ba đối tượng có ba vòng đời

### 2.1. Asset là danh tính, không phải tiếng đang kêu

Một khóa như `bell` trỏ tới một tệp cụ thể trong manifest của trò chơi. Manifest là dữ liệu do ứng dụng kiểm soát, không phải đường dẫn bất kỳ do người chơi nhập. Khóa cần ổn định trong một phiên bản nội dung; khi thay dữ liệu, dùng phiên bản hoặc cơ chế vô hiệu hóa cache rõ ràng thay vì âm thầm đổi ý nghĩa trong lúc những lần phát cũ còn sống.

Chuỗi thường gặp là:

1. Đọc byte tệp qua mạng hoặc gói cục bộ.
2. Kiểm tra kết quả đọc và giới hạn tài nguyên.
3. Giải mã định dạng nén thành dữ liệu âm thanh mà bộ phát sử dụng.
4. Giữ dữ liệu đã giải mã để nhiều lần phát cùng tham chiếu.
5. Bỏ tham chiếu khi không còn chủ sở hữu và chính sách cache cho phép.

Ở Web Audio, `decodeAudioData()` nhận dữ liệu hoàn chỉnh của tệp và trả về `AudioBuffer`; không thể coi một mẩu byte bất kỳ của tệp nén là một đoạn giải mã độc lập. Kết quả được đưa về tần số lấy mẫu của audio context. Đây là nạp vào bộ nhớ, không phải giao thức streaming. [Tài liệu decodeAudioData](https://developer.mozilla.org/en-US/docs/Web/API/BaseAudioContext/decodeAudioData).

### 2.2. Buffer là dữ liệu dùng chung

`AudioBuffer` chứa các mẫu đã giải mã. Dùng chung buffer cho hai lần phát không có nghĩa hai lần phát dùng chung con trỏ tiến độ. Mỗi lần phát giữ trạng thái riêng: lúc bắt đầu, offset, cờ lặp, điểm lặp và lúc dừng.

Ước lượng PCM float32 không nén:

`bytesPCM ≈ thời_lượng_giây × số_mẫu_mỗi_giây × số_kênh × 4`.

Ví dụ tự tính: vòng nước 12 giây, stereo, 48.000 mẫu/giây cần khoảng `12 × 48.000 × 2 × 4 = 4.608.000 byte`, xấp xỉ 4,39 MiB. Chưa tính byte tệp nén, bộ đệm tạm, metadata, cấu trúc engine và sao chép khi nạp. Hai mươi bản giải mã như vậy đã khoảng 87,89 MiB chỉ cho PCM. Vì thế “tệp tải về có 300 KB” không chứng minh chi phí RAM thấp.

Đây là ước lượng để lập ngân sách, không thay thế đo bộ nhớ thực trên nền tảng đích. Với nhạc dài, hãy cân nhắc đường phát hỗ trợ streaming của nền tảng và đo thời gian bắt đầu, bộ nhớ, khả năng seek, mức trễ; đừng ép mọi asset vào cùng chiến lược.

### 2.3. Voice là một lần phát

Trong bài, **voice** là một thực thể phát có mã riêng. Hai tiếng chuông đồng thời là hai voice trỏ cùng buffer. Dừng voice 17 không được dừng voice 18 chỉ vì chúng có chung khóa `bell`.

Web Audio quy định `AudioBufferSourceNode` chỉ được `start()` một lần. Muốn phát lại cùng âm thanh, tạo source node mới và gắn lại buffer có thể dùng chung. Không lưu một source đã kết thúc vào “pool” rồi gọi `start()` lần thứ hai. [Tài liệu AudioBufferSourceNode](https://developer.mozilla.org/en-US/docs/Web/API/AudioBufferSourceNode).

| Đối tượng | Ví dụ | Chủ sở hữu trong mô hình | Khi kết thúc |
|---|---|---|---|
| Khóa asset | `bell` | Manifest của ứng dụng | Thay phiên bản nội dung |
| Công việc nạp | Promise đang đọc/giải mã `bell` | Audio bank | Sẵn sàng, lỗi hoặc bị vô hiệu hóa |
| Buffer | PCM chuông 0,4 giây | Entry trong bank và voice còn sống | Không còn tham chiếu cần giữ |
| Voice | Lần chuông số 17 | Cảnh thông qua handle, bank quản lý nội bộ | Hết tự nhiên hoặc bị dừng |
| Audio context | Đồng hồ và đồ thị âm thanh | Lớp âm thanh cấp ứng dụng | Ứng dụng đóng, không nhất thiết theo từng cảnh |

Tách các đối tượng này làm cho lệnh “bỏ asset khỏi cache” khác hẳn lệnh “dừng một tiếng”. Nếu gộp chúng vào một biến `sound`, người viết rất dễ giải phóng dữ liệu đang được voice khác dùng hoặc giữ nguồn phát vĩnh viễn vì tưởng đó chỉ là cache.

## 3. Hợp đồng trạng thái trước khi viết mã

### 3.1. Trạng thái asset

Bank trong bài có bốn tình huống quan sát được: không có entry, `loading`, `ready`, `failed`. Từ `failed`, gọi `load()` lại tạo một lần thử mới. Từ `loading`, gọi `load()` lần nữa trả về đúng Promise đang có, không phát sinh lần đọc và giải mã thứ hai. Từ `ready`, yêu cầu nạp trả về kết quả sẵn sàng mà không làm lại công việc.

`unload()` khi đang nạp sẽ xóa entry và yêu cầu hủy. Tuy nhiên, yêu cầu hủy không bảo đảm mọi bước đã bắt đầu đều có thể dừng vật lý ngay lập tức. Ví dụ việc giải mã đã được gửi đi có thể vẫn hoàn thành. Điều cần bảo đảm ở tầng sở hữu là kết quả của entry cũ không được đưa trở lại bank sau khi nó đã bị xóa hoặc thay thế.

Vì thế callback phải kiểm tra **danh tính entry**, không chỉ kiểm tra `entries.has(key)`. Nếu entry cũ A và entry mới B cùng mang khóa `rain`, điều kiện “có khóa rain” vẫn đúng khi A trả về muộn. Điều kiện `entries.get(key) === A` mới phân biệt đúng đời công việc.

### 3.2. Trạng thái voice và ý nghĩa lệnh

Mô hình chỉ chấp nhận `play()` khi asset đã `ready` và backend đang cho phép phát. Nó không giữ một hàng đợi hiệu ứng vô thời hạn. Nếu người chơi bấm chuông khi âm thanh chưa được phép chạy, kết quả là từ chối rõ ràng. Khi mở âm thanh sau đó, không tự phát bù tất cả các thao tác cũ.

| Lệnh | Tiền điều kiện | Kết quả được hứa | Không được suy ra |
|---|---|---|---|
| `load(key)` | Bank còn mở, khóa hợp lệ | Một công việc dùng chung cho khóa | Người dùng đã nghe được |
| `play(key)` | Ready, backend running, còn chỗ | Tạo voice mới, trả handle | Loa đang bật hoặc âm nghe rõ |
| `stop(id)` | Có voice tương ứng | Voice được kết thúc và gỡ quản lý | Asset bị xóa khỏi cache |
| `unload(key)` | Không có voice sử dụng entry | Xóa entry; hủy công việc nếu còn nạp | Bộ nhớ vật lý thu hồi ngay tức khắc |
| `close()` | Bất kỳ trạng thái bank | Dừng voice, vô hiệu nạp, không nhận lệnh mới | Đóng audio context dùng chung của ứng dụng |

`stop()` ở lớp quản lý là idempotent: lần đầu trả `true`, các lần sau cho cùng handle trả `false` mà không ném lỗi. Đây là hợp đồng do bài thiết kế, không phải tuyên bố mọi API âm thanh cấp thấp đều có cùng hành vi.

### 3.3. Không trộn dừng, tạm dừng và tắt tiếng

- **Stop:** Kết thúc voice. Phát lại tạo voice mới.
- **Pause:** Giữ một ý nghĩa tiến độ để tiếp tục. API khác nhau triển khai khác nhau. Bài chưa có pause từng voice.
- **Mute:** Giảm âm lượng đầu ra nhưng voice có thể vẫn chạy và tiếp tục chiếm tài nguyên.
- **Suspend context:** Ngừng tiến triển của context và ảnh hưởng nhiều voice dùng chung, không đồng nghĩa pause một hiệu ứng.

Muốn bổ sung pause cho nguồn buffer, cần lưu offset theo đồng hồ audio, vòng lặp và tốc độ phát, sau đó tạo nguồn mới khi resume. Không chỉ lưu thời gian `Date.now()` rồi giả sử nó luôn khớp context, nhất là khi tab bị ẩn hoặc context bị suspend.

## 4. Nạp bất đồng bộ mà không sinh tiếng “ma”

Sơ đồ dưới đây thể hiện quyền nhận kết quả, không khẳng định công việc giải mã bên dưới chắc chắn đã bị dừng:

```mermaid
flowchart TD
    A["Nhận load theo khóa manifest"] --> B{"Bank còn mở?"}
    B -- "Không" --> C["Trả closed"]
    B -- "Có" --> D{"Entry loading hoặc ready?"}
    D -- "Có" --> E["Dùng chung công việc hoặc buffer"]
    D -- "Không" --> F["Tạo entry và bắt đầu nạp"]
    F --> G["Đọc byte rồi giải mã"]
    G --> H{"Entry này vẫn là đời hiện tại?"}
    H -- "Không" --> I["Bỏ kết quả muộn; không phát"]
    H -- "Có, thành công" --> J["Đánh dấu ready"]
    H -- "Có, lỗi" --> K["Ghi failed để chẩn đoán và thử lại"]
    F --> L["Cảnh unload hoặc close"]
    L --> M["Xóa entry và yêu cầu hủy"]
    M --> H
```

### 4.1. Dùng chung công việc không có nghĩa dùng chung quyền hủy

Nếu hai cảnh cùng dùng bank cấp ứng dụng, một cảnh không được tùy tiện hủy asset mà cảnh kia vẫn cần. Bản triển khai dưới đây đơn giản hóa bằng **bank thuộc một cảnh**. Trong bank đó, các voice chia sẻ buffer; khi cảnh đóng, mọi voice của nó cùng đóng.

Trong một hệ thống lớn, cache cấp ứng dụng và scope cấp cảnh nên tách biệt. Cache giữ lease/refcount của các scope; scope hủy các yêu cầu phát riêng; chỉ khi không còn lease và không còn voice liên quan mới được loại buffer theo chính sách. Không dùng số voice đang phát làm đại diện cho mọi nhu cầu tương lai của tất cả các cảnh.

### 4.2. Hủy là hai tầng

`AbortController` có thể dùng để hủy `fetch` và việc tiêu thụ response. Nhưng một API giải mã không nhận `AbortSignal` không tự trở nên có thể hủy chỉ vì loader có controller. Sau `await decodeAudioData(...)`, vẫn cần kiểm tra signal và quyền sở hữu entry. [Tài liệu AbortController.abort](https://developer.mozilla.org/en-US/docs/Web/API/AbortController/abort).

Trong bài:

- Hủy vật lý là cố gắng giảm công việc không còn cần.
- Vô hiệu hóa logic là ngăn kết quả cũ thay đổi trạng thái mới.
- Cả hai cần thiết, nhưng chỉ tầng thứ hai mới là bằng chứng trực tiếp cho mệnh đề “cảnh đã đóng không thể tự phát lại”.

### 4.3. Chọn retry có giới hạn

Lỗi mạng, lỗi giải mã, khóa không tồn tại và dữ liệu rỗng không có cùng cách xử lý. Bản mẫu trả `load-failed` và giữ một thông điệp chẩn đoán ngắn. Giao diện có thể cho người dùng thử lại; bản mẫu không tự retry theo mỗi frame.

Ở sản phẩm thật, thêm giới hạn số lần, backoff, timeout và phân biệt lỗi thường trực với tạm thời. Một tệp sai định dạng không được tải lại 60 lần/giây. Một tiếng hiệu ứng tùy chọn bị thiếu không nên làm hỏng luật chơi; thông tin quan trọng phải có phản hồi hình ảnh hoặc văn bản tương ứng.

## 5. Phát và dừng theo handle, không theo suy đoán

### 5.1. Ready và running là hai điều kiện khác nhau

`ready` mô tả dữ liệu. `running` mô tả khả năng tiến triển của bộ phát. Trên web, chính sách autoplay có thể yêu cầu tương tác của người dùng trước khi âm thanh được phép chạy. Cần một hành động rõ ràng như nút “Bật âm thanh”, xử lý thành công/thất bại và giữ trò chơi sử dụng được khi người chơi không bật. [Hướng dẫn autoplay](https://developer.mozilla.org/en-US/docs/Web/Media/Guides/Autoplay).

Không phát trong callback giải mã chỉ vì buffer vừa sẵn sàng. Quyền phát thuộc hành động hiện tại của cảnh. Preload có thể diễn ra sớm, nhưng mong muốn phát phải được kiểm tra lại sau mọi ranh giới bất đồng bộ.

### 5.2. Giới hạn voice là một chính sách có thể kiểm thử

Mô hình đặt `maxVoices` cho bank. Khi đầy, từ chối voice mới với `voice-limit`, không tự chọn một tiếng đang phát để cắt. Đây là chính sách đơn giản, phù hợp để học vòng đời. Nó không phải lựa chọn tốt nhất cho mọi game.

Nếu sau này thêm ưu tiên hoặc “voice stealing”, phải xác định thứ tự rõ ràng: tiếng giao diện, tiếng môi trường, thời điểm bắt đầu, khoảng cách, quyền không bị cắt. Việc cắt cần dùng cùng đường kết thúc có gỡ tham chiếu, không được chỉ ghi đè phần tử trong mảng. Hạn mức tổng, hạn mức theo loại và hạn mức theo asset là ba yêu cầu khác nhau.

### 5.3. Cleanup phải chạy đúng một lần

Một voice có thể kết thúc tự nhiên, bị người chơi dừng, hoặc bị đóng cùng cảnh. Callback `ended` có thể đến sau lệnh stop. Dùng cờ `done` để mọi đường cùng hội tụ vào một hàm hoàn tất; hàm này xóa voice khỏi map, giảm số người dùng của entry và gỡ node khỏi đồ thị.

Ở API Web Audio, `stop(when)` dùng giây trên hệ thời gian của context; gọi trước khi source đã được `start()` có thể gây `InvalidStateError`. Bản adapter của bài chỉ dừng các nguồn đã start và lớp bank không đưa nguồn chưa tạo xong ra cho người gọi. [Tài liệu stop](https://developer.mozilla.org/en-US/docs/Web/API/AudioScheduledSourceNode/stop).

Dừng cứng có thể tạo tiếng click tùy vị trí sóng và đường gain. Mã dưới ưu tiên sự rõ ràng của quyền sở hữu, chưa triển khai fade-out. Khi thêm fade, voice phải có trạng thái `stopping` còn chiếm chỗ và giữ buffer cho đến thời điểm hoàn tất fade; không được vừa xóa dữ liệu vừa mong bộ phát tiếp tục dùng dữ liệu để fade.

## 6. Lặp là bài toán thời gian và dữ liệu

### 6.1. Ghi rõ miền và đơn vị

Bản mẫu dùng tốc độ phát 1, thời gian đều tính bằng giây, buffer dài `D > 0`. Với một đoạn lặp `[a, b)`, ràng buộc là `0 ≤ a < b ≤ D`. Offset ban đầu của chế độ lặp nằm trong `[a, b)`; bài chủ ý không hỗ trợ phần intro trước `a`.

Nếu thời gian audio đã trôi kể từ bắt đầu là `t ≥ 0`, vị trí lấy mẫu lý tưởng trong mô hình là:

`p(t) = a + ((offset - a + t) mod (b - a))`.

Tại đúng cuối đoạn, vị trí trở về đầu đoạn. Với `a = 1,25`, `b = 4,75`, `offset = 1,25`, mỗi vòng dài 3,5 giây. Tại `t = 7,6`, phần dư là 0,6 nên `p = 1,85` giây. Đây là phép tính vị trí nguồn; không phải thời điểm âm đến tai người nghe.

Web Audio biểu diễn `loopStart` và `loopEnd` theo giây trong buffer. Cấu hình điểm lặp rõ ràng thay vì dựa vào một giá trị ngầm định giúp dữ liệu được kiểm tra trước khi tạo nguồn. [Tài liệu loopStart](https://developer.mozilla.org/en-US/docs/Web/API/AudioBufferSourceNode/loopStart).

### 6.2. Không dùng callback game frame để nối từng vòng

Nếu đợi `ended` rồi gọi phát lại, khoảng chờ xử lý trên luồng chính có thể chen vào giữa các vòng. Với buffer lặp, cấu hình vòng ở bộ phát thay vì dùng `setTimeout(duration)` để phát nguồn kế tiếp. Đồng hồ game dùng để quyết định bật/tắt ngữ cảnh; đồng hồ audio dùng để lên lịch và tiến triển playback.

Điều này không có nghĩa đặt `loop = true` tự sửa được asset. Tệp có khoảng lặng ở đầu/cuối, điểm cắt khác biên độ, đuôi reverb bị cắt, hoặc codec có khoảng đệm vẫn có thể cho cảm giác nối không liền. Cần chuẩn bị nội dung, chọn vùng lặp, nghe kiểm tra và nếu phù hợp thiết kế crossfade. Muốn khẳng định loop “không khe hở” phải kiểm trên đường phát và định dạng thực, không suy ra từ vòng lặp số học.

### 6.3. Tắt lặp và dừng ngay khác nhau

Có ba yêu cầu có thể đều được gọi nôm na là “tắt tiếng nước”:

1. Dừng ngay voice hiện tại.
2. Giảm dần âm lượng trong một khoảng rồi dừng.
3. Không lặp thêm vòng mới nhưng phát nốt phần đuôi theo thiết kế.

Bản mẫu chỉ cung cấp yêu cầu thứ nhất. Nó không đổi `loop` giữa chừng và không hứa “phát nốt vòng” vì điều đó cần định nghĩa thêm offset hiện tại, vùng đuôi, lịch dừng và hành vi nếu context bị suspend. API nhỏ nhưng chính xác tốt hơn một cờ `stopLoop` có ba nghĩa không được kiểm thử.

## 7. Ví dụ hoàn chỉnh: chuông và vòng nước trong khu vườn

Dữ kiện của ví dụ do bài tự xây dựng:

- `bell` dài 0,4 giây, phát một lần.
- `water` dài 8 giây, vòng hợp lệ từ giây 1 đến giây 5.
- Bank thuộc một cảnh; chỉ có tối đa hai voice trong phần kiểm thử đầu.
- Nạp cùng khóa khi đang chờ phải dùng cùng Promise.
- `play()` không chờ nạp và không lưu hàng đợi phát bù.
- Một voice có handle riêng; dừng lần nữa là thao tác không có hiệu lực.
- Asset có voice sống không được unload.
- Khi xóa asset đang nạp, kết quả cũ đến muộn bị bỏ.
- Đóng bank dừng mọi voice, xóa mọi entry và chặn lệnh mới, nhưng không đóng context bên ngoài.

Đầu ra cần quan sát là trạng thái bank, kết quả từng lệnh, danh tính buffer được dùng chung và số lần giải phóng voice. Không cần bật loa để chứng minh các tính chất đó. Ngược lại, một kết quả logic đúng cũng không chứng minh codec được thiết bị hỗ trợ, mức âm lượng phù hợp, loop không click hoặc thao tác có độ trễ thấp.

Bốn quyết định thiết kế đáng chú ý:

1. **Dùng key trong manifest:** tách dữ liệu nội dung khỏi điều khiển và giới hạn phạm vi tài nguyên có thể nạp.
2. **Dùng handle:** cho phép nhiều voice cùng asset mà không mất khả năng dừng riêng lẻ.
3. **Từ chối khi chưa sẵn sàng:** tránh âm cũ bất ngờ xuất hiện sau một đợt tải dài.
4. **Vô hiệu hóa bằng identity:** bảo vệ entry mới trước callback của đời nạp cũ, kể cả khi tầng nạp không thể hủy ngay.

Khi mạng lỗi, mô hình giữ trạng thái failed và cho thử lại có chủ đích. Khi hết voice, nó từ chối rõ ràng. Khi vòng sai, nó không tạo nguồn. Khi backend lỗi lúc tạo/start, nó thu hồi sổ quản lý thay vì để refcount mắc kẹt. Những nhánh này là một phần của bài, không phải chi tiết có thể bỏ khi demo đường thành công.

## 8. Ví dụ chạy được: bank và bộ phát giả lập

Chép toàn bộ khối JavaScript sau thành `audio-lifecycle.cjs` rồi chạy bằng Node.js hiện đại có `AbortController`. Chương trình không đọc mạng, không đọc tệp âm thanh và không phát ra loa. Loader được điều khiển bằng tay; backend mô phỏng đồng hồ và kết thúc voice. Trong bộ giả lập, dừng cố tình gọi callback đồng bộ để thử khả năng chống cleanup hai lần.

```javascript
"use strict";
const assert = require("node:assert/strict");
let checks = 0;
function equal(actual, expected) {
  checks++;
  assert.deepEqual(actual, expected);
}
function truth(value) {
  checks++;
  assert.ok(value);
}
function validOptions(duration, raw = {}) {
  if (!Number.isFinite(duration) || duration <= 0) return null;
  if (raw === null || typeof raw !== "object" || Array.isArray(raw)) return null;
  const loop = raw.loop ?? false;
  if (typeof loop !== "boolean") return null;
  const a = raw.loopStart ?? 0;
  const b = raw.loopEnd ?? duration;
  const offset = raw.offset ?? (loop ? a : 0);
  if (![a, b, offset].every(Number.isFinite)) return null;
  if (offset < 0 || offset >= duration) return null;
  if (loop && !(0 <= a && a < b && b <= duration &&
                a <= offset && offset < b)) return null;
  return { loop, loopStart: a, loopEnd: b, offset };
}
function positionAt(duration, options, elapsed) {
  if (!Number.isFinite(elapsed) || elapsed < 0) {
    throw new RangeError("elapsed must be finite and nonnegative");
  }
  const o = validOptions(duration, options);
  if (!o) throw new RangeError("invalid source options");
  if (!o.loop) return Math.min(duration, o.offset + elapsed);
  return o.loopStart +
    ((o.offset - o.loopStart + elapsed) % (o.loopEnd - o.loopStart));
}
class AudioBank {
  constructor(keys, loader, backend, maxVoices = 8) {
    if (!Number.isInteger(maxVoices) || maxVoices < 1) {
      throw new RangeError("maxVoices");
    }
    this.keys = new Set(keys);
    this.loader = loader;
    this.backend = backend;
    this.maxVoices = maxVoices;
    this.entries = new Map();
    this.voices = new Map();
    this.nextId = 1;
    this.closed = false;
    this.diagnostics = [];
  }
  note(message) {
    this.diagnostics.push(String(message).slice(0, 160));
    if (this.diagnostics.length > 32) this.diagnostics.shift();
  }
  load(key) {
    if (this.closed) return Promise.resolve({ ok: false, reason: "closed" });
    if (!this.keys.has(key)) {
      return Promise.resolve({ ok: false, reason: "unknown-asset" });
    }
    const existing = this.entries.get(key);
    if (existing?.state === "loading") return existing.promise;
    if (existing?.state === "ready") {
      return Promise.resolve({ ok: true, key });
    }
    const entry = {
      key, state: "loading", buffer: null, users: 0,
      controller: new AbortController(), promise: null, error: null
    };
    this.entries.set(key, entry);
    const current = () => !this.closed && this.entries.get(key) === entry;
    entry.promise = Promise.resolve()
      .then(() => {
        if (!current()) return null;
        return this.loader(key, entry.controller.signal);
      })
      .then(buffer => {
        if (!current()) return { ok: false, reason: "stale" };
        if (!buffer || !Number.isFinite(buffer.duration) || buffer.duration <= 0) {
          throw new Error("invalid decoded duration");
        }
        entry.buffer = buffer;
        entry.state = "ready";
        return { ok: true, key };
      })
      .catch(error => {
        if (!current()) return { ok: false, reason: "stale" };
        entry.state = "failed";
        entry.error = String(error?.message ?? error).slice(0, 160);
        return { ok: false, reason: "load-failed" };
      });
    return entry.promise;
  }
  play(key, raw = {}) {
    if (this.closed) return { ok: false, reason: "closed" };
    if (!this.keys.has(key)) return { ok: false, reason: "unknown-asset" };
    const entry = this.entries.get(key);
    if (entry?.state !== "ready") return { ok: false, reason: "not-ready" };
    if (!this.backend.running) return { ok: false, reason: "locked" };
    if (this.voices.size >= this.maxVoices) {
      return { ok: false, reason: "voice-limit" };
    }
    const options = validOptions(entry.buffer.duration, raw);
    if (!options) return { ok: false, reason: "invalid-options" };
    const record = {
      id: this.nextId++, entry, node: null, done: false, requested: null
    };
    try {
      record.node = this.backend.create(entry.buffer, options, () => {
        this.finish(record, record.requested ?? "ended");
      });
    } catch (error) {
      this.note(error?.message ?? error);
      return { ok: false, reason: "backend-create" };
    }
    // Backend contract: create does not start or call onEnded.
    this.voices.set(record.id, record);
    entry.users++;
    try {
      record.node.start();
    } catch (error) {
      this.note(error?.message ?? error);
      this.finish(record, "start-failed");
      return { ok: false, reason: "backend-start" };
    }
    return { ok: true, id: record.id };
  }
  finish(record, reason) {
    if (record.done) return false;
    record.done = true;
    this.voices.delete(record.id);
    record.entry.users--;
    const node = record.node;
    record.node = null;
    try { node?.dispose(); }
    catch (error) { this.note(error?.message ?? error); }
    this.note(`${record.id}:${reason}`);
    return true;
  }
  stop(id) {
    const record = this.voices.get(id);
    if (!record) return false;
    record.requested = "stopped";
    try { record.node.stop(); }
    catch (error) { this.note(error?.message ?? error); }
    finally { this.finish(record, "stopped"); }
    return true;
  }
  unload(key) {
    const entry = this.entries.get(key);
    if (!entry) return { ok: false, reason: "missing" };
    if (entry.users !== 0) return { ok: false, reason: "in-use" };
    this.entries.delete(key);
    entry.controller.abort();
    entry.buffer = null;
    return { ok: true };
  }
  close() {
    if (this.closed) return false;
    this.closed = true;
    for (const id of [...this.voices.keys()]) this.stop(id);
    for (const key of [...this.entries.keys()]) this.unload(key);
    return true;
  }
  snapshot() {
    const out = { closed: this.closed, loading: 0, ready: 0,
                  failed: 0, voices: this.voices.size, users: 0 };
    for (const entry of this.entries.values()) {
      out[entry.state]++;
      out.users += entry.users;
    }
    return out;
  }
}
class ControlledLoader {
  constructor() { this.requests = []; }
  load(key, signal) {
    return new Promise((resolve, reject) => {
      // Deliberately ignores abort: ownership must still reject stale data.
      this.requests.push({ key, signal, resolve, reject });
    });
  }
}
class FakeBackend {
  constructor() {
    this.running = true;
    this.time = 0;
    this.nodes = []; // Test instrumentation, not a production retention policy.
    this.failCreate = false;
    this.failStart = false;
  }
  create(buffer, options, onEnded) {
    if (this.failCreate) {
      this.failCreate = false;
      throw new Error("create injection");
    }
    const backend = this;
    const node = {
      buffer, options, onEnded, started: false, ended: false,
      disposed: false, startTime: null, disposalCount: 0,
      start() {
        if (backend.failStart) {
          backend.failStart = false;
          throw new Error("start injection");
        }
        if (this.started) throw new Error("single-use source");
        this.started = true;
        this.startTime = backend.time;
      },
      end() {
        if (this.ended) return;
        this.ended = true;
        this.onEnded?.();
      },
      stop() { this.end(); },
      dispose() {
        this.disposalCount++;
        this.disposed = true;
        this.onEnded = null;
      }
    };
    this.nodes.push(node);
    return node;
  }
  advance(seconds) {
    if (!Number.isFinite(seconds) || seconds < 0) throw new RangeError("time");
    if (!this.running) return;
    this.time += seconds;
    for (const node of this.nodes) {
      if (node.started && !node.ended && !node.disposed && !node.options.loop &&
          this.time - node.startTime >= node.buffer.duration - node.options.offset) {
        node.end();
      }
    }
  }
}
async function flush() { await Promise.resolve(); await Promise.resolve(); }
async function settleLoad(bank, loader, key, duration, tag = key) {
  const pending = bank.load(key);
  await flush();
  loader.requests.at(-1).resolve({ duration, tag });
  equal(await pending, { ok: true, key });
}
async function main() {
  const loader = new ControlledLoader();
  const backend = new FakeBackend();
  const bank = new AudioBank(["bell", "water", "bad"],
    loader.load.bind(loader), backend, 2);
  equal(bank.play("bell").reason, "not-ready");
  equal((await bank.load("unknown")).reason, "unknown-asset");
  const p = bank.load("bell");
  equal(bank.load("bell"), p);
  await flush();
  equal(loader.requests.length, 1);
  equal(bank.snapshot().loading, 1);
  loader.requests[0].resolve({ duration: 0.4, tag: "bell-v1" });
  equal(await p, { ok: true, key: "bell" });
  equal(await bank.load("bell"), { ok: true, key: "bell" });
  equal(loader.requests.length, 1);
  backend.running = false;
  equal(bank.play("bell").reason, "locked");
  backend.running = true;
  const first = bank.play("bell");
  const second = bank.play("bell");
  truth(first.ok && second.ok && first.id !== second.id);
  equal(backend.nodes[0].buffer, backend.nodes[1].buffer);
  equal(bank.play("bell").reason, "voice-limit");
  equal(bank.unload("bell").reason, "in-use");
  equal(bank.stop(first.id), true);
  equal(bank.stop(first.id), false);
  equal(bank.snapshot().users, 1);
  equal(backend.nodes[0].disposalCount, 1);
  backend.advance(0.4);
  equal(bank.snapshot().voices, 0);
  equal(bank.snapshot().users, 0);
  equal(backend.nodes[1].disposalCount, 1);
  equal(bank.unload("bell"), { ok: true });

  // Old load returns after new load of exactly the same key.
  const old = bank.load("water");
  await flush();
  const oldRequest = loader.requests.at(-1);
  equal(bank.unload("water"), { ok: true });
  equal(oldRequest.signal.aborted, true);
  const fresh = bank.load("water");
  await flush();
  const freshRequest = loader.requests.at(-1);
  freshRequest.resolve({ duration: 8, tag: "new-water" });
  equal(await fresh, { ok: true, key: "water" });
  oldRequest.resolve({ duration: 99, tag: "obsolete-water" });
  equal((await old).reason, "stale");
  const loop = bank.play("water", { loop: true, loopStart: 1, loopEnd: 5 });
  truth(loop.ok);
  equal(backend.nodes.at(-1).buffer.tag, "new-water");
  backend.advance(80);
  equal(bank.snapshot().voices, 1);
  equal(bank.unload("water").reason, "in-use");
  equal(bank.stop(loop.id), true);
  equal(bank.snapshot().users, 0);
  equal(bank.play("water", { loop: true, loopStart: 5, loopEnd: 1 }).reason,
    "invalid-options");
  equal(bank.play("water", { offset: 8 }).reason, "invalid-options");
  equal(bank.play("water", { loop: "yes" }).reason, "invalid-options");
  equal(bank.play("water", { loop: true, loopStart: 1, loopEnd: 5, offset: 0 }).reason,
    "invalid-options");

  // Error, explicit retry and invalid decoded metadata.
  let failure = bank.load("bad");
  await flush();
  loader.requests.at(-1).reject(new Error("decode failure"));
  equal((await failure).reason, "load-failed");
  equal(bank.snapshot().failed, 1);
  await settleLoad(bank, loader, "bad", 2);
  equal(bank.snapshot().failed, 0);
  equal(bank.unload("bad"), { ok: true });
  failure = bank.load("bad");
  await flush();
  loader.requests.at(-1).resolve({ duration: NaN });
  equal((await failure).reason, "load-failed");
  equal(bank.play("bad").reason, "not-ready");

  backend.failCreate = true;
  equal(bank.play("water").reason, "backend-create");
  equal(bank.snapshot().users, 0);
  backend.failStart = true;
  equal(bank.play("water").reason, "backend-start");
  equal(bank.snapshot().users, 0);
  equal(backend.nodes.at(-1).disposalCount, 1);

  // Many lifetime cycles: no negative refcount or unreleased managed voice.
  for (let i = 0; i < 500; i++) {
    const voice = bank.play("water", { offset: (i % 7) / 2 });
    truth(voice.ok);
    equal(bank.snapshot().users, bank.snapshot().voices);
    equal(bank.stop(voice.id), true);
    equal(bank.stop(voice.id), false);
    equal(bank.snapshot().users, 0);
    equal(bank.snapshot().voices, 0);
  }
  truth(bank.diagnostics.length <= 32);
  for (const node of backend.nodes) equal(node.disposalCount, 1);

  // Validate half-open loop interval and repeated boundaries numerically.
  const o = { loop: true, loopStart: 1.25, loopEnd: 4.75 };
  truth(Math.abs(positionAt(8, o, 7.6) - 1.85) < 1e-12);
  equal(positionAt(8, o, 3.5), 1.25);
  for (let i = 0; i < 1000; i++) {
    const value = positionAt(8, o, i * 0.017);
    truth(value >= 1.25 && value < 4.75);
  }
  equal(positionAt(0.4, {}, 1), 0.4);

  // Close while load pending and voice looping.
  const pending = bank.load("bell");
  await flush();
  const pendingRequest = loader.requests.at(-1);
  truth(bank.play("water", { loop: true }).ok);
  equal(bank.close(), true);
  equal(bank.close(), false);
  equal(pendingRequest.signal.aborted, true);
  pendingRequest.resolve({ duration: 0.4, tag: "late-bell" });
  equal((await pending).reason, "stale");
  equal(bank.snapshot(), { closed: true, loading: 0, ready: 0,
    failed: 0, voices: 0, users: 0 });
  equal(bank.play("water").reason, "closed");
  equal((await bank.load("water")).reason, "closed");
  equal(bank.stop(-1), false);
  equal(backend.running, true); // Bank did not close the shared backend.
  console.log(JSON.stringify({ checks, final: bank.snapshot() }, null, 2));
}
main().catch(error => { console.error(error); process.exitCode = 1; });
```

### 8.1. Cách đọc kết quả

Khi không có assertion thất bại, chương trình in số kiểm tra đã thực hiện và snapshot cuối: `closed` là `true`, còn `loading`, `ready`, `failed`, `voices`, `users` đều bằng 0. Nếu một tính chất sai, Node kết thúc với mã lỗi qua `process.exitCode = 1`; không sửa assertion để làm màn hình xanh.

Với nguyên khối chương trình ở trên, kết quả đối chiếu là:

```json
{
  "checks": 4565,
  "final": {
    "closed": true,
    "loading": 0,
    "ready": 0,
    "failed": 0,
    "voices": 0,
    "users": 0
  }
}
```

Con số 4.565 là số assertion của đúng chương trình này, không phải số voice đồng thời, kết quả benchmark hay số phép đo âm thanh thực.

Các điểm chứng minh được bằng mô hình này:

- Hai yêu cầu nạp đang chờ chia sẻ công việc, thay vì chỉ tình cờ nhận cùng dữ liệu.
- Hai voice có handle khác nhau nhưng dùng cùng một buffer.
- Stop cộng với callback kết thúc đồng bộ không giảm refcount hai lần.
- Kết quả cũ của cùng khóa không ghi đè entry mới.
- Loop không bị backend giả tự kết thúc sau một độ dài tệp.
- Lỗi tạo/start không để lại voice mắc kẹt trong sổ quản lý.
- Đóng bank ngăn cả kết quả tải muộn lẫn lệnh mới.

Những gì chưa được chứng minh: độ chính xác lịch phát của trình duyệt, chất lượng nghe, decode định dạng thật, số byte RAM thực, khả năng chống click, hành vi autoplay trên thiết bị cụ thể và tiêu thụ pin. `FakeBackend` còn giữ mảng node để quan sát số lần dispose; mảng đo thử đó không được sao chép nguyên vào bộ phát sản phẩm vì nó sẽ tự giữ lịch sử và buffer.

### 8.2. Giới hạn cố ý của giao diện

`validOptions()` chỉ áp dụng hợp đồng loop khi `loop === true`; điểm loop không dùng trong one-shot. Thời gian playback rate cố định bằng 1. Mô hình không hỗ trợ lên lịch nguồn ở tương lai, pause từng nguồn, stream, đổi vòng khi đang chạy, fade-out hay đồng bộ nhịp. Khi cần những tính năng đó, bổ sung trạng thái và phép thử tương ứng; đừng lén truyền tham số mà bank chưa biết kiểm tra.

`nextId` tăng dần trong một bank; khi tạo bank mới, handle số có thể trùng bank cũ. Trong sản phẩm, giữ cả tham chiếu bank/scope với handle hoặc dùng ID có generation. Tuyệt đối không gửi handle cũ của cảnh A cho bank mới của cảnh B rồi giả định số đó vẫn cùng đối tượng.

## 9. Cầu nối sang Web Audio thực

Khối dưới đây là adapter để dùng cùng lớp `AudioBank`. Nó cần chạy trong trình duyệt có Web Audio, không phải phần tạo tiếng giả trong Node. Các đường dẫn minh họa phải thay bằng tệp được dự án cho phép sử dụng và phục vụ cùng ứng dụng; không tự tải tài nguyên bên ngoài khi chép ví dụ.

```javascript
function makeWebLoader(context, manifest) {
  return async function loadAudio(key, signal) {
    if (!Object.hasOwn(manifest, key)) throw new Error("unknown asset");
    const response = await fetch(manifest[key], {
      signal, credentials: "same-origin"
    });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const bytes = await response.arrayBuffer();
    if (signal.aborted) throw new DOMException("Canceled", "AbortError");
    const buffer = await context.decodeAudioData(bytes);
    // decodeAudioData has no AbortSignal parameter.
    if (signal.aborted) throw new DOMException("Canceled", "AbortError");
    return buffer;
  };
}
function makeWebBackend(context, destination = context.destination) {
  return {
    get running() { return context.state === "running"; },
    create(buffer, options, onEnded) {
      let source = null;
      let gain = null;
      let started = false;
      let disposed = false;
      const dispose = () => {
        if (disposed) return;
        disposed = true;
        if (source) {
          source.onended = null;
          source.disconnect();
        }
        if (gain) gain.disconnect();
        source = null;
        gain = null;
      };
      try {
        source = context.createBufferSource();
        gain = context.createGain();
        gain.gain.value = 0.2; // Demo level, not a loudness/safety guarantee.
        source.buffer = buffer;
        source.loop = options.loop;
        source.loopStart = options.loopStart;
        source.loopEnd = options.loopEnd;
        source.onended = onEnded;
        source.connect(gain);
        gain.connect(destination);
        return {
          start() {
            source.start(context.currentTime, options.offset);
            started = true;
          },
          stop() { if (started && !disposed) source.stop(); },
          dispose
        };
      } catch (error) {
        dispose();
        throw error;
      }
    }
  };
}
```

Ở đây mỗi `create()` tạo một source mới và gain riêng. Khi source hết hoặc bank dừng nó, `dispose()` gỡ callback và kết nối, rồi bỏ tham chiếu. Bỏ tham chiếu cho phép bộ thu gom rác thu hồi về sau; không phải một lệnh buộc trình duyệt trả RAM ngay lập tức. Buffer vẫn có thể được giữ bởi entry ready khác hoặc code bên ngoài.

Mức gain 0,2 chỉ là mức ví dụ tương đối. Không suy ra độ lớn theo dB SPL, độ an toàn nghe hoặc độ cân bằng giữa các tệp. Kiểm thử ở âm lượng thiết bị thấp do người nghe tự chọn, có nút dừng rõ ràng và không dùng âm lượng tăng dần để cố khắc phục lỗi routing.

### 9.1. Mở âm thanh bằng hành động người dùng

Ứng dụng nên có một audio context cấp phù hợp, không tạo context mới mỗi lần bấm chuông. Gọi `resume()` trực tiếp trong handler tương tác và xử lý Promise; sau khi thành công mới đọc lại trạng thái cảnh và yêu cầu phát. `resume()` có thể bị từ chối nếu context đã đóng. [Tài liệu AudioContext.resume](https://developer.mozilla.org/en-US/docs/Web/API/AudioContext/resume).

Một trình tự tích hợp hợp lý:

1. Cấp ứng dụng tạo hoặc cung cấp context theo chính sách nền tảng và quyền người dùng.
2. Cảnh tạo bank với manifest đã biết và giữ trạng thái `alive = true`.
3. Preload asset; hiển thị ready/failed, không tự phát khi nạp xong.
4. Handler “Bật âm thanh” gọi `context.resume()` ngay trong tương tác, rồi kiểm tra `alive` và `context.state`.
5. Một hành động chơi hiện tại gọi `bank.play()` và lưu handle nếu cần dừng.
6. Khi rời cảnh, đặt `alive = false` trước, gỡ handler của cảnh, gọi `bank.close()`.
7. Chỉ chủ sở hữu context cấp ứng dụng mới được quyết định đóng context khi toàn bộ ứng dụng không cần nữa.

Nếu `resume()` giải quyết sau khi cảnh đóng, kiểm tra `alive` ngăn handler tiếp tục thao tác với cảnh cũ. Nếu người dùng chọn không bật, giữ âm thanh tắt và vẫn thể hiện thành công/từ chối bằng hình ảnh. Không tự lặp yêu cầu mở âm thanh sau mỗi frame.

### 9.2. Hợp đồng khi backend lỗi

`create()` không được start hoặc gọi callback kết thúc trước khi trả node. Nếu lỗi nửa chừng, adapter tự gỡ các node đã tạo rồi ném lỗi. `start()` phải hoặc bắt đầu thành công, hoặc ném lỗi để bank gọi đường thu hồi. `dispose()` là thao tác có thể gọi lại an toàn và phải gỡ đường âm thanh ngay cả khi `stop()` gặp lỗi.

Adapter minh họa chưa có bus quản lý của trò chơi, crossfade hoặc điều chỉnh theo cài đặt. Dự án thật có thể nối `destination` tới bus của cảnh thay vì `context.destination`. Không cho từng hiệu ứng tự thay âm lượng master của cả ứng dụng. Hãy thử đường lỗi có kiểm soát trong adapter, nhưng không cố tạo lỗi bằng cách phát mức âm lớn hoặc số voice không giới hạn.

## 10. Thử nghiệm tích hợp: nghe được chưa phải đã đúng

Bộ test mô hình nên chạy nhanh và lặp lại được, nhưng cần thêm một ma trận kiểm tra với tệp và thiết bị thực. Mỗi dòng ghi rõ điều kiện, hành động, kết quả mong muốn và bằng chứng thu được; tách cảm nhận nghe khỏi log điều khiển.

| Điều kiện thử | Hành động | Kết quả cần kiểm |
|---|---|---|
| Asset nhỏ hợp lệ, context đã running | Phát chuông hai lần nhanh | Hai voice độc lập, không lỗi start lại nguồn cũ |
| Trước thao tác bật âm thanh | Bấm thao tác không quan trọng | UI vẫn hoạt động, không có hàng đợi tiếng cũ phát bù |
| Tệp không tồn tại hoặc sai định dạng | Nạp rồi thử lại có chủ đích | Có trạng thái lỗi, không retry theo frame |
| Tải bị trì hoãn | Rời cảnh trước khi hoàn thành | Không tự phát hoặc ghi entry lại cảnh cũ |
| Nạp cùng khóa nhiều nơi trong cùng bank | Bấm nhanh trước ready | Chỉ một công việc decode cho đời entry đó |
| Vòng nước đang chạy | Stop hai lần rồi rời cảnh | Không lỗi, không còn đường phát thuộc cảnh |
| Thiết bị/loa bị tắt tiếng | Phát asset ready | Log accepted không bị ghi thành “đã nghe xác nhận” |
| Đổi tab hoặc hệ điều hành gián đoạn | Quay lại ứng dụng | UI phản ánh context hiện tại, không giả định thời gian audio bằng thời gian tường |
| Điểm lặp đã biên tập | Nghe vài vòng ở mức thoải mái | Kiểm tra click, khoảng lặng, đuôi âm; không chỉ nhìn cờ loop |
| Ngân sách bộ nhớ hạn chế | Vào/ra cảnh lặp nhiều lần | Số entry/voice có giới hạn; đo RAM bằng công cụ nền tảng |

Một snapshot bằng 0 chỉ nói bank không còn giữ các đối tượng được đếm. Nếu ứng dụng vẫn giữ closure của cảnh, mảng lịch sử chứa node hoặc một cache toàn cục giữ buffer, bộ nhớ có thể chưa giảm. Chẩn đoán bằng đường tham chiếu và công cụ của môi trường, không thêm `close()` khắp nơi để ép giảm số đếm.

Độ trễ đầu ra cần phương pháp đo tương ứng. Khoảng từ bấm nút đến lệnh `start()` là độ trễ ở tầng ứng dụng, không bao gồm mọi phần của đường audio và thiết bị. Đừng đổi nhãn một số đo thời gian JavaScript thành “độ trễ tới tai”. Bài này không tiến hành đo audio hoặc nghe thử thực tế.

## 11. Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân có thể có | Kiểm tra và cách sửa |
|---|---|---|
| Lần đầu nghe, lần hai lỗi | Gọi start lại cùng source | Log danh tính voice/source; tạo source mới nhưng dùng lại buffer |
| Một tiếng dừng kéo theo tiếng khác | Lưu theo asset thay vì handle | Dùng map voice ID, thử hai voice cùng key rồi stop một |
| Rời cảnh rồi âm bỗng xuất hiện | Callback nạp cũ tự phát | Tách load khỏi play; kiểm tra scope và identity sau await |
| Unload xong callback đưa dữ liệu trở lại | Chỉ gọi abort, không vô hiệu logic | Xóa entry trước; chặn callback không còn là entry hiện tại |
| Cùng asset bị decode nhiều lần | Chỉ cache sau khi ready | Cache cả Promise ở trạng thái loading |
| Refcount âm hoặc cleanup lặp | Stop và ended cùng giảm số đếm | Hội tụ về finish có cờ done; thử callback đồng bộ lẫn muộn |
| Asset không được giải phóng | Voice hết nhưng vẫn nằm trong map | Gắn kết thúc tự nhiên với finish; loại lịch sử giữ node khỏi bản sản phẩm |
| Ready nhưng im lặng | Context không running, routing hoặc thiết bị | Phân biệt state dữ liệu, context và đầu ra; không tăng gain bừa |
| Loop có khe hoặc click | Nối bằng timer, điểm cắt/tệp không phù hợp | Dùng loop ở bộ phát, biên tập và nghe kiểm tra vùng lặp |
| RAM tăng theo thời gian chơi | Decode trùng, cache vô hạn, closure/lịch sử | Đếm công việc và voice, đặt ngân sách cache, kiểm tra tham chiếu |
| Lỗi cứ lặp mỗi frame | Retry thiếu giới hạn | Đưa retry thành hành động hoặc chính sách có backoff |
| Tiếng đã cũ phát sau khi mở âm thanh | Hàng đợi không có hạn dùng | Với hiệu ứng tức thời, từ chối khi locked; chỉ giữ trạng thái âm nền hiện tại |
| Nhạc cảnh khác bị tắt khi thoát cảnh này | Cảnh đóng context toàn cục | Chỉ đóng bank/scope của cảnh; context thuộc lớp ứng dụng |
| Test luôn pass nhưng vẫn giữ buffer | FakeBackend giữ mọi node để đo | Tách instrumentation khỏi backend sản phẩm; kiểm RAM thật |

Khi điều tra, chọn một trường hợp nhỏ có thể lặp: một asset, hai voice, một lần rời cảnh. Ghi key, ID voice, đời scope, chuyển trạng thái và lý do kết thúc. Không ghi URL nhạy cảm, token hoặc dữ liệu người dùng vào log âm thanh; thông tin đủ để gỡ lỗi thường là ID nội bộ và mã lỗi đã lọc.

## 12. Bài thực hành

Mỗi bài dưới là một trường hợp độc lập. Không mang trạng thái bank của bài trước sang bài sau trừ khi đề nói rõ. Các dữ kiện thời gian giả định playback rate bằng 1 và chưa có suspend.

### Bài 1 — Tính ngân sách PCM

Ba asset đều giải mã float32: chuông mono dài 0,5 giây ở 48.000 Hz; nước stereo dài 10 giây ở 48.000 Hz; tiếng xác nhận mono dài 1,25 giây ở 48.000 Hz. Tính tổng byte PCM và MiB, dùng `1 MiB = 1.048.576 byte`. Hai mươi voice cùng dùng buffer nước có nhất thiết làm phần dữ liệu PCM nhân hai mươi không? Nêu ít nhất hai phần chi phí chưa có trong phép tính.

### Bài 2 — Điểm lặp và offset

Một buffer dài 8 giây có vùng lặp `[1,25; 4,75)`, bắt đầu tại 1,25. Tính vị trí nguồn sau 0; 3,5; 7,6 và 11,2 giây. Xác định tính hợp lệ của các cấu hình độc lập: `a=2,b=2`; `a=-0,1,b=4`; `a=1,b=9`; `a=1,b=5,offset=5`; `a=1,b=5,offset=1`. Giải thích vì sao ví dụ không cho offset đúng tại `b`.

### Bài 3 — Hai voice, một buffer

Bank mới có `bell` ready dài 0,4 giây và `maxVoices=2`. Tại thời gian backend 0, gọi play hai lần lấy A và B; gọi play lần thứ ba; stop A; stop A lần nữa; tiến đồng hồ tới 0,4. Sau từng bước, ghi số voice, số users của entry và kết quả lệnh. Khi nào unload được phép thành công? Không được gộp A và B thành một tiếng.

### Bài 4 — Cuộc đua nạp lại cùng khóa

Đời nạp A của `water` đang chờ. Cảnh unload khóa đó rồi nạp đời B. B hoàn thành trước với buffer dài 8 giây; A hoàn thành sau với buffer dài 99 giây. Viết điều kiện chấp nhận callback, nêu trạng thái cuối và chứng minh vì sao chỉ kiểm tra `has("water")` là sai. Thêm một assertion dùng `ControlledLoader` và tag khác nhau để phát hiện nhầm đời.

### Bài 5 — Đóng khi còn yêu cầu bất đồng bộ

Bank mới đang nạp `bell` và đang có một voice loop `water`. Một handler trước đó đã gọi `context.resume()` nhưng Promise chưa giải quyết. Cảnh bị đóng. Liệt kê thứ tự xử lý để: không còn voice thuộc cảnh, tải muộn không đưa dữ liệu trở lại, handler resume không phát tiếng cũ, context dùng chung vẫn sống cho cảnh khác. Nêu những kết quả nào có thể kiểm bằng mock và những kết quả nào cần trình duyệt thật.

### Bài 6 — Thêm fade-out mà không nói dối về vòng đời

Thiết kế mở rộng `stop(id,{fadeSeconds:0.1})` cho một voice còn phát. Không cần viết DSP hoàn chỉnh. Hãy định nghĩa trạng thái mới, lúc giữ/giảm refcount, hành vi stop lần hai, close trong lúc đang fade, context không tiến thời gian và lỗi backend. Đưa ra ít nhất sáu ca nghiệm thu. Chỉ ra vì sao giảm users ngay lúc bắt đầu fade là sai nếu vẫn cần dữ liệu cho đoạn fade.

<details>
<summary>Đáp án và hướng tự đối chiếu sáu bài</summary>

**Bài 1.** Chuông: `0,5 × 48.000 × 1 × 4 = 96.000 byte`. Nước: `10 × 48.000 × 2 × 4 = 3.840.000 byte`. Xác nhận: `1,25 × 48.000 × 1 × 4 = 240.000 byte`. Tổng là `4.176.000 byte`, xấp xỉ `3,98254 MiB`. Hai mươi voice có thể chia sẻ cùng dữ liệu buffer, nên phần PCM không bắt buộc nhân hai mươi; mỗi voice vẫn có source, state và chi phí xử lý riêng. Chưa tính tệp nén, bộ nhớ decode tạm, metadata, node đồ thị hoặc sao chép nội bộ. Không dùng con số này làm bằng chứng RAM thực đã đo.

**Bài 2.** Vòng dài 3,5 giây. Các vị trí là 1,25; 1,25; 1,85; 1,95 giây. Với 11,2 giây, ba vòng dùng 10,5 giây, dư 0,7 nên kết quả 1,95. Bốn cấu hình đầu sai lần lượt vì vòng rỗng, điểm đầu âm, điểm cuối vượt buffer và offset ở biên ngoài của miền nửa mở. Cấu hình cuối hợp lệ. Hợp đồng `[a,b)` tránh hai biểu diễn khác nhau cho cùng biên nối và làm test biên rõ ràng; đây là lựa chọn kiểm tra của bài, không phải lời tuyên bố mọi API phải từ chối cùng một tập đầu vào.

**Bài 3.** Sau A: voices/users là 1/1. Sau B: 2/2. Lần ba bị `voice-limit`, vẫn 2/2. Stop A trả true, còn 1/1. Stop A lần hai trả false, vẫn 1/1. Đến 0,4 giây, B kết thúc, còn 0/0. Unload trước khi B kết thúc bị `in-use`; sau đó thành công. Callback của A nếu đến muộn không được giảm users thêm vì A đã done. Dừng A không thay đổi buffer mà B đang dùng.

**Bài 4.** Điều kiện là bank chưa closed và `entries.get(key) === entryĐãKhởiTạoCôngViệc`. B được chấp nhận, A bị trả `stale`; buffer cuối dài 8 giây, tag của B. Kiểm `has` chỉ biết khóa có mặt, không biết đời hiện tại là B. Có thể cho A tag `obsolete-water`, B tag `new-water`, sau khi cả hai hoàn thành gọi play và assert node mới dùng tag `new-water`. Khối main đã minh họa chính cấu trúc test này. Abort ở A chỉ là yêu cầu hủy; không được bỏ kiểm tra identity ngay cả khi bộ giả lập cố tình phớt lờ signal.

**Bài 5.** Đặt scope `alive=false` trước để mọi continuation thấy cảnh đã đóng; gỡ các handler của cảnh; close bank để stop loop và xóa/invalidate entry; khi Promise resume giải quyết, handler kiểm tra alive và không play. Bank không tự close context mà nó không sở hữu. Mock kiểm được thứ tự logic, zero voice/users và stale callback. Trình duyệt thật cần kiểm autoplay, statechange, routing, kết thúc nguồn và hành vi thiết bị. Nghe hoặc đo đầu ra cần phép thử riêng; mock không chứng minh im lặng vật lý hay độ trễ.

**Bài 6.** Một thiết kế hợp lý có `playing → stopping → done`. Khi nhận fade, giữ voice trong map và giữ users; lên lịch gain về 0 rồi stop nguồn tại mốc audio phù hợp. Stop lần hai có thể giữ deadline cũ hoặc rút ngắn theo chính sách được ghi rõ, nhưng không kéo dài vô hạn. Close có thể chọn dừng cứng và disconnect ngay để không phụ thuộc audio clock bị suspend. Hoàn tất tự nhiên trong lúc fade cũng đi chung finish một lần. Nếu backend lỗi, vẫn gỡ đường âm và sổ quản lý, ghi chẩn đoán. Sáu ca tối thiểu: fade kết thúc đúng; stop hai lần; natural end trước deadline; close trong fade; context suspend rồi close; lỗi scheduling/stop. Ca bổ sung: fadeSeconds âm/NaN bị từ chối; voice không tồn tại; close hai lần. Giảm users ngay khi bắt đầu fade có thể cho unload xóa quyền sở hữu trong khi voice vẫn cần nguồn; chỉ giảm khi voice thực sự được kết thúc hoặc đường âm đã bị ngắt theo hợp đồng.

</details>

## 13. Câu hỏi tự kiểm tra

1. Một buffer và một source node có thể dùng lại giống nhau không? Vì sao?
2. Ready có đủ chứng minh âm đã phát ra thiết bị không?
3. Tại sao load không nên tự play trong callback thành công?
4. Nếu abort không dừng được decode, tính chất nào vẫn phải đúng?
5. Vì sao phải dùng danh tính entry thay vì chỉ dùng key?
6. Stop một voice, unload asset và close context khác nhau ở phạm vi nào?
7. Mô hình dùng thời gian nào để tính loop, và chưa đo được loại độ trễ nào?
8. Làm thế nào nhận ra test instrumentation đang giữ buffer ngoài ý muốn?

Nếu chưa trả lời được, hãy chạy lại trường hợp nhỏ tương ứng và chỉ ra biến chứng minh kết luận. Đừng dùng “vì test pass” thay cho một lập luận về quyền sở hữu, đơn vị thời gian hoặc phạm vi của bằng chứng.

<details>
<summary>Đáp án gợi ý tám câu tự kiểm tra</summary>

1. **Không dùng lại theo cùng một cách.** Buffer là dữ liệu mẫu có thể chia sẻ, còn một `AudioBufferSourceNode` chỉ start một lần. Mỗi lần phát mới cần source mới để có tiến độ và thời điểm dừng độc lập.
2. **Chưa đủ.** Ready chỉ xác nhận dữ liệu đã giải mã trong bank. Context, routing, mức gain và thiết bị vẫn có thể ngăn đầu ra; log chấp nhận play không thay được nghe hoặc phép đo đầu ra.
3. **Vì tải xong không còn đồng nghĩa hành động còn hiệu lực.** Người chơi có thể đã rời cảnh hoặc thao tác đã cũ. Load chỉ cung cấp dữ liệu; cảnh hiện tại quyết định có phát và có quyền tạo voice hay không.
4. **Kết quả cũ không được đổi trạng thái hiện tại hoặc tự phát.** Kiểm tra closed và identity sau ranh giới bất đồng bộ bảo vệ tính chất đó ngay cả khi việc giải mã vật lý vẫn chạy hết; abort chỉ giảm công việc khi tầng dưới hỗ trợ.
5. **Key không chứa đời của công việc.** Sau unload rồi load lại cùng key, entry mới đã tồn tại nên `has(key)` vẫn true với callback cũ. So sánh `entries.get(key) === entry` mới chứng minh callback thuộc đúng entry đang được giữ.
6. **Ba phạm vi khác nhau.** Stop kết thúc một voice theo handle; unload loại entry không còn voice dùng trong bank; close context ảnh hưởng đồng hồ và đồ thị dùng chung. Một cảnh chỉ đóng bank/scope của nó, không tự đóng context mà ứng dụng sở hữu.
7. **Mô hình dùng thời gian backend tiến triển, tương ứng đồng hồ audio theo hợp đồng.** Nó tính vị trí nguồn và kết thúc voice nhưng không đo toàn bộ thời gian từ thao tác đến âm tại tai. Thời gian JavaScript, decode và độ trễ thiết bị phải được tách và đo bằng phương pháp phù hợp.
8. **Kiểm tra đường tham chiếu ngoài sổ quản lý.** `FakeBackend.nodes` giữ mọi node để đếm dispose, nên snapshot voices/users bằng 0 vẫn có thể đi kèm tham chiếu buffer trong lịch sử test. Backend sản phẩm phải bỏ giữ lịch sử vô hạn; xác minh bộ nhớ thật cần công cụ và phiên thử riêng, không chỉ một snapshot.

</details>

## 14. Checklist nghiệm thu

- [ ] Chỉ các key đã khai báo trong manifest được load/play; key lạ có kết quả từ chối xác định.
- [ ] Hai load cùng key đang chờ trả cùng Promise; phép đếm loader chứng minh chỉ một công việc cho đời entry đó.
- [ ] Hai voice cùng buffer có handle riêng; stop một voice không đổi buffer hoặc kết thúc voice kia.
- [ ] Hết voice budget trả `voice-limit` mà không tạo node hoặc tăng users.
- [ ] Stop lặp, ended muộn và close lặp cùng hội tụ cleanup một lần; users không âm.
- [ ] Unload bị từ chối khi entry còn voice; khi đang nạp, unload vô hiệu identity trước khi chấp nhận bất kỳ kết quả muộn nào.
- [ ] Thử A cũ/B mới cùng key, cho B hoàn thành trước A; phát sau đó phải dùng tag và duration của B.
- [ ] Vùng lặp đạt `0 ≤ a < b ≤ D`; offset nằm trong `[a,b)` và phép thử bao gồm đúng biên nối cùng dữ liệu NaN/âm.
- [ ] Close dừng mọi voice, xóa entry, chặn load/play mới và không đóng context dùng chung.
- [ ] Handler resume kiểm tra lại scope sống và state context trước khi phát, không phát bù thao tác đã cũ.
- [ ] Lỗi create/start và decode có chẩn đoán giới hạn, không để lại refcount mắc kẹt hoặc retry theo frame.
- [ ] Biên bản nghiệm thu tách assertion mô hình khỏi autoplay, nghe loop/click, routing, RAM và độ trễ thực; thông tin chơi quan trọng vẫn có phản hồi không phụ thuộc âm thanh.

## 15. Tài liệu tham khảo

Những nguồn dưới đây giải thích API và cơ chế nền. Kiến trúc bank, số liệu khu vườn, chính sách từ chối play và bộ thử giả lập là mô hình giảng dạy tự xây dựng của bài; không phải khuyến cáo mọi trò chơi đều phải tổ chức y hệt. Tài liệu web có thể cập nhật; khi tích hợp cần kiểm API trên trình duyệt và phiên bản công cụ thực tế của dự án.

1. [W3C — Web Audio API, AudioBufferSourceNode](https://webaudio.github.io/web-audio-api/#AudioBufferSourceNode): nguồn chuẩn để đối chiếu mô hình buffer source và hành vi điều khiển playback.
2. [MDN — AudioBufferSourceNode](https://developer.mozilla.org/en-US/docs/Web/API/AudioBufferSourceNode): source dùng một lần, buffer có thể dùng chung và các thuộc tính cơ bản.
3. [MDN — BaseAudioContext.decodeAudioData](https://developer.mozilla.org/en-US/docs/Web/API/BaseAudioContext/decodeAudioData): đầu vào dữ liệu tệp hoàn chỉnh và kết quả giải mã bất đồng bộ.
4. [MDN — AudioScheduledSourceNode.stop](https://developer.mozilla.org/en-US/docs/Web/API/AudioScheduledSourceNode/stop): lịch dừng theo đồng hồ context và điều kiện lỗi.
5. [MDN — AudioBufferSourceNode.loopStart](https://developer.mozilla.org/en-US/docs/Web/API/AudioBufferSourceNode/loopStart): đơn vị và ý nghĩa mốc lặp trong buffer.
6. [MDN — AudioContext.resume](https://developer.mozilla.org/en-US/docs/Web/API/AudioContext/resume): Promise mở lại tiến triển context và trường hợp context đã đóng.
7. [MDN — Autoplay guide](https://developer.mozilla.org/en-US/docs/Web/Media/Guides/Autoplay): điều kiện phát tự động và vai trò tương tác người dùng.
8. [MDN — AbortController.abort](https://developer.mozilla.org/en-US/docs/Web/API/AbortController/abort): phạm vi yêu cầu hủy ở tầng đọc tài nguyên; không thay thế kiểm tra quyền sở hữu sau bất đồng bộ.
