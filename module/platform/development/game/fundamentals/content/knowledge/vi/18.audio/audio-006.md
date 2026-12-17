# Đồng bộ âm thanh với hoạt ảnh, va chạm và trạng thái chơi

> **Trọng tâm bài học:** Đồng bộ phản hồi từ marker hoạt ảnh, đợt tiếp xúc và trạng thái chơi bằng danh tính sự kiện, quyền sở hữu và ánh xạ đồng hồ rõ ràng, thay vì gọi phát trong mọi callback. **Nguyên tắc cốt lõi:** Sự kiện gameplay đã xác nhận quyết định điều gì cần trình bày; một kế hoạch được backend tiếp nhận vẫn chưa chứng minh âm thanh thực sự được nghe đúng lúc, nên phải tách kiểm thử điều khiển khỏi đo hình–tiếng đầu cuối.

## Mục tiêu học tập

- Phân biệt thời điểm mô phỏng, vị trí trên clip và thời gian của hệ thống âm thanh; không cộng trừ các đồng hồ khác gốc hoặc khác đơn vị.
- Chọn đúng nguồn cho tiếng bước chân, âm tiếp xúc của một đồ vật và âm xác nhận hoàn thành công việc.
- Phát hiện marker bằng đoạn thời gian đã đi qua thay vì chờ giá trị thời gian bằng đúng một con số.
- Gộp nhiều callback của cùng một tiếp xúc thành một lần phản hồi có danh tính; không biến cooldown thành định nghĩa của va chạm.
- Lập kế hoạch phát có xử lý sự kiện trễ, sự kiện quá xa, trùng lặp, hết ngân sách và đổi cảnh.
- Giữ vòng âm thanh liên tục theo trạng thái hiện tại, đồng thời giữ thông tin quan trọng khi người chơi tắt âm thanh.

## 1. Bối cảnh và kiến thức đầu vào

Một tiếng bước chân xuất hiện khi bàn chân còn ở trên không có thể làm chuyển động trông như bị trượt. Một tiếng chậu chạm bàn được phát liên tục mỗi bước vật lý làm người chơi tưởng rằng chậu vẫn đang nảy. Một vòng âm thanh tưới nước còn chạy sau khi đã mở menu làm trạng thái của trò chơi trở nên khó hiểu. Cả ba vấn đề đều có thể xảy ra dù tệp âm thanh hoàn toàn tốt.

Bài học này xây dựng một cầu nối giữa **sự kiện có nghĩa trong trò chơi** và **kế hoạch trình bày bằng âm thanh**. Cầu nối cần biết điều gì đã xảy ra, ai sở hữu nó, thời điểm thuộc đồng hồ nào, sự kiện còn hữu ích không và liệu chính sự kiện đó đã được tiếp nhận trước đây hay chưa. Việc chọn sample đẹp, phối trộn chi tiết hay dựng âm thanh không gian là các công việc liên quan nhưng không thay thế những hợp đồng này.

Cần nắm vòng lặp cập nhật, bước mô phỏng cố định, hoạt ảnh có clip và khái niệm sự kiện. Ví dụ chạy bằng JavaScript trên Node.js, chỉ dùng thư viện chuẩn để kiểm thử. Không cần tệp âm thanh hay engine để chạy phần mô hình. Kết quả mô hình **không** chứng minh độ trễ của loa, sự khớp hình–tiếng khi nhìn/nghe hay chất lượng cảm nhận.

Trong toàn bài, trò chơi mẫu là một khu vườn: người chăm cây đi bộ, đặt chậu lên bàn và tưới cây. Các ngưỡng thời gian, tốc độ và bộ nhớ là lựa chọn minh họa do bài đặt ra, không phải tiêu chuẩn chung cho mọi thiết bị hay mọi người chơi.

## 2. Xác định sự thật trước khi chọn chỗ gọi hàm phát

### 2.1. Sự kiện, cue, voice và âm nghe được là bốn thứ khác nhau

**Sự kiện** là thông tin có nghĩa: chân trái chạm đất trong bước đi số 7, chậu bắt đầu một đợt tiếp xúc với mặt bàn, hoặc nhiệm vụ chăm cây đã được hệ thống luật chơi xác nhận.

**Cue** là quy tắc trình bày sự kiện đó: loại tiếng nào, nhóm âm lượng nào, có biến thể nào, có chú thích hình ảnh tương ứng hay không. Một cue có thể chọn trong nhiều sample mà vẫn đại diện cho cùng một sự kiện.

**Voice** là một lần phát cụ thể của backend. Hai voice có thể dùng chung tài nguyên sample. Một tài nguyên có thể tồn tại mà không có voice nào đang phát.

**Âm nghe được** còn phụ thuộc vào việc nguồn có được lập lịch, bus có bị tắt, thiết bị có hoạt động, có xảy ra tranh chấp kênh và nội dung sample có khoảng lặng đầu hay không. Do đó “đã gọi hàm”, “backend đã nhận kế hoạch” và “người chơi nghe thấy đúng thời điểm” không được dùng thay thế cho nhau.

Trong mã của bài, trạng thái PLANNED chỉ có nghĩa **một kế hoạch điều khiển đã được tiếp nhận vào mô hình**. Không có tín hiệu âm thanh nào được tạo ra.

### 2.2. Nguồn nào được quyền tuyên bố điều gì?

| Phản hồi mong muốn | Nguồn thích hợp | Điều kiện phải bổ sung |
|---|---|---|
| Tiếng chân trái đặt xuống | Marker của một track hoạt ảnh được chọn làm chủ âm bước chân, hoặc bộ điều khiển bước đi | Nhân vật thật sự di chuyển, đang tiếp đất và không phải thao tác seek |
| Tiếng chậu chạm bàn | Sự kiện vật lý đã được giải quyết/được chấp nhận theo hợp đồng engine | Một đợt tiếp xúc mới, cường độ đủ lớn, danh tính cặp vật thể còn hợp lệ |
| Tiếng “đã chăm cây” | Sự kiện commit từ hệ thống nhiệm vụ | Công việc thật sự thành công, không chỉ chạy hết clip |
| Tiếng nước chảy liên tục | Trạng thái tưới đã xác nhận và còn sở hữu bởi nhân vật hiện tại | Bắt đầu một lần, dừng khi hết điều kiện, khi pause hoặc khi chủ sở hữu bị hủy |
| Nhạc nền đổi đoạn theo nhịp | Timeline âm thanh/nhạc được chỉ định làm nguồn nhịp | Có lịch phía trước đủ chuẩn bị, hợp đồng pause và chuyển đoạn rõ ràng |

Đừng đặt “hoàn thành nhiệm vụ” vào callback của animation chỉ vì callback ấy xảy ra gần thời điểm đẹp. Clip có thể bị cắt, tăng tốc, thay bằng bản hỗ trợ khả năng tiếp cận hoặc bị bỏ qua khi nhân vật ở xa. Ngược lại, không nên lấy callback vật lý của mọi bộ phận bàn chân làm nguồn duy nhất cho tiếng bước đi nếu animation và controller có nhịp riêng. Cần quyết định một nguồn cho mỗi loại phản hồi, không cố nghe mọi nguồn rồi hy vọng cooldown che được trùng lặp.

### 2.3. Phản hồi không được trở thành luật chơi

Hệ thống âm thanh có thể từ chối một cue vì ngân sách voice đầy. Điều đó không được làm mất kết quả tưới cây hay thay đổi vị trí chậu. Trong mẫu kiến trúc này:

1. Mô phỏng cập nhật và commit trạng thái.
2. Sự kiện được chụp với danh tính, thời gian và dữ kiện cần trình bày.
3. Lớp trình bày nhận bản chụp đó.
4. Âm thanh, chú thích, hiệu ứng hình ảnh có thể áp dụng giới hạn riêng.
5. Luật chơi không chờ callback kết thúc âm thanh để biết công việc có thành công không.

Nếu một thiết kế trò chơi thực sự lấy âm nhạc làm nguồn nhịp của luật chơi, hãy tuyên bố điều đó thành hợp đồng khác. Không suy ra rằng mọi trò chơi nên dùng đồng hồ frame để điều khiển bản nhạc, hoặc rằng mọi hành động đều phải chờ một sample phát xong.

## 3. Ba đồng hồ và một bản đồ thời gian

### 3.1. Đơn vị giống nhau chưa đủ

Xét ba đại lượng:

- **simMs**: thời gian mô phỏng theo mili giây nguyên, tăng từ đầu phiên mô phỏng.
- **phase**: số chu kỳ hoạt ảnh chưa cuộn lại. Giá trị 2,25 nghĩa là đi qua hai chu kỳ và tới 25% chu kỳ tiếp theo.
- **audioSec**: số giây trên đồng hồ của context hoặc hệ thống âm thanh.

Cả simMs/1000 và audioSec đều tính bằng giây nhưng không nhất thiết có cùng gốc. Sau khi tải cảnh, simMs có thể bằng 1.000 trong khi audioSec bằng 10. Gửi thẳng 1,0 cho API đang chờ thời gian tuyệt đối trên đồng hồ 10 giây có thể biến một lịch tương lai thành một yêu cầu đã ở quá khứ.

Phase không phải giây. Clip dài 0,8 giây chạy với hệ số tốc độ 1,25 có thể đi qua một chu kỳ trong 0,64 giây thời gian tiến trình phát, nếu không có thay đổi tốc độ giữa chừng. Muốn biết lúc marker được vượt qua, phải có liên hệ giữa tiến trình clip và thời gian đã dùng để cập nhật clip.

### 3.2. Ánh xạ cục bộ với tốc độ mô phỏng không đổi

Bài dùng một mốc đồng bộ:

- S₀: thời gian mô phỏng, đơn vị ms.
- A₀: thời gian audio, đơn vị giây.
- r: số giây mô phỏng tiến lên trong một giây audio, r > 0.

Khi r giữ nguyên trong khoảng đang xét:

**A(S) = A₀ + (S − S₀) / (1000 × r)**.

Ví dụ S₀ = 1.000 ms và A₀ = 10 s:

- Ở r = 1, sự kiện tại 1.250 ms ánh xạ tới 10,25 s.
- Ở r = 0,5, cùng chênh lệch 250 ms mô phỏng cần 500 ms audio, nên tới 10,5 s.
- Ở r = 2, chỉ cần 125 ms audio, nên tới 10,125 s.

Đây là **ánh xạ thời gian**, không tự đổi cao độ hay tốc độ playback của sample. Nếu slow motion cần kéo dài tiếng nước hoặc giữ nguyên cao độ, đó là quyết định trình bày và khả năng của backend, không tự được giải quyết bởi phép chia cho r.

Mô hình không nhận r = 0. Pause là một ranh giới chính sách: ngừng tạo cue mới theo mô phỏng, hủy hoặc giữ các lịch đã gửi theo loại nội dung và thiết lập lại mốc khi tiếp tục. Không lấy một công thức có chia cho tốc độ để xử lý pause bằng cách đưa vào số 0.

### 3.3. Kiểm tra mốc hiện tại trước khi dùng nó

Một mốc cũ có thể sai sau đổi tốc độ, context bị suspend, đổi thiết bị, tải cảnh hoặc điều chỉnh timeline. Trước khi xử lý sự kiện, mô hình so sánh:

**residual = A(now.simMs) − now.audioSec**.

Nếu trị tuyệt đối vượt 30 ms, cầu nối trả REBASE_REQUIRED thay vì tiếp tục phát các lịch có vẻ hợp lệ nhưng dùng sai mốc. Con số 30 ms là hàng rào chẩn đoán của ví dụ, không phải độ lệch mà mọi người đều chấp nhận hay một phép đo đồng bộ cảm nhận.

Ở tích hợp thật, lấy cặp mốc càng gần cùng thời điểm quan sát càng tốt. Nếu đọc hai đồng hồ qua các bước công việc dài, chính phép lấy mẫu mốc đã có sai số. Có thể đo khoảng trước/sau và ghi nhận bất định. Không “sửa drift” bằng cách lặng lẽ cộng một hằng số tùy ý cho mọi cue.

### 3.4. Thời gian xử lý không phải thời gian sự kiện

Một tiếp xúc xảy ra ở simMs = 980 nhưng được lớp trình bày đọc ở simMs = 1.000. Giữ cả hai thông tin. Nếu ghi đè timestamp sự kiện bằng 1.000, log luôn cho thấy “không trễ” và không thể phân biệt nguồn sinh chậm với backend khởi phát chậm.

Với mốc trên, timestamp gốc 980 ánh xạ tới 9,98 s. Khi audio đang ở 10 s, sự kiện trễ 20 ms theo mô hình. Cầu nối có thể cho phát ở 10,01 s với lead 10 ms. Kết quả này không quay ngược thời gian; nó thể hiện một chính sách phục hồi muộn có ghi nhận độ trễ.

## 4. Chính sách lập lịch: sớm, đúng, trễ và không còn ý nghĩa

### 4.1. Không đoán trước sự kiện bất định

Một marker hoạt ảnh đang chạy liên tục có thể cho phép dự đoán ngắn hạn nếu action chưa thể bị hủy trong cửa sổ đó, hoặc backend có khả năng hủy lịch tương ứng. Một chậu chưa biết có thực sự chạm bàn không thì không nên được phát tiếng chạm chỉ vì quỹ đạo dự đoán nói rằng có thể chạm.

**Lookahead là một ngân sách điều khiển, không phải giấy phép đổi dự đoán thành sự thật.** Khi phải lựa chọn, một tiếng phản hồi tương tác hơi muộn sau sự kiện đã xác nhận thường tốt hơn tiếng xác nhận một việc không xảy ra. Với phân cảnh được biên soạn sẵn và âm nhạc, có thể chọn nguồn timeline khác và lập lịch xa hơn, nhưng phải ghi rõ khả năng hủy/cắt cảnh.

### 4.2. Cửa sổ trễ theo ý nghĩa cue

Bảng sau là hợp đồng minh họa:

| Cue | Trễ tối đa được tiếp nhận | Hành vi khi quá hạn |
|---|---:|---|
| footstep | 120 ms | Bỏ tiếng bước cũ, không phát một tràng bước đã qua |
| pot_contact | 180 ms | Bỏ âm chạm cũ, log nguyên nhân nếu đang điều tra |
| task_done | 300 ms | Bỏ one-shot cũ; giao diện trạng thái hiện tại vẫn cho biết nhiệm vụ đã xong |

Không dùng âm task_done như nơi duy nhất lưu thông tin hoàn thành. Nếu người chơi chuyển tab, trở lại sau hai giây rồi nghe một tràng tiếng xác nhận cũ, họ có thể hiểu sai rằng công việc vừa hoàn tất lúc đó. Trạng thái nhiệm vụ nên được dựng lại từ dữ liệu hiện tại; cue tức thời đã quá hạn có thể không còn cần thiết.

Cầu nối cho tối đa 200 ms tương lai và tối thiểu 10 ms lead trước khi gửi lịch tới sink mô phỏng. Nó không cam kết rằng 10 ms đủ cho giải mã, streaming hay mọi backend. Trong sản phẩm, preload, độ dài lookahead, khả năng hủy và yêu cầu tương tác phải được thử trên cấu hình thực.

### 4.3. Tách các kết quả để log có thể giải thích

| Kết quả | Ý nghĩa trong bài | Có nên tự thử lại? |
|---|---|---|
| INVALID | Thiếu hoặc sai dữ kiện | Không; sửa producer |
| OLD_SCENE | Sự kiện thuộc phiên cảnh không còn sống | Không |
| REBASE_REQUIRED | Mốc đồng hồ không còn đáng tin trong hợp đồng hiện tại | Dừng đường lập lịch, đồng bộ lại rồi xét trạng thái hiện tại |
| DUPLICATE | Danh tính sự kiện đã được tiếp nhận trong cửa sổ lưu nhớ | Không phát lại |
| TOO_FAR | Sự kiện nằm xa hơn cửa sổ dự đoán | Có thể giữ phía producer nếu thật sự dự đoán được và còn có chủ sở hữu |
| STALE | Sự kiện đã quá tuổi có ích của cue | Không phát bù vô điều kiện |
| SEEN_FULL | Bộ nhớ chống trùng đã hết chỗ cho cửa sổ hiện tại | Bỏ/coalesce hoặc giảm tải theo ưu tiên, không xóa tùy tiện danh tính chưa hết hạn |
| BACKEND_REJECTED | Sink chưa nhận được kế hoạch | Chỉ thử lại nếu còn đúng hạn và lỗi cho phép phục hồi |
| PLANNED | Kế hoạch điều khiển đã được nhận | Chưa đồng nghĩa với âm nghe được |

Mã không triển khai một hàng đợi retry ẩn. Như vậy một lỗi backend không âm thầm kéo dài tuổi sự kiện. Nếu thêm retry, phải đặt hạn chót, giới hạn số lần và tái kiểm tra scene/owner khi thực hiện.

## 5. Hoạt ảnh: vượt qua marker thay vì so bằng timestamp

### 5.1. Đoạn nửa mở tránh vừa mất vừa lặp

Giả sử chân trái có marker ở phase 0,25 và chân phải ở 0,75. Trong một frame, phase đi từ 0,20 tới 0,29. Kiểm tra “phase bằng 0,25” thường không bao giờ đúng. Kiểm tra “phase lớn hơn 0,25” trong mọi frame lại phát lặp.

Quy tắc dùng ở đây là **from < markerOccurrence ≤ to**. Đầu cũ mở, đầu mới đóng:

- Từ 0,20 tới 0,25: phát marker trái.
- Từ 0,25 tới 0,30: không phát lại marker trái.
- Từ 0,70 tới 1,30: phát marker phải ở 0,75 và marker trái ở 1,25.
- Từ 0 tới 2,10: có bốn lần bước tại 0,25; 0,75; 1,25; 1,75.

Giữ phase chưa cuộn lại giúp phân biệt lần thứ nhất và lần thứ hai của cùng một marker. Danh tính có thể ghép **sceneEpoch + entityGeneration + animationRun + cycleIndex + markerId**. Không chỉ dùng tên “left_foot” cho mọi bước của nhân vật.

Marker phase 0 cần một quy ước riêng khi vào action. Với đoạn (0, to], occurrence ở 0 không phát; occurrence ở 1 có thể phát khi tới chu kỳ kế. Nếu muốn âm ngay khi vào trạng thái, phát từ một sự kiện enter có danh tính riêng, thay vì vừa enter vừa giả một marker đã vượt qua.

### 5.2. Khi nào không được quét đoạn?

Seek từ phase 0,2 tới 10,2 để khôi phục tư thế không có nghĩa nhân vật vừa thực hiện mười chu kỳ bước chân. Reverse playback, đổi clip, teleport hoặc resume sau khoảng dừng dài cũng cần chính sách khác.

Ví dụ đặt giới hạn tối đa bốn chu kỳ tiến liên tục mỗi lần gọi. Vượt giới hạn hoặc quay lùi sẽ ném lỗi yêu cầu resync, không tạo một mảng hàng triệu cue. Bên tích hợp bắt điều kiện này, cập nhật vị trí con trỏ hiện tại mà không phát bù bước quá khứ. Các marker ảnh hưởng luật chơi không được tùy tiện bỏ cùng cue trang trí; luật chơi phải có nguồn sự kiện riêng.

### 5.3. Crossfade không tạo hai đôi chân

Khi clip walk và run đều có marker, crossfade có thể cho hai callback gần nhau. Các cách hợp lệ gồm:

1. Chọn một track làm chủ tiếng bước trong mỗi thời điểm, với chính sách chuyển chủ rõ ràng.
2. Cho controller nhịp bước độc lập sinh cue từ quãng đường thực tế, còn animation chỉ lấy mẫu pha tương ứng.
3. Ánh xạ callback của nhiều clip về một sự kiện chân chạm đã có danh tính chung, nếu hệ thống có đủ thông tin làm việc đó.

Cooldown toàn cục không thay thế được quyền sở hữu. Nó có thể vô tình nuốt bước của nhân vật khác hoặc giữ lại marker sai nhưng bỏ marker đúng. Với nhân vật đứng yên mà hoạt ảnh chân vẫn chuyển động nhẹ, điều kiện grounded/moving cần được xét tại producer; cầu nối âm thanh không nên tự suy vận tốc từ tên cue.

## 6. Va chạm: một đợt tiếp xúc không phải một callback

### 6.1. Begin, stay và end khác nhau

Chậu được đặt lên bàn có thể tạo một contact manifold gồm nhiều điểm, nhiều callback và nhiều bước mô phỏng liên tục. Mục tiêu không phải “phát mỗi lần callback chạy”, mà là nhận diện **đợt tiếp xúc bắt đầu** có đủ ý nghĩa.

Mô hình ContactEpisodes lưu trạng thái cho cặp vật thể:

- Trước đó không chạm, hiện chạm: begin.
- Trước đó chạm, hiện vẫn chạm: stay.
- Hiện không chạm: separate, cho phép một begin sau này.

Đổi thứ tự tham số chậu–bàn thành bàn–chậu không tạo một cặp mới. Danh tính vật thể phải kèm generation khi dùng pooling, vì “pot-7” được tái sử dụng không nên thừa kế callback của đối tượng cũ.

### 6.2. Dùng đại lượng cường độ có đơn vị và hướng rõ ràng

Trong bài, host cung cấp **closingNormalSpeed**, tốc độ tương đối tiến lại theo pháp tuyến tại tiếp xúc, đơn vị world-unit/s. Host phải chốt world-unit ứng với mét hay đơn vị thiết kế nào và quy ước dấu của engine. Tham số của mô hình luôn là số không âm đã được quy về “tốc độ đóng”.

Không lấy nguyên độ lớn vận tốc tương đối rồi gọi đó là cường độ va đập theo pháp tuyến. Hai vật trượt nhanh dọc bề mặt có thể có tốc độ tương đối lớn nhưng không tạo cú chạm mạnh theo hướng pháp tuyến. Cũng không gọi phép ánh xạ tốc độ bên dưới là mô hình năng lượng vật lý: nó không dùng khối lượng, độ đàn hồi, diện tích hay đáp ứng vật liệu.

Mẫu chỉ phát begin khi tốc độ lớn hơn 0,4. Gain điều khiển là:

**g = clamp((closingNormalSpeed − 0,4) / 1,6; 0; 1)**.

Vậy 1,2 unit/s cho g = 0,5 và 4 unit/s bị chặn ở g = 1. Đây là đường cong do người thiết kế chọn cho bài học, không phải âm lượng âm học ở tai người chơi.

### 6.3. Cooldown là hàng rào phụ

Cặp vừa phát tiếng được đặt cooldown 100 ms để giảm tiếng rào rào khi tiếp xúc chập chờn. Nếu begin mới xảy ra trong cooldown, nó bị bỏ. Dù thời gian trôi qua đủ 100 ms khi cặp vẫn touching, mô hình cũng không tự phát lại. Muốn có một tiếng chạm khác phải xuất hiện một lần separate rồi một begin khác hợp lệ.

Một begin quá nhẹ cũng đánh dấu rằng cặp đã ở trạng thái touching. Nếu sau đó chậu tì mạnh hơn nhưng chưa tách ra, mô hình không coi stay đó là cú chạm mới. Với âm cọ, lăn hoặc kéo dài, xây một bộ điều khiển loop theo trạng thái/cường độ riêng; không ép one-shot begin làm mọi việc.

Bộ nhớ có giới hạn số cặp. Chỉ record đã tách và quá thời gian giữ mới được dọn. Record đang touching không tự biến mất chỉ vì đã im lặng lâu, vì quên nó có thể biến stay thành begin giả. Khi không còn callback end vì đối tượng bị hủy, host phải chủ động giải phóng record của generation tương ứng hoặc tạo bộ quản lý mới khi đổi cảnh.

## 7. Vòng âm thanh và vòng đời cảnh

### 7.1. Reconcile trạng thái thay vì gọi play mỗi frame

Với tiếng tưới nước, ta muốn “có đúng một loop khi đang watering”. Mỗi lần cập nhật, tính **desiredLoop** từ trạng thái hiện tại rồi so với loop đang có:

- Cùng giá trị: không làm gì.
- Khác giá trị: dừng loop cũ, bắt đầu loop mới nếu có.
- Pause/menu/hủy nhân vật: desiredLoop rỗng theo chính sách bài.
- Resume: đọc trạng thái có thẩm quyền hiện tại, không phát lại toàn bộ lịch sử enter.

LoopReconciler trong ví dụ chỉ đếm lệnh start/stop. Gọi reconcile("watering") một nghìn lần vẫn chỉ có một lần start. Nó không phải bộ phát âm thật và không thay thế xử lý async của backend.

Nếu startLoop là bất đồng bộ, phải gắn generation/token cho yêu cầu. Khi tác vụ tải xong mà state đã rời watering, bỏ kết quả và giải phóng handle, không gắn voice vào scene hiện tại chỉ vì tên node giống nhau.

### 7.2. Scene epoch khác với tên màn chơi

Người chơi có thể rời “garden”, rồi tải lại “garden”. Nếu chỉ so chuỗi tên màn, callback của lần trước vẫn có vẻ hợp lệ. Dùng scene epoch như garden@1, garden@2, tăng ở mỗi phiên cảnh hoặc lần dựng lại audio context có đổi gốc đồng hồ.

Khi chuyển epoch, cần:

1. Chặn producer cũ sinh thêm sự kiện.
2. Hủy các kế hoạch còn thuộc epoch cũ và dừng loop theo sở hữu.
3. Đổi mốc đồng hồ và epoch đang hoạt động.
4. Khởi tạo trạng thái tiếp xúc/trình bày của epoch mới.
5. Khôi phục trạng thái hiện tại của giao diện và loop, không phát lại cue lịch sử.
6. Bỏ callback async mang epoch cũ kể cả nó hoàn tất sau khi cảnh mới đã sẵn sàng.

Chỉ thay mapping mà quên hủy lịch đã gửi có thể vẫn tạo “tiếng ma” vài chục mili giây sau đó. Ngược lại, hủy cue đã phát không thể thu hồi mẫu âm thanh đã ra khỏi thiết bị. Backend thật cần quy tắc stop/fade phù hợp để hạn chế tiếng click và không hứa hủy hoàn toàn phần âm đã nghe.

### 7.3. Chống trùng có cửa sổ, không phải “exactly once” vĩnh viễn

Ví dụ giữ ID đã tiếp nhận trong 2 giây, tối đa 64 ID. Sau thời gian này, ID bị quên. Để dùng chính sách đó đúng, producer phải bảo đảm ID một sự kiện không đổi và đường vận chuyển không phát lại ID cũ ngoài cửa sổ mà hệ thống định dựa vào.

Đối với task_done có tác dụng luật chơi, tính idempotent của commit phải nằm ở hệ thống nhiệm vụ/lưu trạng thái. Cache của audio chỉ bảo vệ phản hồi trang trí trong một cửa sổ hữu hạn. Đừng dùng nó để chứng minh một thao tác gameplay chỉ được commit đúng một lần.

Khi cache đầy, mẫu từ chối sự kiện mới thay vì đẩy ra một ID chưa hết hạn. Đây là lựa chọn dễ kiểm chứng, không nhất thiết là lựa chọn nghe hay nhất cho mọi game. Có thể dành ngân sách riêng cho cue quan trọng, coalesce bước chân hoặc bỏ cue trang trí theo ưu tiên. Mọi cách đó vẫn phải giữ giới hạn bộ nhớ và nói rõ điều gì có thể bị bỏ.

## 8. Ví dụ hoàn chỉnh: cây, chậu và bản kế hoạch âm thanh

### 8.1. Hợp đồng đầu vào và đầu ra

Ta dùng một snapshot:

| Dữ kiện | Giá trị |
|---|---|
| Scene đang sống | garden@1 |
| Chủ sở hữu bước chân | gardener@1 |
| Mốc đồng hồ | S₀ = 1.000 ms, A₀ = 10 s, r = 1 |
| Thời điểm lớp trình bày đang xử lý | simMs = 1.000, audioSec = 10 |
| Lead tối thiểu của mô hình | 0,01 s |
| Lookahead tối đa | 0,20 s |
| ID cache | 2 s, tối đa 64 phần tử |
| Chú thích của footstep | “Bước chân” |
| Chú thích của pot_contact | “Chậu chạm bàn” |

Đầu ra mong muốn của phần demo:

- Bước tại simMs = 1.000 được tiếp nhận, lên lịch ở 10,01 s.
- Cùng ID gửi lại bị nhận diện là trùng, không tạo kế hoạch thứ hai.
- Bước có timestamp 700 ms bị bỏ vì quá trễ.
- Cue dự đoán hợp lệ ở 1.100 ms được lập lịch 10,1 s.
- Chậu bắt đầu tiếp xúc với tốc độ đóng 1,2 unit/s tạo gain 0,5, kế hoạch ở 10,01 s.
- Tắt âm thanh chỉ làm trường audio của kế hoạch bằng false; chú thích vẫn tồn tại.

Bốn quyết định thiết kế chính: giữ timestamp gốc để thấy tuổi cue; dùng một danh tính chung cho retry thay vì tạo ID mới; lập lịch và chú thích qua cùng bản kế hoạch thời gian; tách hẳn mô hình điều khiển khỏi phát âm thực để có thể kiểm thử mà không giả kết quả nghe.

Nếu callback thuộc garden@0, nó bị bỏ trước khi dùng mapping của garden@1. Nếu backend từ chối kế hoạch, cache chưa ghi ID đó, nên một retry trong hạn có thể được tiếp nhận. Nếu audio clock đi lùi trong cùng epoch, mô hình ném lỗi thay vì tiếp tục hết hạn cache theo một trục thời gian không còn hợp lệ.

### 8.2. Sơ đồ đường đi và đường từ chối

```mermaid
flowchart TD
    A["Mô phỏng commit hoặc track có chủ sở hữu"] --> B["Chụp sự kiện: epoch, owner, ID, timestamp"]
    B --> C{"Đúng cảnh và dữ kiện?"}
    C -- "Không" --> X["Bỏ và ghi lý do có giới hạn"]
    C -- "Có" --> D{"Mốc đồng hồ còn hợp lệ?"}
    D -- "Không" --> R["Hủy lịch cũ và thiết lập lại mốc"]
    D -- "Có" --> E{"ID còn trong cache?"}
    E -- "Có" --> X
    E -- "Không" --> F{"Còn đúng hạn và đủ ngân sách?"}
    F -- "Không" --> X
    F -- "Có" --> G["Tạo kế hoạch theo audio clock"]
    G --> H{"Sink nhận kế hoạch?"}
    H -- "Không" --> J["Retry có hạn hoặc bỏ"]
    H -- "Có" --> I["Nhớ ID và chuyển tới audio cùng chú thích"]
    I --> K["Hủy theo owner hoặc epoch khi vòng đời kết thúc"]
```

### 8.3. Chạy mô hình

Lưu khối JavaScript dưới đây thành một tệp tùy chọn trong dự án thực hành rồi chạy bằng Node.js. Không cài dependency. Mã không mở mạng, không truy cập microphone, không phát âm và không đọc tài nguyên của game. Toàn bộ dữ kiện là dữ kiện tổng hợp nằm trong khối.

Các tên PlanSink, PLANNED và counters chủ ý nhắc rằng đây là **mô hình kế hoạch**. Đừng đổi nhãn accepted thành “người chơi đã nghe” trong báo cáo kiểm thử.

```javascript
"use strict";
const assert = require("node:assert/strict");
let checks = 0;
const ok = (x, why = "") => { checks++; assert.ok(x, why); };
const eq = (a, b) => { checks++; assert.deepEqual(a, b); };
const near = (a, b, eps = 1e-9) => ok(Math.abs(a - b) <= eps);
const throws = fn => { checks++; assert.throws(fn); };
const clamp = (x, lo, hi) => Math.max(lo, Math.min(hi, x));
const finite = x => typeof x === "number" && Number.isFinite(x);
const nameOK = x => typeof x === "string" && x.length > 0 && x.length <= 80;
const simOK = x => Number.isSafeInteger(x) && x >= 0;

class ClockMap {
  constructor(simMs, audioSec, simRate = 1) {
    if (!simOK(simMs) || !finite(audioSec) || audioSec < 0 ||
        !finite(simRate) || simRate <= 0) throw new Error("BAD_CLOCK");
    this.simMs = simMs;
    this.audioSec = audioSec;
    this.simRate = simRate; // simulation seconds / audio-clock second
  }
  at(simMs) {
    if (!simOK(simMs)) throw new Error("BAD_SIM_TIME");
    return this.audioSec + (simMs - this.simMs) / (1000 * this.simRate);
  }
}

const catalog = Object.freeze({
  footstep: { duration: 0.08, caption: "Bước chân", maxLate: 0.12 },
  pot_contact: { duration: 0.12, caption: "Chậu chạm bàn", maxLate: 0.18 },
  task_done: { duration: 0.30, caption: "Đã chăm cây", maxLate: 0.30 }
});

// This is a bounded CONTROL-PLAN sink, not an audio renderer.
class PlanSink {
  constructor(capacity = 32) {
    if (!Number.isSafeInteger(capacity) || capacity < 1) throw new Error("BAD_CAPACITY");
    this.capacity = capacity;
    this.active = new Map();
    this.accepted = 0;
    this.cancelled = 0;
    this.retired = 0;
    this.rejectNext = false; // fault injection for tests
  }
  submit(plan) {
    if (this.rejectNext) { this.rejectNext = false; throw new Error("SINK_BUSY"); }
    if (this.active.size >= this.capacity) throw new Error("SINK_FULL");
    if (this.active.has(plan.id)) throw new Error("HANDLE_COLLISION");
    this.active.set(plan.id, Object.freeze({ ...plan }));
    this.accepted++;
    return plan.id;
  }
  cancelWhere(predicate) {
    for (const [id, plan] of this.active) {
      if (predicate(plan)) { this.active.delete(id); this.cancelled++; }
    }
  }
  retire(audioNow) {
    for (const [id, plan] of this.active) {
      if (plan.end <= audioNow) { this.active.delete(id); this.retired++; }
    }
  }
}

class CueBridge {
  constructor(scene, clock, sink, { ttl = 2, maxSeen = 64, audioEnabled = true } = {}) {
    if (!nameOK(scene) || !(clock instanceof ClockMap) ||
        !(sink instanceof PlanSink) || !finite(ttl) || ttl <= 0 ||
        !Number.isSafeInteger(maxSeen) || maxSeen < 1 ||
        typeof audioEnabled !== "boolean") throw new Error("BAD_BRIDGE");
    this.scene = scene;
    this.clock = clock;
    this.sink = sink;
    this.ttl = ttl;
    this.maxSeen = maxSeen;
    this.audioEnabled = audioEnabled;
    this.seen = new Map();
    this.lastAudio = -Infinity;
    this.minLead = 0.01;
    this.maxFuture = 0.20;
    this.maxClockResidual = 0.03;
  }
  readNow(now) {
    if (!now || !simOK(now.simMs) || !finite(now.audioSec) || now.audioSec < 0)
      throw new Error("BAD_NOW");
    if (now.audioSec < this.lastAudio) throw new Error("AUDIO_CLOCK_REWIND");
    this.lastAudio = now.audioSec;
    this.sink.retire(now.audioSec);
    for (const [key, expiresAt] of this.seen)
      if (expiresAt <= now.audioSec) this.seen.delete(key);
  }
  admit(ev, now) {
    this.readNow(now);
    if (!ev || !nameOK(ev.scene) || !nameOK(ev.owner) ||
        !nameOK(ev.token) || !nameOK(ev.cue) || !Object.hasOwn(catalog, ev.cue) ||
        !simOK(ev.simMs) || !finite(ev.gain) || ev.gain < 0 || ev.gain > 1)
      return { status: "INVALID" };
    if (ev.scene !== this.scene) return { status: "OLD_SCENE" };
    const residual = this.clock.at(now.simMs) - now.audioSec;
    if (Math.abs(residual) > this.maxClockResidual + 1e-9)
      return { status: "REBASE_REQUIRED" };
    const id = JSON.stringify([ev.scene, ev.owner, ev.cue, ev.token]);
    if (this.seen.has(id)) return { status: "DUPLICATE" };
    const target = this.clock.at(ev.simMs);
    if (target - now.audioSec > this.maxFuture + 1e-9)
      return { status: "TOO_FAR" };
    const meta = catalog[ev.cue];
    if (now.audioSec - target > meta.maxLate + 1e-9)
      return { status: "STALE" };
    if (this.seen.size >= this.maxSeen) return { status: "SEEN_FULL" };
    const when = Math.max(target, now.audioSec + this.minLead);
    const plan = {
      id, scene: ev.scene, owner: ev.owner, cue: ev.cue,
      when, target, gain: ev.gain,
      audio: this.audioEnabled && ev.gain > 0,
      caption: meta.caption,
      end: when + Math.max(meta.duration, 0.7)
    };
    try {
      this.sink.submit(plan);
    } catch (error) {
      return { status: "BACKEND_REJECTED", reason: error.message };
    }
    // Remember only an accepted control plan, not a promise of audible output.
    this.seen.set(id, now.audioSec + this.ttl);
    return { status: "PLANNED", when, id };
  }
  cancelOwner(owner) {
    this.sink.cancelWhere(plan => plan.scene === this.scene && plan.owner === owner);
    // Retain seen IDs: duplicate callbacks from a cancelled action stay suppressed.
  }
  switchScene(nextScene, nextClock) {
    if (!nameOK(nextScene) || nextScene === this.scene || !(nextClock instanceof ClockMap))
      throw new Error("NEED_NEW_SCENE_EPOCH");
    const oldScene = this.scene;
    this.sink.cancelWhere(plan => plan.scene === oldScene);
    this.scene = nextScene;
    this.clock = nextClock;
    this.seen.clear();
    this.lastAudio = -Infinity; // new audio-context origin is allowed at this boundary
  }
}

// One authoritative track; only forward continuous playback, max four cycles per call.
function markerCrossings(from, to, markers) {
  if (!finite(from) || !finite(to) || from < 0 || to < from || to - from > 4 ||
      !Array.isArray(markers)) throw new Error("RESYNC_OR_BAD_MARKERS");
  const ids = new Set();
  for (const m of markers) {
    if (!m || !nameOK(m.id) || ids.has(m.id) ||
        !finite(m.phase) || m.phase < 0 || m.phase >= 1)
      throw new Error("BAD_MARKER");
    ids.add(m.id);
  }
  const out = [];
  for (let cycle = Math.floor(from); cycle <= Math.floor(to); cycle++) {
    for (const m of markers) {
      const phase = cycle + m.phase;
      if (from < phase && phase <= to) out.push({ cycle, marker: m.id, phase });
    }
  }
  return out.sort((a, b) => a.phase - b.phase || a.marker.localeCompare(b.marker));
}

const pairKey = (a, b) => JSON.stringify([a, b].sort());
class ContactEpisodes {
  constructor({ capacity = 32, retentionMs = 2000, cooldownMs = 100 } = {}) {
    if (!Number.isSafeInteger(capacity) || capacity < 1 ||
        !simOK(retentionMs) || !simOK(cooldownMs)) throw new Error("BAD_CONTACT_LIMIT");
    this.capacity = capacity;
    this.retentionMs = retentionMs;
    this.cooldownMs = cooldownMs;
    this.pairs = new Map();
    this.serial = 0;
    this.lastNow = -1;
  }
  sample(a, b, touching, closingNormalSpeed, simMs) {
    if (!nameOK(a) || !nameOK(b) || a === b || typeof touching !== "boolean" ||
        !finite(closingNormalSpeed) || closingNormalSpeed < 0 ||
        !simOK(simMs) || simMs < this.lastNow) throw new Error("BAD_CONTACT_SAMPLE");
    this.lastNow = simMs;
    for (const [key, value] of this.pairs)
      if (!value.touching && simMs - value.lastSeen > this.retentionMs)
        this.pairs.delete(key);
    const key = pairKey(a, b);
    let record = this.pairs.get(key);
    if (!record) {
      if (!touching) return { status: "SEPARATE" };
      if (this.pairs.size >= this.capacity) return { status: "CONTACT_FULL" };
      record = { touching: false, lastSeen: simMs, lastSound: -Infinity };
      this.pairs.set(key, record);
    }
    const begin = touching && !record.touching;
    record.touching = touching;
    record.lastSeen = simMs;
    if (!begin) return { status: touching ? "STAY" : "SEPARATE" };
    if (closingNormalSpeed <= 0.4) return { status: "QUIET_BEGIN" };
    if (simMs - record.lastSound < this.cooldownMs) return { status: "COOLDOWN" };
    if (!Number.isSafeInteger(this.serial + 1)) throw new Error("CONTACT_SERIAL_EXHAUSTED");
    this.serial++;
    record.lastSound = simMs;
    return {
      status: "CONTACT_CUE",
      token: "contact-" + this.serial,
      gain: clamp((closingNormalSpeed - 0.4) / 1.6, 0, 1),
      pair: key
    };
  }
}

// Persistent sounds follow current state; they are not one-shot callback spam.
class LoopReconciler {
  constructor() { this.current = null; this.starts = 0; this.stops = 0; }
  reconcile(state) {
    if (!["idle", "watering", "paused", "menu"].includes(state)) throw new Error("BAD_STATE");
    const desired = state === "watering" ? "water_loop" : null;
    if (desired === this.current) return;
    if (this.current !== null) this.stops++;
    this.current = desired;
    if (desired !== null) this.starts++;
  }
}

const event = (changes = {}) => ({
  scene: "garden@1", owner: "gardener@1", cue: "footstep",
  token: "walk-1:left:0", simMs: 1000, gain: 0.5, ...changes
});
const make = options => {
  const sink = new PlanSink();
  const bridge = new CueBridge("garden@1", new ClockMap(1000, 10), sink, options);
  return { sink, bridge };
};

near(new ClockMap(1000, 10).at(1250), 10.25);
near(new ClockMap(1000, 10, 0.5).at(1250), 10.5);
near(new ClockMap(1000, 10, 2).at(1250), 10.125);
for (const bad of [0, -1, NaN, Infinity]) throws(() => new ClockMap(0, 0, bad));
throws(() => new ClockMap(-1, 0));
throws(() => new ClockMap(0, -1));
throws(() => new ClockMap(0, 0).at(0.5));
{
  const { bridge, sink } = make();
  const a = bridge.admit(event(), { simMs: 1000, audioSec: 10 });
  eq(a.status, "PLANNED"); near(a.when, 10.01);
  eq(bridge.admit(event(), { simMs: 1000, audioSec: 10 }).status, "DUPLICATE");
  eq(sink.active.size, 1);
  eq(bridge.admit(event({ token: "next", simMs: 1100 }),
    { simMs: 1000, audioSec: 10 }).status, "PLANNED");
  eq(bridge.admit(event({ token: "far", simMs: 1201 }),
    { simMs: 1000, audioSec: 10 }).status, "TOO_FAR");
  eq(bridge.admit(event({ token: "late", simMs: 879 }),
    { simMs: 1000, audioSec: 10 }).status, "STALE");
  eq(bridge.admit(event({ token: "edge", simMs: 880 }),
    { simMs: 1000, audioSec: 10 }).status, "PLANNED");
  bridge.cancelOwner("gardener@1");
  eq(sink.active.size, 0);
  eq(bridge.admit(event(), { simMs: 1000, audioSec: 10 }).status, "DUPLICATE");
  eq(bridge.admit(event({ scene: "garden@0" }),
    { simMs: 1000, audioSec: 10 }).status, "OLD_SCENE");
  eq(bridge.admit(event({ token: "skew" }),
    { simMs: 1000, audioSec: 10.04 }).status, "REBASE_REQUIRED");
  throws(() => bridge.admit(event(), { simMs: 1000, audioSec: 9 }));
  bridge.switchScene("garden@2", new ClockMap(0, 0));
  eq(bridge.admit(event(), { simMs: 0, audioSec: 0 }).status, "OLD_SCENE");
  eq(bridge.admit(event({ scene: "garden@2", simMs: 0 }),
    { simMs: 0, audioSec: 0 }).status, "PLANNED");
  throws(() => bridge.switchScene("garden@2", new ClockMap(0, 0)));
}
{
  const { bridge, sink } = make({ maxSeen: 1 });
  sink.rejectNext = true;
  eq(bridge.admit(event(), { simMs: 1000, audioSec: 10 }).status, "BACKEND_REJECTED");
  eq(bridge.seen.size, 0);
  eq(bridge.admit(event(), { simMs: 1000, audioSec: 10 }).status, "PLANNED");
  eq(bridge.admit(event({ token: "other" }),
    { simMs: 1000, audioSec: 10 }).status, "SEEN_FULL");
  eq(bridge.admit(event({ token: "other", simMs: 3000 }),
    { simMs: 3000, audioSec: 12 }).status, "PLANNED");
  eq(bridge.seen.size, 1);
}
{
  const { bridge, sink } = make({ audioEnabled: false });
  const result = bridge.admit(event(), { simMs: 1000, audioSec: 10 });
  const plan = sink.active.get(result.id);
  eq(plan.audio, false); eq(plan.caption, "Bước chân");
  sink.retire(10.8);
  eq(sink.active.size, 0);
}
{
  const { bridge } = make();
  for (const changes of [{ gain: -1 }, { gain: 2 }, { gain: NaN },
    { cue: "__proto__" }, { token: "" }, { simMs: -1 }, { simMs: 1.5 }]) {
    eq(bridge.admit(event(changes), { simMs: 1000, audioSec: 10 }).status, "INVALID");
  }
}
const markers = [{ id: "left", phase: 0.25 }, { id: "right", phase: 0.75 }];
eq(markerCrossings(0, 2.1, markers).map(x => x.phase), [0.25, 0.75, 1.25, 1.75]);
eq(markerCrossings(0.25, 0.75, markers).map(x => x.marker), ["right"]);
eq(markerCrossings(0, 0, markers), []);
eq(markerCrossings(0, 1, [{ id: "zero", phase: 0 }]).map(x => x.phase), [1]);
throws(() => markerCrossings(2, 1, markers));
throws(() => markerCrossings(0, 4.01, markers));
throws(() => markerCrossings(0, 1, [{ id: "x", phase: 1 }]));
throws(() => markerCrossings(0, 1, [{ id: "x", phase: 0 }, { id: "x", phase: 0.5 }]));
for (let n = 1; n <= 150; n++) {
  const split = n / 100;
  const whole = markerCrossings(0, 2, markers);
  const pieces = [...markerCrossings(0, split, markers), ...markerCrossings(split, 2, markers)];
  eq(pieces, whole);
}
{
  const contacts = new ContactEpisodes();
  const first = contacts.sample("pot@1", "table@1", true, 1.2, 1000);
  eq(first.status, "CONTACT_CUE"); near(first.gain, 0.5);
  for (let n = 1; n <= 500; n++)
    eq(contacts.sample("table@1", "pot@1", true, 2, 1000 + n).status, "STAY");
  eq(contacts.sample("pot@1", "table@1", false, 0, 1600).status, "SEPARATE");
  const second = contacts.sample("pot@1", "table@1", true, 4, 1700);
  eq(second.status, "CONTACT_CUE"); eq(second.gain, 1);
  ok(second.token !== first.token);
  eq(contacts.sample("pot@1", "table@1", false, 0, 1710).status, "SEPARATE");
  eq(contacts.sample("pot@1", "table@1", true, 1, 1720).status, "COOLDOWN");
  eq(contacts.sample("pot@1", "table@1", true, 1, 1900).status, "STAY");
  eq(contacts.sample("pot@1", "table@1", false, 0, 2000).status, "SEPARATE");
  eq(contacts.sample("pot@1", "table@1", true, 0.4, 2200).status, "QUIET_BEGIN");
  throws(() => contacts.sample("pot@1", "pot@1", true, 1, 2300));
  throws(() => contacts.sample("pot@1", "table@1", true, 1, 100));
}
{
  const contacts = new ContactEpisodes({ capacity: 1, retentionMs: 200 });
  eq(contacts.sample("a", "b", true, 1, 0).status, "CONTACT_CUE");
  eq(contacts.sample("a", "c", true, 1, 1).status, "CONTACT_FULL");
  contacts.sample("a", "b", false, 0, 10);
  eq(contacts.sample("a", "c", true, 1, 211).status, "CONTACT_CUE");
  eq(contacts.pairs.size, 1);
}
{
  const loops = new LoopReconciler();
  for (let n = 0; n < 1000; n++) loops.reconcile("watering");
  eq(loops.starts, 1); eq(loops.stops, 0);
  loops.reconcile("paused"); loops.reconcile("paused");
  eq(loops.starts, 1); eq(loops.stops, 1);
  loops.reconcile("watering"); loops.reconcile("menu");
  eq(loops.starts, 2); eq(loops.stops, 2); eq(loops.current, null);
}
{
  // Bounded long run: each event is one second apart; old plans and IDs expire.
  const { bridge, sink } = make({ maxSeen: 4 });
  for (let i = 0; i < 1000; i++) {
    const simMs = 1000 + i * 1000, audioSec = 10 + i;
    const result = bridge.admit(event({ simMs, token: "step-" + i }), { simMs, audioSec });
    eq(result.status, "PLANNED");
    ok(bridge.seen.size <= 2);
    ok(sink.active.size <= 1);
  }
}
const demo = make();
const now = { simMs: 1000, audioSec: 10 };
const first = demo.bridge.admit(event(), now);
const duplicate = demo.bridge.admit(event(), now);
const tooOld = demo.bridge.admit(event({ token: "old", simMs: 700 }), now);
const next = demo.bridge.admit(event({ token: "future", simMs: 1100 }), now);
const contactsDemo = new ContactEpisodes();
const contact = contactsDemo.sample("pot@1", "table@1", true, 1.2, 1000);
const contactResult = demo.bridge.admit(event({
  owner: "pot@1", cue: "pot_contact", token: contact.token, gain: contact.gain
}), now);
console.log(JSON.stringify({
  checks,
  statuses: [first.status, duplicate.status, tooOld.status, next.status, contactResult.status],
  plannedTimes: [...demo.sink.active.values()].map(p => Number(p.when.toFixed(3))),
  contactGain: Number(contact.gain.toFixed(3))
}, null, 2));
```

Kết quả của chương trình:

```json
{
  "checks": 3724,
  "statuses": [
    "PLANNED",
    "DUPLICATE",
    "STALE",
    "PLANNED",
    "PLANNED"
  ],
  "plannedTimes": [
    10.01,
    10.1,
    10.01
  ],
  "contactGain": 0.5
}
```

### 8.4. Đọc cấu trúc chương trình

**ClockMap** không biết clip hay sample. Nó chỉ chuyển timestamp mô phỏng sang đồng hồ audio với một tốc độ không đổi trong đoạn hiện tại. Kiểm thử bao gồm tốc độ 0,5; 1; 2 và từ chối tốc độ không hợp lệ.

**markerCrossings** trả các occurrence có cycle và tên marker. Nó không tự phát footstep. Producer còn phải quyết định occurrence có tương ứng với bước chân hợp lệ không, gắn run ID, tính timestamp mô phỏng trong đoạn và gửi cue. Tách như vậy giúp kiểm tra việc chia frame mà không trộn thêm lỗi backend.

**ContactEpisodes** nhận các cặp đã được host gộp. Nó không phải bộ giải va chạm. Nếu một vật có ba collider cùng chạm bàn, adapter phải gộp chúng về hợp đồng cặp/đợt phù hợp trước khi gọi sample; nếu không, callback end của một collider có thể bị hiểu nhầm là toàn bộ cặp đã tách.

**CueBridge** kiểm tra hiện trạng đồng hồ, sự kiện và cửa sổ hữu ích rồi tạo một bản kế hoạch bất biến. ID ghép bằng JSON của mảng, tránh xung đột do tự nối chuỗi bằng một dấu phân cách cũng có thể có trong tên. Dữ kiện bên ngoài vẫn cần được producer chuẩn hóa; thư viện này không phải bộ parser an toàn tổng quát cho dữ liệu tùy ý.

**PlanSink** giữ các kế hoạch đang còn hạn, đếm accepted/cancelled/retired và cho phép chủ động gây lỗi một lần. Nó không có mảng log tăng vô hạn. Bản kế hoạch được dọn sau thời điểm end, bằng thời điểm dự kiến cộng lớn nhất của thời lượng sample giả định và 0,7 giây chú thích minh họa. Sản phẩm thật phải quản lý kết thúc voice và thời lượng phụ đề theo nội dung, không coi 0,7 giây là thời lượng đọc chung.

**LoopReconciler** cho thấy logic chênh lệch trạng thái bằng bộ đếm. Khi thay bằng backend thật, current phải nắm handle có vòng đời và yêu cầu start đang chờ, không chỉ chuỗi tên loop.

### 8.5. Bộ nhớ giới hạn không đồng nghĩa mọi nguồn rác đã tự được dọn

Mỗi control update nên gọi readNow với snapshot thời gian hiện tại ngay cả khi không có cue mới, để retire các kế hoạch và hết hạn cache. Ví dụ chạy nhiều sự kiện nên việc đó cũng diễn ra trong admit. Nếu trò chơi dừng gọi hoàn toàn thì mô hình không có timer nền bí mật để dọn hộ.

Bảng contact có giới hạn capacity, cache ID có maxSeen, sink có capacity. Số lượng bị giới hạn không bảo đảm không có resource leak của backend thật: một AudioSource, buffer, node hoặc callback async có thể còn sống ngoài các Map này. Kiểm thử dài cần đếm cả handle thật, allocation, pending load, đăng ký callback và các bus/scene owner.

Khi một cặp active bị hủy, adapter nên cung cấp thao tác removeOwner cho bộ contact thật. Mã học tập không có thao tác đó; cách đơn giản ở biên đổi cảnh là tạo ContactEpisodes mới. Nếu thêm removeOwner, không phân tích chuỗi ID cặp bằng cách split dấu tùy ý; lưu cấu trúc dữ kiện cần để tìm đúng generation.

### 8.6. Các giới hạn chủ ý

Mô hình chỉ quét marker tiến liên tục; không hỗ trợ phát lùi hoặc tự tái dựng âm khi seek. Nó chỉ có một audio clock trong epoch, không ước lượng drift lâu dài, không đo đường truyền tới loa, không phát streaming, không quản lý pitch thay đổi trong thời gian sample đang phát và không xử lý nhạc theo nhịp.

PlanSink không cho biết sample đầu tiên thực sự ra khi nào. Nhánh BACKEND_REJECTED chỉ mô phỏng từ chối kế hoạch nguyên khối. Adapter thật có thể lập lịch audio thành công nhưng tạo phụ đề thất bại, hoặc ngược lại. Cần tách báo cáo lỗi theo kênh và giữ phản hồi thị giác khi audio lỗi; không rollback một thành công gameplay để cố có giao dịch nguyên tử giữa loa và UI.

Nhiều phần mềm dùng đồng hồ có độ phân giải cao hơn mili giây nguyên. Ở đây simMs là phép lượng tử hóa có chủ ý để tập trung vào hợp đồng. Với timestamp nguyên do làm tròn, sai số lượng tử hóa có thể tới nửa mili giây; không tự tuyên bố chính xác theo sample từ bộ kiểm thử dùng ms.

## 9. Nối mô hình với engine hoặc Web Audio

### 9.1. Giữ adapter mỏng và không giấu đơn vị

Adapter nhận kế hoạch có **when theo giây trên audio clock**, không nhận một số “delay” không rõ gốc. Nó chọn tài nguyên cue, bảo đảm tài nguyên cần thiết đã sẵn sàng, tạo voice riêng, đặt bus/gain và đăng ký handle theo scene/owner. Nếu API cần delay tương đối, adapter chuyển đổi tại biên bằng đúng đồng hồ đã định; nếu API nhận timestamp tuyệt đối, không trừ now lần nữa.

Tất cả đường trả về cần phân biệt ít nhất: thiếu asset, context chưa cho phát, voice budget đầy, timestamp không còn hợp lệ và lỗi vòng đời. Không đổi mọi lỗi thành “đã phát” chỉ vì không muốn console có cảnh báo.

Tài nguyên audio nên được chuẩn bị theo ngân sách. Một thông báo “buffer đang tải” không có nghĩa có thể lên lịch chính xác một tiếng tương tác sẽ xảy ra sau 10 ms. Với cue bất định, có thể ưu tiên giữ sample ngắn đã giải mã, dùng một fallback phù hợp hoặc bỏ tiếng cũ khi quá hạn. Không giữ hàng nghìn cue tương tác trong khi chờ một tệp mạng tải xong.

### 9.2. Ví dụ định hướng cho Web Audio

Web Audio có timeline của context, các nguồn được lập lịch theo timeline đó và một đồ thị xử lý âm thanh. Khi dùng AudioBufferSourceNode, tạo nguồn cho mỗi lần phát theo vòng đời API; đừng cố gọi start lặp trên cùng một nguồn đã bắt đầu. Nếu cần hủy theo owner, lưu các nguồn đã gửi lịch và dừng/ngắt kết nối theo quy tắc backend. Tham khảo đặc tả chính thức cho chi tiết [AudioScheduledSourceNode và AudioBufferSourceNode](https://www.w3.org/TR/webaudio/#AudioScheduledSourceNode).

Kế hoạch của bài không nên được truyền thẳng vào trình duyệt mà bỏ qua:

- Trạng thái context và quyền bắt đầu phát theo tương tác người dùng.
- Việc audio buffer đã giải mã xong hay chưa.
- Sự phù hợp giữa audio clock trong ClockMap và context.currentTime đang được dùng.
- Việc hủy các nguồn đã lập lịch khi rời cảnh.
- Tách lỗi đường âm thanh khỏi giao diện chú thích.
- Kiểm tra dừng/giải phóng không tạo click hoặc giữ kết nối ngoài ý muốn.

Để ước lượng quan hệ giữa timeline context và thời gian đầu ra, đặc tả cung cấp getOutputTimestamp với cặp mốc contextTime và performanceTime. Đây là thông tin khác với việc đơn thuần đọc currentTime, và vẫn không thay thế kiểm tra đồng bộ hình–tiếng đầu cuối trên thiết bị. Không cộng/trừ output latency hai lần vì đã dùng một ước lượng đầu ra ở bước trước. [Web Audio: getOutputTimestamp](https://www.w3.org/TR/webaudio/#dom-audiocontext-getoutputtimestamp)

### 9.3. Ví dụ định hướng cho Unity

Unity cung cấp AudioSettings.dspTime cho thời gian của hệ thống audio và AudioSource.PlayScheduled cho lịch tuyệt đối trên timeline đó. Điều quan trọng là đưa đúng timeline vào adapter và chuẩn bị nguồn đủ sớm; không coi PlayScheduled là cách quay về phát ở một thời điểm quá khứ. [Unity 6.0: dspTime](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/AudioSettings-dspTime.html), [Unity 6.0: PlayScheduled](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/AudioSource.PlayScheduled.html)

Animation Event là cơ chế gọi hàm tại một điểm trên clip. Nó là đầu vào tiện lợi cho presentation, nhưng việc marker thuộc action nào, clip nào được quyền sinh bước chân trong crossfade và callback có còn đúng scene/owner không vẫn phải do kiến trúc của dự án giải quyết. Không suy từ sự tồn tại của một callback rằng nó là commit luật chơi. [Unity 6.0: Animation Event](https://docs.unity3d.com/6000.0/Documentation/Manual/script-AnimationWindowEvent.html)

Collision.relativeVelocity mô tả vận tốc tương đối; cường độ phản hồi của bài yêu cầu đại lượng đóng theo pháp tuyến đã được host xác định. Adapter cần kiểm tra hướng normal, quy ước dấu, đơn vị và thời điểm lấy vận tốc của phiên bản physics đang dùng. Không đổi tên độ lớn vector thành “năng lượng va chạm”. [Unity 6.0: Collision.relativeVelocity](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/Collision-relativeVelocity.html)

Các đường tài liệu được khóa theo 6000.0 để chỉ rõ ngữ cảnh tra cứu. Tên node, callback hay thuộc tính có thể khác với package/phiên bản của dự án; đọc lại đúng tài liệu khi tích hợp thay vì chép chữ ký hàm từ một bài khái niệm.

### 9.4. Ví dụ định hướng cho Godot

Godot phân biệt AudioStreamPlayer không định vị với các player 2D/3D. Khi rời trạng thái tưới, đừng chỉ chờ finished để dọn loop/owner: tín hiệu kết thúc tự nhiên không đại diện cho mọi đường dừng hoặc rời cây scene. Cần có đường stop/cleanup rõ ràng của chính hệ thống. [Godot: AudioStreamPlayer](https://docs.godotengine.org/en/stable/classes/class_audiostreamplayer.html)

Tài liệu đồng bộ audio của Godot giải thích rằng phát âm, trộn buffer và hiển thị hình có các độ trễ khác nhau. Với trò chơi cần đồng bộ chặt theo nhạc, nên đọc các công cụ ước lượng thời gian phát và đầu ra mà engine cung cấp thay vì chỉ tích lũy delta của frame. Trang tài liệu stable được mở khi soạn bài có cảnh báo chưa cập nhật hết cho nhánh hiện tại; đối chiếu phiên bản và kiểm thử thực tế trước khi dùng công thức/API. [Godot: Sync the gameplay with audio and music](https://docs.godotengine.org/en/stable/tutorials/audio/sync_with_audio.html)

## 10. Đo lệch đúng chỗ, không chỉ in “play called”

### 10.1. Nhật ký tối thiểu cho một sự kiện

Trong một bản debug có giới hạn dung lượng, ghi:

| Nhóm | Trường cần biết |
|---|---|
| Danh tính | scene epoch, owner generation, action/run/contact token, cue |
| Nguồn | Loại producer: marker, physics begin, commit trạng thái |
| Mô phỏng | eventSimMs, thời điểm producer gửi, thời điểm consumer nhận |
| Mapping | Anchor, simRate, residual và thế hệ mapping |
| Audio plan | Target timestamp, timestamp dự định gửi backend, thời điểm backend nhận |
| Kết quả điều khiển | PLANNED, bỏ trễ, trùng, backend từ chối, hủy theo vòng đời |
| Kết quả đo thực nếu có | Mốc bắt đầu tín hiệu đã quan sát, phương pháp đo và bất định |

Không cần gửi toàn bộ log này ra máy chủ để làm bài. Có thể giữ ring buffer cục bộ và xuất khi người thử đồng ý. Đừng trộn tên tài khoản, lời thoại microphone hay thông tin cá nhân vào ID debug; những dữ kiện đó không cần cho hợp đồng thời gian này.

### 10.2. Phân tách các phần độ trễ

Nếu ký hiệu:

- T_event: sự kiện có thẩm quyền.
- T_submit: yêu cầu được gửi tới backend.
- T_signal: phần đầu nội dung âm hữu ích xuất hiện trong tín hiệu đầu ra đo được.
- T_visual: hình thể hiện sự kiện xuất hiện ở thiết bị hiển thị.

Thì T_submit − T_event phản ánh đường xử lý trước backend sau khi quy đổi về cùng trục đo. T_signal − T_submit còn gồm nhiều thành phần khác, trong đó có chuẩn bị voice, buffer, đầu ra và khoảng lặng biên soạn trong sample. Đại lượng người thử đang đánh giá khi nói “tiếng đi sau hình” gần với T_signal − T_visual hơn là chỉ khoảng cách tới lời gọi hàm.

Không được trừ timestamp của simulation khỏi timestamp của máy thu rồi gọi đó là latency. Phải có đồng bộ/hiệu chuẩn giữa các nguồn thời gian hoặc đo cùng một thiết bị thu với mốc chung. Phương pháp đo và giới hạn phải được ghi cùng kết quả.

### 10.3. Thử theo ma trận nhỏ nhưng có giá trị

Giữ cùng phiên bản asset, cùng kịch bản và ghi rõ thiết bị đầu ra. Các ca quan trọng gồm:

1. Đi đều với frame ổn định rồi đổi tốc độ hoạt ảnh.
2. Một frame dài đi qua hai marker.
3. Crossfade walk/run và cắt action.
4. Chậu có nhiều điểm tiếp xúc, đứng yên trên bàn rồi nhấc lên đặt lại.
5. Một cue lặp lại cùng ID, không tạo thêm voice.
6. Pause khi cue tương lai đã được gửi, rồi resume.
7. Đổi cảnh trong lúc load hoặc lịch phát còn chờ.
8. Tắt riêng âm hiệu ứng, vẫn nhận thông tin nhiệm vụ bằng hình/chữ.
9. Giới hạn voice/cache bị chạm tới.
10. Context âm thanh bị tạm ngừng hoặc thay đổi thiết bị.

Giảm buffer có thể đổi tradeoff hiệu năng và độ ổn định; không đặt cấu hình nhỏ nhất chỉ vì muốn con số latency đẹp. Kiểm tra dropout, crackle, tải CPU và khả năng hoạt động trên cấu hình yếu. Bài này không thực hiện phép đo buffer hay thử nghe nên không đưa ra cấu hình “tối ưu”.

### 10.4. Không phát bù bão sự kiện để che một frame treo

Sau frame treo 400 ms, có thể đã qua nhiều bước chân. Lựa chọn phục hồi gồm bỏ tiếng quá cũ, chỉ giữ phản hồi mới nhất theo loại, hoặc đưa loop về trạng thái hiện tại. Lựa chọn nào cũng phải bảo toàn state gameplay và các thông tin thiết yếu.

Nếu một bước chậm làm chương trình gọi play 30 lần cùng lúc, tăng polyphony chỉ làm lỗi khó chịu hơn. Đầu tiên xem lại tuổi sự kiện, khoảng marker quét, quyền sở hữu clip và chính sách phục hồi. Tối ưu không phải chỉ giảm số sample mà còn giữ đúng ý nghĩa thời gian.

## 11. Thông tin phải còn dùng được khi không nghe tiếng

Tiếng bước chân thường là phản hồi trang trí, nhưng tiếng xác nhận nhiệm vụ và tiếng báo trạng thái có thể mang thông tin cần thiết. Phân loại điều đó theo **vai trò trong nhiệm vụ**, không theo việc sample nằm trong bus SFX hay Dialogue.

Các lựa chọn của ví dụ:

- Trạng thái nhiệm vụ hoàn thành có dấu hiệu hình ảnh bền hơn one-shot.
- Chú thích ngắn mô tả âm có nghĩa có thể tồn tại ngay cả khi audio bị tắt.
- Tắt/mở nhóm âm không làm thay đổi luật tưới, contact state hoặc thời điểm commit.
- Không dùng chỉ màu sắc hoặc hiệu ứng nhấp nháy làm kênh thay thế duy nhất.
- Người chơi có thể tắt phản hồi phụ lặp lại; thông báo thiết yếu vẫn có cách đọc.
- Hủy cue tương lai thì hủy cả chú thích tương lai không còn đúng, tránh thông báo một sự kiện đã bị hủy.

Một caption có nội dung tốt nhưng hiển thị sớm trước hành động 200 ms vẫn có thể làm hỏng ý nghĩa. Cùng kế hoạch thời gian giúp liên hệ hai kênh, nhưng scheduler UI và audio không tự nhiên có cùng độ chính xác. Khi backend audio thất bại, có thể vẫn hiển thị thông tin gameplay đã commit bằng UI, với chính sách không phụ thuộc vào việc voice có phát được hay không.

Không đòi người thử phải nghe âm lượng lớn, dùng tai nghe hay chịu khó chịu để chứng minh chương trình đồng bộ. Dùng cài đặt thoải mái do người thử chọn và cho phép dừng. Kết quả đo kỹ thuật và phản hồi sử dụng là hai nguồn bằng chứng bổ sung, không phải một chứng nhận sức khỏe.

## 12. Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân đáng kiểm tra | Hướng sửa cụ thể |
|---|---|---|
| Bước chân mất ngẫu nhiên khi FPS đổi | So phase bằng đúng marker | Quét đoạn (from, to], kiểm thử chia đoạn |
| Mỗi chân phát hai tiếng trong crossfade | Hai clip đều làm chủ audio | Chọn track/controller làm chủ hoặc gộp về cùng ID bước |
| Chậu nằm yên vẫn phát lách tách liên tục | Callback stay bị coi là begin | Theo dõi episode cho cặp đã gộp, dùng âm cọ riêng nếu cần |
| Âm tiếp xúc của hai vật bị lẫn | Dùng một cooldown toàn cục | Lưu theo pair/generation và có giới hạn dung lượng |
| Tiếng vừa rời cảnh vẫn vang lên | Chỉ xóa queue phía game, chưa hủy lịch backend | Giữ handle theo epoch và dừng/hủy đúng backend |
| Tải lại cùng màn nghe cue lần trước | Epoch chỉ là tên màn | Cấp generation mới cho mỗi phiên cảnh |
| Log luôn báo không trễ nhưng người dùng thấy trễ | Ghi timestamp lúc consume thay cho lúc event | Giữ timestamp nguồn, đo thêm backend/đầu ra |
| Audio chạy trước hình sau pause | Dùng mapping cũ, context và sim pause khác nhau | Chặn producer, xử lý pending và lập mốc mới |
| Retry tạo hai tiếng | Tạo token mới mỗi lần retry | Token thuộc sự kiện, không thuộc nỗ lực gửi |
| Nhiệm vụ chưa xong đã phát “thành công” | Lấy marker cuối clip làm commit | Phát từ sự kiện commit đã xác nhận |
| Nước chảy càng lúc càng dày | Gọi start loop trong mọi Update | Reconcile desired/current, quản lý cả async start |
| Cache chống trùng tăng mãi | Không sweep khi không có sự kiện mới | Tick dọn định kỳ và đặt capacity rõ |
| Quên ID chưa hết hạn rồi phát lại | Đẩy cache kiểu LRU không xét cửa sổ | Dùng chính sách đầy minh bạch hoặc phân vùng ưu tiên |
| Caption nói một việc không xảy ra | Caption không hủy theo action/scene | Gắn chung ID/owner/epoch và đường hủy |
| Kiểm thử pass nhưng sample nghe vẫn muộn | Mô hình chỉ kiểm tra control plan | Kiểm tra khoảng lặng asset và đo/nghe đầu cuối riêng |
| Một vật pooled nhận tiếng của thế hệ trước | ID tái sử dụng không có generation | Gắn generation cho producer, callback và handle |

Chẩn đoán theo đường đi: sự kiện đúng chưa, timestamp đúng chưa, mapping đúng chưa, plan đúng chưa, backend có nhận chưa, tín hiệu đầu ra thực sự ở đâu. Đừng đổi nhiều ngưỡng cùng lúc khi chưa biết sai ở tầng nào.

## 13. Bài thực hành

Mỗi bài dưới đây độc lập; bắt đầu từ đối tượng mới trừ khi đề nói rõ chuỗi hành động trong cùng một đối tượng. Dùng đơn vị đã nêu, không cộng các ca của các bài với nhau.

### Bài 1 — Đổi đồng hồ ở chế độ chậm

Tạo ClockMap với S₀ = 5.000 ms, A₀ = 20 s, r = 0,5. Lúc consumer chạy, now.simMs = 5.100 và now.audioSec = 20,2. Tính residual và target của:

- Cue A: footstep mới, timestamp 5.125 ms.
- Cue B: footstep khác ID, timestamp 5.000 ms.

Dùng minLead = 0,01 s, maxFuture = 0,20 s và maxLate footstep = 0,12 s. Đầu ra cần có target, kết quả tiếp nhận và thời điểm kế hoạch nếu có. Giải thích vì sao không tự kéo dài sample khi r giảm.

### Bài 2 — Chia frame không được đổi số bước

Marker trái ở phase 0,25, phải ở 0,75. Run ID cố định run-4. Phase đi tiến tuyến tính một chu kỳ trong 1.000 ms mô phỏng, với phase 0 ứng với simMs = 0.

Quét từ 0,70 tới 2,30. Liệt kê cycle, marker, phase occurrence và timestamp ms. Sau đó chia đúng đoạn này tại 1,25 và nối hai kết quả. Kết quả có khác không? Đề xuất token riêng cho từng occurrence, và nêu cách xử lý nếu thay vì chạy liên tục, người dùng seek thẳng từ 0,70 tới 2,30.

### Bài 3 — Tiếp xúc chập chờn

Dùng một ContactEpisodes mới, cooldown 100 ms. Cùng cặp chậu–bàn có các mẫu sau:

| simMs | touching | closingNormalSpeed |
|---:|---|---:|
| 0 | true | 1,2 |
| 20 | false | 0 |
| 60 | true | 1,0 |
| 150 | true | 2,0 |
| 180 | false | 0 |
| 200 | true | 0,3 |
| 230 | false | 0 |
| 240 | true | 2,0 |

Ghi status của từng mẫu. Có mấy CONTACT_CUE, token và gain là gì? Giải thích vì sao mẫu 150 không tự phát lại sau cooldown và vì sao mẫu 200 vẫn ảnh hưởng trạng thái touching.

### Bài 4 — Từ chối backend và cache đầy

Tạo bridge/sink mới theo make, nhưng maxSeen = 1, ttl = 2 s. Scene và owner mặc định. Ở now = {simMs: 1000, audioSec: 10}:

1. Bật sink.rejectNext rồi gửi event A, token A.
2. Gửi lại đúng event A, giữ nguyên ID và timestamp.
3. Gửi event B cùng timestamp nhưng token B.
4. Gọi cancelOwner cho gardener@1.
5. Gửi lại đúng event B ngay tại now trên.

Cuối cùng ở now = {simMs: 3000, audioSec: 12}, gửi một **event mới C**, token C, timestamp 3000. Liệt kê kết quả từng lần admit, kích thước cache và số plan được sink chấp nhận. Có cần xóa ID A khi hủy owner không? Phân biệt số accepted lũy kế với số plan active còn lại.

### Bài 5 — Loop và epoch

Tạo LoopReconciler mới. Gọi watering 20 lần, paused hai lần, watering một lần, idle hai lần. Tính starts/stops/current.

Trong một bridge riêng có hai plan còn active thuộc garden@1, chuyển sang garden@2 với mốc ClockMap mới ở simMs = 0, audioSec = 0. Gửi callback cũ garden@1 và một event mới garden@2. Event mới dùng lại cùng chuỗi token ở epoch mới nhưng timestamp 0. Nêu kết quả, số plan cũ phải còn và những bước host phải làm thêm ngoài switchScene.

### Bài 6 — Chứng minh đúng mức

Dùng make({audioEnabled: false}) rồi gửi footstep mặc định tại now mặc định. Cho biết plan.audio và plan.caption. Tiếp theo thiết kế một biên bản nghiệm thu tối thiểu gồm:

- Hai ca tự động cho lifecycle/dedup.
- Một ca thông tin vẫn đọc được khi tắt SFX.
- Một ca kiểm tra hình–tiếng trên thiết bị thực.
- Các trường phải ghi để không nhầm “đã lập lịch” với “đã nghe đúng”.

Không cần thực hiện thử người dùng để làm bài này. Đầu ra là kế hoạch kiểm tra có điều kiện thành công rõ, không phải một tuyên bố thiết bị đã đạt độ trễ nào.

<details>
<summary>Gợi ý và kết quả để tự đối chiếu sáu bài</summary>

**Bài 1.** A(now) = 20 + 100/500 = 20,2, nên residual = 0. Cue A có target = 20 + 125/500 = 20,25 s; sớm 50 ms so với now, vẫn trong lookahead, kết quả PLANNED ở 20,25 s. Cue B target = 20 s, trễ 200 ms, quá 120 ms nên STALE, không có kế hoạch. r chỉ xuất hiện trong mapping timestamp; thời lượng hay pitch của sample cần quy tắc/backend khác.

**Bài 2.** Các occurrence là phải cycle 0 ở 0,75 → 750 ms; trái cycle 1 ở 1,25 → 1.250 ms; phải cycle 1 ở 1,75 → 1.750 ms; trái cycle 2 ở 2,25 → 2.250 ms. Đoạn (0,70;1,25] chứa hai occurrence đầu, đoạn (1,25;2,30] chứa hai occurrence sau. Occurrence 1,25 không lặp vì đầu trái của đoạn sau mở. Token có thể là run-4:right:0, run-4:left:1, run-4:right:1, run-4:left:2, kết hợp thêm scene và owner ở bridge. Seek cập nhật cursor và bỏ cue quá khứ theo chính sách, không dùng kết quả quét chạy liên tục như lịch sử hành động thực.

**Bài 3.** Status lần lượt: CONTACT_CUE, SEPARATE, COOLDOWN, STAY, SEPARATE, QUIET_BEGIN, SEPARATE, CONTACT_CUE. Hai token là contact-1 và contact-2. Gain lần đầu (1,2 − 0,4)/1,6 = 0,5; lần sau (2 − 0,4)/1,6 = 1. Mẫu 60 đã chuyển record sang touching dù bị cooldown, nên mẫu 150 là stay. Mẫu 200 quá nhẹ không phát âm nhưng vẫn bắt đầu một episode touching; cần separate trước một begin khác. Serial chỉ tăng khi thật sự sinh CONTACT_CUE.

**Bài 4.** Kết quả admit: BACKEND_REJECTED, PLANNED, SEEN_FULL, SEEN_FULL, PLANNED cho C ở thời điểm sau. Sau từ chối đầu tiên, cache 0; sau A thành công, cache 1. B không được sink nhận. Hủy owner làm active về 0 nhưng cache vẫn 1; vì vậy B gửi ngay sau vẫn SEEN_FULL. Đến audioSec = 12, ID A hết hạn; C được nhận và cache lại bằng 1. Số accepted lũy kế = 2 (A và C); active cuối = 1 (C). Không xóa A chỉ vì hủy owner, vì callback trùng của A không nên làm sống lại cue đã bị hủy. Sự kiện quá hạn phải qua kiểm tra tuổi ngay cả khi cache đã quên nó.

**Bài 5.** Sau 20 watering: starts = 1, stops = 0. paused lần đầu dừng, lần thứ hai không đổi. watering sau đó bắt đầu lần 2; idle đầu dừng lần 2, idle sau không đổi. Cuối starts = 2, stops = 2, current = null. switchScene phải hủy hết hai plan thuộc garden@1; callback cũ OLD_SCENE. Event mới garden@2, timestamp 0 và dữ kiện hợp lệ có thể PLANNED ở 0,01 s; token giống chuỗi cũ không bị trùng vì epoch khác. Host còn phải chặn producer cũ, dừng loop/async load, reset contact manager hoặc giải phóng owner, dựng UI từ state mới và cấp mốc lấy từ audio context thật.

**Bài 6.** plan.audio = false và caption = “Bước chân”; kết quả vẫn là một control plan. Ví dụ nghiệm thu tự động: cùng ID hai lần chỉ tăng accepted một lần; đổi epoch hủy pending cũ và callback cũ không tạo plan. Ca tắt SFX: công việc vẫn commit và UI trạng thái/chú thích không phụ thuộc voice. Ca thiết bị: dùng kịch bản, asset và mức âm thoải mái cố định, ghi đồng thời mốc hình và tín hiệu âm theo một trục đo đã hiệu chuẩn, lặp nhiều lần và nêu bất định. Biên bản tách event time, target, submit/accept, actual observed onset nếu có, trạng thái scene/owner, thiết bị và phương pháp. Không suy ra kết quả nghe từ counter của mô hình.

</details>

## 14. Câu hỏi tự kiểm tra

1. Vì sao timestamp hai giá trị đều có đơn vị giây vẫn không chắc trừ được cho nhau?
2. Vì sao một callback animation không nên tự quyết định nhiệm vụ đã thành công?
3. Cửa sổ (from, to] giải quyết hai lỗi nào ở biên marker?
4. Vì sao cooldown đã hết vẫn không làm contact stay trở thành begin?
5. Khi cache chống trùng đủ 64 ID còn hạn, vì sao xóa ID cũ nhất có thể đổi bảo đảm của hệ thống?
6. Bỏ một cue STALE có làm mất trạng thái “nhiệm vụ hoàn thành” không, trong kiến trúc của bài?
7. Hủy plan trong Map phía game có bảo đảm âm đã phát ngoài loa biến mất không?
8. Kiểm thử Node.js pass 3.724 checks chứng minh và không chứng minh điều gì?

<details>
<summary>Tự đối chiếu tám câu hỏi</summary>

1. Có thể khác gốc thời gian, tốc độ tiến, trạng thái pause và thiết bị/context; cần mapping hoặc mốc đo chung, không chỉ chuyển đơn vị.
2. Animation là presentation có thể bị đổi/cắt/seek. Thành công cần commit từ luật chơi; callback có thể xin trình bày nhưng không thay thế kiểm tra nghiệp vụ.
3. Một marker đúng tại to được nhận, nên không bị mất do bỏ lỡ phép so bằng; marker trùng với from không được nhận lại, nên tránh lặp ở frame sau.
4. Cooldown chỉ lọc một begin đã xảy ra. Điều kiện tạo begin vẫn là chuyển từ không touching sang touching; không có chuyển cạnh thì không có đợt mới.
5. Một bản sao của ID bị xóa vẫn có thể quay lại trong cửa sổ mà hệ thống đang hứa chống trùng. Cần giữ cửa sổ, phân vùng ngân sách hoặc nói rõ quy tắc bỏ/giảm tải.
6. Không. UI/trạng thái nhiệm vụ được dựng từ dữ liệu có thẩm quyền, không từ việc voice có phát. Cue tức thời cũ có thể bỏ mà không đảo kết quả.
7. Không. Phải hủy cả handle ở backend nếu còn có thể; mẫu âm đã đi ra thiết bị không thu hồi được. Stop/fade cũng có giới hạn và cần thử riêng.
8. Chứng minh các assertion của mô hình điều khiển, hợp đồng thời gian, marker, contact và giới hạn bộ nhớ đã chạy như mô tả. Không chứng minh engine tích hợp đúng, sample hay, không click, latency thấp hoặc người chơi cảm thấy hình–tiếng khớp.

</details>

Trước khi chuyển mô hình vào dự án, tự yêu cầu bằng chứng cụ thể: ID có generation, mỗi phản hồi có nguồn duy nhất, mapping có kiểm tra discontinuity, các hàng đợi đều có giới hạn, loop có đường dừng và thông tin thiết yếu còn đọc được khi tắt âm. Phần chưa đo phải được ghi “chưa đo”, không thay bằng một con số đẹp từ dữ liệu tổng hợp.

## 15. Checklist nghiệm thu

- [ ] Mỗi cue có một producer được chỉ định; task_done xuất phát từ commit luật chơi, không từ việc clip hoặc voice chạy hết.
- [ ] Snapshot sự kiện giữ nguyên timestamp nguồn, scene epoch, owner generation và token ổn định qua retry; thử hai lần cùng ID chỉ tạo một plan trong cửa sổ lưu nhớ.
- [ ] Hợp đồng ghi rõ simMs, audioSec và simRate; phép tính ở r = 0,5 và r = 2 cho đúng target mà không tự thay đổi pitch hay thời lượng sample.
- [ ] Residual quá ngưỡng trả REBASE_REQUIRED; đường pause, context suspend và đổi tốc độ có chính sách xử lý pending cùng mốc mới trước khi lập lịch tiếp.
- [ ] Quét marker qua đoạn (from, to] cho cùng kết quả khi chia frame; seek, reverse và bước nhảy quá giới hạn đi qua nhánh resync thay vì phát bù toàn bộ lịch sử.
- [ ] Tiếp xúc đã gộp collider phân biệt begin/stay/separate; stay qua thời gian cooldown không tạo thêm CONTACT_CUE và generation cũ không sở hữu record mới.
- [ ] Thử riêng TOO_FAR, STALE, SEEN_FULL và BACKEND_REJECTED; lỗi sink không ghi ID thành công giả, không tạo retry vô hạn hoặc làm đảo kết quả gameplay.
- [ ] Cache ID, bảng contact, plan đang sống và log đều có capacity cùng đường dọn; kiểm thử dài kiểm tra cả pending load/handle backend ngoài mô hình.
- [ ] Loop reconcile cùng trạng thái nhiều lần chỉ start một lần; pause, rời trạng thái, hủy owner và đổi epoch có đường stop/cancel thực ở backend.
- [ ] Đổi scene hủy lịch cũ, chặn producer cũ và bỏ callback epoch cũ; host tái tạo contact/loop/UI theo state hiện tại thay vì phát lại cue quá khứ.
- [ ] Khi audio tắt hoặc lỗi, thông tin nhiệm vụ đã commit vẫn đọc được bằng UI/chú thích; phản hồi của action đã hủy không còn xuất hiện ở một kênh khác.
- [ ] Biên bản tách event/target/submit/accept khỏi onset quan sát; ghi thiết bị, asset, phương pháp và bất định cho phép đo thực, ghi rõ chưa đo nếu mới chạy Node.js.

## 16. Tài liệu tham khảo

Các nguồn sau được mở khi soạn bài. Chúng mô tả API hoặc công cụ; các ngưỡng, mã JavaScript, dữ kiện khu vườn và chính sách phục hồi là thiết kế giảng dạy riêng của bài. Với đường stable hoặc đặc tả đang phát triển, khóa phiên bản phù hợp dự án trước khi áp dụng.

1. [W3C — Web Audio API](https://www.w3.org/TR/webaudio/): timeline context, nguồn được lập lịch, lifecycle, trạng thái context và thông tin đầu ra. Trang được mở là bản Web Audio API 1.1 Working Draft, không coi mọi mục của bản dự thảo là đã được mọi trình duyệt triển khai.
2. [Unity 6.0 — AudioSettings.dspTime](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/AudioSettings-dspTime.html): đồng hồ audio của engine, không thay bằng thời gian frame.
3. [Unity 6.0 — AudioSource.PlayScheduled](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/AudioSource.PlayScheduled.html): lịch phát trên timeline tuyệt đối và nhu cầu chuẩn bị nguồn.
4. [Unity 6.0 — Add an Animation Event](https://docs.unity3d.com/6000.0/Documentation/Manual/script-AnimationWindowEvent.html): callback tại vị trí clip; quyền sở hữu nghiệp vụ vẫn cần do dự án định nghĩa.
5. [Unity 6.0 — Collision.relativeVelocity](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/Collision-relativeVelocity.html): dữ kiện vận tốc tương đối, cần diễn giải đúng hướng/đơn vị khi tạo cue tiếp xúc.
6. [Godot — AudioStreamPlayer](https://docs.godotengine.org/en/stable/classes/class_audiostreamplayer.html): player không định vị, play/stop và giới hạn ý nghĩa của tín hiệu finished.
7. [Godot — Sync the gameplay with audio and music](https://docs.godotengine.org/en/stable/tutorials/audio/sync_with_audio.html): các đồng hồ và độ trễ của đường âm thanh/hình ảnh; kiểm tra cảnh báo phiên bản của trang trước khi tích hợp.
