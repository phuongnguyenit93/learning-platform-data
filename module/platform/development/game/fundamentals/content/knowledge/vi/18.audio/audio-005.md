# Phối trộn nhóm âm thanh và ưu tiên kênh phát

> **Trọng tâm bài học:** Thiết kế tuyến phối trộn, envelope ducking và chính sách cấp voice để thông tin quan trọng còn rõ mà lựa chọn âm lượng của người chơi không bị ghi đè.
> **Nguyên tắc cốt lõi:** Tách quyền điều khiển gain khỏi quyền cấp phát voice, đồng thời kiểm chứng riêng ngân sách logic và số voice thật của backend thay vì suy từ một map hay một thanh mute.

## Mục tiêu học tập

- Vẽ đường đi từ một nguồn âm qua nhóm chức năng tới đầu ra, phát hiện đường nối lặp hoặc tín hiệu đi tắt qua thanh âm lượng.
- Chuyển giữa dB theo biên độ và hệ số nhân tuyến tính, tính tổng gain theo một tuyến mà không cộng trực tiếp các hệ số nhân.
- Giải thích vì sao âm riêng lẻ không vượt đỉnh vẫn có thể làm tổng bản phối vượt ngưỡng biểu diễn ở đầu ra.
- Thiết kế ducking có thời gian hạ và hồi riêng, không ghi đè lựa chọn âm lượng của người chơi.
- Cấp số lượng voice hữu hạn bằng quy tắc ưu tiên xác định, giới hạn theo nhóm, bảo vệ có chủ đích và cơ chế chống thay thế liên tục.
- Kiểm thử quyết định điều khiển bằng dữ liệu tổng hợp, đồng thời chỉ ra phần bắt buộc phải kiểm tra lại bằng engine, thiết bị và nghe thực tế.

## 1. Bối cảnh và phạm vi

Một bản nguyên mẫu có thể phát từng âm thanh đúng mà cả cảnh vẫn khó nghe: nhạc che lời hướng dẫn, vài chục tiếng tưới cây lấn tín hiệu xác nhận, hoặc thanh âm lượng nhạc vô tình kéo nhỏ cả giao diện. Vấn đề không chỉ nằm ở tệp âm thanh. Nó còn nằm ở tuyến tín hiệu, quyền điều khiển mức âm, chính sách chọn âm nào được phát và cách xử lý khi ngân sách đã đầy.

Bài này xây dựng một bộ điều khiển phối trộn cho trò chơi chăm sóc khu vườn. Ta tách rõ **đường đi của tín hiệu**, **độ khuếch đại**, **ducking** và **quyết định cấp voice**. Ví dụ JavaScript chạy bằng Node.js chỉ mô phỏng toán học và trạng thái; nó không tạo tiếng, không đo độ to cảm nhận, không chứng minh chất lượng bản phối và không đo CPU/DSP của thiết bị.

Cần biết hàm, mảng, `Map`, thời gian tính bằng giây và phép nhân số thực. Không cần sở hữu middleware âm thanh. Nếu đang dùng Unity, Godot hoặc Web Audio, hãy giữ nguyên các hợp đồng của bài rồi ánh xạ sang đúng API phiên bản dự án. Tên thuộc tính giống nhau không bảo đảm chiều ưu tiên hay hành vi voice giống nhau.

**Phạm vi:** phối trộn runtime và phân bổ voice trong trò chơi. Bài không hướng dẫn mastering chuyên nghiệp, không áp đặt mục tiêu LUFS cho mọi nền tảng, không coi một thanh âm lượng là bảo đảm an toàn thính giác và không thay thế phép đo tín hiệu đầu ra thật.

## 2. Năm khái niệm dễ bị gọi chung là “kênh”

### 2.1. Tài nguyên, voice và bus không phải một thứ

Một tệp tiếng tưới cây có thể được giải mã một lần nhưng có ba lần phát chồng nhau. Khi đó có một tài nguyên dùng chung và ba voice. Mỗi voice có vị trí phát, tiến độ, gain và vòng đời riêng.

Một **bus** nhận tín hiệu từ nhiều voice hoặc bus con, xử lý chung rồi chuyển tiếp. Nhóm `Music` có thể có hai voice trong một lần chuyển nhạc nhưng chỉ một bộ điều khiển mức nhóm. Nút mute `Music` cần tắt mọi tuyến thuộc nhóm ấy, không chỉ voice được tạo đầu tiên.

Một **kênh tín hiệu** lại có thể là trái/phải của stereo. Giới hạn “16 voice” không có nghĩa là 16 kênh loa, và một voice stereo không đương nhiên tiêu thụ đúng một đơn vị công việc bằng một voice mono. Chi phí còn phụ thuộc giải mã, spatialization, effect, resampling và nền tảng.

| Từ dùng trong bài | Đơn vị quản lý | Ví dụ | Không được suy ra |
|---|---|---|---|
| Tài nguyên/clip | Dữ liệu âm thanh | Một bản ghi tiếng bình tưới | Đã có voice đang phát |
| Voice | Một lần phát | Tiếng bình tưới của chậu A | Chỉ có một kênh PCM |
| Bus/nhóm | Tuyến phối trộn | Tất cả hiệu ứng chăm cây | Là giới hạn voice tự động |
| Kênh PCM | Thành phần tín hiệu | Trái và phải | Là nhóm chức năng |
| Slot trong ví dụ | Chỗ cấp phát logic | Slot 0 đến 3 | Là con số voice phần cứng của engine |

Khi báo lỗi, nên nói “một voice UI đi nhầm bus Music” thay vì “kênh bị sai”. Câu đầu chỉ ra cả đối tượng lẫn tuyến cần kiểm tra.

### 2.2. Độ ưu tiên không phải âm lượng

Âm xác nhận lưu có thể cần giữ lại dù phát nhẹ. Một tiếng nước lớn ở gần có thể không quan trọng bằng thông báo hướng dẫn đang diễn ra. Bật gain cao lên không phải cách nâng độ ưu tiên, và đặt ưu tiên cao không tự làm tín hiệu nổi bật trong bản phối.

Hãy tách ba quyết định:

1. **Có phát không?** Quy tắc sự kiện, cooldown, quyền riêng tư, tùy chọn người chơi.
2. **Có được cấp voice không?** Ngân sách, quota nhóm, ưu tiên và đối tượng có thể bị thay thế.
3. **Phát ra đầu cuối với mức nào?** Gain nguồn, gain bus, tùy chọn, ducking, spatialization và các effect.

Ta có thể từ chối một âm trang trí trước khi nạp thêm tài nguyên. Nhưng một bus đang mute chưa chắc khiến engine dừng giải mã hoặc giải phóng voice; điều ấy phụ thuộc engine và cấu hình. Không dùng mute như bằng chứng rằng chi phí voice đã biến mất.

## 3. Dựng cây phối trộn theo quyền điều khiển

### 3.1. Một cây đủ nhỏ để giải thích

Bản nguyên mẫu dùng năm nhóm:

- `Music`: nhạc nền và chuyển đoạn nhạc.
- `Ambience`: đài phun nước, gió và côn trùng trong cảnh.
- `SFX`: tưới cây, nhặt lá, đặt chậu.
- `UI`: xác nhận lựa chọn và điều hướng.
- `Dialogue`: lời hướng dẫn trong trò chơi.

Mỗi voice nối vào đúng một nhóm chính. Năm nhóm nối vào `Master`, rồi mới tới đầu ra. Nếu có send reverb, đó là một tuyến bổ sung cần kiểm tra riêng; nó không phải lý do nối lại tín hiệu khô hai lần vào Master.

```mermaid
flowchart TD
    A["Sự kiện trong trò chơi"] --> B["Kiểm tra tùy chọn và dữ liệu"]
    B --> C{"Được cấp voice?"}
    C -->|Không| D["Ghi lý do từ chối có giới hạn"]
    C -->|Có| E["Voice và gain nguồn"]
    E --> F["Music"]
    E --> G["Ambience"]
    E --> H["SFX"]
    E --> I["UI"]
    E --> J["Dialogue"]
    J --> K["Trạng thái lời thoại đã nhận"]
    K --> L["Envelope ducking cho Music"]
    L -. "Điều khiển gain, không truyền PCM" .-> F
    F --> M["Master và tùy chọn tổng"]
    G --> M
    H --> M
    I --> M
    J --> M
    M --> N["Đầu ra và phép đo thực tế"]
```

Sơ đồ dùng các nhánh `E → F/G/H/I/J` để diễn tả lựa chọn một tuyến theo loại voice, không phải gửi đồng thời một voice vào cả năm nhóm. Đường chấm từ envelope chỉ là dữ liệu điều khiển; âm lời thoại không bị trộn thêm vào nhóm nhạc qua đường đó.

### 3.2. Mỗi tầng có một trách nhiệm

Một cách phân quyền thực dụng:

| Tầng | Chủ sở hữu | Trách nhiệm |
|---|---|---|
| Gain nguồn | Dữ liệu clip và logic phát | Hiệu chỉnh chênh lệch giữa tài nguyên, biến thiên nhỏ có giới hạn |
| Gain nhóm cơ sở | Người thiết kế âm thanh | Tương quan Music/Ambience/SFX/UI/Dialogue |
| Tùy chọn người chơi | Hệ thống settings | Music 0–100%, mute, lựa chọn trợ năng |
| Gain ducking | Bộ điều khiển ngữ cảnh | Tạm nhường chỗ cho thông tin quan trọng |
| Gain Master | Tùy chọn tổng và thiết kế đầu ra | Điều khiển mức toàn cảnh, giữ biên dự phòng |
| Compressor/limiter nếu có | Chuỗi DSP đã kiểm chứng | Xử lý động học theo cấu hình, không thay thế quyết định nội dung |

Đừng để mỗi sự kiện gọi trực tiếp “đặt âm lượng Music bằng 0.2”. Hai sự kiện đồng thời sẽ giành quyền ghi: lời hướng dẫn muốn hạ nhạc, menu muốn mờ nhạc, còn settings vừa nhận thay đổi của người chơi. Nếu cùng viết một biến, sự kiện kết thúc sau có thể khôi phục nhạc về giá trị cũ đã lỗi thời.

Thay vào đó, lưu các thành phần độc lập và tính kết quả. Ví dụ:

`gainMusic = source × groupBase × userMusic × contextDuck × master`.

Nếu menu và lời thoại cùng muốn duck nhạc, phải chọn luật tổng hợp rõ ràng: lấy mức suy giảm mạnh nhất, nhân các lớp, hay ưu tiên trạng thái. Không có luật mặc định phù hợp mọi trò chơi. Với hai lý do đều yêu cầu cùng một mức -12 dB, nhân hai lớp thành -24 dB thường là một lỗi vô tình. Một bộ điều khiển trung tâm có thể lấy gain nhỏ nhất của các yêu cầu đang còn hiệu lực.

### 3.3. Định tuyến sai có thể tạo mức gấp đôi

Khi một voice được nối trực tiếp vào Master và đồng thời qua bus SFX tới Master, tín hiệu khô có thể cộng hai lần. Hai bản sao cùng pha có biên độ gấp đôi, tương đương tăng khoảng 6.02 dB. Chỉ nhìn gain của SFX không giải thích được hiện tượng vì đường đi tắt bỏ qua nó.

Quy trình truy vết:

1. Mute bus dự kiến. Nếu vẫn nghe âm, có tuyến khác hoặc một voice khác.
2. Solo nguồn và xem từng meter trước/sau nhóm.
3. Kiểm tra send có mang bản sao khô hay chỉ hiệu ứng mong muốn.
4. Kiểm tra scene đổi nhưng voice cũ hoặc bus cũ còn tồn tại.
5. Xác minh tùy chọn người chơi tác động cả đường khô và phần send/return được định nghĩa là thuộc nhóm.

Một graph có hiệu ứng hồi âm đuôi dài cần chính sách mute riêng: người chơi mute Music thì phần đuôi reverb của nhạc có được còn nghe không? Với lựa chọn mute được hiểu là im ngay, giữ đuôi nhạc là vi phạm kỳ vọng. Nếu cần fade chống click, phải giới hạn và kiểm tra rõ chuyển tiếp.

## 4. Tính gain và biên dự phòng mà không trộn lẫn đơn vị

### 4.1. dB của gain theo biên độ

Trong bài, dB của hệ số gain được tính theo tỷ số biên độ:

- `gain = 10^(dB / 20)`.
- `dB = 20 × log10(gain)` với gain dương.
- Gain bằng 0 là im hẳn; giá trị dB tương ứng là âm vô cùng, không phải một số hữu hạn.

Các giá trị hữu ích:

| Gain dB | Hệ số biên độ xấp xỉ |
|---|---:|
| 0 dB | 1 |
| -6.0206 dB | 0.5 |
| -12.0412 dB | 0.25 |
| -20 dB | 0.1 |
| +6.0206 dB | 2 |

Giảm biên độ một nửa **không đồng nghĩa** người nghe luôn cảm thấy độ to giảm một nửa. Cảm nhận phụ thuộc phổ, thời lượng, nội dung, thiết bị, môi trường và người nghe. Cũng không thay công thức 20 bằng 10 tùy ý: công thức 10 log10 dành cho tỷ số công suất theo hợp đồng khác.

`0 dB gain` nghĩa là không thay đổi biên độ ở tầng ấy. `0 dBFS` là một mốc của mức tín hiệu số tương đối với full scale. Không đồng nhất hai phát biểu “gain 0 dB” và “tín hiệu đang chạm đỉnh 0 dBFS”.

### 4.2. Nhân gain tuyến tính, cộng dB theo tuyến

Giả sử voice có gain nguồn -2 dB, bus Music -8 dB, Master -6 dB. Bỏ qua mọi effect phi tuyến, tổng gain thiết kế trên tuyến là:

`-2 + (-8) + (-6) = -16 dB`.

Nếu người chơi chọn hệ số tuyến tính 0.5 và envelope ducking hiện là 0.25:

`gainHiệuLực = 10^(-16/20) × 0.5 × 0.25 ≈ 0.019811`.

Không lấy `-16 + 0.5 + 0.25` vì đang cộng những đại lượng khác đơn vị. Nếu muốn quy đổi hai hệ số cuối sang dB, chúng lần lượt khoảng -6.0206 và -12.0412 dB, rồi mới cộng vào cùng tuyến.

Một slider hiển thị 50% không bắt buộc ánh xạ thành biên độ 0.5. Giao diện có thể dùng đường cong dễ điều khiển hơn. Bài chọn hệ số tuyến tính để phép tính minh bạch; ứng dụng thật cần nêu đường ánh xạ và dùng nó nhất quán khi lưu/đọc settings.

### 4.3. Tổng tín hiệu không phải tổng dB

Với các voice đã qua gain và định tuyến, mẫu đầu ra tuyến tính được tính như tổng các mẫu đóng góp. Hai tín hiệu cùng giá trị 0.6 tại một thời điểm có thể cho tổng 1.2. Hai tín hiệu trái dấu có thể triệt bớt, nhưng không thiết kế ngân sách dựa vào may mắn triệt pha.

Nếu biết biên độ tuyệt đối của mỗi nguồn không vượt `pᵢ` và gain tuyến tính không âm là `gᵢ`, có chặn trên bảo thủ:

`peakBound = Σ(pᵢ × gᵢ)`.

Đây là bất đẳng thức tam giác cho một kênh tín hiệu. Nó không phải peak đo được, không phải loudness, và thường quá bảo thủ vì đỉnh các nguồn không trùng nhau. Tuy vậy, nó giúp kiểm tra một cấu hình đơn giản có thể vượt đỉnh hay không.

Phải kiểm tra theo từng kênh PCM nếu xử lý stereo hoặc multichannel. Pan law, spatializer, send/return và effect thay đổi đóng góp. Một phép tính mono không chứng minh đỉnh stereo hoặc true peak của đầu ra thật.

### 4.4. Vì sao vẫn cần nghe và đo

Bus có thể xử lý floating point nên một số tầng trung gian chứa biên độ trên 1 mà chưa clipping ngay tại tầng ấy. Nhưng thiết bị hoặc bước chuyển định dạng phía sau có giới hạn. Effect phi tuyến cũng có thể bão hòa trước Master. Hạ Master không sửa được một stage đã clip trước đó.

Giữ **headroom** là chừa biên dự phòng cho cộng dồn và thay đổi ngữ cảnh. Không có một con số -6 dB bắt buộc cho mọi trò chơi. Giá trị Master -6 dB trong ví dụ chỉ là dữ liệu giảng dạy. Muốn quyết định cấu hình thực, cần xem meter ở vị trí đúng, kiểm tra cảnh dày âm, nghe ở thiết bị mục tiêu và kiểm tra chuỗi sau effect.

Limiter là hàng rào có hành vi động học, không phải phép “tất cả nguồn cứ để lớn nhất”. Nó có thể tạo pumping, thay đổi transient và không giải quyết thông tin bị che lấp. Đừng đánh đổi khả năng đọc tín hiệu để chỉ làm meter trông không đỏ.

## 5. Ducking là trạng thái phối trộn, không phải lệnh ghi đè settings

### 5.1. Chọn tín hiệu kích hoạt

Ducking hạ tạm một nhóm để nhường khoảng trống cho nhóm khác. Trong khu vườn, lời hướng dẫn được nhận vào hệ thống phát sẽ hạ Music. Nó không nhất thiết tắt nhạc và cũng không thay gain của lời hướng dẫn.

Có ít nhất hai cách kích hoạt:

- **Theo sự kiện/trạng thái:** có voice Dialogue đã được chấp nhận và được xem là đang hoạt động.
- **Theo tín hiệu sidechain:** bộ dò mức của một tín hiệu điều khiển compressor/ducker.

Bài dùng cách thứ nhất để có kiểm thử xác định mà không cần PCM. Nó không mô phỏng compressor sidechain. Một khoảng im lặng nằm trong clip thoại vẫn giữ duck nếu voice còn sống; đó là lựa chọn chính sách, không phải lỗi toán học.

Không kích hoạt chỉ vì đã gọi `requestDialogue`. Yêu cầu có thể bị từ chối, tải thất bại hoặc chưa phát do chờ quyền audio. Khi ấy nhạc bị hạ nhưng không có lời nào xuất hiện. Trong mô hình số học, “đang có Dialogue” được lấy từ danh sách voice đã nhận. Adapter thật cần quyết định chính xác mốc “đã nhận”, “đang chờ” và “đã bắt đầu nghe được”.

### 5.2. Gain đích và envelope có trạng thái

Một envelope gain với đích không đổi có thể cập nhật bằng:

`gMới = đích + (gCũ - đích) × exp(-dt / τ)`.

Trong đó:

- `dt` là số giây trôi qua trên clock điều khiển đã chọn.
- `τ` là hằng số thời gian dương, không phải “thời gian hoàn tất”.
- Khi hạ nhạc dùng `τAttack`; khi hồi dùng `τRelease`.
- Sau một τ, sai lệch còn khoảng 36.8%; sau ba τ còn khoảng 5%.

Ở đây chọn độ sâu -12 dB, attack 0.03 s và release 0.25 s. Đây là ba tham số ví dụ, không phải preset bắt buộc. Nội dung nhiều lời, nhạc có transient mạnh hoặc người chơi không muốn thay đổi mức động có thể cần chính sách khác.

Sau 30 ms hạ nhạc, hệ số chưa tới 10^(-12/20). Với gain ban đầu 1:

`g(0.03) ≈ 0.526661`.

Mức đó tương đương khoảng -5.57 dB, chưa phải -12 dB. Gọi “attack 30 ms nên đúng 30 ms nhạc đã hạ trọn -12 dB” là hiểu sai hằng số thời gian.

### 5.3. Nhiều lời thoại và trạng thái kết thúc

Dùng một boolean thay đổi bằng “start đặt true, end đặt false” dễ sai khi có hai lời thoại chồng nhau: lời thứ nhất kết thúc sẽ trả nhạc lên dù lời thứ hai còn phát. Có thể dùng tập ID voice còn hoạt động, hoặc đếm tham chiếu với bảo đảm không stop hai lần. Trong ví dụ, kiểm tra bất kỳ voice Dialogue nào trong pool là đủ.

Nếu trò chơi chỉ cho một lời hướng dẫn mỗi lúc, per-bus cap và chính sách queue/drop vẫn phải được nêu. Không nên tự phát hai câu cùng lúc chỉ vì pool tổng còn chỗ. Queue cũng cần giới hạn số phần tử, thời hạn và quy tắc bỏ câu đã hết ngữ cảnh.

Sự kiện `ended` của backend, đổi scene, pause hoặc giải phóng audio context đều phải cập nhật trạng thái. Một voice bị mất tham chiếu nhưng vẫn nằm trong bộ đếm có thể giữ nhạc thấp mãi. Ngược lại, xóa trạng thái trước khi tail thật kết thúc có thể trả nhạc quá sớm.

### 5.4. Clock và thao tác người chơi

Chọn clock nhất quán:

- Game pause có thể đóng băng clock mô phỏng nhưng audio/UI vẫn chạy theo thời gian thật.
- Hạ nhạc do mở menu có thể cần tiếp tục trong pause.
- Tab trình duyệt bị hạn chế timer khiến cập nhật render không đều.
- Automation của audio engine có thể chạy chính xác hơn việc ghi gain mỗi khung hình.

Công thức exponential có tính nhất quán theo cách chia bước khi **đích và τ không đổi**. Nó không cứu được việc bỏ qua sự kiện bắt đầu/kết thúc nằm giữa một bước dài. Khi đích đổi giữa khoảng thời gian, cần chia tại mốc sự kiện hoặc lên lịch trên clock audio phù hợp.

Trong Web Audio, `AudioParam.setTargetAtTime` cũng dùng tiến trình tiến dần theo hằng số thời gian. Tuy vậy, tích hợp thực phải xử lý automation cũ, giá trị tại mốc hủy và trạng thái browser. Không vừa để audio automation chạy vừa ghi một biến gain khác mỗi frame vào cùng tham số.


## 6. Cấp voice hữu hạn: chọn điều gì được nghe trước

### 6.1. Hai ngân sách phải tách ra

**Ngân sách logic** giới hạn số voice do game yêu cầu hoặc quản lý. **Ngân sách phát thực** giới hạn số voice đang được backend render, kể cả voice đang fade-out. Chúng chỉ bằng nhau khi adapter thực thi đúng hợp đồng.

Ví dụ pool cho bốn slot và thay slot 2 bằng âm mới. Nếu adapter fade âm cũ trong 50 ms rồi đồng thời phát âm mới ở slot 2, trong khoảng đó có năm voice thực. “Map chỉ có bốn phần tử” không chứng minh giới hạn phát thực được giữ.

Có ba chính sách phổ biến:

1. Dừng voice cũ hoàn toàn rồi phát mới: dễ giữ trần, có nguy cơ click hoặc khoảng trống.
2. Fade-out rồi mới phát mới ở chính slot: giữ trần nhưng thêm độ trễ cho âm mới; phải giới hạn hoặc hủy yêu cầu đang chờ.
3. Chừa một ngân sách tail riêng để fade chồng: ít gián đoạn hơn nhưng trần thực bằng voice chính cộng tail đang sống, không phải chỉ voice chính.

Ví dụ số học không tạo sample nên chỉ xuất quyết định `start`, `replace` hoặc `reject`. Không được hiểu `replace` là đã giải quyết âm học của quá trình chuyển. Trò chơi thật cần chọn một trong ba chính sách và kiểm tra cả các tình huống nhiều lần thay thế trong cùng cửa sổ fade.

### 6.2. Quota nhóm ngăn một loại âm lấn hết pool

Một pool tổng 32 voice không tự ngăn 32 tiếng lá cây chen hết các tín hiệu khác. Có thể đặt quota nhóm hoặc quota theo sự kiện/đối tượng. Bài dùng hai tầng:

- Trần tổng `capacity`.
- Trần số voice cùng bus `caps[bus]`.

Khi nhóm UI đã đầy, yêu cầu UI mới chỉ được cân nhắc thay một voice UI; nó không được đuổi một voice Ambience rồi làm nhóm UI vượt quota. Khi nhóm chưa đầy nhưng pool tổng đầy, mới tìm ứng viên trên toàn pool.

Đây là **trần trên**, không phải chỗ được dành sẵn. `Dialogue ≤ 1` không bảo đảm luôn còn một slot trống cho Dialogue. Nếu muốn lời quan trọng luôn có khả năng bắt đầu, cần thêm cơ chế reservation hoặc quy tắc thay thế phù hợp; nếu mọi slot đều được bảo vệ, yêu cầu mới vẫn có thể bị từ chối.

Quota theo bus cũng không xử lý hết spam: hai nguồn SFX cùng nhóm có thể chiếm hết quota lặp đi lặp lại. Với tiếng tưới cây theo nhiều đối tượng, một giới hạn theo emitter hoặc cooldown từ gameplay có thể hợp lý hơn việc nâng pool liên tục.

### 6.3. Thứ tự ưu tiên cần có chiều và phép hòa rõ

Quy ước trong mã của bài: **số priority lớn hơn nghĩa là quan trọng hơn**, trong khoảng 0–100. Đó là quy ước nội bộ, không phải quy tắc chung của engine. Chẳng hạn API `AudioSource.priority` của Unity dùng chiều ngược: giá trị thấp hơn biểu thị ưu tiên cao hơn. Phải có một adapter đổi chiều có kiểm thử thay vì chép trực tiếp con số.

Bài chọn ứng viên bị thay bằng khóa sắp xếp:

1. Priority thấp nhất.
2. Nếu bằng nhau, audibility thấp nhất.
3. Nếu vẫn bằng, voice được nhận sớm nhất.

Sau đó yêu cầu mới còn phải **thực sự tốt hơn** ứng viên:

- Priority cao hơn; hoặc
- Priority bằng và audibility cao hơn quá một biên 0.1.

Nếu bằng hoàn toàn, giữ voice cũ. Việc dùng số thứ tự chỉ để chọn ứng viên không có nghĩa một âm mới được quyền đuổi âm cũ chỉ vì mới hơn. Chính sách này tránh hàng loạt tiếng tương đương thay nhau liên tục.

Đôi khi âm mới hơn có giá trị hơn, như một âm UI xác nhận trạng thái mới nhất. Khi đó có thể dùng chính sách “latest wins” cho riêng nhóm ấy. Phải nói rõ vì sao, chứ không làm tác dụng phụ của cách sắp xếp mảng.

### 6.4. Audibility chỉ là ước lượng có hợp đồng

Trong bài, `audibility` là điểm 0–1 đã được tính trước, không phải mức dB đo được. Nó có thể phản ánh khoảng cách hoặc độ liên quan của đối tượng trong cảnh. Mã không suy nó từ PCM.

Nếu lấy audibility từ gain sau ducking rồi dùng điểm ấy để quyết định voice nào còn sống, có thể tạo vòng phản hồi: lời thoại làm nhạc nhỏ, nhạc trở thành “kém nghe”, bị cắt, lời thoại kết thúc nhưng nhạc không còn để hồi. Tương tự, người chơi kéo volume một nhóm về 0 không tự bày tỏ rằng họ muốn mất vĩnh viễn tiến độ nhạc nhóm đó.

Nên xác định rõ:

- Điểm tính trước hay sau tùy chọn người chơi?
- Có cập nhật theo vị trí giữa chừng không?
- Một voice bị ưu tiên thấp có tiếp tục tiến độ ảo không?
- Khi trở lại nghe được, bắt đầu lại hay nối tiếp?
- Khoảng bao lâu mới đánh giá lại?

Ví dụ giữ điểm cố định trong một voice để mô hình nhỏ và kiểm thử xác định. Cảnh động cần cập nhật có hysteresis và chính sách re-evaluation riêng. Đừng âm thầm thay điểm bằng khoảng cách mỗi frame mà vẫn mong kiểm thử tĩnh chứng minh tính ổn định.

### 6.5. Bảo vệ không có nghĩa miễn phí

Cờ `protected` khiến một voice không thể bị voice stealing trong pool này. Nhạc nền liên tục và lời hướng dẫn đang phát được bảo vệ để ví dụ thể hiện trường hợp có lý do giữ tiến độ.

Nhưng nếu mọi voice đều được bảo vệ, pool không còn khả năng ưu tiên yêu cầu mới. Vì thế:

- Chỉ dữ liệu chính sách đã kiểm soát được phép đặt cờ bảo vệ.
- Giới hạn số voice có thể được bảo vệ.
- Vẫn cho phép dừng rõ ràng, hết thời hạn hoặc giải phóng scene.
- Ghi nhận số lần từ chối vì không có ứng viên hợp lệ.
- Không dùng priority tối đa cho mọi âm “có vẻ quan trọng”.

Pool mẫu từ chối yêu cầu mới nếu tất cả ứng viên phù hợp được bảo vệ. Nó không có fallback tự ý tăng trần, queue vô hạn hay lấy slot ở bus đang vượt giới hạn. Bị từ chối một cách giải thích được tốt hơn mở rộng không kiểm soát.

### 6.6. Voice ảo là một lựa chọn khác, không phải thuật ngữ thay cho “bỏ”

Một số engine có thể virtualize voice: trạng thái và tiến độ vẫn tồn tại nhưng không render tín hiệu đầy đủ, rồi có thể trở lại khi đủ quan trọng. Hành vi phụ thuộc engine, codec và cấu hình.

Pool trong bài **không virtualize**. Voice bị thay được xóa khỏi danh sách. Nếu đó là nhạc loop chưa được bảo vệ, nó sẽ không tự trở lại. Cần gọi lại theo trạng thái mong muốn hoặc dùng một tầng quản lý nhạc riêng.

Không quảng cáo mô hình này như bộ quản lý âm thanh hoàn chỉnh. Nó là lõi xác định cho quyết định admission, giúp thấy rõ những gì engine/middleware còn phải thực hiện.

## 7. Sản phẩm mẫu — Giữ lời hướng dẫn trong khu vườn

Sản phẩm đầu-cuối gồm cấu hình bus/pool và chuỗi yêu cầu ở mục 7.1, bảng kết quả cần đạt ở mục 7.2, cùng chương trình chạy nguyên khối và JSON đầu ra ở mục 8. Nghiệm thu phần điều khiển bằng các quyết định thay/từ chối, thứ tự slot, gain duck và chặn trên đã nêu; việc nghe và đo bản phối thật vẫn là bước tích hợp riêng, không được suy ra từ kết quả Node.js.

### 7.1. Dữ liệu đầu vào độc lập

Cảnh có bốn slot logic. Tất cả thời điểm tính bằng giây trên cùng một clock đơn điệu. Mỗi clip được giả sử có biên độ tuyệt đối của từng mẫu mono không vượt 0.8. Giả định biên độ chỉ dùng cho phép chặn trên, không được xem là kết quả đo tài nguyên thật.

Cấu hình nhóm:

| Bus | Gain nhóm | Trần voice |
|---|---:|---:|
| Music | -8 dB | 1 |
| Ambience | -12 dB | 1 |
| SFX | -9 dB | 2 |
| UI | -6 dB | 1 |
| Dialogue | -3 dB | 1 |

Master là -6 dB. Gain nguồn của các voice trong ca bằng 0 dB. Tùy chọn người chơi là hệ số 1 và không nhóm nào mute. Chỉ Music nhận duck -12 dB khi Dialogue đang được chấp nhận; attack 0.03 s, release 0.25 s.

Bốn yêu cầu ban đầu ở thời điểm 0:

| ID | Bus | Priority | Audibility | Bảo vệ |
|---|---|---:|---:|---|
| music | Music | 5 | 1.0 | Có |
| fountain | Ambience | 20 | 0.5 | Không |
| watering | SFX | 30 | 0.7 | Không |
| leaf | SFX | 10 | 0.4 | Không |

Ở thời điểm 0.1 có thêm lời `guide` priority 100, bảo vệ, và âm `confirm` của UI priority 80. Thời hạn của mỗi voice là 10 giây tính từ lúc được nhận. Các yêu cầu được xử lý theo thứ tự đã liệt kê, không đồng thời theo nghĩa không có thứ tự.

### 7.2. Kết quả cần quan sát

- Bốn yêu cầu đầu đều nhận được slot.
- `guide` thay `leaf`: music dù priority 5 vẫn không nằm trong tập có thể thay.
- `confirm` thay `fountain`: lúc này đây là ứng viên không bảo vệ có priority thấp nhất.
- Tiếng SFX mới priority 5 bị từ chối vì không tốt hơn `watering`.
- Lời Dialogue thứ hai bị từ chối: quota Dialogue đầy và lời hiện tại được bảo vệ.
- Yêu cầu trùng ID `confirm` khi ID ấy còn sống bị từ chối.
- Danh sách còn `music`, `confirm`, `watering` và `guide` nếu đọc theo thứ tự slot.
- Sau một bước envelope 30 ms với Dialogue hoạt động, gain duck Music khoảng 0.526661.
- Chặn trên mono của tổng bốn voice theo các giả định này khoảng 0.711130.

Danh sách theo slot không phải thứ tự quan trọng. Không được lấy vị trí đầu mảng làm “voice ưu tiên nhất”. Slot chỉ là định danh vị trí có thể tái sử dụng.

### 7.3. Lý do của thiết kế và nhánh ngoại lệ

**Một: nhạc được bảo vệ, không được đẩy lên mức priority cao giả tạo.** Ta muốn giữ tính liên tục của một voice cụ thể nhưng vẫn thể hiện độ quan trọng ngữ nghĩa thấp của nhạc so với lời. Cờ và priority giải quyết hai câu hỏi khác nhau. Đổi sang trò chơi có nhạc ngắn không cần liên tục có thể bỏ bảo vệ.

**Hai: duck dựa trên Dialogue được nhận, không dựa vào tất cả request.** Lời thứ hai bị từ chối không tạo thêm một lớp -12 dB. Nhạc không bị hạ thành -24 dB chỉ vì hai nút cùng yêu cầu lời hướng dẫn.

**Ba: UI có quota riêng nhưng không có slot dành sẵn.** UI có thể thay âm ít quan trọng khi pool đầy. Nếu tất cả slot được bảo vệ, UI vẫn có thể bị từ chối. Đây là ngoại lệ được chấp nhận của mô hình, không phải bảo đảm “UI luôn nghe được”.

**Bốn: người chơi vẫn giữ quyền tắt nhóm.** Nếu userMusic bằng 0, việc release duck không đưa nhạc về mức nghe được. Envelope có thể hồi nội bộ về 1, nhưng gain hiệu lực vẫn nhân 0.

**Năm: số liệu đỉnh là chặn trên với nguồn giả định.** Nếu nguồn thật cao hơn 0.8, thêm reverb hoặc effect tăng mức, giá trị 0.711130 không còn là chứng cứ cho đầu ra. Phải chạy lại phép đo thật sau khi lắp graph.

**Sáu: slot logic không chứng minh giới hạn backend.** Mọi quyết định replace cần lệnh dừng/nhường slot có xác nhận hoặc chính sách tail có ngân sách. Đoạn mã sau chỉ kiểm thử phần quyết định.

## 8. Ví dụ JavaScript tự chứa

Sao chép toàn bộ khối sau vào một môi trường Node.js có `Object.hasOwn`. Có thể chạy trực tiếp bằng `node` hoặc lưu thành một tệp ví dụ riêng trong dự án học tập của bạn. Mã không tải tệp, không kết nối mạng và không phát audio.

Các tên bus trong mã dùng chữ thường. Hàm `cue` chỉ rút gọn dữ liệu. Không cho dữ liệu mạng hoặc nội dung người dùng tự quyết `protected`/priority trong ứng dụng thật; hãy ánh xạ sự kiện sang cấu hình do game sở hữu.

Quy tắc vòng đời là khoảng nửa mở: voice sống từ `startAt` và hết hạn khi `now >= endAt`. Vì vậy một voice hết đúng ở 10.0 đã không còn chiếm slot khi yêu cầu mới ở 10.0 được xử lý. Clock không được lùi. Bộ nhớ voice giữ tối đa `capacity` phần tử; kiểm thử stress dùng dữ liệu tổng hợp để kiểm tra bất biến, không đo hiệu năng.

```js
"use strict";

// Pure control/math model. No AudioContext, PCM processing or real playback.
let checks = 0;
function ok(value, message) {
  checks += 1;
  if (!value) throw new Error(message || "assertion");
}
function close(a, b, eps = 1e-9) {
  ok(Number.isFinite(a) && Number.isFinite(b) && Math.abs(a - b) <= eps,
    "expected " + a + " ~= " + b);
}
function throws(fn) {
  let caught = false;
  try { fn(); } catch { caught = true; }
  ok(caught, "expected failure");
}
function finite(x, label) {
  if (!Number.isFinite(x)) throw new Error(label + " must be finite");
  return x;
}
function unit(x, label) {
  finite(x, label);
  if (x < 0 || x > 1) throw new Error(label + " outside [0,1]");
  return x;
}
function dbToGain(db) {
  if (db === -Infinity) return 0;
  finite(db, "db");
  const g = Math.pow(10, db / 20);
  if (!Number.isFinite(g)) throw new Error("gain overflow");
  return g;
}
function gainToDb(g) {
  finite(g, "gain");
  if (g < 0) throw new Error("negative gain unsupported");
  return g === 0 ? -Infinity : 20 * Math.log10(g);
}
function smoothGain(current, target, dt, tau) {
  unit(current, "current");
  unit(target, "target");
  finite(dt, "dt");
  finite(tau, "tau");
  if (dt < 0 || tau <= 0) throw new Error("bad time");
  return target + (current - target) * Math.exp(-dt / tau);
}

const BUS_DB = Object.freeze({
  music: -8, ambience: -12, sfx: -9, ui: -6, dialogue: -3
});
const BUS_NAMES = Object.keys(BUS_DB);
const MASTER_DB = -6;
function requireBus(bus) {
  if (!Object.hasOwn(BUS_DB, bus)) throw new Error("unknown bus");
}
function effectiveGain(bus, sourceDb, preference, duckGain, muted = false) {
  requireBus(bus);
  finite(sourceDb, "sourceDb");
  unit(preference, "preference");
  unit(duckGain, "duckGain");
  if (muted) return 0;
  return dbToGain(sourceDb + BUS_DB[bus] + MASTER_DB) *
    preference * duckGain;
}
class DuckEnvelope {
  constructor(depthDb = -12, attack = 0.03, release = 0.25) {
    finite(depthDb, "depthDb");
    finite(attack, "attack");
    finite(release, "release");
    if (depthDb > 0 || depthDb < -60 || attack <= 0 || release <= 0)
      throw new Error("bad duck config");
    this.targetLow = dbToGain(depthDb);
    this.attack = attack;
    this.release = release;
    this.gain = 1;
  }
  step(hasAdmittedDialogue, dt) {
    if (typeof hasAdmittedDialogue !== "boolean")
      throw new Error("dialogue flag must be boolean");
    const target = hasAdmittedDialogue ? this.targetLow : 1;
    const tau = target < this.gain ? this.attack : this.release;
    this.gain = smoothGain(this.gain, target, dt, tau);
    return this.gain;
  }
}

// Larger priority is more important IN THIS EXAMPLE.
// Protected is authored policy, not an arbitrary untrusted event parameter.
class VoicePool {
  constructor(capacity, caps, audibilityMargin = 0.1) {
    if (!Number.isInteger(capacity) || capacity < 1 || capacity > 128)
      throw new Error("bad capacity");
    unit(audibilityMargin, "audibilityMargin");
    for (const bus of BUS_NAMES) {
      if (!Number.isInteger(caps[bus]) ||
          caps[bus] < 1 || caps[bus] > capacity) throw new Error("bad bus cap");
    }
    this.capacity = capacity;
    this.caps = Object.freeze({ ...caps });
    this.margin = audibilityMargin;
    this.voices = new Map();
    this.serial = 0;
    this.time = 0;
  }
  advance(now) {
    finite(now, "now");
    if (now < this.time) throw new Error("clock went backwards");
    this.time = now;
    for (const [id, v] of this.voices) {
      if (v.endAt <= now) this.voices.delete(id);
    }
  }
  request(spec, now) {
    requireBus(spec.bus);
    if (typeof spec.id !== "string" || spec.id.length < 1 ||
        spec.id.length > 80) throw new Error("bad id");
    if (!Number.isInteger(spec.priority) ||
        spec.priority < 0 || spec.priority > 100) throw new Error("bad priority");
    unit(spec.audibility, "audibility");
    finite(spec.duration, "duration");
    finite(now, "now");
    if (spec.duration <= 0 || !Number.isFinite(now + spec.duration))
      throw new Error("bad duration");
    if (typeof spec.protected !== "boolean") throw new Error("bad protection");
    this.advance(now);
    if (this.voices.has(spec.id))
      return { action: "reject", reason: "duplicate-active" };
    const all = [...this.voices.values()];
    const sameBus = all.filter(v => v.bus === spec.bus);
    const busFull = sameBus.length >= this.caps[spec.bus];
    let victim = null;
    if (busFull || all.length >= this.capacity) {
      const eligible = (busFull ? sameBus : all)
        .filter(v => !v.protected)
        .sort((a, b) =>
          a.priority - b.priority ||
          a.audibility - b.audibility ||
          a.serial - b.serial);
      if (eligible.length === 0)
        return { action: "reject", reason: "no-eligible-victim" };
      victim = eligible[0];
      // Hysteresis only within equal priority. Exact equality never churns.
      const better = spec.priority > victim.priority ||
        (spec.priority === victim.priority &&
         spec.audibility > victim.audibility + this.margin);
      if (!better) return { action: "reject", reason: "not-better" };
    }
    const used = new Set(all.map(v => v.slot));
    let slot = victim ? victim.slot : 0;
    if (!victim) while (used.has(slot)) slot += 1;
    if (slot >= this.capacity) throw new Error("internal slot overflow");
    if (victim) this.voices.delete(victim.id);
    const voice = {
      ...spec, slot, serial: ++this.serial,
      startAt: now, endAt: now + spec.duration
    };
    this.voices.set(voice.id, voice);
    return {
      action: victim ? "replace" : "start",
      slot, id: voice.id, removed: victim ? victim.id : null
    };
  }
  stop(id, now) {
    this.advance(now);
    return this.voices.delete(id);
  }
  list(now) {
    this.advance(now);
    return [...this.voices.values()]
      .map(v => ({ ...v })).sort((a, b) => a.slot - b.slot);
  }
  clear(now) {
    this.advance(now);
    this.voices.clear();
  }
}
function peakBound(voices, gains, sourcePeak = 0.8) {
  unit(sourcePeak, "sourcePeak");
  let bound = 0;
  for (const voice of voices) {
    const g = gains[voice.bus];
    finite(g, "effective bus gain");
    if (g < 0) throw new Error("negative effective gain");
    bound += sourcePeak * g;
  }
  return bound;
}

const caps = { music: 1, ambience: 1, sfx: 2, ui: 1, dialogue: 1 };
function cue(id, bus, priority, audibility = 1, protectedVoice = false,
             duration = 10) {
  return { id, bus, priority, audibility, protected: protectedVoice, duration };
}
const pool = new VoicePool(4, caps);
const decisions = [];
decisions.push(pool.request(cue("music", "music", 5, 1, true), 0).action);
decisions.push(pool.request(cue("fountain", "ambience", 20, 0.5), 0).action);
decisions.push(pool.request(cue("watering", "sfx", 30, 0.7), 0).action);
decisions.push(pool.request(cue("leaf", "sfx", 10, 0.4), 0).action);
const speech = pool.request(cue("guide", "dialogue", 100, 1, true), 0.1);
const ui = pool.request(cue("confirm", "ui", 80, 1), 0.1);
ok(speech.action === "replace" && speech.removed === "leaf");
ok(ui.action === "replace" && ui.removed === "fountain");
ok(pool.request(cue("extra", "sfx", 5), 0.1).reason === "not-better");
ok(pool.request(cue("guide-again", "dialogue", 100, 1, true), 0.1)
  .reason === "no-eligible-victim");
ok(pool.request(cue("confirm", "ui", 90), 0.1)
  .reason === "duplicate-active");

const musicDuck = new DuckEnvelope();
const active = pool.list(0.1);
const admittedSpeech = active.some(v => v.bus === "dialogue");
const duckAt30ms = musicDuck.step(admittedSpeech, 0.03);
const gains = Object.fromEntries(BUS_NAMES.map(bus => [
  bus, effectiveGain(bus, 0, 1, bus === "music" ? duckAt30ms : 1)
]));
const bound = peakBound(active, gains);
const output = {
  initial: decisions,
  replacedByDialogue: speech.removed,
  replacedByUI: ui.removed,
  active: active.map(v => v.id),
  musicDuckAt30ms: Number(duckAt30ms.toFixed(6)),
  conservativeMonoPeakBound: Number(bound.toFixed(6))
};

// Gain and envelope contracts.
close(dbToGain(0), 1);
close(dbToGain(-20), 0.1);
close(dbToGain(-6.020599913279624), 0.5);
ok(dbToGain(-Infinity) === 0);
ok(gainToDb(0) === -Infinity);
throws(() => gainToDb(-0.2));
throws(() => dbToGain(NaN));
throws(() => dbToGain(Infinity));
throws(() => smoothGain(1, 0.2, -1, 0.1));
throws(() => smoothGain(1, 0.2, 0.1, 0));
throws(() => new DuckEnvelope(3));
throws(() => effectiveGain("unknown", 0, 1, 1));
throws(() => effectiveGain("music", 0, 1.1, 1));
ok(effectiveGain("dialogue", 0, 1, 1, true) === 0);
close(effectiveGain("music", -2, 0.5, 0.25),
      dbToGain(-16) * 0.125);
close(duckAt30ms, dbToGain(-12) +
      (1 - dbToGain(-12)) * Math.exp(-1));
close(smoothGain(0.3, 1, 0, 0.25), 0.3);
for (let db = -60; db <= 12; db += 0.5)
  close(gainToDb(dbToGain(db)), db, 1e-10);
for (const hz of [30, 60, 120, 240]) {
  const e = new DuckEnvelope(-12, 0.03, 0.25);
  let previous = 1;
  for (let i = 0; i < hz; i++) {
    const g = e.step(true, 1 / hz);
    ok(g <= previous + 1e-12 && g >= e.targetLow - 1e-12);
    previous = g;
  }
  close(e.gain, e.targetLow + (1 - e.targetLow) * Math.exp(-1 / 0.03));
  const startRelease = e.gain;
  for (let i = 0; i < hz; i++) e.step(false, 1 / hz);
  close(e.gain, 1 + (startRelease - 1) * Math.exp(-1 / 0.25));
}
const frozen = new DuckEnvelope();
frozen.step(true, 0);
close(frozen.gain, 1);

// Pool boundaries, per-bus cap, strict outranking and expiry.
const oneCaps = { music: 1, ambience: 1, sfx: 1, ui: 1, dialogue: 1 };
const one = new VoicePool(1, oneCaps);
ok(one.request(cue("a", "sfx", 20, 0.5), 0).action === "start");
ok(one.request(cue("tie", "sfx", 20, 0.5), 0).action === "reject");
ok(one.request(cue("near", "sfx", 20, 0.59), 0).action === "reject");
ok(one.request(cue("far", "sfx", 20, 0.7), 0).action === "replace");
ok(one.list(10).length === 0);
ok(one.request(cue("reused", "ui", 50, 1, false, 1), 10).action === "start");
ok(one.list(11).length === 0); // end is exclusive
throws(() => one.list(10.9));
throws(() => one.request(cue("bad", "sfx", 1, 1, false, 0), 11));
throws(() => one.request(cue("bad", "sfx", 1, 1.1), 11));
throws(() => new VoicePool(0, oneCaps));
const group = new VoicePool(4, caps);
group.request(cue("ui-old", "ui", 50), 0);
group.request(cue("unrelated", "sfx", 1), 0);
const groupDecision = group.request(cue("ui-new", "ui", 80), 0);
ok(groupDecision.removed === "ui-old"); // cannot steal unrelated sfx
ok(group.list(0).length === 2);
ok(!group.stop("missing", 0));
group.clear(0);
ok(group.list(0).length === 0);

// Deterministic stress: invariants, not a real performance benchmark.
let seed = 123456789;
function random() {
  seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
  return seed / 4294967296;
}
const stress = new VoicePool(4, caps);
stress.request(cue("reserved-music", "music", 0, 1, true, 100), 0);
for (let i = 0; i < 1200; i++) {
  const now = i * 0.005;
  const bus = BUS_NAMES[1 + Math.floor(random() * (BUS_NAMES.length - 1))];
  const result = stress.request(cue("v" + i, bus,
    Math.floor(random() * 101), random(), false, 0.02 + random()), now);
  const live = stress.list(now);
  ok(live.length <= 4);
  ok(new Set(live.map(v => v.slot)).size === live.length);
  ok(live.every(v => v.slot >= 0 && v.slot < 4));
  ok(live.some(v => v.id === "reserved-music"));
  ok(result.removed !== "reserved-music");
  for (const name of BUS_NAMES)
    ok(live.filter(v => v.bus === name).length <= caps[name]);
}
stress.clear(6);
ok(stress.list(6).length === 0);
console.log(JSON.stringify({ ...output, checks }, null, 2));

```

Chạy nguyên khối cho kết quả:

```json
{
  "initial": [
    "start",
    "start",
    "start",
    "start"
  ],
  "replacedByDialogue": "leaf",
  "replacedByUI": "fountain",
  "active": [
    "music",
    "confirm",
    "watering",
    "guide"
  ],
  "musicDuckAt30ms": 0.526661,
  "conservativeMonoPeakBound": 0.71113,
  "checks": 12642
}
```

Số `checks` bao gồm các lần kiểm tra nhỏ trong vòng lặp, không phải 12,642 kịch bản nghe độc lập. Stress tạo 1,200 yêu cầu theo seed cố định; mỗi bước kiểm tra trần tổng, duy nhất slot, quota từng bus và voice được bảo vệ. Không có phép đo thời gian chạy làm benchmark trong chương trình.

### 8.1. Những bảo đảm thực sự của mã

- `VoicePool` không giữ quá `capacity` voice trong map và không cấp hai voice cùng slot logic.
- Quota nhóm được kiểm tra trước khi chọn ứng viên: một UI mới khi UI đầy không thay âm bus khác để vượt quota.
- Các trường thời gian và mức gain từ chối NaN/Infinity theo hợp đồng của từng hàm. Riêng âm vô cùng ở đầu vào `dbToGain` có nghĩa im hẳn.
- Clock đơn điệu được thực thi bởi `advance`; tại mốc `endAt` voice đã hết hạn.
- Cùng bộ input, cùng thứ tự request và cùng seed sẽ có cùng quyết định.
- Vòng đời ID chỉ chống trùng **khi ID còn đang hoạt động**. Sau khi voice kết thúc, cùng ID có thể được dùng lại.
- Đích duck cố định cho kết quả envelope nhất quán khi chia thời gian thành 30, 60, 120 hoặc 240 bước mỗi giây, trong sai số số thực được kiểm thử.

Hai hàm `dbToGain` và `gainToDb` hỗ trợ gain dương có thể trên 1. Riêng `smoothGain` bị giới hạn 0–1 vì nó đang mô hình hóa hệ số suy giảm. Đừng coi giới hạn của hàm envelope là luật rằng toàn bộ graph âm thanh không được có gain trên 1.

### 8.2. Những điều mã không chứng minh

Mã không đo peak từ mẫu audio, không đo true peak, không đo LUFS, không xử lý panning, không resample và không chạy compressor. Không có cơ chế decode, stream, cache clip, nhận audio focus hoặc khôi phục thiết bị. Nó cũng không chứng minh một lời hướng dẫn thực sự đã nghe được.

Pool chỉ xóa descriptor hết hạn theo clock kiểm tra. Backend thật cần đồng bộ với sự kiện kết thúc có token, thay đổi pitch, loop và pause. Một clip đổi tốc độ hoặc loop không có `endAt = startAt + duration` đơn giản như ví dụ. Nếu giữ descriptor hết hạn theo ước lượng sai, có thể tính sai duck và cấp slot trước khi voice thật kết thúc.

Không dùng `protected` như kiểm soát truy cập. Các trường công khai của lớp là để dễ học và quan sát; lớp chưa đóng gói chống mã khác sửa `voices` hoặc thuộc tính cấu hình. Trong ứng dụng lớn nên chỉ xuất API cần dùng, sao chép/đóng băng policy đúng mức và kiểm tra đầu vào ở ranh giới tin cậy.

## 9. Đưa lõi quyết định vào engine mà không tạo hai hệ thống giành quyền

### 9.1. Tách ba lớp

Một cách tổ chức gọn:

1. **Lớp ý định:** nhận sự kiện “đặt chậu thành công”, “bắt đầu hướng dẫn”. Nó quyết định cue nào còn hợp lệ và có cần phát không.
2. **Lớp chính sách:** ánh xạ cue sang bus, priority, quota, protection và gain thiết kế; trả quyết định start/replace/reject.
3. **Adapter backend:** tạo/dừng voice thật, nối graph, áp automation, báo token kết thúc và số voice vật lý.

Lớp chính sách không được tự gọi gameplay để lặp lại hành động khi âm bị từ chối. Đặt chậu thành công vẫn thành công khi SFX không được cấp voice. Âm thanh là phản hồi, không phải nguồn sự thật cho hành động.

Ngược lại, đừng đợi âm kết thúc để ghi nhận thao tác gameplay quan trọng. Asset lỗi hoặc hệ thống audio đang mute không nên làm hành động treo. Nếu một hoạt cảnh cần nhịp âm chính xác, lưu mốc trình bày/simulation đã thiết kế, không dùng một callback thiết bị không bảo đảm như luật chơi duy nhất.

### 9.2. Một callback cũ không được dừng người mới

Giả sử slot 2 đang phát tiếng lá, rồi được tái sử dụng cho UI. Callback `ended` của tiếng lá tới muộn. Nếu chỉ gọi `stopSlot(2)`, nó có thể xóa UI vừa được nhận.

Mỗi lần dùng lại slot cần token thế hệ. Adapter giữ cặp `(slot, generation)`; callback chỉ được tác động khi token còn khớp. ID sự kiện dùng cho chống phát trùng và token slot dùng cho chống callback lỗi thời là hai mục đích khác nhau.

Trace nên ghi được:

- Slot 2, generation 11: tiếng lá được yêu cầu dừng.
- Slot 2, generation 12: UI mới được nhận theo chính sách backend.
- Callback kết thúc generation 11: bỏ qua vì token hiện tại là 12.
- Callback kết thúc generation 12: giải phóng đúng UI.

Đối với fade-before-start, callback kết thúc voice cũ có thể là điều kiện mở slot cho yêu cầu đang chờ. Khi ấy giữ token của cả giai đoạn và không khởi động lại fade vô hạn mỗi lần một cue mới đến. Một pending request mỗi slot đã là giới hạn bộ nhớ; nếu thay pending, phải chọn chính sách newest/better rõ ràng.

### 9.3. Ánh xạ vào Web Audio

Với Web Audio, có thể biểu diễn gain nguồn, gain nhóm và Master bằng các `GainNode` khác nhau. Gain là hệ số không có đơn vị được nhân vào mẫu tín hiệu; không đưa trực tiếp -12 vào tham số gain khi ý định là -12 dB. Cần đổi bằng `10^(-12/20)`. Xem [GainNode](https://developer.mozilla.org/en-US/docs/Web/API/GainNode).

Một graph thực tế có thể là:

`source → sourceGain → categoryGain → userGain → duckGain → masterGain → destination`.

Không nhất thiết cần một node cho mọi thành phần nếu bạn tính kết quả tập trung; nhưng tách node giúp tránh hai chủ sở hữu cùng ghi một `AudioParam`. Đổi lại có thêm đối tượng/graph cần quản lý. Quyết định dựa trên độ rõ quyền sở hữu và profiling, không phải số node càng ít luôn càng tốt.

Với automation, dùng clock `AudioContext.currentTime` và hiểu lịch đã có trên tham số. `setTargetAtTime` diễn tả tiến dần theo hằng số thời gian; nó không chạm đích chính xác ở một thời hạn hữu hạn. Tài liệu [setTargetAtTime](https://developer.mozilla.org/en-US/docs/Web/API/AudioParam/setTargetAtTime) giải thích ý nghĩa thời gian ấy. Nếu cần chuyển gain về đúng 0 tại một mốc, chọn cách lên lịch phù hợp và kiểm tra chuyển tiếp khi hủy/đổi đích.

Không nên tự động tạo audio context mới cho mỗi voice. Thiết kế graph, quyền bắt đầu audio từ tương tác người dùng, trạng thái suspend/resume và quy trình ngắt node là việc của adapter. Chương trình Node của bài không kiểm tra các hành vi trình duyệt đó.

### 9.4. Ánh xạ vào Unity hoặc Godot

Trong Unity, tuyến nguồn tới nhóm mixer và tham số nhóm cần cấu hình có chủ đích. Mixer group là nơi xử lý/phối các tín hiệu, không thay thế hoàn toàn chính sách giới hạn cue của trò chơi. Tài liệu [Audio Mixer window](https://docs.unity.com/en-us/engine/6000.0/manual/audio/mixer/mixer) mô tả cây nhóm và chuỗi xử lý. Nếu dùng snapshot cho pause/dialogue, xác định nó sở hữu tham số nào, tránh đồng thời ghi cùng tham số từ settings và logic khác.

Với Unity `AudioSource.priority`, đối chiếu chiều và giới hạn của phiên bản; không chép nguyên priority 0–100 của ví dụ vào rồi mong giữ cùng ý nghĩa. Engine có cơ chế real/virtual voice riêng, cần kiểm tra cấu hình thật và giới hạn nền tảng. Tham khảo [AudioSource.priority](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/audiosource/priority).

Trong Godot, định tuyến bus là một phần của layout audio. Tài liệu [Audio buses](https://docs.godotengine.org/en/stable/tutorials/audio/audio_buses.html) mô tả meter và đường đi giữa bus. Kiểm tra tên bus sau khi đổi layout; một fallback không được báo ra có thể khiến âm đi Master sai kỳ vọng. Hiệu ứng và chế độ phát trên nền tảng web có thể có giới hạn khác bản desktop, nên cần thử đúng chế độ xuất của dự án.

Bài không cung cấp script engine để giả vờ đã tích hợp. Công thức và pool là nền tảng kiểm thử độc lập; bước tiếp theo trong dự án thật là một adapter nhỏ có trace đầu vào/đầu ra, sau đó mới nghe và đo.

### 9.5. Tùy chọn trợ năng và giảm bất ngờ

- Có thanh riêng cho nhạc, hiệu ứng và lời khi nhóm ấy thực sự tồn tại.
- Cho phép mute rõ ràng, không tự mở lại vì thay scene hay kết thúc duck.
- Không dùng âm thanh làm cách duy nhất thông báo nội dung cần thiết; phối hợp văn bản hoặc dấu hiệu hình ảnh phù hợp.
- Tránh kiểm thử bằng cách đột ngột tăng âm lượng để “nghe rõ hơn”. Người kiểm thử kiểm soát mức thiết bị và có thể dừng.
- Nếu có chế độ động học hẹp hoặc ducking khác, lưu như preference độc lập, không sửa dữ liệu clip gốc.
- Kiểm tra ở mức âm thoải mái do người nghe chọn, trên cả thiết bị/đường phát mục tiêu.

Gain nhỏ trong phần mềm không cho biết mức áp suất âm tại tai: còn phần cứng, hệ điều hành, tai nghe và cách sử dụng. Không gắn nhãn “an toàn thính giác” chỉ vì số Master âm hoặc peak không clip.

## 10. Kiểm tra bản phối bằng chứng cứ đúng tầng

### 10.1. Log nên trả lời câu hỏi, không chỉ ghi “Play”

Một bản ghi có ích cho mỗi quyết định gồm:

- Cue, bus, slot/generation và scene/session liên quan.
- Priority, audibility, quota trước/sau.
- Kết quả start/replace/reject, lý do và ID bị thay.
- Gain nguồn, bus cơ sở, user, duck, Master ở tầng điều khiển.
- Clock và mốc quyết định; mốc backend xác nhận nếu khác.
- Số voice logic, vật lý và tail đang hoạt động.

Giới hạn ring buffer hoặc tổng hợp theo khoảng thời gian. Log vô hạn mỗi khung hình có thể làm chính phiên điều tra thay đổi tải. Không ghi nội dung lời thoại riêng tư, đường dẫn tệp người dùng hoặc dữ liệu không cần cho chẩn đoán.

Các số thống kê đơn giản:

| Chỉ số | Câu hỏi nó giúp trả lời | Không tự chứng minh |
|---|---|---|
| Tỷ lệ reject theo bus/lý do | Quota hay bảo vệ đang gây thiếu voice? | Người chơi có nhận ra thiếu âm không |
| Số replace mỗi giây | Có churn hay event spam không? | Nguyên nhân chắc chắn là pool quá nhỏ |
| Voice logic/vật lý/tail | Adapter có giữ trần thật không? | Chi phí CPU của từng voice bằng nhau |
| Gain thành phần và meter | Điều khiển sai hay tín hiệu thực quá lớn? | Độ to cảm nhận giữa mọi nội dung |
| Thời gian từ cue tới phát | Có trễ do tải/queue/fade không? | Nguyên nhân nằm ở render frame |
| DSP/CPU trên thiết bị | Cấu hình có vượt ngân sách không? | Chất lượng bản phối đủ rõ |

### 10.2. Một quy trình thử có kiểm soát

1. Cố định scene, seed, sequence cue và tài nguyên. Lưu cấu hình bus/pool.
2. Kiểm tra tuyến bằng mute/solo trước khi chỉnh gain.
3. Chạy cảnh thưa âm để phát hiện click, loop sai, audio còn sót sau scene.
4. Chạy sequence dày âm có chủ đích; quan sát voice vật lý và lý do reject.
5. So sánh một thay đổi mỗi lần: quota, priority, duck depth hoặc attack/release.
6. Đo meter ở cả trước effect có thể bão hòa và đầu ra cần kiểm tra.
7. Nghe ở mức thoải mái với thiết bị mục tiêu; xác nhận lời và tín hiệu UI còn hiểu được.
8. Lặp lại với userMusic = 0, mute Dialogue, pause/resume và mất/khôi phục audio.
9. Kết luận chỉ trong phạm vi thử; ghi phần chưa thử thay vì ghi “audio tối ưu”.

Giảm số voice có thể giảm một loại chi phí nhưng làm cảnh trống hoặc khiến voice stealing nghe rõ. Tăng release duck có thể làm chuyển tiếp dịu hơn nhưng giữ nhạc thấp quá lâu. Quyết định tốt cân bằng tính rõ, cảm giác và chi phí đo được, không chỉ tối thiểu hóa một con số.

## 11. Lỗi thường gặp và cách sửa

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra và sửa cụ thể |
|---|---|---|
| Music mute nhưng vẫn nghe nhạc | Tuyến đi tắt hoặc return không thuộc mute | Solo nguồn, lần theo graph, gắn mọi tuyến được coi là Music vào chính sách mute |
| Hết lời nhưng nhạc vẫn thấp | Voice count/token không được giải phóng | So danh sách Dialogue với backend, xử lý ended/scene cleanup đúng generation |
| Có lời nhưng nhạc nhấp nhô liên tục | Duck kích theo từng frame mức nhỏ hoặc sự kiện trùng | Chọn hợp đồng trạng thái/sidechain, giữ envelope, giới hạn sự kiện |
| Kéo slider xong lát sau bị khôi phục | Duck/snapshot ghi đè preference | Tách user gain khỏi context gain, tính lại từ trạng thái hiện tại |
| Mọi cue đều “quan trọng” | Priority không phân tầng và bảo vệ quá rộng | Xem reject/churn theo nhóm, giảm protection và định nghĩa mức ưu tiên bằng tác vụ |
| UI vượt quota dù pool còn trần tổng | Chọn victim toàn pool trước khi kiểm quota bus | Khi bus đầy chỉ xét victim cùng bus, thêm kiểm thử độc lập |
| Pool báo bốn nhưng backend phát sáu | Tail fade không tính vào ngân sách | Đếm voice vật lý và tail, chọn fade-before-start hoặc tail budget có trần |
| Âm đều cùng priority thay nhau liên tục | Dùng tuổi làm điều kiện luôn thắng | Tách chọn victim khỏi phép outrank, giữ tie và thêm biên audibility |
| PeakBound nhỏ nhưng đầu ra clip | Giả định peak nguồn sai hoặc thiếu effect/send | Đo nguồn thật và meter sau từng stage, cập nhật hợp đồng |
| Tổng gain bị sai nhiều bậc | Trộn dB với hệ số tuyến tính | Gắn đơn vị vào tên/trường, test 0 dB, -20 dB và mute |
| Có tiếng click lúc mute/replace | Nhảy gain/dừng ở sample khác 0 | Dùng chuyển tiếp có lịch theo backend, kiểm tra ngân sách trong fade |
| Cũ ended làm mất âm mới | Tái dùng slot không có token | So generation trước khi sửa state hoặc giải phóng |
| Event lặp lại sau khi clip hết | Chống duplicate chỉ kiểm voice đang sống | Dedupe/cooldown có giới hạn ở lớp sự kiện theo ý nghĩa gameplay |
| Giảm volume không giảm CPU | Backend vẫn decode/render voice mute | Profile, dùng chính sách pause/virtualize/stop phù hợp, không suy từ mức gain |

Các dòng trên là giả thuyết điều tra, không phải kết luận mặc định. Ví dụ “nhạc vẫn thấp” cũng có thể do người chơi vừa hạ slider; cần xem các gain thành phần trước khi sửa ducking.

## 12. Bài thực hành

Mỗi bài dưới đây là một ca độc lập. Đừng mang trạng thái pool, envelope hoặc settings của bài trước sang bài sau trừ khi đề yêu cầu rõ.

### Bài 1 — Theo một tuyến gain

Một voice SFX có gain nguồn -4 dB, gain nhóm -9 dB và Master -6 dB. Preference người chơi là hệ số tuyến tính 0.5. Có một lớp duck -3 dB; không có effect hay send.

Yêu cầu:

1. Tính tổng gain dB của ba tầng thiết kế trước preference và duck.
2. Tính gain tuyến tính hiệu lực cuối cùng.
3. Nếu người chơi mute SFX trong lúc duck release, giá trị hiệu lực phải bằng bao nhiêu?
4. Viết ít nhất ba assertion cho phép tính, không đồng nhất 0 dB với mute.

Đầu ra mong muốn là công thức, một số xấp xỉ sáu chữ số thập phân và các trường hợp kiểm thử.

### Bài 2 — Chặn trên không phải peak đo được

Có bốn voice mono. Mỗi voice có biên độ tuyệt đối không quá 0.75 và gain hiệu lực 0.4. Chưa có effect hay tín hiệu khác.

Yêu cầu:

1. Tính chặn trên bảo thủ của tổng.
2. Nếu thêm một gain chung 0.5 ở sau tổng, chặn trên còn bao nhiêu?
3. Muốn chặn trên không vượt 0.9 bằng đúng một gain chung, hệ số lớn nhất là gì và tương ứng bao nhiêu dB?
4. Nếu sau gain chung có reverb chưa biết gain đỉnh, kết quả có chứng minh đầu ra không vượt 0.9 không? Giải thích.

Không giả sử các đỉnh nguồn triệt pha; không dùng chữ “đo được” cho kết quả tính.

### Bài 3 — Hai đoạn envelope

Envelope bắt đầu ở 1; đích khi có lời là -12 dB. Attack τ = 0.03 s, release τ = 0.25 s.

- Có lời liên tục 0.06 s.
- Lời kết thúc đúng ở mốc đó.
- Tiếp tục release trong 0.25 s.

Yêu cầu:

1. Tính gain sau đoạn attack.
2. Dùng chính kết quả ấy làm giá trị đầu cho release và tính gain cuối.
3. So sánh với cập nhật attack bằng sáu bước 0.01 s và release bằng 25 bước 0.01 s.
4. Nêu vì sao một bước 0.31 s với đích “có lời” từ đầu tới cuối là sai với ca này.

Sai số so sánh số thực cho phép 1e-9 khi dùng cùng công thức double.

### Bài 4 — Quota và bảo vệ

Khởi tạo pool mới capacity 3, mọi bus có cap 1, margin audibility 0.1. Mọi voice có duration 10 s.

Ban đầu ở t = 0:

- `music`: Music, priority 5, audibility 1, protected.
- `birds`: Ambience, priority 30, audibility 0.4, không protected.
- `ui-old`: UI, priority 60, audibility 0.7, không protected.

Lần lượt ở t = 0.1:

1. `ui-new`: UI, priority 80, audibility 1, không protected.
2. `guide`: Dialogue, priority 100, audibility 1, protected.
3. `water`: SFX, priority 90, audibility 1, không protected.
4. `guide-2`: Dialogue, priority 100, audibility 1, protected.

Hãy ghi action, victim hoặc lý do reject của từng yêu cầu; cuối cùng liệt kê các ID sống. Tất cả priority trong bài này dùng chiều **số lớn quan trọng hơn** của ví dụ.

### Bài 5 — Giữ trần khi thay voice có fade

Backend có bốn slot phát thực và không có ngân sách tail bổ sung. Slot 1 đang phát voice A. Chính sách đã chọn là fade-before-start, một pending descriptor tối đa cho mỗi slot.

- t = 0.000: B có mức ưu tiên hợp lệ để thay A, bắt đầu fade A trong 0.020 s.
- t = 0.005: C tốt hơn B và còn hợp lệ.
- t = 0.010: D tốt hơn C và còn hợp lệ.
- t = 0.020: fade A kết thúc.

Yêu cầu thiết kế:

1. Ghi voice thật đang phát và pending descriptor ở cả bốn mốc.
2. Không khởi động lại fade A khi C hoặc D đến.
3. Chọn chính sách pending tốt hơn thắng và chỉ bắt đầu voice sau khi A đã nhường slot.
4. Nêu giới hạn số voice thật và số pending tại slot 1.
5. Giải thích lỗi của cách mỗi yêu cầu bắt đầu ngay trong khi A/C/B còn fade.

Không cần tạo audio; có thể viết một máy trạng thái nhỏ hoặc bảng trace với assertion về trần và thứ tự.

### Bài 6 — Settings, callback muộn và scene

Scene 1 dùng slot 2 generation 11 cho một lời hướng dẫn. Sau đổi scene, mọi voice cũ được yêu cầu giải phóng. Scene 2 dùng lại slot 2 generation 12 cho một lời mới. Người chơi đặt userMusic = 0.3 trong lúc duck đang ở 0.4.

Sau đó callback kết thúc generation 11 tới, rồi lời mới generation 12 kết thúc. Có thể còn một lời Dialogue khác ở một slot khác tùy nhánh kiểm thử.

Yêu cầu:

1. Mô tả điều kiện callback generation 11 được phép sửa trạng thái.
2. Nêu gain thành phần nào không được “khôi phục về 1” khi hết duck.
3. Viết ít nhất bốn tình huống kiểm thử: callback cũ; ended mới khi không còn lời; ended mới khi còn lời khác; mute Music trước khi release.
4. Chỉ ra dữ liệu phải dọn khi scene kết thúc và dữ liệu preference phải giữ lại.

<details>
<summary>Đáp án và cách tự đối chiếu sáu bài</summary>

**Bài 1**

Ba tầng thiết kế cho `-4 - 9 - 6 = -19 dB`. Duck thêm -3 dB là hệ số `10^(-3/20)`. Gain cuối:

`10^(-19/20) × 0.5 × 10^(-3/20) ≈ 0.03971641173621408`.

Có thể kiểm tra gain xấp xỉ 0.039716, `dbToGain(0) = 1` và kết quả khi mute bằng đúng 0. Release duck không được xóa mute hoặc đổi preference 0.5 về 1. Hàm gain không cần biết người nghe cảm thấy mức ấy “to bằng bao nhiêu”.

**Bài 2**

Chặn trên là `4 × 0.75 × 0.4 = 1.2`. Thêm hệ số 0.5 còn 0.6. Muốn chặn trên không quá 0.9, gain chung tối đa `0.9 / 1.2 = 0.75`, tương đương khoảng `-2.498774732166 dB`.

Đó chỉ là chặn trên cho chuỗi đã định nghĩa. Nếu phía sau có reverb chưa biết ảnh hưởng đỉnh hoặc tuyến tín hiệu khác, chưa thể chứng minh đầu ra dưới 0.9. Cần thêm hợp đồng effect hoặc phép đo đầu ra. Không gọi 1.2 là peak thực của bốn tài nguyên.

**Bài 3**

Đích thấp là `a = 10^(-12/20) ≈ 0.251188643151`.

- Sau attack: `a + (1 - a) × exp(-2) ≈ 0.352529240221`.
- Sau release: `1 + (0.352529240221 - 1) × exp(-1) ≈ 0.761808818718`.

Chia bước tại cùng các mốc đổi đích cho kết quả tương đương trong sai số số thực. Một bước dài giữ đích thấp suốt 0.31 s đã bỏ qua sự kiện lời kết thúc ở 0.06 s, nên mô tả sai đầu vào. Tính nhất quán theo dt không có nghĩa được bỏ qua mốc đổi trạng thái.

**Bài 4**

| Yêu cầu | Action | Giải thích |
|---|---|---|
| ui-new | replace ui-old | UI đầy cap 1 nên chỉ xét UI, dù birds ít ưu tiên hơn |
| guide | replace birds | Dialogue còn quota; pool tổng đầy; music được bảo vệ |
| water | replace ui-new | SFX chưa có voice; music và guide được bảo vệ; UI 80 thấp hơn SFX mới 90 |
| guide-2 | reject | Dialogue đầy và voice Dialogue hiện tại được bảo vệ |

Cuối cùng còn music, water và guide. Nếu kết quả đầu đuổi birds thay vì ui-old thì đã vi phạm quota UI. Nếu water bị từ chối chỉ vì là SFX thì đã tự thêm một luật không có trong đề; trong chính sách này priority 90 có thể thay UI 80.

**Bài 5**

| Mốc | Voice thật tại slot 1 | Pending | Hành động |
|---|---|---|---|
| 0.000 | A đang fade | B | Giữ hạn kết thúc fade 0.020 |
| 0.005 | A đang fade | C | Thay pending B; không phát B/C |
| 0.010 | A đang fade | D | Thay pending C; không reset fade |
| 0.020 | D bắt đầu sau khi A dừng | Không | Kiểm lại D còn hợp lệ trước phát |

Slot 1 có tối đa một voice thật và một pending descriptor. Nếu D hết ngữ cảnh ở 0.020, bỏ pending và để slot rỗng thay vì phát phản hồi muộn. Toàn bộ backend vẫn tối đa bốn voice thực. Descriptor chờ không phải voice phát.

Cách bắt đầu B/C/D ngay khi A chưa kết thúc có thể tạo overlap nhiều voice và vượt trần. Nếu backend muốn overlap, cần một tail budget độc lập có giới hạn và chính sách khi budget đầy, không thể gọi nó là cùng trần bốn.

**Bài 6**

Callback chỉ được sửa slot nếu scene/lifecycle và generation còn khớp voice hiện tại. Generation 11 không khớp 12 nên không xóa lời mới, không giải phóng slot của lời mới và không giảm bộ đếm đang sống một cách mù quáng.

Preference userMusic vẫn 0.3; duck là hệ số khác. Khi không còn Dialogue, duck hồi về 1 theo envelope, không “khôi phục userMusic” từ bản sao cũ. Khi còn lời khác, giữ yêu cầu duck phù hợp. Nếu Music đã mute, kết quả hiệu lực vẫn bằng 0 dù envelope hồi.

Các kiểm thử tối thiểu:

- Callback gen 11 không đổi voice gen 12 và không đổi userMusic.
- Callback gen 12 khi không còn lời làm đích duck chuyển về 1, không nhất thiết gain lập tức bằng 1.
- Callback gen 12 khi còn lời khác không trả nhạc lên.
- Mute Music vẫn giữ đầu ra nhóm bằng 0 trong và sau release.
- Đổi scene dọn voice/pending/callback liên quan, nhưng giữ preference đã được lưu và cấu hình trợ năng thuộc người chơi.

</details>

## 13. Câu hỏi tự kiểm tra

1. Vì sao một tài nguyên âm thanh có thể tương ứng nhiều voice nhưng chỉ đi qua một bus?
2. Gain nguồn 0 dB có nghĩa là tín hiệu đang chạm 0 dBFS không?
3. Vì sao priority không nên được tính chỉ bằng volume sau ducking?
4. Vì sao một Dialogue request bị từ chối không nên tự làm nhạc hạ?
5. Cap Dialogue bằng 1 có bảo đảm luôn có slot rảnh cho Dialogue không?
6. Tại sao giữ tie có thể hữu ích hơn thay voice cũ bằng mọi voice mới cùng điểm?
7. Map có bốn phần tử đã đủ chứng minh backend không phát quá bốn voice chưa?
8. Kết quả stress xác định và peakBound 0.711130 còn thiếu gì trước khi kết luận chất lượng âm thanh?

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Tài nguyên là dữ liệu dùng chung; mỗi lần phát là một trạng thái thời gian riêng. Bus là tuyến tổng hợp/điều khiển chung, không phải bản sao tài nguyên.
2. Không. 0 dB gain là nhân 1. Tín hiệu đầu vào có thể nhỏ, im hoặc đã vượt ngưỡng ở một tầng khác; dBFS mô tả mức tín hiệu so với full scale.
3. Duck làm thay đổi mức vì ngữ cảnh, không nhất thiết làm giảm giá trị ngữ nghĩa. Dùng kết quả duck để xếp hạng có thể tạo vòng phản hồi loại voice rồi không tự khôi phục.
4. Không có lời được phát nên việc hạ nhạc có thể gây khoảng trống vô cớ. Nên kích theo trạng thái được xác nhận của hệ thống phát, với hợp đồng rõ cho thời gian chờ và lỗi tải.
5. Không. Nó chỉ là trần trên của nhóm. Reservation, protected budget hoặc chính sách thay thế là quyết định khác.
6. Giữ tie giảm churn, click và reset tiến độ. Nếu muốn latest-wins, hãy áp dụng như một chính sách riêng có lý do chứ không vô tình dùng tuổi như vé thay thế.
7. Chưa. Voice cũ đang fade, các tail, nguồn ngoài pool hoặc callback trễ có thể vẫn tồn tại. Cần đếm và ràng buộc voice thật ở adapter.
8. Cần tích hợp graph, tài nguyên thật, DSP/backend đúng nền tảng, phép đo đầu ra và nghe kiểm soát. Stress chỉ chứng minh những bất biến được lập trình kiểm tra; chặn trên chỉ đúng dưới các giả định được nêu.

</details>

## 14. Checklist nghiệm thu

- [ ] Mỗi nguồn có một tuyến khô chính và mute/solo cho kết quả đúng dự kiến.
- [ ] Các trường dB, gain tuyến tính, thời gian và điểm audibility được phân biệt.
- [ ] User settings không bị snapshot hoặc duck kết thúc ghi đè.
- [ ] Quota nhóm và trần tổng được kiểm thử độc lập.
- [ ] Chiều priority được chuyển đúng khi đi vào engine.
- [ ] Voice được bảo vệ có lý do, số lượng có giới hạn và không làm mọi yêu cầu mới đói slot.
- [ ] Tie, hysteresis, duplicate-active và ID tái sử dụng có hành vi được nêu rõ.
- [ ] Replace có chính sách stop/fade/tail thực, không chỉ xóa một phần tử map.
- [ ] Callback có token thế hệ; scene cleanup dọn cả pending và voice.
- [ ] Duck có mốc bắt đầu/kết thúc đúng, thử nhiều lời và pause/resume.
- [ ] Phân biệt chặn trên tính toán với meter/peak/loudness thật.
- [ ] Báo cáo ghi rõ phần đã chạy số học và phần chưa nghe/chưa chạy engine.

## 15. Tài liệu tham khảo

Các nguồn được đối chiếu khi soạn bài. Khóa phiên bản engine/API theo dự án; đường `stable` và tài liệu trực tuyến có thể đổi theo thời gian. Pool, cấu hình khu vườn, số liệu, bài tập và kiểm thử trong bài là mô hình giảng dạy tự xây dựng, không phải một pipeline hay benchmark lấy từ các nguồn này.

1. [W3C — Web Audio API, Recommendation 2021](https://www.w3.org/TR/webaudio-1.0/): nền tảng graph, tín hiệu và các node xử lý; dùng bản 1.0 để phân biệt với tài liệu nhánh mới hơn.
2. [MDN — GainNode](https://developer.mozilla.org/en-US/docs/Web/API/GainNode): gain tuyến tính áp lên tín hiệu và lưu ý khi đổi giá trị đột ngột.
3. [MDN — AudioParam.setTargetAtTime](https://developer.mozilla.org/en-US/docs/Web/API/AudioParam/setTargetAtTime): đích, clock và hằng số thời gian của chuyển tiếp.
4. [Godot — Audio buses](https://docs.godotengine.org/en/stable/tutorials/audio/audio_buses.html): bus, meter, đường định tuyến và effect; đọc đúng phiên bản/nền tảng.
5. [Unity 6.0 — Audio Mixer window](https://docs.unity.com/en-us/engine/6000.0/manual/audio/mixer/mixer): cây nhóm mixer và chuỗi xử lý tín hiệu.
6. [Unity 6.0 — AudioSource.priority](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/audiosource/priority): quy ước ưu tiên và liên hệ với real/virtual voice; không đồng nhất với pool tự viết của bài.
