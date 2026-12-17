# Quản lý độ trễ, nén và bộ nhớ âm thanh

> **Trọng tâm bài học:** Phân biệt độ trễ phía ứng dụng với độ trễ nghe được, rồi chọn nén, nạp và giữ dữ liệu bằng ngân sách có đơn vị rõ ràng. **Nguyên tắc cốt lõi:** tính cả dữ liệu đang dùng, phần đặt chỗ và các tầng streaming; kiểm chứng chính sách bằng mô hình nhưng chỉ kết luận về thiết bị bằng phép đo thật tương ứng.

## Mục tiêu học tập

- Vẽ đường đi từ sự kiện gameplay đến mẫu âm thanh đầu tiên và chỉ ra phần nào đã đo, phần nào chỉ được ước lượng.
- Tính byte PCM từ số khung mẫu, số kênh và kiểu mẫu; phân biệt byte truyền tải, bộ đệm giải mã và tổng bộ nhớ tiến trình.
- Chọn dữ liệu giải mã thường trú, giải mã khi cần hoặc streaming theo loại cue, tần suất sử dụng và giới hạn của backend.
- Dùng đặt chỗ trước khi giải mã, lease khi đang sử dụng và chính sách loại bỏ hữu hạn để tránh làm rỗng cache đang phát.
- Tính dung lượng hàng đợi streaming theo thời gian đệm; xử lý thiếu dữ liệu, kết thúc bình thường và áp lực ngược thành những trường hợp khác nhau.
- Đọc phân vị của một tập nhật ký mà không biến mẫu thiếu, yêu cầu bị hủy hay số liệu giả lập thành bằng chứng về trải nghiệm nghe thực tế.

Khi nhân vật đặt một hạt giống xuống đất, tiếng “tách” đến muộn có thể làm thao tác có vẻ không được ghi nhận. Nhưng sửa bằng cách giải nén sẵn toàn bộ thư viện lại có thể khiến điện thoại thiếu bộ nhớ ngay khi vào vườn. Hai triệu chứng liên quan đến âm thanh nhưng không có cùng cách chữa: một bên là đường đi của một sự kiện theo thời gian, bên kia là vòng đời của dữ liệu trong bộ nhớ.

Bài này xây dựng một cách quyết định có kiểm chứng: tính đúng kích thước ở từng dạng biểu diễn, đưa công việc chuẩn bị ra khỏi đường phản hồi quan trọng, giữ ngân sách cho cả phần đã dùng lẫn phần đang chờ hoàn tất, rồi đo riêng độ trễ phía ứng dụng và độ trễ thực sự nghe được. Những con số của khu vườn và chương trình bên dưới là dữ liệu học tập tự tạo, không phải kết quả benchmark của engine, trình duyệt hay thiết bị nào.

## 1. Bối cảnh và kiến thức cần có

Cần biết đơn vị giây/mili giây, Promise hoặc tác vụ bất đồng bộ, bản đồ khóa–giá trị và vòng lặp cập nhật trò chơi. Ví dụ chạy bằng JavaScript với Node.js, không cần loa, tài khoản, mạng hay thư viện âm thanh. Có thể chuyển ý tưởng sang Unity, Godot hoặc backend riêng, nhưng không được mặc định cách giải mã và cấp phát giống nhau.

## 2. Độ trễ không phải một số duy nhất

### 2.1 Chốt hai đầu của phép đo

Ít nhất có bốn phép đo thường bị gọi chung là “audio latency”:

| Phép đo | Mốc đầu và mốc cuối | Dùng để trả lời | Không tự chứng minh |
|---|---|---|---|
| Độ trễ điều phối | Sự kiện gameplay được ghi nhận → gửi yêu cầu cho lớp âm thanh | Hàng đợi sự kiện hoặc khung game có làm chậm không? | Thiết bị đã phát ra âm thanh |
| Thời gian chuẩn bị tài nguyên | Bắt đầu yêu cầu asset → dữ liệu đủ sẵn sàng cho cách phát đã chọn | Đọc, tải, giải mã hoặc khởi tạo đang tốn bao lâu? | Âm thanh đã bắt đầu |
| Độ trễ phía ứng dụng | Sự kiện → ứng dụng nộp lệnh phát hợp lệ | Đường code quan trọng đã xử lý xong lúc nào? | Mẫu âm thanh đã tới tai |
| Độ trễ đầu-cuối | Một tín hiệu đầu vào được xác định → âm thanh được quan sát ở đầu ra được xác định | Trải nghiệm phản hồi trên cấu hình thử là bao nhiêu? | Mọi thiết bị, mọi đường xuất âm thanh đều như vậy |

Một lời gọi `play()` trả về không có nghĩa là loa đã rung. Tương tự, `decode` xong chỉ nói dữ liệu giải mã có sẵn, không nói nguồn đã được nối, context đã chạy hay bộ đệm đầu ra đã tiêu thụ.

Nếu dùng quay phim hoặc thu âm để đối chiếu, phải mô tả tín hiệu đầu vào, cách đồng bộ hai đầu, đường thu, tần số ghi, cách nhận diện onset và sai số. Phép loopback điện không tự bao gồm mọi phần của đường âm học; phép thu qua micro lại có thêm đường truyền và xử lý của hệ thu. Giữ nhãn phương pháp đo, không gộp chúng thành một cột không chú giải.

### 2.2 Tách đường đi trước khi tối ưu

Xét cue đặt hạt giống. Trên một lần chạy lạnh, đường đi có thể gồm:

1. Thiết bị đầu vào tạo sự kiện.
2. Game nhận và xác nhận thao tác hợp lệ.
3. Lớp âm thanh tra cue, tìm dữ liệu hoặc khởi động yêu cầu nạp.
4. Bộ đọc lấy byte nén từ gói cài đặt, bộ nhớ đệm hoặc mạng.
5. Bộ giải mã tạo dữ liệu PCM hoặc đủ khối đầu tiên cho stream.
6. Bộ lập lịch nộp nguồn và thời điểm bắt đầu.
7. Đồ thị DSP trộn, hiệu ứng và đổi cấu hình kênh nếu cần.
8. Hệ thống đầu ra và thiết bị tiêu thụ các mẫu đã chuẩn bị.
9. Tín hiệu đạt mốc có thể nhận biết trong phép đo.

Một lần chạy ấm có thể bỏ bước 4–5 khỏi đường của sự kiện, nhưng không tự bỏ bước 1–2 hoặc 6–9. “Ấm” cũng cần nhãn rõ: file trong cache đĩa, byte nén trong RAM, PCM đã giải mã, context đã resume và stream đã có dữ liệu là các trạng thái khác nhau.

Không cộng tùy tiện thời gian của những tác vụ chạy song song. Nếu hai asset nạp đồng thời, tổng thời gian chờ của cảnh không nhất thiết bằng tổng thời gian từng asset. Cần theo dõi đường phụ thuộc thực tế, bao gồm cả lúc một tác vụ phải đợi giới hạn số job.

### 2.3 Bộ đệm có chi phí nhưng cũng có nhiệm vụ

Nếu một khối có Q khung mẫu và tần số fs khung/giây, thời gian âm thanh chứa trong khối là:

**Tkhối = Q / fs giây.**

Với Q = 256 và fs = 48.000 Hz, khối chứa khoảng 5,333 ms âm thanh. Đây là phép chia đơn vị, không phải kết luận hệ thống chỉ trễ 5,333 ms. Có thể có nhiều khối, hàng đợi ở tầng khác, thời gian giải mã và phần cứng.

Giảm Q có thể làm hệ thống phải gọi xử lý thường xuyên hơn. Nếu không xử lý kịp hạn, kết quả có thể là đứt tiếng chứ không phải “độ trễ thấp hơn miễn phí”. Cần thử đồng thời độ ổn định và thời gian đáp ứng trên bản build và thiết bị đích.

Trong Web Audio, `baseLatency` mô tả phần độ trễ xử lý từ cuối đồ thị tới hệ thống âm thanh chủ; `outputLatency` là ước lượng phần đầu ra tới khi thiết bị xử lý mẫu đầu của bộ đệm. Chúng có đơn vị giây và không thay thế phép đo đầu-cuối. Đọc đúng ý nghĩa và kiểm tra hỗ trợ của API, không cộng lại vào một phép đo vốn đã bao gồm cùng đoạn đường. [MDN: baseLatency](https://developer.mozilla.org/en-US/docs/Web/API/AudioContext/baseLatency), [MDN: outputLatency](https://developer.mozilla.org/en-US/docs/Web/API/AudioContext/outputLatency).

### 2.4 Độ trễ chủ ý và thời điểm nghe được

Đặt một nguồn nhạc vào thời điểm tương lai có thể giúp khớp nhịp, nhưng khoảng nhìn trước đó là độ trễ được chọn có chủ ý. Không áp dụng nguyên xi một cửa sổ lập lịch dài của nhạc nền cho tiếng xác nhận nút bấm rồi coi mọi độ chậm là lỗi codec.

Một asset còn có thể chứa im lặng đầu file hoặc fade-in sáng tạo. Khi đo, cần phân biệt:

- Thời điểm nguồn bắt đầu tiêu thụ mẫu.
- Thời điểm mẫu khác không xuất hiện.
- Thời điểm vượt ngưỡng onset đã định nghĩa.
- Thời điểm người tham gia nhận biết được tín hiệu trong bối cảnh.

Cắt im lặng thừa có thể sửa một phần độ chậm, nhưng không được cắt mất phần chuẩn bị mang ý nghĩa thẩm mỹ hoặc làm hỏng điểm lặp. Hãy kiểm tra asset và thiết kế cue trước khi đổi cấu hình DSP.

## 3. Ba kích thước của cùng một asset

### 3.1 File nhỏ không đồng nghĩa PCM nhỏ

Một đoạn nhạc có thể chiếm ít byte trong gói cài đặt nhờ mã hóa nén, nhưng khi được giải mã hoàn toàn sẽ trở thành một dãy mẫu có kích thước phụ thuộc thời lượng, số kênh, tần số và dạng mẫu.

Đặt:

- F: số khung mẫu trong một kênh.
- C: số kênh.
- B: số byte cho mỗi mẫu của một kênh.
- fs: số khung mẫu mỗi giây.

Khi biết F chính xác:

**Mpcm = F × C × B byte.**

Nếu chỉ ước lượng từ thời lượng D:

**F ≈ D × fs**, với quy tắc làm tròn rõ ràng.

“Khung mẫu” ở đây chứa một mẫu của mỗi kênh tại cùng vị trí thời gian, không phải một khung hình game. Âm thanh stereo có C = 2, không nhân thời lượng thêm hai lần.

Trong `AudioBuffer` của Web Audio, dữ liệu kênh được truy cập như mẫu Float32; bài dùng B = 4 cho mô hình dữ liệu giải mã này. Đây không phải lời khẳng định mọi engine giữ mọi clip bằng Float32. Khi đã có buffer thật, lấy số khung và số kênh thực tế, thay vì dùng thuộc tính của file gốc sau một quá trình resample. [W3C: Web Audio API 1.0](https://www.w3.org/TR/webaudio-1.0/).

### 3.2 Ví dụ số học độc lập với codec

Một bản nhạc 180 giây, stereo, 48.000 Hz:

- F = 180 × 48.000 = 8.640.000 khung.
- PCM Float32 = 8.640.000 × 2 × 4 = **69.120.000 byte**.
- Chia 1.048.576 được **65,91796875 MiB**.

Nếu giả sử luồng nén CBR 128 kbit/s:

- Ước lượng payload = 180 × 128.000 / 8 = **2.880.000 byte**.
- Tương đương khoảng **2,747 MiB**.
- Công thức này chưa cộng header, metadata hoặc chi phí container; với VBR phải dùng dung lượng file hoặc thống kê bitrate thực tế.

Không có mâu thuẫn khi file khoảng vài MiB tạo ra PCM vài chục MiB. Cũng không được dùng tỉ lệ trong ví dụ này như một “hệ số giải nén chuẩn” cho mọi nội dung.

Dùng đúng đơn vị: 1 MB = 1.000.000 byte; 1 MiB = 1.048.576 byte; bitrate thường dùng bit/giây. Nhầm bit với byte làm ước lượng lệch tám lần.

### 3.3 Bộ nhớ đỉnh không chỉ có dữ liệu còn giữ

Một ước lượng tổng quát cho việc rà soát là:

**Mđỉnh ≈ Mnén-đang-giữ + MPCM-đang-giữ + Mđặt-chỗ + Mstream + Mdecoder + MDSP + Msao-chép + Mmetadata.**

Các số hạng phải cùng một miền hạch toán. Nếu bộ theo dõi đã tính đầu ra của job vào PCM thì không cộng lại đầu ra đó vào đặt chỗ. Nếu công cụ engine gộp decoder vào một nhóm âm thanh khác, ghi rõ cách đối chiếu.

Không coi công thức này là phép đo RAM thực. Nó nhắc ta tìm những khoản thường bị bỏ sót:

- Byte tải về vẫn còn được Promise, closure hoặc cache nén tham chiếu.
- Hai bản PCM do chuyển đổi hoặc sao chép dữ liệu.
- Đầu ra giải mã đang được tạo trước khi cache chấp nhận.
- Hai nhạc nền và hai bộ đệm stream trong lúc crossfade.
- Tail của hiệu ứng vẫn chạy sau khi nguồn dừng.
- Bộ nhớ cấp phát theo pool chưa được trả lại cho hệ điều hành.
- Tác vụ cảnh cũ hoàn tất sau khi người chơi đã chuyển cảnh.

Giải phóng một tham chiếu là bước quản lý vòng đời, không phải bảo đảm số RAM của tiến trình giảm tức thì. Phải xem allocator, backend và công cụ đo thực tế. Đừng kết luận rò rỉ chỉ từ việc số “reserved” chưa giảm; cũng đừng bỏ qua một xu hướng tăng không có giới hạn.

### 3.4 Dùng chung dữ liệu, không nhân nhầm theo số voice

Mười lần phát cùng một tiếng bước chân có thể dùng chung một dữ liệu giải mã bất biến nhưng có mười trạng thái phát riêng. Nhân nguyên PCM của clip với mười sẽ phóng đại nếu backend thật sự chia sẻ.

Chiều ngược lại, một bộ giải mã theo voice, một bản sao do API trả ra hoặc một hiệu ứng theo nguồn có thể tạo chi phí riêng. Vì thế bảng ngân sách nên tách:

| Khoản | Đơn vị số lượng | Cần xác nhận |
|---|---|---|
| Dữ liệu clip đã giải mã | Asset duy nhất | Có chia sẻ giữa voice không? |
| Trạng thái voice | Voice đồng thời | Giới hạn thực và chi phí backend |
| Decoder đang hoạt động | Decoder/stream/voice tùy backend | Có dùng chung hay không? |
| Bộ đệm ring | Stream đồng thời | Số kênh, độ dài và dạng mẫu |
| Hiệu ứng | Instance hoặc bus | Tail, buffer và trạng thái riêng |
| Metadata quản lý | Entry/job/lease | Có giới hạn số lượng độc lập không? |

Tối ưu bộ nhớ đúng là giảm một khoản có thật. Giảm số voice không chắc đã giảm phần PCM giữ thường trú; giảm số clip không chắc đã giải quyết đỉnh DSP CPU.

## 4. Nén và chính sách nạp là hai quyết định khác nhau

### 4.1 Không dùng đuôi file làm toàn bộ chính sách

Container, codec, cấu hình import và cách nạp ở runtime là bốn lớp cần phân biệt. Một file nén trên đĩa có thể được giải mã toàn bộ khi vào cảnh. Một tài nguyên gọi là “stream” trong engine có thể là luồng mẫu từ bộ nhớ, không phải tải mạng từng mảnh.

Đặt câu hỏi theo thứ tự:

1. Nội dung dùng để làm gì, và phản hồi đầu tiên cần sẵn lúc nào?
2. Backend có hỗ trợ loại nội dung và codec trên nền tảng đích không?
3. Dữ liệu nằm trên đĩa, RAM nén, RAM giải mã hay hàng đợi ngắn?
4. Ai trả chi phí decode, ở lúc nạp hay khi phát?
5. Trong cảnh đông nhất có bao nhiêu voice, stream và job cùng tồn tại?
6. Khi thiếu dữ liệu hoặc thiếu ngân sách, hệ thống làm gì thay vì treo game?

Thay codec nhưng giữ nguyên kiểu giải nén thường trú có thể giảm gói tải mà gần như không giảm kích thước PCM. Đổi kiểu nạp lại có thể chuyển chi phí sang lúc phát dù file vẫn giống nhau.

### 4.2 Ba chiến lược có điều kiện

| Chiến lược | Chuẩn bị | Lợi ích chính | Giá phải trả | Ứng viên trong khu vườn |
|---|---|---|---|---|
| Giải mã và giữ thường trú | Nạp trước vùng tương tác | Loại đọc/decode khỏi đường phản hồi ấm | RAM cho asset; vẫn có chi phí voice/DSP/đầu ra | Cue UI ngắn, bước chân lặp nhiều |
| Giữ nén hoặc giải mã khi cần | Chọn một chính sách rõ theo backend | Giảm lượng PCM phải giữ cùng lúc | Decode, queue hoặc đợi lần đầu; cần điều tiết job | Chuông hiếm, hội thoại được báo trước |
| Streaming từng phần | Có backend stream và bộ đệm hữu hạn | Không cần giữ PCM của toàn bài dài | I/O, decoder, bộ đệm, underrun, seek/loop phức tạp | Nhạc và nền môi trường dài |

Đây là cách phân tích, không phải quy tắc “ngắn luôn PCM, dài luôn stream”. Một thiết bị có ngân sách CPU khác, một đoạn thoại phải khớp miệng ngay hoặc một bản nhạc tương tác có nhiều stem có thể làm thay đổi lựa chọn.

Unity phân biệt các kiểu nạp như Decompress On Load, Compressed In Memory và Streaming; lựa chọn điều chuyển công việc giải nén và phần dữ liệu được giữ. Cần kiểm tra platform override và build đích, không suy từ preset trên máy phát triển. [Unity 6.0: Audio Clip Import Settings](https://docs.unity.com/en-us/engine/6000.0/manual/audio/reference/class-audio-clip).

Godot có tùy chọn import khác nhau cho WAV, Ogg Vorbis và MP3; cấu hình kênh, tần số và nén cũng ảnh hưởng tài nguyên. Lấy tài liệu đúng phiên bản đang dùng, không chép một bảng chi phí của phiên bản khác thành số đo dự án. [Godot 4.5: Importing audio samples](https://docs.godotengine.org/en/4.5/tutorials/assets_pipeline/importing_audio_samples.html).

### 4.3 Giữ chất lượng theo ngữ cảnh

Những thay đổi cần kiểm tra bằng nghe và bằng dữ liệu, không chỉ bằng byte:

- **Mono thay stereo:** có thể phù hợp với một nguồn điểm, nhưng không tự phù hợp với nhạc hoặc nền có hình ảnh stereo chủ ý.
- **Giảm sample rate:** giảm số mẫu của biểu diễn PCM tương ứng, nhưng cần lọc/resample đúng; không xóa cơ học mỗi mẫu thứ hai. Nếu backend resample lại về cùng tần số đích, không tính tiết kiệm PCM runtime như thể tần số vẫn thấp hơn.
- **Đổi bitrate hoặc codec:** nghe artifact trên chính nội dung, kiểm tra cue rất ngắn, tail, âm sắc và chi phí trên thiết bị yếu.
- **Cắt asset:** loại im lặng thừa có thể có ích, nhưng phải bảo toàn loop và fade theo ý đồ.
- **Giảm biến thể:** tiết kiệm dữ liệu duy nhất nhưng có thể tạo cảm giác lặp. Cần cân đối với tần suất nghe, không chỉ số file.

Giữ bản nguồn chất lượng cao trong quy trình nội dung; tạo bản phân phối phù hợp bằng import/build. Tránh nén mất dữ liệu nhiều vòng khi mỗi lần xuất lại lấy file đã nén làm nguồn.

### 4.4 Giới hạn quan trọng của ví dụ Web Audio

`decodeAudioData()` nhận dữ liệu file đầy đủ và trả buffer đã giải mã, có resample theo context. Nó không phải API “đưa bất kỳ mảnh byte nào vào để streaming tự chạy”. Muốn stream phải chọn backend phù hợp và xử lý ranh giới container/codec, quyền phát, lỗi và backpressure đúng cách. [MDN: decodeAudioData](https://developer.mozilla.org/en-US/docs/Web/API/BaseAudioContext/decodeAudioData).

Vì vậy mô hình hàng đợi khung mẫu ở mục 8 không được quảng cáo như một decoder streaming hoàn chỉnh. Nó chỉ giúp kiểm tra chính sách dung lượng, mốc nạp lại và phản ứng khi thiếu dữ liệu.

## 5. Sản phẩm mẫu: khu vườn có 4 MiB cache giải mã

### 5.1 Dữ kiện và đầu ra mong muốn

Một nguyên mẫu vườn cây dùng biểu diễn Float32, 48.000 Hz cho các buffer được giải mã hoàn toàn trong mô hình. Ngân sách **cache PCM giữ lại** là 4 MiB = 4.194.304 byte, không phải ngân sách RAM của toàn hệ thống âm thanh. Giới hạn metadata là 8 entry tính cả đang giải mã và 32 lease đang dùng.

Có các asset độc lập sau:

| Asset | Thời lượng, kênh | Byte PCM trong mô hình | Chính sách ban đầu |
|---|---|---:|---|
| Xác nhận UI | 0,1 s, mono | 19.200 | Giải mã trước vùng tương tác |
| Bốn biến thể bước chân | Mỗi biến thể 0,4 s, mono | Tổng 307.200 | Giải mã trước, dùng chung dữ liệu mỗi biến thể |
| Tưới cây | 2,5 s, mono | 480.000 | Chuẩn bị trước khi cấp công cụ |
| Chuông nhà kính | 1,2 s, stereo | 460.800 | Cache có thể loại bỏ khi không dùng |
| Một câu hướng dẫn | 12 s, mono | 2.304.000 | Chỉ chuẩn bị câu sắp dùng, hoặc stream nếu backend phù hợp |
| Nhạc nền | 180 s, stereo | 69.120.000 | Không đưa cả PCM vào cache 4 MiB |
| Môi trường dài | 60 s, stereo | 23.040.000 | Không đưa cả PCM vào cache 4 MiB |

Tổng UI + bốn bước chân + tưới cây = **806.400 byte**. Thêm chuông và một câu hướng dẫn là **3.571.200 byte**; còn **623.104 byte** trong ngân sách cache.

Kết quả cần có không phải “âm thanh luôn phát ngay”, mà là một hợp đồng xử lý:

- Cue đã được chuẩn bị và còn hợp lệ có thể lấy lease để nộp yêu cầu phát mà không đọc/decode lại trong đường ấm.
- Mọi admission vào cache tính cả byte đang được đặt chỗ cho job chưa xong.
- Không loại bỏ entry có lease còn sống.
- Một yêu cầu quá lớn, một yêu cầu bị chặn bởi nội dung đang dùng và một kết quả về muộn có mã phản hồi khác nhau.
- Nhạc dài dùng đường riêng đã có ngân sách stream và chính sách lỗi, không lách giới hạn bằng cách giấu PCM ngoài bảng.
- Nhật ký phân biệt nộp lệnh thành công, bị hủy, thất bại, chưa xong và thiếu mốc thời gian.

“Chuẩn bị trước” là trước khi vùng tương tác cho phép cue xảy ra, không nhất thiết phải ghim vĩnh viễn cả đời ứng dụng. Quyền ghim phải có chủ sở hữu và thời điểm kết thúc.

**Sản phẩm bàn giao hoàn chỉnh:** bảng chính sách theo cue và byte ở mục 5.1, quyết định từ chối lời hướng dẫn thứ hai ở mục 5.3, luồng xử lý ở mục 5.4 và chương trình có đầu ra đối chiếu ở mục 8. Chương trình dùng cache 1.000 byte như một ca rút gọn độc lập để tái hiện các nhánh ghim, loại bỏ, hủy và callback về muộn; không giả vờ đang mô phỏng dung lượng của cả khu vườn 4 MiB. Việc tích hợp backend theo mục 9 và phép đo theo mục 10 là phần nghiệm thu còn lại, không phải kết quả nghe đã thu được.

### 5.2 Tại sao chọn như vậy?

**Quyết định 1: giữ ít nội dung dùng thường xuyên, không giữ mọi thứ.** UI và bước chân xuất hiện nhiều nên đưa đọc/decode ra khỏi đường phản hồi có ích. Nhưng nhạc dài vượt riêng toàn ngân sách: tối ưu codec tải xuống không làm 69.120.000 byte PCM tự biến mất.

**Quyết định 2: tách ngân sách cache và ngân sách stream.** Một ring 36.000 khung stereo Float32 tốn 288.000 byte cho payload mẫu. Hai stream trong lúc chuyển nhạc cần riêng hai payload, tức 576.000 byte, chưa tính decoder, byte nén, voice và DSP. Nếu không khai báo phần này, báo cáo “cache chỉ 4 MiB” sẽ che giấu chi phí thực.

**Quyết định 3: đặt chỗ trước khi bắt đầu job.** Nếu hai câu hướng dẫn cùng giải mã và chỉ kiểm tra khi xong, cả hai có thể cho rằng phần trống ban đầu thuộc về mình. Đặt chỗ là quyết định đồng bộ của lớp quản lý, còn decode là việc bất đồng bộ đi sau.

**Quyết định 4: bảo vệ nội dung còn người dùng.** Một câu đang phát có lease. Loại bỏ khóa khỏi cache không đồng nghĩa backend dừng đọc dữ liệu; vì vậy không được tuyên bố đã tiết kiệm byte của nó trong khi nguồn vẫn giữ buffer. Lease thể hiện nghĩa vụ đó trong mô hình.

**Quyết định 5: có kết quả từ chối rõ.** Khi không đủ ngân sách, lớp âm thanh có thể đợi một điểm chuẩn bị an toàn, dùng phương án stream đã hỗ trợ hoặc bỏ một lớp trang trí. Không tự ý bỏ phản hồi quan trọng mà chỉ có âm thanh: phải giữ tín hiệu giao diện hoặc phụ đề tương ứng.

### 5.3 Một tình huống vượt ngân sách

Giả sử UI, bước chân, tưới cây và câu hướng dẫn đầu đang được sử dụng; chỉ chuông được phép loại bỏ. Câu hướng dẫn tiếp theo cần 2.304.000 byte.

- Trước yêu cầu: dùng 3.571.200 byte.
- Nếu loại chuông: còn dùng 3.110.400 byte.
- Cộng câu mới: 5.414.400 byte, vẫn vượt 4.194.304 byte.

Do đó **không được** khởi động decode đầy đủ theo chính sách này. Không thể chữa bằng cách “LRU mạnh hơn” vì những entry còn lại đang được bảo vệ. Cần thay lịch chuẩn bị, kết thúc quyền sử dụng cũ, chọn đường stream đã hỗ trợ hoặc đưa thiết kế lời thoại về từng đoạn nhỏ có chủ ý.

Khi câu cũ kết thúc và lease cuối được trả, nó mới trở thành ứng viên loại bỏ. Không xóa lease bằng timeout giả để làm số liệu đẹp hơn nếu backend vẫn còn dùng tài nguyên.

### 5.4 Luồng kiểm soát và nhánh lỗi

```mermaid
flowchart TD
  A["Sự kiện hoặc kế hoạch chuẩn bị"] --> B{"Asset đã sẵn và còn hợp lệ?"}
  B -->|"Có"| L["Lấy lease có giới hạn"]
  B -->|"Chưa"| C{"Đường phát đã chọn"}
  C -->|"Giải mã đầy đủ"| D["Lập kế hoạch byte và slot, tính cả đặt chỗ"]
  D --> E{"Đủ chỗ sau khi loại entry không ghim?"}
  E -->|"Không"| F["Đợi, chọn fallback hợp lệ hoặc bỏ lớp phụ"]
  E -->|"Có"| G["Đặt chỗ rồi mở job có token cảnh"]
  G --> H{"Job xong và token vẫn còn hiệu lực?"}
  H -->|"Không"| I["Hủy đặt chỗ, bỏ kết quả về muộn"]
  H -->|"Có"| J{"Kích thước thật không vượt dự toán?"}
  J -->|"Không"| I
  J -->|"Có"| K["Commit entry vào cache"]
  K --> L
  C -->|"Streaming được hỗ trợ"| M["Đặt ngân sách decoder và ring riêng"]
  M --> N{"Đủ watermark để bắt đầu?"}
  N -->|"Chưa"| O["Giữ priming hoặc báo không sẵn"]
  O --> N
  N -->|"Đủ"| P["Nộp phát, giám sát refill và underflow"]
  L --> P
  P --> Q["Kết thúc hoặc hủy: trả lease, đóng stream"]
```

Sơ đồ mô tả logic của bài, không mô tả luồng thời gian cứng của một engine. Cả cache và stream phải đi qua quyền phát của nền tảng, quyền sở hữu cảnh và chính sách trộn/giới hạn voice.

## 6. Cache có ngân sách: chuẩn bị, sử dụng và kết thúc

### 6.1 Ba trạng thái dữ liệu cần hạch toán

Phân biệt:

- **Chưa nhận:** không có kết quả và không giữ chỗ.
- **Đang chuẩn bị:** giữ một reservation cho kết quả dự kiến; chưa được cấp lease phát.
- **Đã sẵn:** có dữ liệu đã commit; có thể cấp lease nếu còn giới hạn sử dụng.

Tổng byte đã sẵn + tổng byte đặt chỗ phải không vượt ngân sách cache. Số entry đã sẵn + số job đang đặt chỗ cũng không vượt số slot. Một triệu entry “chỉ vài byte” vẫn có metadata và chi phí tra cứu, nên giới hạn byte không thay thế giới hạn số lượng.

Trong code, mỗi asset chỉ có một entry hoặc một job đang chuẩn bị. Job trùng bị trả `duplicate`. Ứng dụng thật thường ánh xạ nhiều người chờ tới cùng một Promise thay vì giải mã lại. Ví dụ không cài đặt cơ chế Promise dùng chung để giữ phần chính sách đọc được.

### 6.2 Lập kế hoạch loại bỏ trước khi sửa trạng thái

Thuật toán admission:

1. Xác thực ID và dự toán byte nguyên dương.
2. Từ chối asset lớn hơn toàn ngân sách.
3. Liệt kê entry không có lease, sắp theo lần sử dụng từ cũ đến mới.
4. Tính thử các nạn nhân cho tới khi đủ cả byte và slot.
5. Nếu vẫn thiếu: trả lỗi, không xóa một nửa cache rồi mới nhận ra bất khả thi.
6. Nếu đủ: xóa đúng các entry đã chọn, tạo reservation và trả ticket.

Tính nguyên tử ở đây là trong một lần chạy đồng bộ của mô hình JavaScript. Trong engine có nhiều luồng, cần tuần tự hóa hoặc khóa đúng lớp quản lý; không được đọc–sửa bộ đếm từ nhiều nơi mà giả định mọi lời gọi đều nguyên tử.

Khi admission thành công rồi job sau đó lỗi, các entry đã bị loại bỏ không tự quay lại. Đó là lựa chọn thiết kế của ví dụ: giải phóng trước khi tạo kết quả mới. Nếu muốn rollback tài nguyên thật, phải dự trù bộ nhớ cho cả bản cũ và bản mới, không chỉ viết một lệnh khôi phục khóa.

### 6.3 Lease không phải bản sao dữ liệu

Lease là bằng chứng một bên còn cần entry, không phải thao tác clone PCM. Mỗi lần `acquire` thành công trả một token riêng. `release` chỉ xử lý token còn hiệu lực; lặp lại cùng token không được giảm tham chiếu lần nữa.

Đời sống đúng của một lease có thể gồm:

- Lấy trước khi nguồn hoặc backend bắt đầu giữ buffer.
- Chuyển quyền sở hữu lease sang voice đã nhận phát.
- Trả ở đúng đường kết thúc: hoàn tất, hủy hoặc lỗi khởi tạo.
- Với backend cần giữ dữ liệu tới khi ngừng đọc thật sự, chỉ trả sau tín hiệu xác nhận thích hợp.

Không trả lease ngay sau khi gọi phát nếu nguồn còn dùng buffer. Ngược lại, một branch lỗi quên trả lease sẽ làm entry “bận mãi”, khiến cache từ chối dù không có tiếng nào đang phát.

### 6.4 Dự toán thiếu không được coi là thành công

Khi output thật lớn hơn reservation, ví dụ bỏ reservation và trả `underestimated`, không đưa dữ liệu ấy vào cache. Bên tích hợp phải bỏ tham chiếu kết quả, ghi lỗi dự toán và chọn lại chính sách. Không đổi ngân sách ngầm để hợp thức hóa output.

Nhưng có một giới hạn quan trọng: **khi nhận ra output quá lớn, decoder có thể đã cấp phát nó rồi**. Reservation trong bài chỉ giới hạn cam kết logic cho phần PCM được cache chấp nhận. Nó không điều khiển allocator của trình duyệt hay bảo đảm không có đỉnh tạm thời.

Muốn kiểm soát đỉnh tốt hơn phải kết hợp:

- Metadata đáng tin về số khung, kênh và format đích.
- Giới hạn số job decode đồng thời và dung lượng đầu vào.
- Phần dự phòng cho decoder, sao chép và output chưa commit.
- Backend cho biết hoặc cho giới hạn kích thước output nếu có.
- Thử nghiệm thực tế các file dài, hỏng, metadata sai và trường hợp resample.
- Đường thất bại sạch khi cấp phát không thành công.

Một giới hạn dự toán bảo thủ giúp giảm rủi ro; nó không phải cơ chế ép bộ nhớ của hệ điều hành.

### 6.5 Token job và token cảnh giải quyết hai vấn đề

Ticket của cache ngăn kết quả của reservation đã hủy commit trở lại. Token thế hệ cảnh ngăn một kết quả còn hợp lệ về mặt cache bị gắn nhầm vào cảnh mới.

Khi rời nhà kính, ứng dụng đánh dấu yêu cầu cảnh cũ không còn được nhận, hủy reservation còn chờ và dừng/đóng nguồn do cảnh sở hữu. Nếu nền tảng không hủy được decode đang chạy, vẫn phải để nó hoàn tất an toàn rồi bỏ kết quả. “Không còn cần” không đồng nghĩa “công việc vật lý đã biến mất tức thì”.

Không reset bộ đếm token về số cũ trong khi callback cũ còn có thể về. Token phải duy nhất trong miền sở hữu; khi thay cả instance quản lý, callback cũ chỉ được nói chuyện với instance cũ đã bị vô hiệu hóa.

## 7. Streaming: dùng một cửa sổ hữu hạn, không giả vờ dữ liệu vô hạn

### 7.1 Tính payload của ring theo khung mẫu

Mô hình stream có:

- fs = 48.000 khung/giây.
- Stereo Float32: 8 byte/khung.
- Capacity = 36.000 khung = 0,75 giây = 288.000 byte payload.
- Low watermark = 12.000 khung = 0,25 giây.
- Resume/start watermark = 24.000 khung = 0,5 giây.

Khi hàng đợi giảm tới low, bên đọc nên yêu cầu nạp lại, không đợi bằng không. Khi đang priming hoặc đã stalled, đợi mức resume giúp tránh chuyển liên tục giữa chạy và đứt tiếng vì từng mẩu nhỏ.

Đây là cấu hình thử cho mô hình, không phải giá trị khuyến nghị cho mọi trò chơi. Bộ đệm lớn tăng dung lượng và thời gian priming; bộ đệm nhỏ giảm dư địa cho biến động I/O và decode. Chọn bằng phân bố thời gian refill trên thiết bị đích, cộng khoảng dự phòng có giải thích.

Nếu phát với tốc độ tiêu thụ r lần tốc độ chuẩn, thời gian đệm tương ứng là `queued / (fs × r)` với r > 0. Các phép tính 0,25–0,75 giây trên giả sử r = 1. Không giữ nguyên nhãn giây khi thay đổi tốc độ lấy mẫu tiêu thụ.

### 7.2 Đừng đánh đồng hết file và hết dữ liệu tạm thời

Một lần backend cần N khung có ba khả năng:

| Trạng thái | Ý nghĩa | Xử lý trong mô hình |
|---|---|---|
| Đủ mẫu | Tiêu thụ N khung | Tiếp tục playing |
| Thiếu mẫu nhưng nguồn chưa EOF | Không cấp kịp dữ liệu | Cấp phần có sẵn, phần còn lại là silence kế hoạch, tăng underflow và chuyển stalled |
| Thiếu mẫu vì EOF thật | Nội dung đã kết thúc | Tiêu thụ phần cuối, đánh dấu ended, không ghi lỗi starvation |

Silence trong mô hình là số khung đầu ra cần được xử lý, không phải lệnh phát âm thanh thực. Engine thật có thể giữ đồng hồ, ngừng nguồn, dùng fade hay chuyển cảnh; cách chọn phải bảo toàn ý nghĩa timeline và tránh tiếng lách tách.

Nếu âm thanh gắn với hội thoại, tự động bỏ qua phần mất rồi tiếp tục sau có thể làm mất thông tin. Có thể cần tạm dừng đoạn lời, hiển thị văn bản hoặc nạp lại có kiểm soát. Không dùng một chính sách trang trí cho mọi loại cue.

### 7.3 Backpressure là một phần của hợp đồng

Khi ring chỉ còn chỗ cho 12.000 khung mà decoder đưa 20.000 khung, mô hình trả:

- `accepted = 12000`
- `remaining = 8000`

Phần còn lại **không được vứt đi rồi coi là đã phát**. Bên sản xuất phải giữ phần dư trong một vùng cũng có ngân sách, tạm dừng sản xuất hoặc chia chunk theo lượng chỗ cho phép. Nếu đầu vào byte được nạp vô hạn vào một mảng khác, ring hữu hạn không giúp tổng bộ nhớ hữu hạn.

Tương tự, không giải mã nhanh toàn bài thành các chunk PCM rồi xếp vào một danh sách không giới hạn và gọi đó là “streaming tiết kiệm RAM”. Cần giới hạn cả queue byte nén, queue đã giải mã và số tác vụ đang chờ.

### 7.4 Trung bình nhanh hơn chưa đủ

Đọc/giải mã trung bình nhanh hơn tốc độ tiêu thụ là điều cần quan tâm, nhưng vài đợt chậm ở đuôi phân bố vẫn có thể làm ring cạn. Một phép thử tốt ghi:

- Mức queued nhỏ nhất và lịch sử quanh từng underflow.
- Thời gian từ yêu cầu refill đến lúc khung mẫu sẵn sàng.
- Số chunk đồng thời, kích thước và phần dư bị giữ.
- Trạng thái CPU, I/O và backend khi sự cố xảy ra.
- Mức watermark, số stream và tốc độ tiêu thụ.

Không cộng p99 của tải mạng và p99 của decode rồi khẳng định có bảo đảm p99 chung. Các giai đoạn có thể phụ thuộc nhau và phân vị không cộng theo quy tắc đó. Hãy đo toàn đoạn refill cần bảo vệ; nếu dùng tổng các cận bảo thủ thì phải nêu cận và điều kiện của chúng.

Chuyển nhạc thường làm hai stream cùng sống. Seek, lặp và đổi chất lượng cũng có thể cần dữ liệu chồng lấn. Dự trù giai đoạn chuyển, không chỉ trạng thái ổn định một stream.

## 8. Ví dụ chạy được: chính sách ngân sách và nhật ký giả lập

Chép toàn bộ khối sau vào một file JavaScript, chạy bằng Node.js có hỗ trợ `node:assert/strict` và `Array.prototype.at`. Chương trình không đọc file asset, không tạo âm thanh và không gọi mạng. Nó kiểm tra ba cơ chế độc lập:

1. `DecodedCache`: admission, đặt chỗ, LRU với entry không ghim, lease và kết quả về muộn.
2. `StreamQueue`: watermark, backpressure, starvation và EOF.
3. `latencySummary`: thống kê mốc nộp lệnh phía ứng dụng với dữ liệu thiếu được tách riêng.

Các hàm `pcmBytes` và `cbrBytes` dùng đơn vị tường minh. Bộ đếm trong cache là token cục bộ của instance; trạng thái bên trong không được sửa trực tiếp từ code gọi. Kiểm tra invariant có chủ ý tốn thêm thao tác để dễ học, không dành cho callback audio thời gian thực.

```javascript
"use strict";
const assert = require("node:assert/strict");
let checks = 0;
function eq(a, b) { checks++; assert.deepEqual(a, b); }
function near(a, b, eps = 1e-8) {
  checks++; assert.ok(Math.abs(a - b) <= eps);
}
function rejects(fn) { checks++; assert.throws(fn); }
function integer(n, min = 0) {
  if (!Number.isSafeInteger(n) || n < min) throw Error("integer");
  return n;
}
function finite(n, min = 0) {
  if (!Number.isFinite(n) || n < min) throw Error("finite");
  return n;
}
function identity(id) {
  if (typeof id !== "string" || id.trim() === "") throw Error("id");
  return id;
}
function product(...factors) {
  const n = factors.reduce((a, b) => a * b, 1);
  return integer(n);
}
function pcmBytes(frames, channels, bytesPerSample = 4) {
  return product(integer(frames), integer(channels, 1),
                 integer(bytesPerSample, 1));
}
function cbrBytes(seconds, kbps) {
  return integer(Math.ceil(finite(seconds) * finite(kbps) * 1000 / 8));
}
class DecodedCache {
  constructor(budget, maxSlots = 8, maxLeases = 32) {
    this.budget = integer(budget);
    this.maxSlots = integer(maxSlots, 1);
    this.maxLeases = integer(maxLeases, 1);
    this.entries = new Map();
    this.pending = new Map();
    this.leases = new Map();
    this.serial = 0;
  }
  stamp() {
    if (this.serial === Number.MAX_SAFE_INTEGER) throw Error("serial");
    return ++this.serial;
  }
  get used() {
    return [...this.entries.values()].reduce((n, e) => n + e.bytes, 0);
  }
  get reserved() {
    return [...this.pending.values()].reduce((n, e) => n + e.bytes, 0);
  }
  invariant() {
    const slots = this.entries.size + this.pending.size;
    if (this.used + this.reserved > this.budget ||
        slots > this.maxSlots || this.leases.size > this.maxLeases)
      throw Error("budget invariant");
    const ids = new Set(this.entries.keys());
    for (const p of this.pending.values()) {
      if (ids.has(p.id)) throw Error("duplicate");
      ids.add(p.id);
    }
    for (const [id, e] of this.entries) {
      const count = [...this.leases.values()].filter(v => v === id).length;
      if (e.refs !== count) throw Error("lease invariant");
    }
  }
  begin(id, estimate) {
    identity(id); integer(estimate, 1);
    if (this.entries.has(id) ||
        [...this.pending.values()].some(p => p.id === id))
      return { ok: false, reason: "duplicate" };
    if (estimate > this.budget)
      return { ok: false, reason: "too-large" };
    let bytes = this.used + this.reserved;
    let slots = this.entries.size + this.pending.size;
    const victims = [];
    const candidates = [...this.entries.entries()]
      .filter(([, e]) => e.refs === 0)
      .sort((a, b) => a[1].touched - b[1].touched);
    for (const [key, e] of candidates) {
      if (bytes + estimate <= this.budget && slots + 1 <= this.maxSlots)
        break;
      victims.push(key); bytes -= e.bytes; slots--;
    }
    if (bytes + estimate > this.budget || slots + 1 > this.maxSlots)
      return { ok: false, reason: "budget-or-pins" };
    const ticket = this.stamp();
    for (const key of victims) this.entries.delete(key);
    this.pending.set(ticket, { id, bytes: estimate });
    this.invariant();
    return { ok: true, ticket, evicted: victims };
  }
  commit(ticket, actual) {
    integer(actual, 1);
    const p = this.pending.get(ticket);
    if (!p) return { ok: false, reason: "stale" };
    if (actual > p.bytes) {
      this.pending.delete(ticket);
      this.invariant();
      return { ok: false, reason: "underestimated" };
    }
    const touched = this.stamp();
    this.pending.delete(ticket);
    this.entries.set(p.id, { bytes: actual, refs: 0, touched });
    this.invariant();
    return { ok: true };
  }
  cancel(ticket) {
    const removed = this.pending.delete(ticket);
    this.invariant();
    return removed;
  }
  acquire(id) {
    identity(id);
    const e = this.entries.get(id);
    if (!e) return { ok: false, reason: "not-ready" };
    if (this.leases.size === this.maxLeases)
      return { ok: false, reason: "lease-limit" };
    const lease = this.stamp();
    e.refs++; e.touched = lease;
    this.leases.set(lease, id);
    this.invariant();
    return { ok: true, lease };
  }
  release(lease) {
    const id = this.leases.get(lease);
    if (id === undefined) return false;
    this.leases.delete(lease);
    this.entries.get(id).refs--;
    this.invariant();
    return true;
  }
  snapshot() {
    return {
      used: this.used, reserved: this.reserved,
      ready: [...this.entries.keys()].sort(),
      pending: this.pending.size, leases: this.leases.size
    };
  }
}
class StreamQueue {
  constructor(capacity, low, resume) {
    this.capacity = integer(capacity, 1);
    this.low = integer(low);
    this.resume = integer(resume, 1);
    if (!(low < resume && resume <= capacity)) throw Error("watermarks");
    this.queued = 0;
    this.state = "priming";
    this.eof = false;
    this.underflows = 0;
  }
  push(frames) {
    integer(frames);
    if (this.eof) throw Error("closed input");
    const accepted = Math.min(frames, this.capacity - this.queued);
    this.queued += accepted;
    if (this.queued >= this.resume) this.state = "playing";
    return { accepted, remaining: frames - accepted };
  }
  end() {
    this.eof = true;
    this.state = this.queued > 0 ? "playing" : "ended";
  }
  consume(frames) {
    integer(frames);
    if (frames === 0) return { audio: 0, silence: 0 };
    if (this.state !== "playing") return { audio: 0, silence: frames };
    const audio = Math.min(frames, this.queued);
    this.queued -= audio;
    const silence = frames - audio;
    if (silence > 0 && !this.eof) {
      this.underflows++;
      this.state = "stalled";
    }
    if (this.eof && this.queued === 0) this.state = "ended";
    return { audio, silence };
  }
  needsRefill() {
    return !this.eof && this.queued <= this.low;
  }
}
function quantile(sorted, p) {
  if (sorted.length === 0) return null;
  return sorted[Math.max(0, Math.ceil(p * sorted.length) - 1)];
}
function latencySummary(rows, budgetMs) {
  finite(budgetMs);
  if (!Array.isArray(rows) || rows.length > 10000) throw Error("rows");
  const ids = new Set();
  const out = { total: rows.length, validSubmitted: 0, invalid: 0,
    pending: 0, cancelled: 0, failed: 0, late: 0, appMs: null };
  const samples = [];
  for (const row of rows) {
    identity(row.id);
    if (ids.has(row.id)) throw Error("duplicate event");
    ids.add(row.id);
    if (["pending", "cancelled", "failed"].includes(row.outcome)) {
      out[row.outcome]++;
      continue;
    }
    if (row.outcome !== "submitted") throw Error("outcome");
    const t = [row.eventMs, row.dispatchMs, row.readyMs, row.submitMs];
    const valid = t.every(v => Number.isFinite(v) && v >= 0) &&
      t.every((v, i) => i === 0 || v >= t[i - 1]);
    if (!valid) { out.invalid++; continue; }
    const value = t[3] - t[0];
    samples.push(value);
    if (value > budgetMs) out.late++;
  }
  samples.sort((a, b) => a - b);
  out.validSubmitted = samples.length;
  out.appMs = { p50: quantile(samples, 0.5), p95: quantile(samples, 0.95),
    p99: quantile(samples, 0.99), worst: samples.at(-1) ?? null };
  return out;
}
const MiB = 1024 * 1024;
eq(pcmBytes(180 * 48000, 2), 69120000);
eq(cbrBytes(180, 128), 2880000);
near(pcmBytes(180 * 48000, 2) / MiB, 65.91796875);
eq(pcmBytes(57600, 1), 230400);
for (let frames = 0; frames < 1000; frames++) {
  eq(pcmBytes(frames, 2), frames * 8);
  eq(pcmBytes(frames, 1), frames * 4);
}
rejects(() => pcmBytes(0.5, 2));
rejects(() => pcmBytes(Number.MAX_SAFE_INTEGER, 2));
rejects(() => cbrBytes(-1, 128));
const cache = new DecodedCache(1000, 4, 4);
const a = cache.begin("ui", 300);
eq(a.ok, true); eq(cache.commit(a.ticket, 300).ok, true);
const ui = cache.acquire("ui");
const b = cache.begin("leaf", 400);
eq(cache.commit(b.ticket, 350).ok, true);
const c = cache.begin("water", 500);
eq(c.evicted, ["leaf"]);
eq(cache.snapshot(), { used: 300, reserved: 500,
  ready: ["ui"], pending: 1, leases: 1 });
eq(cache.begin("water", 500), { ok: false, reason: "duplicate" });
eq(cache.begin("music", 1200), { ok: false, reason: "too-large" });
eq(cache.commit(c.ticket, 500).ok, true);
const water = cache.acquire("water");
const before = cache.snapshot();
eq(cache.begin("bell", 400), { ok: false, reason: "budget-or-pins" });
eq(cache.snapshot(), before);
eq(cache.release(water.lease), true);
eq(cache.release(water.lease), false);
const bell = cache.begin("bell", 400);
eq(bell.evicted, ["water"]);
eq(cache.cancel(bell.ticket), true);
eq(cache.commit(bell.ticket, 400), { ok: false, reason: "stale" });
const big = cache.begin("bad-estimate", 400);
eq(cache.commit(big.ticket, 401),
   { ok: false, reason: "underestimated" });
eq(cache.reserved, 0);
eq(cache.release(ui.lease), true);
const actual = cache.begin("actual", 200);
eq(cache.commit(actual.ticket, 180).ok, true);
const leases = Array.from({ length: 4 }, () => cache.acquire("actual"));
eq(cache.acquire("actual"), { ok: false, reason: "lease-limit" });
for (const l of leases) eq(cache.release(l.lease), true);
eq(cache.acquire("absent"), { ok: false, reason: "not-ready" });
const slot = new DecodedCache(1000, 1);
const s = slot.begin("one", 1); slot.commit(s.ticket, 1);
eq(slot.begin("two", 1).evicted, ["one"]);
const q = new StreamQueue(36000, 12000, 24000);
eq(q.needsRefill(), true);
eq(q.push(12000), { accepted: 12000, remaining: 0 });
eq(q.consume(480), { audio: 0, silence: 480 });
eq(q.state, "priming");
q.push(12000);
eq(q.state, "playing");
eq(q.consume(14400), { audio: 14400, silence: 0 });
eq(q.needsRefill(), true);
eq(q.consume(14400), { audio: 9600, silence: 4800 });
eq(q.state, "stalled"); eq(q.underflows, 1);
q.push(12000); eq(q.state, "stalled");
q.push(12000); eq(q.state, "playing");
eq(q.push(20000), { accepted: 12000, remaining: 8000 });
q.end();
eq(q.consume(40000), { audio: 36000, silence: 4000 });
eq(q.state, "ended"); eq(q.underflows, 1);
rejects(() => q.push(1));
rejects(() => new StreamQueue(100, 80, 80));
for (let i = 1; i <= 500; i++) {
  const stream = new StreamQueue(100, 20, 50);
  stream.push(i);
  eq(stream.queued, Math.min(i, 100));
  stream.consume(i);
  eq(stream.queued >= 0 && stream.queued <= 100, true);
}
const records = [12, 14, 16, 20, 28, 90].map((ms, i) => ({
  id: "event-" + i, outcome: "submitted",
  eventMs: 1000, dispatchMs: 1002, readyMs: 1004, submitMs: 1000 + ms
}));
records.push({ id: "missing", outcome: "submitted",
  eventMs: 1000, dispatchMs: 1002, readyMs: 1004, submitMs: null });
records.push({ id: "cancel", outcome: "cancelled" });
records.push({ id: "failure", outcome: "failed" });
records.push({ id: "pending", outcome: "pending" });
const report = latencySummary(records, 40);
eq(report, { total: 10, validSubmitted: 6, invalid: 1,
  pending: 1, cancelled: 1, failed: 1, late: 1,
  appMs: { p50: 16, p95: 90, p99: 90, worst: 90 } });
eq(latencySummary([], 40).appMs.p95, null);
rejects(() => latencySummary([records[0], records[0]], 40));
rejects(() => latencySummary([{ id: "x", outcome: "unknown" }], 40));
const reversed = { id: "reverse", outcome: "submitted",
  eventMs: 10, dispatchMs: 9, readyMs: 11, submitMs: 12 };
eq(latencySummary([reversed], 40).invalid, 1);
console.log(JSON.stringify({
  memory: { encodedBytes: cbrBytes(180, 128),
    decodedBytes: pcmBytes(180 * 48000, 2),
    ringBytes: pcmBytes(36000, 2) },
  cache: cache.snapshot(),
  stream: { state: q.state, underflows: q.underflows },
  latency: report,
  checks
}, null, 2));
```

Đầu ra của chương trình như đã kiểm tra:

```json
{
  "memory": {
    "encodedBytes": 2880000,
    "decodedBytes": 69120000,
    "ringBytes": 288000
  },
  "cache": {
    "used": 480,
    "reserved": 0,
    "ready": [
      "actual",
      "ui"
    ],
    "pending": 0,
    "leases": 0
  },
  "stream": {
    "state": "ended",
    "underflows": 1
  },
  "latency": {
    "total": 10,
    "validSubmitted": 6,
    "invalid": 1,
    "pending": 1,
    "cancelled": 1,
    "failed": 1,
    "late": 1,
    "appMs": {
      "p50": 16,
      "p95": 90,
      "p99": 90,
      "worst": 90
    }
  },
  "checks": 3056
}
```

### 8.1 Đọc kết quả đúng phạm vi

- `memory` là số byte tính từ giả định, không phải bộ đo RAM.
- Cache thử dùng **1.000 byte giả lập** để nhìn rõ các nhánh; không dùng số nhỏ này làm cấu hình production. Hai entry cuối có tổng 480 byte, không còn reservation và không còn lease.
- Stream gặp đúng một đợt thiếu mẫu khi chưa EOF. Khoảng silence sau EOF không tăng underflow.
- Có 10 bản ghi, nhưng chỉ 6 bản ghi nộp lệnh có đủ mốc hợp lệ. Một bản ghi thiếu mốc không được biến thành 0 ms.
- p50 của bài dùng **nearest-rank**: sắp tăng và lấy vị trí ceil(p × N), đánh số từ 1. Với sáu mẫu, p50 là mẫu thứ ba, tức 16 ms; không lấy trung bình 16 và 20. Phải ghi rõ quy ước khi đối chiếu công cụ khác.
- p95 và p99 đều là 90 ms trong tập rất nhỏ này. Không có đủ dữ liệu để kết luận chính xác về đuôi phân bố của một thiết bị.
- 3.056 kiểm tra pass xác nhận hành vi của mô hình và các trường hợp đã nêu. Chúng không xác nhận codec, Web Audio, thiết bị, chất lượng âm thanh, mức sử dụng CPU hay thời gian nghe thực tế.

### 8.2 Những điều chương trình cố ý không làm

Mô hình không chứa mẫu âm thanh, không có bộ đọc file và không triển khai decoder. `StreamQueue` đếm khung mẫu đã giải mã, không hiểu packet codec. `DecodedCache` hạch toán metadata và byte, không giữ một `AudioBuffer` thật. Vì thế không có nghĩa là chạy 3.056 kiểm tra đã chứng minh một backend không bao giờ out-of-memory.

Một backend thật còn cần kiểm tra kích thước từ metadata, xử lý lỗi decode, đồng bộ luồng, quản lý quyền phát, đóng decoder, dừng nguồn và giải phóng tài nguyên native. Không gọi thuật toán sắp xếp LRU, tạo mảng thống kê hoặc logging dày đặc trực tiếp trong callback xử lý audio thời gian thực.

Thêm test theo hợp đồng khi mở rộng: cap đồng thời decoder, pin của voice bị fade-out, đổi thiết bị, thoát cảnh giữa decode, tạo lại context và dữ liệu file không đọc được. Không chỉ thêm số vòng lặp ngẫu nhiên rồi gọi đó là bảo đảm chất lượng toàn hệ thống.

## 9. Tích hợp backend mà không phá hợp đồng

### 9.1 Trình tự cho một clip ngắn giải mã hoàn toàn

Một trình tự ứng dụng có thể là:

1. Tra manifest tin cậy của build để lấy ID phiên bản và dự toán output.
2. Kiểm tra entry sẵn; nếu đã có, lấy lease theo quyền sở hữu của người gọi.
3. Nếu chưa có, tham gia job cùng ID đang chạy hoặc xin admission mới.
4. Sau khi admission thành công mới đọc/decode; đặt giới hạn job và byte đầu vào ngoài cache.
5. Khi tác vụ hoàn tất, kiểm tra token cảnh và ticket còn hiệu lực.
6. Đọc số khung, số kênh, dạng mẫu thật; so với dự toán.
7. Commit thành công rồi cấp lease cho voice; lỗi ở bất kỳ đoạn nào đều có đường hủy đặt chỗ.
8. Nộp phát với thời điểm và quyền sở hữu xác định; kết thúc/lỗi/hủy trả lease đúng một lần.

Bước 7 và bước 8 nên được thiết kế như một thao tác chuyển quyền rõ ràng. Nếu commit thành công nhưng acquire bị từ chối vì cap lease, không có voice mới; dữ liệu vẫn có thể nằm không ghim và được loại bỏ về sau.

Không giữ khóa ID quá thô. Hai asset khác phiên bản, sample rate đích hoặc cấu hình kênh khác nhau không được nhận nhầm cùng entry chỉ vì có cùng tên hiển thị. Chọn khóa có đủ thuộc tính làm thay đổi dữ liệu, và dùng cùng quy tắc ở lớp manifest lẫn cache.

### 9.2 Gắn mốc thời gian với đúng đồng hồ

Mốc event, dispatch, ready và submit trong ví dụ đều là mili giây trên cùng một đồng hồ đơn điệu và cùng gốc. Ở đây ready là lúc yêu cầu đang xét xác nhận đủ dữ liệu, không phải timestamp lịch sử của lần decode. Với entry đã sẵn, đánh dấu ready khi tra cứu cho yêu cầu hiện tại, tại hoặc sau dispatch; nếu cần, lưu timestamp decode lịch sử trong trường riêng. Thời gian `AudioContext.currentTime` lại tính theo giây trong miền của context; không lấy nó trừ trực tiếp `performance.now()`.

Nếu cần liên hệ clock âm thanh và clock hiệu năng, dùng cơ chế ánh xạ được backend hỗ trợ và lưu cả điều kiện đo. `getOutputTimestamp()` cung cấp cặp mốc liên hệ giữa vị trí đầu ra và thời gian hiệu năng trong Web Audio; nó không phải micro nghe âm thanh và không tự xác nhận onset âm học. [MDN: getOutputTimestamp](https://developer.mozilla.org/en-US/docs/Web/API/AudioContext/getOutputTimestamp).

Khi context bị suspend, resume, tạo lại hoặc đổi thiết bị, đánh giá lại mapping và trạng thái stream. Không tiếp tục một đường hồi quy thời gian cũ như thể không có thay đổi.

### 9.3 Nạp nền không có nghĩa là phát được ngay

Một job nạp bất đồng bộ có thể giúp tránh chặn main thread nhưng vẫn mất thời gian thực. Nếu sự kiện gameplay tới trước khi asset sẵn, chỉ có vài lựa chọn có ý nghĩa:

- Đợi trong một màn hình chuẩn bị, trước khi cho thao tác cần cue diễn ra.
- Chọn cue thay thế đã sẵn nếu giữ được thông tin và ý đồ.
- Bỏ một lớp trang trí không quan trọng nhưng vẫn giữ phản hồi thị giác/văn bản cần thiết.
- Báo không sẵn hoặc lùi đoạn có thể lùi theo thiết kế.
- Dùng đường stream thích hợp đã được triển khai và có ngân sách.

Không phát “bù” tất cả tiếng bước chân đã lỡ sau khi tải xong. Một tiếng xác nhận cũ có thể gây hiểu lầm về thao tác hiện tại. Mỗi loại cue cần hạn còn giá trị; sự kiện hết hạn kết thúc bằng trạng thái bị bỏ hoặc bị hủy, không phải một mẫu độ trễ thành công.

### 9.4 Mute, pause và giải phóng không đồng nghĩa

Giảm gain về 0 không chắc dừng decoder, đọc dữ liệu hay DSP. Pause nguồn có thể giữ bộ đệm để resume. Unload asset có thể chưa làm backend thả dữ liệu nếu vẫn có voice giữ.

Vì thế “tắt nhạc” cần được định nghĩa: im tiếng tức thì, tạm ngưng để tiếp tục cùng vị trí hay dừng và trả tài nguyên. Đường tối ưu không được đổi hành vi người dùng mong đợi mà không thể hiện trong thiết kế.

Một mục cài đặt cũng không nên làm mất quyền tiếp cận thông tin. Khi audio chưa sẵn hoặc bị người chơi tắt, trạng thái hạt đã được đặt, nhiệm vụ đã hoàn tất và lời hướng dẫn thiết yếu vẫn cần được truyền đạt bằng kênh phù hợp.

## 10. Đo và so sánh một cách có thể lặp lại

### 10.1 Lập ma trận trước khi thay nhiều biến

Tạo một cảnh thử do chính dự án sở hữu: mở vườn, đi một vòng cố định, dùng bình tưới, kích hoạt một câu hướng dẫn, chuyển nhạc và rời cảnh. Giữ danh sách sự kiện có ID và thứ tự tái hiện.

Một ma trận nhỏ có thể phân tách:

| Chiều thử | Các mức cần phân biệt | Mục đích |
|---|---|---|
| Trạng thái dữ liệu | Chưa tải; đã có byte nén; đã có PCM | Tìm chi phí chuẩn bị |
| Trạng thái phát | Context mới/resume; đường phát đã chạy | Không nhầm mở audio với decode |
| Phần cứng/đầu ra | Những cấu hình thiết bị dự án hỗ trợ | Nhìn phần backend/đầu ra |
| Tải đồng thời | Một cue; số voice/stream đông nhất dự kiến | Tìm nghẽn CPU, I/O và đỉnh bộ nhớ |
| Vòng đời | Vào cảnh; chơi ổn định; crossfade; rời–vào lặp lại | Tìm tài nguyên chồng lấn và giữ quá lâu |
| Build | Bản target với cấu hình import đã ghi | Tránh lấy Editor làm đại diện mặc định |

Không cần tạo hàng trăm tổ hợp ngay. Bắt đầu từ một giả thuyết có thể bác bỏ: “cue đầu tiên trễ chủ yếu vì giải mã muộn”, “hai decoder đồng thời làm ring cạn”, hoặc “mỗi lần vào cảnh giữ lại một buffer cũ”. Chọn phép thử phân biệt giả thuyết ấy với các nguyên nhân cạnh tranh.

### 10.2 Thu cả thời gian, tỷ lệ lỗi và bộ nhớ

Với mỗi nhóm điều kiện, lưu ít nhất:

- Số yêu cầu dự định, thành công được nộp, bị hủy, thất bại, còn chờ và nhật ký không hợp lệ.
- Phân bố độ trễ ở một mốc đã định nghĩa, cùng số mẫu hợp lệ.
- Số lần underflow và thời lượng thiếu theo chính sách backend.
- Byte PCM được cache chấp nhận, byte đặt chỗ và cap metadata.
- Số decoder/job, số stream và payload ring ở các giai đoạn chuyển.
- Chỉ số bộ nhớ/CPU từ công cụ runtime, ghi rõ đơn vị và miền hạch toán.
- Cấu hình import, build, thiết bị, đường xuất và phiên bản backend.

Không chỉ báo “p95 giảm” nếu thay đổi đồng thời làm nhiều yêu cầu thất bại. Có thể những cue chậm nhất đã bị bỏ khỏi tập thành công. Giữ mẫu lỗi và mẫu bị hủy ở các cột riêng để phát hiện hiệu ứng này.

Trong Unity, Audio Profiler phân biệt tải trộn/DSP, streaming và thông tin bộ nhớ âm thanh; đối chiếu các bộ đếm theo ý nghĩa chính thức, không đổi tên thành “độ trễ nghe”. [Unity 6.0: Audio Profiler](https://docs.unity.com/en-us/engine/6000.0/manual/audio/profiler).

### 10.3 Phân vị và tỷ lệ cần mẫu số rõ ràng

Trong nhật ký giả lập có sáu mẫu nộp hợp lệ: 12, 14, 16, 20, 28 và 90 ms. Với ngưỡng **phía ứng dụng** 40 ms của bài:

- Một mẫu vượt ngưỡng trong sáu mẫu hợp lệ.
- Có thêm một yêu cầu được khai báo submitted nhưng thiếu mốc.
- Một yêu cầu bị hủy, một thất bại, một còn chờ.
- Không thể nói “chín trên mười phản hồi nhanh” vì chín bản ghi còn lại không phải chín lần thành công dưới ngưỡng.
- Không thể kết luận độ trễ đầu-cuối nhỏ hơn 40 ms vì chưa đo âm thanh đầu ra.

Tách cold/warm thay vì trộn rồi nhìn một số trung bình. Có thể báo tổng trải nghiệm theo tần suất thực tế, nhưng vẫn giữ hai nhóm để thấy lỗi lần đầu.

Nếu số mẫu quá ít, báo phân bố thô hoặc từng mẫu và giới hạn kết luận. Một p99 bằng cực đại của sáu giá trị chỉ là một thống kê trên sáu giá trị; nó không xác định đuôi của hàng nghìn lần sử dụng tương lai.

### 10.4 Kiểm chứng thay đổi và cả đường quay lại

Một lượt sửa có thể là đưa UI và bước chân vào giai đoạn chuẩn bị có giới hạn thay vì decode lần đầu. So sánh trước/sau với cùng trình tự, thiết bị và loại trạng thái cache. Sau đó kiểm tra:

1. Lần phát đầu đã loại được chờ decode khỏi đường nào?
2. Đỉnh nạp cảnh tăng bao nhiêu và có chặn thao tác không?
3. Chơi lâu có giữ tài nguyên ngoài cap không?
4. Rời–vào cảnh nhiều lần có quay về mức hợp lý không?
5. Khi nạp thất bại hoặc có hai job đồng thời, trạng thái có kết thúc sạch không?
6. Chất lượng nghe, đồng bộ và khả năng tiếp cận có được giữ không?

Nếu chỉ có kết quả mô hình Node, hãy ghi “chính sách qua kiểm tra” và để việc nghe/đo backend ở trạng thái chưa thử. Không đổi một điểm chưa đo thành chữ PASS.

## 11. Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra và sửa có mục tiêu |
|---|---|---|
| File nhạc nhỏ nhưng RAM tăng mạnh | Giải mã đầy đủ thành PCM dài | Tính từ số khung và kênh thật; xem load type và thử đường stream phù hợp |
| Lần đầu chậm, các lần sau nhanh | Đọc/decode hoặc mở đường audio ở lần đầu | Gắn mốc riêng, thử từng mức ấm; chuẩn bị trước đúng cue thay vì nạp mọi thứ |
| Lệnh phát sớm nhưng vẫn nghe muộn | Hàng đợi đầu ra, onset trong asset hoặc clock sai | Kiểm tra asset, phép đo đầu-cuối và clock; không kết luận decoder chỉ từ lời gọi play |
| Cache vượt cap khi nhiều job xong cùng lúc | Chỉ tính dữ liệu đã commit | Đặt chỗ trước job và tính cả reservation |
| Cache từ chối dù không nghe gì | Lease bị quên hoặc nguồn im nhưng vẫn sống | Theo ID chủ sở hữu và đường kết thúc; không reset refs tùy tiện |
| LRU loại clip đang dùng | Không ghim hoặc trả lease quá sớm | Gắn lease với vòng đời backend thực và kiểm tra eviction chỉ refs = 0 |
| CPU tăng sau khi giảm RAM | Decode chuyển sang lúc phát hoặc tăng số stream | Đo decode/DSP/stream riêng; xét lại concurrency và chính sách theo cue |
| Streaming vẫn ăn bộ nhớ liên tục | Queue byte/chunk ngoài ring không có giới hạn | Hạch toán toàn pipeline, áp dụng backpressure và cap phần dư |
| Đứt tiếng dù throughput trung bình cao | Đợt refill chậm hoặc contention ở đuôi phân bố | Xem queued trước underflow và thời gian refill toàn đoạn; điều chỉnh watermark với bằng chứng |
| Mỗi EOF bị báo là một lỗi | Không phân biệt kết thúc thật với starvation | Đánh dấu EOF; cho phát phần đuôi ngắn hơn watermark mà không tăng lỗi thiếu dữ liệu |
| Mỗi lần rời cảnh lại xuất hiện tiếng cũ | Callback về muộn không kiểm tra thế hệ | Hủy ticket, kiểm tra token cảnh và bỏ kết quả đã hết giá trị |
| Bộ đệm hẹp nhưng tổng RAM vẫn lớn | Decoder, copy, hiệu ứng hoặc pool chưa được tính | Đối chiếu công cụ runtime với bảng ngân sách, tránh gọi tổng payload là tổng RAM |
| Báo cáo p95 đẹp hơn sau khi sửa | Các yêu cầu chậm bị hủy hoặc thiếu log | Báo mọi outcome và mẫu số; không cho bản ghi thiếu mốc thành 0 ms |
| Đổi codec làm loop hoặc cue ngắn nghe sai | Biên đoạn, padding, fade hoặc artifact | Nghe đúng asset ở đúng backend, kiểm tra điểm lặp; không chỉ so dung lượng |
| Thử nghiệm tốt trên Editor, lỗi ở thiết bị | Import override, backend và tải thực khác | Đo build target, lưu cấu hình, giữ Editor như một điều kiện riêng |
| Mute nhạc nhưng vẫn tốn decode | Mute chỉ đổi gain | Xác định semantics pause/stop/unload; đóng tài nguyên khi hành vi cho phép |

Một dòng bảng là hướng điều tra, không phải chẩn đoán chắc chắn. Cần bằng chứng trước/sau cho đúng nhánh: thời gian chuẩn bị, trạng thái lease, queued hoặc bộ đếm backend tương ứng.

## 12. Bài thực hành

Mỗi bài dưới đây là một ca độc lập. Không dùng trạng thái cache hoặc stream còn lại từ bài khác. Giữ đề và sản phẩm tự giải trước khi mở phần đối chiếu.

### Bài 1 — Tính ba dạng byte, không suy theo đuôi file

Một asset dài đúng 95 giây, 44.100 khung/giây, stereo. Bản nguồn phân phối được giả định có payload CBR 96 kbit/s; bản giải mã của bài giữ Float32, không resample.

Yêu cầu:

1. Tính số khung, byte PCM và MiB PCM.
2. Ước lượng payload nén, bỏ qua container/metadata theo đề.
3. Giải thích vì sao giảm bitrate nén còn 64 kbit/s không tự giảm byte PCM của cùng cấu hình giải mã.
4. Nêu hai khoản khiến bộ nhớ đỉnh có thể lớn hơn byte PCM tính được.

Sản phẩm: bảng có đơn vị và tối đa ba câu giải thích. Không cần tìm hay tải một asset thật.

### Bài 2 — Admission không được xóa nửa cache khi thất bại

Dùng cache ngân sách 1.000 byte, 4 slot, đủ cap lease. Các thao tác ban đầu:

- A đã commit 300 byte và có một lease.
- B đã commit 350 byte, không có lease, là entry không ghim cũ nhất.
- Yêu cầu C dự toán 500 byte; nếu nhận thì commit đúng 500.
- Lấy một lease cho C, rồi xin D dự toán 400 byte.
- Sau khi nhận kết quả của D, trả lease của C, xin lại D 400 byte, hủy ticket mới và giả lập callback cũ cố commit D.

Yêu cầu: ghi byte đã dùng, byte đặt chỗ, entry bị loại và mã phản hồi sau từng yêu cầu. Vì sao không được loại A để làm yêu cầu D thành công? Callback sau hủy có được tái tạo entry không?

### Bài 3 — Đuôi ngắn không phải underrun

Một `StreamQueue` mới có capacity 24.000, low 6.000, resume 12.000 khung; fs = 48.000 Hz, stereo Float32.

Thực hiện theo thứ tự:

1. Push 12.000.
2. Consume 9.000.
3. Consume 6.000.
4. Push 6.000.
5. Báo `end()`.
6. Consume 8.000.

Tính payload capacity, thời gian capacity/low/resume, queued/state qua từng bước, số khung audio/silence ở các consume và tổng số underflow. Tại sao `end()` có thể cho phép phần đuôi nhỏ hơn resume được phát?

### Bài 4 — Một báo cáo có thể đẹp nhưng thiếu bằng chứng

Có bảy mẫu nộp hợp lệ với độ trễ app: 8, 12, 16, 20, 24, 80 và 100 ms. Có thêm một bản ghi submitted thiếu submit, một cancelled và một failed; không có pending. Ngưỡng app của ca là 40 ms.

Yêu cầu:

1. Dùng nearest-rank tính p50, p95, p99 và cực đại.
2. Báo tổng bản ghi, submitted hợp lệ, không hợp lệ, hủy, lỗi và số vượt ngưỡng.
3. Nêu mẫu số cho tỷ lệ vượt ngưỡng trong tập submitted hợp lệ.
4. Có được nói 8/10 yêu cầu thành công dưới 40 ms hay không? Có biết độ trễ nghe ở loa hay không?

### Bài 5 — Cache đạt cap không có nghĩa tổng hệ thống đạt cap

Một kế hoạch chuyển nhạc có những khoản sau, tất cả là giả định dung lượng, không phải số đo:

- Cache PCM đã dùng: 3.571.200 byte.
- Hai ring, mỗi ring 288.000 byte.
- Hai vùng byte nén, mỗi vùng tối đa 262.144 byte.
- Hai vùng làm việc decoder, mỗi vùng được đề quy ước 150.000 byte.
- Ngân sách tạm tính cho đúng các khoản này là 5 MiB; không có khoản nào tính trùng.

Yêu cầu:

1. Tính tổng và phần còn trống.
2. Nếu muốn nhận thêm job có reservation PCM 500.000 byte, tổng cam kết có còn trong 5 MiB không?
3. Nếu không đủ, đề xuất một cách đổi lịch hoặc giảm chồng lấn mà không giả vờ ring/decoder không có chi phí.
4. Vì sao vẫn chưa thể gọi tổng này là toàn bộ RAM âm thanh thật của tiến trình?

### Bài 6 — Thiết kế thí nghiệm phân biệt nguyên nhân

Trong một nguyên mẫu, cue UI lần đầu thường có vẻ chậm, nhưng chưa có số đo. Có hai giả thuyết:

- H1: đọc và giải mã lần đầu chiếm phần lớn độ chờ.
- H2: dữ liệu đã sẵn nhưng phần điều phối hoặc đầu ra làm phản hồi chậm.

Thiết kế một phép thử có ba điều kiện: chưa có dữ liệu, chỉ có byte nén, đã có PCM. Giữ cùng cue và thiết bị. Nêu ít nhất bốn mốc cần ghi, outcome lỗi/hủy, cách xử lý audio chưa được cấp quyền chạy và phép đo nào mới đánh giá được onset ở đầu ra.

Sản phẩm: một bảng kế hoạch cùng tiêu chí chấp nhận/bác bỏ từng giả thuyết, một thay đổi duy nhất mỗi lượt và một giới hạn kết luận. Không cần thu âm người thật, không cần mở âm lượng lớn và không được bịa số kết quả.

<details>
<summary>Gợi ý và đáp án đối chiếu sáu bài</summary>

**Bài 1.** F = 95 × 44.100 = **4.189.500 khung**. PCM = 4.189.500 × 2 × 4 = **33.516.000 byte**, khoảng **31,963 MiB**. Payload CBR = 95 × 96.000 / 8 = **1.140.000 byte**; ở 64 kbit/s là **760.000 byte**. Cả hai vẫn giải mã thành cùng số khung và kênh Float32 theo đề, nên PCM không tự nhỏ đi. Byte nén còn giữ, output tạm, workspace decoder hoặc copy đều có thể làm đỉnh cao hơn; chỉ chọn hai khoản có giải thích là đủ.

**Bài 2.** Trước C: used = 650, reserved = 0. Để nhận C, loại B không ghim; used = 300, reserved = 500. Commit C: used = 800, reserved = 0. A và C đều có lease, nên D 400 bị `budget-or-pins`; trạng thái vẫn 800/0, không có entry bị xóa. Trả lease C rồi xin lại D: loại C, used = 300, reserved = 400. Hủy D: used = 300, reserved = 0. Callback ticket đã hủy trả `stale`, không tạo D. A còn lease nên việc xóa nó sẽ vi phạm nghĩa vụ giữ dữ liệu cho bên đang sử dụng.

**Bài 3.** Capacity = 24.000 × 2 × 4 = **192.000 byte**. Thời gian tương ứng: capacity 0,5 s, low 0,125 s, resume 0,25 s. Sau push: queued 12.000, playing. Consume 9.000: audio 9.000, silence 0, queued 3.000, playing. Consume 6.000: audio 3.000, silence 3.000, queued 0, stalled, underflows = 1. Push 6.000: queued 6.000, vẫn stalled. `end()`: queued 6.000, chuyển playing vì đã biết đó là phần đuôi cuối cùng; chờ đủ resume sẽ không bao giờ đạt. Consume 8.000: audio 6.000, silence 2.000, queued 0, ended; underflows vẫn 1 vì không còn đòi thêm dữ liệu sau EOF.

**Bài 4.** N = 7, vị trí nearest-rank lần lượt là 4, 7, 7; p50 = **20**, p95 = p99 = cực đại = **100 ms**. Tổng = 10, validSubmitted = 7, invalid = 1, cancelled = 1, failed = 1, pending = 0. Có **2/7** submitted hợp lệ vượt 40 ms, khoảng 28,57%; đó không phải tỷ lệ lỗi đầu-cuối của toàn hệ thống. Chỉ năm mẫu hợp lệ không vượt ngưỡng; một bản ghi thiếu mốc chưa thể phân loại nhanh/chậm. Không có mốc quan sát đầu ra nên không biết onset ở loa.

**Bài 5.** Tổng = 3.571.200 + 576.000 + 524.288 + 300.000 = **4.971.488 byte**. 5 MiB = **5.242.880 byte**, còn **271.392 byte**. Thêm reservation 500.000 tạo cam kết **5.471.488 byte**, vượt **228.608 byte**. Có thể đợi một stream/decoder kết thúc rồi nhận job, chuẩn bị trước ở một giai đoạn không chồng lấn hoặc chọn lịch chuyển có ít nguồn cùng sống hơn nếu giữ ý đồ âm nhạc. Đổi kích thước ring phải thử lại độ ổn định, không chỉ trừ số byte. Đây vẫn chỉ là subtotal được đề liệt kê, chưa bao gồm toàn bộ voice, DSP, allocator, copy và phần nền khác của runtime.

**Bài 6.** Một kế hoạch đạt yêu cầu ghi event, dispatch, yêu cầu dữ liệu, đủ dữ liệu, nộp phát; nếu đo đầu ra thì thêm mốc quan sát có phương pháp và mapping clock rõ. H1 được ủng hộ nếu chênh lệch theo điều kiện nằm chủ yếu ở đoạn chuẩn bị, còn điều phối tương tự; vẫn cần xem biến nhiễu và số lượt. Nếu PCM sẵn mà app submit vẫn chậm, kiểm tra dispatch/lập lịch trước; nếu submit nhanh mà đầu ra chậm, H2 còn một nhánh cần phép đo đầu ra. Context chưa được phép chạy là outcome/điều kiện riêng, không ghi là codec chậm. So sánh cả lỗi, hủy và mẫu thiếu; giữ âm lượng thử thoải mái, chỉ dùng tín hiệu tự tạo và thiết bị của dự án. Không thể kết luận “codec tốt nhất” từ một cue, một thiết bị hoặc chỉ nhật ký app.

</details>

## 13. Câu hỏi tự kiểm tra

Tự trả lời trước khi áp dụng:

1. Bitrate nén thay đổi khoản nào, và khi nào số khung PCM vẫn không đổi?
2. Tại sao byte của asset đang phát không được “giải phóng trên giấy” bằng cách xóa khóa cache?
3. Reservation bảo vệ được cam kết nào? Nó không thể ép decoder làm điều gì?
4. Vì sao một ring hữu hạn chưa đủ để giới hạn cả pipeline streaming?
5. Thiếu mẫu trước EOF khác kết thúc phần đuôi như thế nào?
6. Tại sao phải tách submitted thiếu mốc khỏi những lần submitted có đủ mốc?
7. Một p99 trên sáu mẫu cho biết gì và không cho biết gì?
8. Kết quả nào trong chương trình là dữ liệu giả lập, và việc nào vẫn cần backend cùng thiết bị thật?

<details>
<summary>Đáp án gợi ý tám câu hỏi tự kiểm tra</summary>

1. **Bitrate nén chủ yếu đổi byte phân phối hoặc byte nén còn giữ.** Nếu thời lượng, số khung, số kênh và kiểu PCM đích không đổi thì PCM giữ lại vẫn cùng kích thước; không được lấy mức giảm dung lượng file làm mức giảm RAM giải mã.

2. **Xóa khóa không hủy nghĩa vụ giữ dữ liệu của nguồn đang phát.** Backend có thể vẫn đọc buffer; lease chỉ được trả ở điểm kết thúc quyền sử dụng đã xác định, nếu không phép hạch toán sẽ báo phần trống không có thật.

3. **Reservation bảo vệ cam kết logic của cache và số slot cho job được chấp nhận.** Nó không ép allocator của decoder ngừng cấp phát, không bao gồm tự động byte nén, bản sao hay output tạm; vẫn cần cap job, dự toán và đo đỉnh thật.

4. **Một ring chỉ giới hạn payload trong chính ring đó.** Queue byte nén, chunk dư, decoder đồng thời hoặc danh sách PCM chờ có thể vẫn tăng vô hạn; phải đặt cap từng tầng và truyền backpressure về bên sản xuất.

5. **Trước EOF, thiếu mẫu là không cấp kịp dữ liệu còn được mong đợi; sau EOF, phần đuôi ngắn là kết thúc đã biết.** Mô hình tăng underflow và stalled ở nhánh đầu, còn cho phát phần đuôi rồi ended mà không ghi thêm starvation ở nhánh sau.

6. **Submitted thiếu mốc chưa có độ trễ hợp lệ.** Thay nó bằng 0 hoặc bỏ âm thầm sẽ làm phân bố đẹp giả; tách invalid để giữ mẫu số và công bố cả cancelled, failed, pending.

7. **Nearest-rank p99 của sáu mẫu bằng cực đại quan sát, ở ví dụ là 90 ms.** Nó mô tả tập sáu mẫu này chứ không ước lượng chắc chắn đuôi của hàng nghìn lần tương lai; còn cần số mẫu, điều kiện và phạm vi thống kê.

8. **Toàn bộ byte tính, trạng thái cache/stream và nhật ký độ trễ trong code là mô hình tự tạo.** Backend và thiết bị thật vẫn cần để kiểm tra decode, CPU/RAM thực, quyền phát, onset đầu ra, đứt tiếng và chất lượng nghe; số kiểm tra pass không thay thế các phép đo ấy.

</details>

## 14. Checklist nghiệm thu

Một phần triển khai có thể đem đi thử nếu từng điều kiện dưới đây đã được đối chiếu bằng test hoặc bằng bằng chứng được ghi rõ; mục chưa đo phải giữ trạng thái chưa xác nhận:

- [ ] Đơn vị byte/bit, frame/sample, giây/mili giây và MB/MiB được ghi rõ.
- [ ] Các cue quan trọng có điều kiện sẵn sàng trước tương tác, không tự phát bù cue đã hết hạn.
- [ ] Admission tính reservation, slot, lease và job; không chỉ nhìn used PCM.
- [ ] Trường hợp từ chối giữ trạng thái hợp lệ và có phản hồi theo thiết kế.
- [ ] Nguồn đang dùng giữ dữ liệu tới đúng điểm backend ngừng cần nó.
- [ ] Hủy/đổi cảnh vô hiệu hóa kết quả về muộn, trả quyền sở hữu đúng một lần.
- [ ] Stream có cap cho cả payload, byte nén, phần dư và decoder đồng thời.
- [ ] EOF, priming và starvation không bị nhập làm một.
- [ ] Báo cáo có mọi outcome và phương pháp phân vị, không gọi app submit là onset âm học.
- [ ] Giới hạn mô hình, chất lượng nghe và phép đo chưa thực hiện đều được công bố.
- [ ] Đối chiếu byte PCM 69.120.000, payload ring 288.000 và bộ thống kê 6 valid / 1 invalid / 1 pending / 1 cancelled / 1 failed của chương trình với đầu ra khi chạy lại.
- [ ] Lưu điều kiện đo build/thiết bị/đường xuất, phân biệt cold/warm và ghi các giới hạn chưa kiểm chứng thay vì gắn nhãn PASS cho trải nghiệm nghe.

Kết luận cốt lõi: đừng mua độ trễ thấp bằng một ngân sách bộ nhớ không được hạch toán, và đừng mua con số RAM đẹp bằng việc chuyển toàn bộ chi phí vào lần người chơi cần phản hồi. Chọn thời điểm chuẩn bị và vòng đời dữ liệu theo cue; kiểm tra bất biến bằng code, rồi kiểm chứng đường âm thanh thật bằng phép đo phù hợp.

## 15. Tài liệu tham khảo

Những nguồn dưới đây được đối chiếu khi soạn bài. Chúng định nghĩa API hoặc cấu hình engine, không xác nhận số liệu khu vườn, thuật toán cache và các ngưỡng giả lập của bài. Khóa phiên bản dự án và kiểm tra hỗ trợ trên nền tảng đích trước khi tích hợp.

1. [W3C — Web Audio API 1.0](https://www.w3.org/TR/webaudio-1.0/): mô hình buffer, sample frame, đồ thị âm thanh và các giao diện cơ bản. Bản này là tài liệu 1.0 cố định, không khẳng định bao phủ mọi phần mở rộng mới.
2. [MDN — BaseAudioContext.decodeAudioData](https://developer.mozilla.org/en-US/docs/Web/API/BaseAudioContext/decodeAudioData): dữ liệu file đầy đủ, giải mã bất đồng bộ và resample theo context.
3. [MDN — AudioContext.baseLatency](https://developer.mozilla.org/en-US/docs/Web/API/AudioContext/baseLatency): ý nghĩa, đơn vị và phạm vi của ước lượng độ trễ xử lý.
4. [MDN — AudioContext.outputLatency](https://developer.mozilla.org/en-US/docs/Web/API/AudioContext/outputLatency): ý nghĩa phần ước lượng độ trễ đầu ra; kiểm tra tương thích trước khi dùng.
5. [MDN — AudioContext.getOutputTimestamp](https://developer.mozilla.org/en-US/docs/Web/API/AudioContext/getOutputTimestamp): cặp timestamp liên hệ clock audio và clock hiệu năng, không phải phép thu âm.
6. [Unity 6.0 — Audio Clip Import Settings reference](https://docs.unity.com/en-us/engine/6000.0/manual/audio/reference/class-audio-clip): các kiểu nạp và tùy chọn import; dùng đúng platform override.
7. [Unity 6.0 — Audio Profiler module reference](https://docs.unity.com/en-us/engine/6000.0/manual/audio/profiler): các nhóm chỉ số CPU/streaming/bộ nhớ âm thanh khi đối chiếu runtime.
8. [Godot 4.5 — Importing audio samples](https://docs.godotengine.org/en/4.5/tutorials/assets_pipeline/importing_audio_samples.html): định dạng và tùy chọn import liên quan đến nén, số kênh và tần số.
