# Quản lý phiên bản điều khoản theo khoảng thời gian có hiệu lực

> Phiên bản mới nhất trong kho tài liệu không nhất thiết là phiên bản áp dụng cho một sự kiện bảo hiểm. Một quyết định phải nối được đúng hợp đồng, người được bảo hiểm, quyền lợi và mốc thời gian với bộ điều khoản có hiệu lực, đồng thời giữ lại bằng chứng về những gì hệ thống đã biết lúc ra quyết định.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt thời gian có hiệu lực nghiệp vụ với thời gian ban hành, chấp thuận, nhập liệu và giải quyết hồ sơ.
- Lập bảng phiên bản theo phạm vi áp dụng và biểu diễn biên thời gian không chồng lấn, không bỏ sót ngoài chủ đích.
- Xác định bộ điều khoản cho một sự kiện, kể cả khi hồ sơ đến muộn hoặc sửa đổi chỉ tác động một phần hợp đồng.
- Đặc tả việc ghi nhận muộn, sửa sai và điều chỉnh có hiệu lực quá khứ mà không xóa dấu vết quyết định trước.
- Kiểm tra hồ sơ bổ sung, yêu cầu trùng và nhiều hồ sơ cùng sử dụng hạn mức khi sự kiện thuộc các phiên bản khác nhau.
- Xây dựng dữ liệu kiểm thử cho ngày chuyển tiếp, khoảng trống, chồng lấn, tái tục và ngày sự kiện chưa đủ chứng cứ.

Bài phục vụ phân tích nghiệp vụ bảo hiểm, không hướng dẫn giải quyết một hợp đồng thật. Các mã, điều khoản, ngày năm 2027 và số tiền trong ví dụ đều giả định. Khi triển khai, căn cứ là bộ hợp đồng, sửa đổi được chấp thuận và yêu cầu pháp lý áp dụng cho chính sản phẩm; không lấy giả định của bài thay cho những căn cứ đó.

## 1. Một phiên bản cần trả lời nhiều hơn câu hỏi “bản số mấy?”

### 1.1. Mã phiên bản không tự xác định quyền áp dụng

Các tên V1, V2 hoặc 2027.07 giúp nhận diện nội dung, nhưng chưa nói được nội dung áp dụng cho ai. Hai hợp đồng cùng tên sản phẩm có thể được phát hành theo hai thế hệ quy tắc. Trong một hợp đồng, quyền lợi bổ sung có thể bắt đầu sau sản phẩm chính; một xác nhận chỉ thay đổi phần bảo vệ của một người.

Một bản ghi phiên bản cần trả lời:

| Câu hỏi | Thông tin cần xác định |
|---|---|
| Nội dung nào? | Định danh bản quy tắc, điều khoản riêng hoặc sửa đổi và bản nguồn có thể mở lại |
| Cho ai hoặc cái gì? | Hợp đồng, người hay đối tượng được bảo hiểm, quyền lợi, kế hoạch và phạm vi liên quan |
| Trong khoảng nào? | Mốc đầu, mốc cuối, cách hiểu biên và múi giờ hoặc lịch nghiệp vụ |
| Được chọn theo ngày nào? | Mốc xác định trong điều khoản: sự kiện, tham gia, tái tục hoặc mốc khác có căn cứ |
| Có thẩm quyền chưa? | Dự thảo, chấp thuận, hủy trước hiệu lực hoặc sửa sai được phê duyệt |
| Sửa phần nào? | Nội dung thêm, thay, bỏ; phần còn giữ nguyên và quan hệ với bản trước |
| Hệ thống biết từ khi nào? | Thời gian nhận được nguồn, ghi nhận và sửa bản ghi |
| Vì sao có bản này? | Hồ sơ thay đổi, căn cứ, người phê duyệt và điều kiện chuyển tiếp |

Không suy rằng tập tin tải về sau luôn thay thế tập tin trước. AIA Việt Nam có thông báo sửa nội dung điều khoản với danh sách sản phẩm và mốc áp dụng cụ thể. Ví dụ này cho thấy cần quản lý cả phạm vi lẫn thời gian, không đủ để kết luận một hợp đồng bất kỳ tự đổi điều khoản. [Thông báo điều chỉnh của AIA Việt Nam](https://www.aia.com.vn/vi/ve-chung-toi/truyen-thong/thong-bao/thong-bao-dieu-chinh-quy-tac-dieu-khoan-spbh.html).

### 1.2. Tách các lớp đang bị gộp vào một cột phiên bản

| Lớp | Ý nghĩa thời gian | Không nên suy ra |
|---|---|---|
| Danh mục sản phẩm | Khi nào cung cấp cấu hình nào cho giao dịch mới | Đóng bán là mất hiệu lực mọi hợp đồng đã phát hành |
| Bộ quy tắc chuẩn | Nội dung và phạm vi của một thế hệ quy tắc | Hợp đồng hiện hữu luôn theo bản chuẩn mới nhất |
| Cấu hình hợp đồng đã chấp thuận | Cam kết cụ thể và các sửa đổi | Yêu cầu đang chờ đã tạo quyền lợi mới |
| Tư cách từng người hoặc đối tượng | Ai được bảo vệ, trong khoảng nào | Có tên hiện tại thì mọi sự kiện cũ đều được bảo vệ |
| Điều khoản riêng của quyền lợi | Phần nào được sửa, cho sự kiện/giao dịch nào | Đổi một quyền lợi làm đổi toàn bộ hợp đồng |
| Sổ hạn mức và kỳ sử dụng | Khoản đã dùng, đang phân bổ trong đúng nhóm/kỳ | Mỗi phiên bản điều khoản tạo một quỹ tiền mới |

Các lớp này liên quan nhưng không có cùng vòng đời. Bản đồ phiên bản của một quyền lợi cần dẫn tới bộ nguồn và lịch sử tư cách, không chỉ một trường phiên bản sản phẩm hiện tại.

### 1.3. Bộ áp dụng có thể hợp thành từ nhiều nguồn

NAIC giải thích endorsement/rider là sửa đổi hợp đồng hiện hữu và có thể được phát hành ở nhiều giai đoạn. Điều này hỗ trợ cách đọc phần sửa cùng bản gốc. Nguồn thuộc bối cảnh Hoa Kỳ, không tạo quy tắc ưu tiên pháp lý mặc định tại Việt Nam. [NAIC: Insurance Endorsement or Rider](https://content.naic.org/article/consumer-insight-what-insurance-endorsement-or-rider).

Ví dụ bộ nguồn cho MED của Lan:

```text
Bản quy tắc cơ sở BL1
+ Giấy chứng nhận HD-VT-27
+ Danh sách người được bảo hiểm: Lan
+ E02: chỉ thay ba quy tắc của MED từ 01/07/2027
= Bộ quyết định MED-V2 đã được giải quan hệ nguồn
```

MED-V2 là nhãn kết quả ghép nguồn, không có nghĩa BL1 bị xóa. Quyền lợi không thuộc E02 vẫn giữ nguồn tương ứng. Nếu quan hệ hai nguồn chưa rõ, kết quả phải là “cần xác nhận cách áp dụng”, không phải “bản có số lớn nhất thắng”.

## 2. Tách các đồng hồ trước khi thiết kế khoảng hiệu lực

### 2.1. Nhiều ngày khác nhau trong cùng một thay đổi

| Mốc | Câu hỏi trả lời | Ví dụ giả định |
|---|---|---|
| Đề nghị | Khách hàng đề nghị khi nào? | 18/06 |
| Soạn hoặc ban hành | Tài liệu được tạo khi nào? | 20/06 |
| Chấp thuận | Thẩm quyền phù hợp đã chấp thuận khi nào? | 25/06 |
| Bắt đầu hiệu lực | Thay đổi áp dụng từ khi nào, với điều kiện gì? | 01/07 |
| Nhận/ghi nhận trên hệ thống | Dữ liệu vào công cụ khi nào? | 03/07 |
| Sự kiện | Tình huống được xác định xảy ra khi nào? | 30/06 hoặc 01/07 |
| Tiếp nhận hồ sơ | Khách hàng gửi yêu cầu chi trả khi nào? | 05/07 |
| Bổ sung | Bằng chứng mới đến khi nào? | 20/07 |
| Quyết định/thanh toán | Xét quyền lợi và thực hiện tiền khi nào? | Các mốc vận hành riêng |

Không lấy ngày cuối bảng thay ngày đầu hiệu lực. “Đã chấp thuận 25/06” không đồng nghĩa áp dụng từ 25/06 nếu nguồn ghi bắt đầu 01/07.

### 2.2. Hiệu lực nghiệp vụ khác thời gian ghi nhận

**Hiệu lực nghiệp vụ** trả lời: tại thời điểm đang xét, thỏa thuận nào áp dụng? **Thời gian ghi nhận** trả lời: tại một thời điểm quá khứ, hệ thống giữ thông tin gì về thỏa thuận đó?

E02 có hiệu lực 01/07 nhưng nhập 03/07. Ngày 04/07, sau khi xác minh nguồn, tra sự kiện 01/07 phải xét E02 theo phạm vi thật. Tra dữ liệu hệ thống từng biết ngày 02/07 lại là câu hỏi kiểm toán khác. Kết quả kiểm toán có thể chỉ ra dữ liệu cũ, không tự chứng minh quyết định khi đó đúng điều khoản.

Microsoft mô tả bảng temporal dạng system-versioned theo dõi lịch sử dữ liệu bằng thời gian giao dịch của hệ quản trị. Lịch sử kỹ thuật vì vậy không tự cung cấp khoảng hiệu lực hợp đồng do nghiệp vụ xác nhận. Đây là nhận định thiết kế từ hai ý nghĩa thời gian, không phải yêu cầu chọn SQL Server. [Microsoft Learn: Temporal tables](https://learn.microsoft.com/en-us/sql/relational-databases/tables/temporal/overview?view=sql-server-ver17).

Mô hình khái niệm có thể đặt tên riêng:

```text
effective_from / effective_to: khoảng áp dụng nghiệp vụ đã xác nhận
recorded_from / recorded_to: khoảng bản ghi được hệ thống ghi nhận
approved_at: mốc chấp thuận và căn cứ thẩm quyền
source_id: định danh tài liệu làm căn cứ
```

Tên trường do nhóm thiết kế. Không dùng một tên giống “ValidFrom” trong công nghệ làm bằng chứng đó là ngày có hiệu lực bảo hiểm.

### 2.3. Mốc chọn phải có căn cứ của quyền lợi

Khi đặc tả quyết định quyền lợi trong bài, cần dùng phiên bản tại ngày xảy ra sự kiện để xác định phạm vi, khấu trừ, giới hạn và cách tính. Tuy vậy, phải định nghĩa **sự kiện nào, thời điểm nào**: ngày tai nạn, khởi phát được xác minh, đợt điều trị hay khái niệm cụ thể trong hợp đồng.

Nếu sản phẩm còn kiểm tra thời điểm thông báo, yêu cầu, tham gia hoặc tái tục, ghi những kiểm tra đó thành điều kiện riêng có nguồn. Không giản lược mọi loại bảo hiểm về một trường ngày, cũng không bỏ điều kiện khác chỉ vì đã chọn được bản cho ngày sự kiện.

Một đợt nằm viện qua ngày chuyển tiếp có thể xét theo sự kiện hoặc theo dịch vụ/ngày điều trị, tùy quy tắc. Chưa có nguồn thì không tự chia tiền ở nửa đêm bằng thuật toán chung.

## 3. Biểu diễn khoảng hiệu lực để mốc biên chỉ có một nghĩa

### 3.1. Chốt quy ước biên và lịch nghiệp vụ

Mọi ngày giờ trong ví dụ dùng Asia/Ho_Chi_Minh, UTC+07:00. Bài dùng khoảng **bao gồm đầu, không bao gồm cuối**, ký hiệu [từ, đến). Đây là quy ước biểu diễn, không phải quy định pháp luật chung.

```text
MED-V1: [01/01/2027 00:00, 01/07/2027 00:00)
MED-V2: [01/07/2027 00:00, 01/01/2028 00:00)

Điều kiện chọn:
  effective_from <= thời_điểm_sự_kiện < effective_to
```

Đúng 00:00 ngày 01/07 chỉ chọn V2. Không cho V1 kết thúc “01/07, có bao gồm” đồng thời V2 bắt đầu “01/07, có bao gồm”, vì sẽ có hai ứng viên tại biên.

| Sự kiện giả định | Kết quả |
|---|---|
| 31/12/2026 23:59 | Ngoài khoảng tham gia khai báo; không tự kéo dài V1 |
| 01/01/2027 00:00 | MED-V1 |
| 30/06/2027 23:50 | MED-V1 |
| 01/07/2027 00:00 | MED-V2 |
| 31/12/2027 23:59 | MED-V2 |
| 01/01/2028 00:00 | Không chọn từ hai dòng kỳ 2027; cần kiểm tra kỳ sau |

Nếu nguồn chỉ ghi ngày, phải chốt cách diễn giải và mức chính xác cần thiết. Không thêm một giờ giả để biến sự kiện chưa rõ ngày thành đủ căn cứ. Khi lưu UTC, vẫn giữ múi giờ và quy ước nghiệp vụ để giải thích kết quả.

### 3.2. Khoảng trống khác với không có bảo hiểm

Giả sử V1 kết thúc 01/07 nhưng V2 bắt đầu 02/07. Khoảng 01/07 chưa có ánh xạ. Có thể:

1. Nhập thiếu mốc hoặc bỏ sót sửa đổi.
2. Thật sự có gián đoạn bảo vệ đã được xác nhận.
3. Đang dùng nhầm lịch bán mới làm lịch hợp đồng.

Không tự kéo dài V1, kéo sớm V2 hoặc từ chối chỉ từ khoảng trống trong dữ liệu. Cần xác minh nguyên nhân, tách lỗi dữ liệu khỏi trạng thái bảo vệ đã có căn cứ.

Một năm nhuận, quy tắc đếm ngày hoặc ngày hết hạn ghi “đến hết” cũng phải được diễn giải thống nhất. Không tự cắt một ngày vì độ chính xác của trường dữ liệu khác cách viết trong nguồn.

### 3.3. Chồng lấn phải xét đúng lớp và khóa

BL1 và E02 có thể cùng tồn tại vì E02 sửa một phần BL1. Ngược lại, hai bản cùng tự nhận là cấu hình MED cuối cùng của Lan tại một thời điểm là xung đột nếu chưa giải được quan hệ.

| Tình huống | Cách phân tích |
|---|---|
| Hai quyền lợi hoặc hai người khác nhau cùng thời gian | Có thể bình thường; không bỏ khóa phân biệt |
| Bản gốc và sửa đổi một phần | Giải quan hệ nguồn, giữ phần không bị sửa |
| Hai bản kết quả cùng phạm vi, chưa rõ thay thế | Chặn tự động chọn, chuyển xác minh |
| Bản ghi cũ và bản sửa sai cùng khoảng hiệu lực | Xét trục ghi nhận và mục đích truy vấn |
| Bản tương lai đã chấp thuận và bản hiện hành | Có thể bình thường nếu không lấn khoảng áp dụng |

Câu hỏi kiểm tra là: ở lớp **kết quả đã giải quan hệ**, cùng phạm vi và cùng góc nhìn ghi nhận, có đúng một cấu hình cho mốc cần xét không? Không chỉ hỏi “có hai tài liệu trùng ngày không?”

### 3.4. Hết hiệu lực không đồng nghĩa xóa lịch sử

Một bản không còn áp dụng cho sự kiện mới vẫn có thể cần để giải quyết hồ sơ cũ, khiếu nại hoặc bổ sung. Cờ “đã ngừng dùng” phải nói rõ ngừng chọn cho giao dịch nào.

Tái tục có thể tạo kỳ mới theo điều kiện đã xác nhận. Không vì xuất hiện kỳ mới mà xóa bản kỳ cũ hoặc chuyển hồ sơ sự kiện cũ sang hạn mức kỳ mới. Quan hệ giữa các kỳ và bộ nguồn là thông tin cần lưu, không phải phép suy từ số hợp đồng giống nhau.

## 4. Quy trình tạo, sử dụng và sửa phiên bản có kiểm soát

### 4.1. Từ đề nghị đến cấu hình được áp dụng

```mermaid
flowchart TD
    A["Nhận nguồn thay đổi và phạm vi"] --> B["Xác minh chấp thuận và ngày hiệu lực"]
    B --> C["So sánh phần thêm, thay, bỏ với bản trước"]
    C --> D["Lập lịch theo hợp đồng, người và quyền lợi"]
    D --> E{"Biên thời gian và quan hệ nguồn đã rõ?"}
    E -->|"Chưa"| F["Giữ vấn đề cần xác minh, không tự kích hoạt"]
    F --> B
    E -->|"Rồi"| G["Phê duyệt cấu hình và bàn giao"]
    G --> H["Tra sự kiện và tư cách được bảo vệ"]
    H --> I["Chốt bộ nguồn, đọc đúng sổ hạn mức"]
    I --> J["Lưu quyết định, phiên bản và bằng chứng"]
    J --> K["Bổ sung, đối soát hoặc điều chỉnh có dấu vết"]
```

Ngày hiệu lực trong tương lai không làm dự thảo thành bản chấp thuận. Một bản đã chấp thuận cho tương lai cần sẵn sàng đúng mốc, nhưng không tác động sớm tới sự kiện cũ.

Tách trạng thái quản trị và kết quả hiệu lực: “đã chấp thuận” là trạng thái hồ sơ thay đổi; “áp dụng tại thời điểm t” là kết quả xét phạm vi, thời gian và điều kiện. Một cờ active không đủ để tra lịch sử.

### 4.2. Chọn phiên bản chưa phải hoàn tất tính tiền

Trình tự tham khảo:

1. Xác minh hợp đồng, người/đối tượng và sự kiện.
2. Xác định mốc chọn theo quyền lợi.
3. Tra tư cách tham gia và bộ nguồn, gồm sửa đổi được chấp thuận.
4. Phát hiện thiếu ánh xạ, xung đột và chứng cứ chưa đủ.
5. Giải phạm vi, cách tính, khấu trừ, giới hạn và người nhận.
6. Liên kết chứng từ với sự kiện/hồ sơ gốc; kiểm dữ liệu đã tính.
7. Xác định khóa hạn mức, kỳ, số đã chi và phân bổ của hồ sơ khác.
8. Lập quyết định có giải thích; thực hiện phê duyệt và thanh toán theo luồng phù hợp.
9. Lưu nguồn và dữ kiện đã dùng để truy nguyên.

Ảnh chụp điều khoản tại quyết định không thay sổ hạn mức hiện tại khi có bổ sung. Điều khoản theo sự kiện có thể giữ nguyên, còn chứng cứ và số dư đã đổi. Đọc đúng cả hai lịch sử thay vì đóng băng tất cả tại lần xét đầu.

### 4.3. Ghi nhận muộn và sửa sai

E02 nhập 03/07 nhưng nguồn xác nhận hiệu lực 01/07: lưu cả hai mốc. Giao dịch xử lý khi dữ liệu chưa cập nhật cần được nhận diện để đánh giá, không chỉ sửa màn hình hiện tại rồi coi mọi việc đã đúng.

Cần biết:

- Hợp đồng, quyền lợi và sự kiện nào bị ảnh hưởng.
- Quyết định nào đã dùng bộ nguồn khác kết quả xác minh hiện nay.
- Đã phê duyệt, giữ chỗ, trả tiền hoặc thông báo gì.
- Ai có thẩm quyền điều chỉnh và cách xử lý chênh lệch.
- Phần nào chỉ sửa dữ liệu, phần nào ảnh hưởng nghĩa vụ.

Không tự chi thêm hoặc thu hồi tiền chỉ vì tìm thấy khác biệt phiên bản. Đây là đặc tả phát hiện và chuyển xử lý; hành động thật cần căn cứ và thẩm quyền phù hợp.

**Sửa sai ghi nhận:** nguồn ghi 01/07 nhưng nhập 02/07. Điều chỉnh theo nguồn và giữ lịch sử.

**Thay đổi thỏa thuận có hiệu lực quá khứ:** hồ sơ mới được chấp thuận để tác động từ mốc trước ngày chấp thuận. Không coi đây là sửa lỗi nhập liệu; phải xác minh tính hợp lệ, phạm vi và quan hệ nguồn.

Không xóa quyết định gốc hoặc sửa số tiền đã trả như thể từ đầu hệ thống đã biết thông tin mới. Kết quả điều chỉnh cần liên kết quyết định cũ và nêu chênh lệch. Nếu tổng mới nhỏ hơn số đã trả, không tự biến số âm thành lệnh thu tiền; cần luồng sai lệch riêng.

## 5. Ví dụ hoàn chỉnh: nhận hồ sơ sau ngày đổi nhưng sự kiện thuộc bản cũ

### 5.1. Dữ kiện sản phẩm giả định

Đơn vị tiền ở mục 5 là **triệu đồng**. HD-VT-27 có kỳ [01/01/2027, 01/01/2028). Minh là bên mua; Lan là người được bảo hiểm và người nhận hoàn trả MED. Thu được chỉ định cho quyền lợi tử vong khác, không tự nhận MED.

Mọi điều kiện phạm vi và chứng từ được gọi là “đã xác minh” trong phép tính đã đủ căn cứ theo giả định. Không có loại trừ, đồng chi trả hoặc phối hợp quyền lợi ngoài dữ kiện đề.

| Thuộc tính MED | MED-V1 | MED-V2 |
|---|---:|---:|
| Sự kiện của Lan trong khoảng | [01/01, 01/07) năm 2027 | [01/07/2027, 01/01/2028) |
| Khấu trừ một sự kiện | 1 | 2 |
| Doanh nghiệp trả sau khấu trừ | 100% | 80% |
| Trần một sự kiện | 40 | 60 |
| Hạn mức năm chung MED và SURG của Lan | 100 | 100 |
| Khóa sổ | HD-VT-27 + Lan + NHOM-YTE + kỳ 2027 | Cùng khóa, không tạo quỹ mới |

Nguồn giả định đã xác nhận:

- BL1 và giấy chứng nhận quy định cấu hình ban đầu, người tham gia và kỳ.
- E02 chấp thuận 25/06, hiệu lực 00:00 ngày 01/07, không hồi tố; hệ thống ghi nhận 03/07.
- E02 chỉ thay khấu trừ, tỷ lệ và trần sự kiện MED. SURG và nội dung khác không tự đổi.
- Hạn mức năm 100 không nạp lại khi đổi phiên bản. MED/SURG cùng trừ vào sổ trên.
- Bổ sung cho cùng sự kiện thì cộng chi phí hợp lệ, trừ khấu trừ một lần, tính tổng rồi lấy chênh lệch so với chính hồ sơ đã chi.
- Phân bổ được phê duyệt cho hồ sơ khác giảm khả dụng. Chuyển giữ chỗ sang đã chi không tính cả hai lần; giải phóng cần quyết định và dấu vết hợp lệ.

Các cơ chế và thứ tự tính chỉ dùng cho ca này, không phải công thức chung của mọi sản phẩm.

### 5.2. Bảng nguồn và thời gian

| Bộ áp dụng | Phạm vi | Hiệu lực nghiệp vụ | Ghi nhận trên hệ thống | Nguồn |
|---|---|---|---|---|
| MED-V1 | MED/Lan/HD-VT-27 | [01/01, 01/07) năm 2027 | Bản nền có từ phát hành; mốc đóng 01/07 được biết khi nhập E02 | BL1 + giấy chứng nhận + biên E02 |
| MED-V2 | Cùng phạm vi MED | [01/07/2027, 01/01/2028) | Từ 03/07 khi nhận E02 đã chấp thuận | BL1 giữ phần không đổi + E02 |

Cột ghi nhận không kéo hiệu lực V1 tới 03/07. Nó giải thích độ trễ dữ liệu, còn lịch nghiệp vụ đã xác minh chuyển tại 01/07.

```text
Hồ sơ: HS-A
Hợp đồng/người/quyền lợi: HD-VT-27 / Lan / MED
Sự kiện đã xác minh: 30/06/2027 23:50, UTC+07:00
Tiếp nhận: 05/07/2027
Bộ áp dụng: MED-V1
Nguồn: BL1 + giấy chứng nhận; đã xem E02 nhưng không hồi tố
Khấu trừ: 1/sự kiện; tỷ lệ doanh nghiệp 100%; trần sự kiện 40
Khóa sổ: HD-VT-27 + Lan + NHOM-YTE + kỳ 2027
Người nhận MED: Lan, theo dữ kiện đã kiểm tra
```

Ngày nhận 05/07 không đưa A sang V2. Minh có thể nộp nhưng không mặc nhiên nhận tiền; Thu cũng không thay Lan chỉ vì là người thụ hưởng quyền lợi khác.

### 5.3. Lần xét đầu HS-A

Chi phí hợp lệ A = **26**. Hồ sơ khác trong NHOM-YTE đã chi **60**. Không có giữ chỗ khác.

```text
Sau khấu trừ = max(26 - 1, 0) = 25
Theo tỷ lệ V1 = 25 × 100% = 25
Trần sự kiện = 40
Khả dụng năm = 100 - 60 = 40
Duyệt A = min(25, 40, 40) = 25
```

Giả sử đã chi đúng 25 cho Lan. Sổ năm đã chi **85**, còn **15**. Không mở sổ V2 vì thanh toán tháng 7.

Chọn nhầm V2 sẽ tính (26 - 2) × 80% = **19,2**, sai quyền lợi sự kiện cũ. Trần V2 cao hơn không có nghĩa dùng V2 luôn được nhiều tiền hơn.

### 5.4. Nhánh chính: A bổ sung khi không có hồ sơ cạnh tranh

Ngày 20/07, chứng từ mới thuộc cùng sự kiện A, không trùng, tăng chi phí hợp lệ **10**, tổng từ 26 thành **36**. Trong **nhánh này**, không có sử dụng hay phân bổ mới từ hồ sơ khác sau lần đầu.

```text
Chi phí cộng dồn A = 26 + 10 = 36
Sau khấu trừ một lần = max(36 - 1, 0) = 35
Theo tỷ lệ và trần sự kiện = min(35 × 100%, 40) = 35
Phần hạn mức dành cho toàn bộ A = 100 - 60 = 40
Tổng quyền lợi A = min(35, 40) = 35
Đã chi chính A = 25
Chi bổ sung = 35 - 25 = 10
```

Sử dụng năm sau chi thêm = **60 + 25 + 10 = 95**, còn **5**. Không trừ khấu trừ mới và không dùng V2 riêng cho 10 bổ sung.

Không lấy 15 còn sau lần chi đầu làm trần tổng A rồi trừ tiếp 25. Số dư 15 đã phản ánh khoản A = 25; cách đó trừ tác động của A hai lần. Phải thống nhất cách tính tổng quyền lợi và cách lấy chênh lệch.

### 5.5. Nhánh độc lập: B giữ chỗ trước lúc A bổ sung

**Không cộng nhánh này vào nhánh chính.** Bắt đầu lại sau chi đầu A: hồ sơ khác chi 60, A chi 25, chưa chi bổ sung.

B là sự kiện khác ngày **10/07/2027**, cùng Lan và sổ NHOM-YTE. Chi phí hợp lệ **12**, đã đủ và được phê duyệt V2 trước bổ sung A. Theo thứ tự phân bổ được chấp thuận trong giả định:

```text
B theo V2 = min(max(12 - 2, 0) × 80%, 60) = 8
Khả dụng trước B = 100 - 60 - 25 = 15
Phân bổ B = min(8, 15) = 8
Khả dụng sau B = 100 - 60 - 25 - 8 = 7
```

Khi A bổ sung, bộ điều khoản vẫn V1 nhưng phải xét phân bổ B:

```text
A theo chi phí cộng dồn và trần sự kiện = 35
Phần hạn mức dành cho toàn bộ A = 100 - 60 - 8 = 32
Tổng A có thể cấp ở trạng thái này = min(35, 32) = 32
Đã chi A = 25
Phần bổ sung có thể duyệt = 32 - 25 = 7
```

| Thành phần sau chi thêm A = 7 | Đã chi | Đang phân bổ |
|---|---:|---:|
| Hồ sơ khác | 60 | 0 |
| A lũy kế | 32 | 0 |
| B | 0 | 8 |
| Tổng | 92 | 8 |
| Khả dụng | 0 | Không mở quỹ theo phiên bản |

Chênh lệch **3** giữa A theo quyền lợi 35 và được cấp 32 cần giải thích bằng giới hạn chung. Có được chờ hoặc tái xét như thế nào phải theo quy tắc; không tự hứa 3 sẽ được trả sau.

Nếu sau đó quyết định hợp lệ loại B và giải phóng đủ 8, xem lại A theo quy trình giả định: A có thể tăng 32 lên 35, thêm **3**, sổ còn **5**. Không cấp lại toàn bộ 35, không tăng hạn mức 100 thành 108.

Nếu B được thanh toán 8, chuyển giữ 8 thành đã chi 8, tổng vẫn 100. Gửi lại cùng lệnh không chi thêm 8, không giảm sổ lần nữa. Nếu chứng từ bổ sung A thực chất là bản chụp lại đã tính, chi phí cộng dồn không tăng; cần kiểm người, sự kiện và định danh chứng từ, không chỉ tên tập tin.

### 5.6. Biên chuyển tiếp và bằng chứng mới

Ca C độc lập, chi phí hợp lệ 12 và không vướng hạn mức:

| Ngày sự kiện xác minh | Bộ | Số trước hạn mức năm |
|---|---|---:|
| 30/06/2027 23:50 | V1 | min(12 - 1, 40) = 11 |
| 01/07/2027 00:00 | V2 | min((12 - 2) × 80%, 60) = 8 |

Không lấy ngày nhận hay giờ máy chủ để phá hòa. Nếu chứng cứ sửa ngày sự kiện qua biên, giữ lịch sử dữ kiện và quyết định, xác minh thẩm quyền rồi lập điều chỉnh. Chưa xác định được trước/sau biên thì ghi thiếu căn cứ, không chọn bản ít chi hơn hoặc có lợi hơn theo cảm tính.

Ca E03 sau đây cũng **độc lập**: một sửa đổi hợp lệ mới thay tỷ lệ V2 từ 80% thành 90% cho cùng phạm vi từ 01/07, có căn cứ hồi tố rõ. Với chi phí 12, nếu đủ hạn mức, tổng mới **9**, khác 8 trước đó **1**. Cần quyết định chênh lệch có truy nguyên, không sửa giao dịch đã trả 8 thành 9 trong lịch sử. Không cộng E03 vào bảng A/B nếu chưa lập lại đầy đủ dữ kiện của nhánh.

### 5.7. Điểm phân tích rút ra

1. Ngày sự kiện chọn thỏa thuận trong ca; ngày nhận/bổ sung là mốc vận hành, không tự đổi bản.
2. E02 sửa MED, không tự sửa SURG hoặc quyền lợi tử vong.
3. Điều khoản cũ và sổ hiện cập nhật có thể cùng cần cho bổ sung. Giữ bản không có nghĩa bỏ phân bổ mới.
4. Mã công thức không phải khóa sinh quỹ. Cùng nhóm/kỳ phải kiểm tổng dù hai sự kiện dùng hai bản.
5. Quyền hưởng, quyền nộp và quyền nhận riêng biệt; công thức đổi không tự đổi vai trò.
6. Ghi nhận muộn, sửa dữ kiện sự kiện và thay thỏa thuận hồi tố cần dấu vết nhưng khác căn cứ xử lý.


### 5.8. Sản phẩm bàn giao: bộ tiêu chí nghiệm thu lịch phiên bản

Bảng này chuyển các dữ kiện đã chốt thành kết quả kiểm chứng được cho người đặc tả và người nghiệm thu. Tiền vẫn là triệu đồng. VT-04 dùng nhánh chính; VT-06 bắt đầu lại sau lần chi đầu A; VT-07 và VT-08 là hai hướng tiếp theo khác nhau của nhánh B, không cộng hai hướng vào cùng một sổ. Các ca biên C và E03 vẫn độc lập như mục 5.6.

| Mã | Given — Cho trước | When — Khi | Then — Kết quả và bằng chứng đạt |
|---|---|---|---|
| VT-01 | A có sự kiện 30/06/2027 23:50; nhận 05/07; chi phí 26; hồ sơ khác đã chi 60, không giữ chỗ | Chọn nguồn và xét lần đầu | Dùng MED-V1: khấu trừ 1, tỷ lệ 100%, trần 40; duyệt 25 cho Lan. Bản ghi quyết định dẫn BL1, giấy chứng nhận và E02 không hồi tố; không dùng ngày nhận để chọn V2 hoặc tự trả cho Minh/Thu. |
| VT-02 | Ca C độc lập có chi phí 12, đủ phạm vi và hạn mức; hai khoảng dùng quy ước [từ, đến) | Thử sự kiện ngay trước biên và đúng 01/07/2027 00:00 theo UTC+07:00 | Trước biên dùng V1, số theo sự kiện 11; đúng biên chỉ chọn V2, số 8. Không chọn đồng thời hai bản hoặc tạo một khoảng thiếu bảo vệ từ lỗi so sánh biên. |
| VT-03 | E02 chỉ sửa khấu trừ, tỷ lệ và trần sự kiện MED; MED/SURG vẫn chung sổ năm 100 | Áp E02 vào cấu hình hợp đồng từ 01/07 | MED kế thừa phần không bị sửa và nhận ba thay đổi; SURG giữ nguồn tương ứng. Không tạo một quỹ năm 100 mới cho MED-V2, không thay toàn bộ hợp đồng. |
| VT-04 | Nhánh chính: A đã chi 25, hồ sơ khác chi 60; bổ sung hợp lệ tăng chi phí A từ 26 lên 36; không phát sinh sử dụng khác | Xét chứng từ mới ngày 20/07 | Vẫn V1 và một khấu trừ: tổng A 35, chi thêm 10. Tổng sử dụng năm 95, còn 5; quyết định bổ sung liên kết A và khoản đã chi 25, không dùng số dư 15 làm trần tổng rồi trừ 25 lần nữa. |
| VT-05 | Một chứng từ A đã được kiểm tra và tính vào tổng chi phí được gửi lại qua kênh khác | Đối chiếu người, sự kiện, định danh chứng từ và lịch sử sử dụng | Liên kết lần gửi với hồ sơ gốc; không tăng chi phí, không tạo sự kiện/khấu trừ/quỹ mới. Lưu dấu vết tiếp nhận nhưng không sinh quyết định chi bổ sung chỉ do đổi tập tin hoặc kênh. |
| VT-06 | Nhánh cạnh tranh: hồ sơ khác chi 60, A chi 25; B sự kiện 10/07 có chi phí 12, được phân bổ 8 theo V2 trước khi A bổ sung | A tăng tổng chi phí lên 36 | Điều khoản A vẫn V1 nhưng phải trừ phân bổ B khi kiểm sổ: tổng A cấp được 32, chi thêm 7. Sổ có 92 đã chi và 8 đang giữ, khả dụng 0; ghi riêng chênh 3 do tổng năm, không tự hứa sẽ trả sau. |
| VT-07 | Tiếp từ VT-06; B chưa thanh toán và có quyết định hợp lệ giải phóng đủ 8 | Tái xét A theo quy trình giả định | Giải phóng B có dấu vết, không tăng trần năm. A có thể tăng từ 32 lên 35, chỉ chi thêm 3; tổng đã chi 95 và khả dụng 5 sau khi hoàn tất, không chi lại toàn bộ 35. |
| VT-08 | Hướng khác từ VT-06: B được thực hiện thanh toán đúng 8 theo quyết định đã phân bổ | Xác nhận thành công rồi nhận lại cùng yêu cầu thanh toán | Chuyển 8 giữ chỗ thành 8 đã chi; tổng sử dụng vẫn 100, không phải 108. Lần gửi lặp được nhận diện theo giao dịch đã thực hiện, không tạo khoản chi hoặc trừ sổ lần thứ hai. |
| VT-09 | E02 có hiệu lực nghiệp vụ 01/07 nhưng được hệ thống ghi nhận 03/07; lịch sử cũ còn lưu | Tra nguồn áp dụng cho sự kiện 01/07 hiện nay và tra dữ liệu đã biết ngày 02/07 | Hai kết quả nêu rõ mục đích và trục thời gian: nguồn đã xác minh áp E02 từ 01/07; ảnh dữ liệu từng biết 02/07 có thể chưa có E02. Không dời ngày hiệu lực sang ngày nhập hoặc ghi đè quyết định gốc để che độ trễ; giao dịch bị ảnh hưởng được đưa vào đánh giá riêng. |
| VT-10 | Ca E03 độc lập: thay tỷ lệ V2 thành 90% từ 01/07 có chấp thuận và căn cứ hồi tố rõ; chi phí 12, đủ hạn mức; trước đó đã chi 8 | Phê duyệt quyết định điều chỉnh sau xác minh | Tổng mới là 9, chênh thêm 1; giữ giao dịch đã chi 8 và liên kết điều chỉnh riêng. Nếu E03 mới là đề nghị chưa được chấp thuận thì không tự thay tỷ lệ hiện áp dụng hoặc phát sinh khoản 1. |

Mỗi ca cần đối chiếu cả kết quả chọn nguồn và kết quả sổ tiền. Một phép tính đúng công thức nhưng mở quỹ mới theo mã phiên bản vẫn không đạt; một lịch khoảng đúng nhưng chọn sai người nhận hoặc xóa quyết định gốc cũng không đạt.

## 6. Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả | Cách sửa |
|---|---|---|
| Lấy bản mới nhất theo ngày tải | Sai sự kiện cũ hoặc nhóm hợp đồng | Chọn theo phạm vi, mốc nghiệp vụ và quan hệ nguồn |
| Dùng ngày tiếp nhận cho mọi quyền lợi | Hồ sơ đến muộn mất căn cứ đúng | Tách sự kiện/tiếp nhận và các điều kiện thời gian riêng |
| Lấy ngày chấp thuận làm ngày hiệu lực | Áp sớm/muộn | Lưu hai mốc độc lập |
| Lịch sử nhập liệu được coi là lịch thỏa thuận | Nhập muộn thành gián đoạn bảo vệ | Tách hiệu lực và ghi nhận, kiểm nguồn |
| Hai khoảng cùng bao gồm biên | Hai bản cùng được chọn | Chốt quy ước và thử đúng mốc |
| Tự lấp khoảng trống bằng bản gần nhất | Che lỗi hoặc tạo phạm vi không có căn cứ | Ghi vấn đề và xác minh nguyên nhân |
| Cấm mọi nguồn chồng nhau | Không diễn đạt sửa đổi từng phần | Tách lớp nguồn với kết quả giải quan hệ |
| Sửa MED rồi thay cả hợp đồng | Mất điều khoản ngoài phạm vi | Ghi phần thêm/thay/bỏ và phần kế thừa |
| Mỗi bản tạo quỹ hạn mức mới | Vượt tổng cam kết | Tách công thức với khóa sổ/kỳ |
| Bổ sung dùng bản mới hoặc tạo sự kiện mới | Trừ lặp, sai trần, chi trùng | Gắn hồ sơ gốc sau xác minh, tính tổng và chênh lệch |
| Đóng băng số dư lần đầu | Bỏ phân bổ hồ sơ khác | Đọc sổ đúng thời điểm tái xét |
| Sửa trực tiếp tiền đã trả | Mất kiểm toán và đối soát | Giữ gốc, tạo quyết định/giao dịch điều chỉnh |
| Hủy trước hiệu lực bị coi như hết hiệu lực sau áp dụng | Dùng bản chưa từng có hiệu lực | Tách trạng thái và khoảng thực tế |
| Dùng múi giờ máy chủ mặc định | Sai sự kiện sát biên | Giữ lịch nghiệp vụ và thử chuyển múi giờ |

Cảnh báo xung đột cần chứa khóa đối tượng, thời điểm, nguồn và bằng chứng cần xác minh. Không buộc nhân viên chọn tùy ý một bản để qua màn hình.

## 7. Bài thực hành

Bốn ca **độc lập**, không cộng số dư. Tiền tính bằng triệu đồng. Ngoài các vấn đề được nêu, phạm vi, người nhận và chứng từ đã đủ căn cứ.

### Bài 1. Lập lịch có biên và phạm vi

Hợp đồng H có cả MED và SURG của Lan trong [01/01/2027, 01/01/2028). Nền K1 từ đầu kỳ. K2 chấp thuận 20/06, hiệu lực 00:00 ngày 01/07 cho sự kiện MED của Lan; không hồi tố, không thay SURG. K2 nhập 04/07. Thời điểm theo UTC+07:00.

Lập khoảng MED-V1/V2 và bộ SURG; ghi mốc chấp thuận/nhập riêng. Chọn MED cho sự kiện 30/06 23:59 và 01/07 00:00, đều nhận 05/07. Giải thích không chồng biên và vì sao 04/07 không chọn bản sự kiện.

### Bài 2. Tính bổ sung đúng bản

D có sự kiện 15/06/2027, nhận 10/07. T1: khấu trừ 2/sự kiện, trả 100% sau khấu trừ, trần sự kiện 30, hạn mức năm 80. T2 chỉ cho sự kiện từ 01/07, không hồi tố, khấu trừ 4 và trả 70%. Cùng sổ năm, hồ sơ khác đã chi 40; không giữ chỗ hay sử dụng mới giữa hai lần D.

Chi phí ban đầu D = 22, đã trả đúng. Bổ sung cùng sự kiện, không trùng, tăng chi phí 15. Tính chi đầu, tổng quyền lợi, chi thêm và sử dụng năm. Giải thích không dùng T2, không trừ khấu trừ mới và không trừ tác động khoản đã chi hai lần.

### Bài 3. Hai bản chung một sổ

E/F cùng người/kỳ, hạn mức năm chung 70, hồ sơ khác đã chi 30, không giữ chỗ khác. Thứ tự chấp thuận E trước F.

- E trước mốc chuyển: U1 khấu trừ 1/sự kiện, trả 100%, trần 30; chi phí 26; đã trả đúng.
- F sau mốc chuyển: U2 khấu trừ 2/sự kiện, trả 80%, trần 40; chi phí 22; đủ điều kiện phân bổ, chưa trả.

Tính E, F trước hạn mức, khoản phân bổ F và chênh vì hạn mức chung; tổng đã chi cộng giữ chỗ. Chỉ ra lỗi mở quỹ 70 cho U2 và lỗi tính F bằng U1, mỗi lỗi riêng.

### Bài 4. Phân biệt ba vấn đề thời gian

G có sự kiện 02/07/2027. M2 chấp thuận 25/06, nguồn ghi hiệu lực 01/07 nhưng 05/07 mới nhập; trước đó hệ thống còn M1 mở chưa có mốc cuối. Ngày 10/07 phát hiện nhập M2 nhầm hiệu lực 02/07. Ngày 20/07 có đề nghị M3 muốn thay cách tính từ 01/07, chưa chấp thuận.

Lập bản ghi xử lý: M2 nhập muộn, M2 sai mốc, M3 chưa chấp thuận. Phân biệt “bản cho G theo nguồn hiện nay” và “hệ thống biết gì ngày 03/07”. Nêu ba tiêu chí nghiệm thu bảo toàn quyết định cũ, không kích hoạt M3 và tách hiệu lực/ghi nhận.

<details>
<summary>Gợi ý đối chiếu bài thực hành</summary>

**Bài 1**

| Phạm vi/mốc | Kết quả |
|---|---|
| MED-V1 | [01/01/2027 00:00, 01/07/2027 00:00) |
| MED-V2 | [01/07/2027 00:00, 01/01/2028 00:00) |
| SURG | K1 trong khoảng tham gia xác minh; K2 không sửa |
| Chấp thuận K2 | 20/06, không đồng nhất ngày 01/07 |
| Ghi nhận K2 | 04/07, dùng kiểm toán, không dời hiệu lực |

30/06 23:59 dùng V1; 01/07 00:00 dùng V2. Đầu khoảng được lấy, cuối không lấy nên biên chỉ có một bản. Nhận 05/07 không đổi sự kiện. Nhập muộn cần đánh giá tác động, không kéo V1 tới 04/07.

**Bài 2**

```text
Chi đầu = min(max(22 - 2, 0), 30, 80 - 40) = 20
Chi phí cộng dồn = 22 + 15 = 37
Tổng theo sự kiện = min(max(37 - 2, 0), 30) = 30
Hạn mức dành toàn bộ D = 80 - 40 = 40
Tổng D = min(30, 40) = 30
Chi thêm = 30 - 20 = 10
Sử dụng năm = 40 + 20 + 10 = 70
Còn khả dụng = 10
```

D thuộc T1 theo sự kiện 15/06; T2 không hồi tố. Bổ sung không tăng số sự kiện. Số dư 20 sau trả đầu đã phản ánh D = 20; dùng 20 làm trần tổng rồi trừ 20 tiếp sẽ tính hai lần tác động của chi trước.

**Bài 3**

```text
E = min(26 - 1, 30) = 25
Khả dụng sau E = 70 - 30 - 25 = 15
F trước hạn mức = min((22 - 2) × 80%, 40) = 16
Phân bổ F = min(16, 15) = 15
Chênh vì tổng năm = 16 - 15 = 1
Đã chi cộng giữ chỗ = 30 + 25 + 15 = 70
```

Quỹ U2 riêng bỏ tổng đã sử dụng; U1 cho F là sai công thức sự kiện. Đúng công thức nhưng sai sổ vẫn vượt tổng, đúng sổ nhưng sai công thức vẫn sai quyền lợi. Cách xử lý phần chênh lệch 1 chưa được cấp cần theo quy tắc, không tự hứa chi sau.

**Bài 4**

| Việc | Xử lý cần đặc tả |
|---|---|
| M2 nhập muộn | Giữ hiệu lực 01/07, lưu ghi nhận 05/07, tìm quyết định bị ảnh hưởng |
| M2 nhập nhầm 02/07 | Sửa theo nguồn 01/07, giữ bản trước và dấu vết 10/07; kiểm giao dịch tại biên 01/07 |
| M3 mới đề nghị | Không thay M2 nếu chưa có chấp thuận, phạm vi và hiệu lực hợp lệ |

G thuộc M2 theo nguồn hiện nay. Truy vấn hệ thống 03/07 có thể còn M1; kết quả đó không chứng minh quyết định đúng. Cần đánh giá tác động và quy trình điều chỉnh.

Ba tiêu chí:

1. Khi sửa M2, quyết định gốc dùng M1 ngày 03/07 vẫn mở lại được; điều chỉnh có liên kết/căn cứ riêng.
2. M3 chưa chấp thuận không thay M2 cho G chỉ vì ghi ngày hiệu lực đề nghị 01/07.
3. Tra nguồn hiện nay và tra dữ liệu đã biết 03/07 hiện rõ mục đích, thời gian ghi nhận và nguồn; không che khác biệt bằng nhãn “hiện tại”.

</details>

## 8. Câu hỏi tự kiểm tra

1. Vì sao mã phiên bản và hai cột ngày chưa đủ cho một hồ sơ?
2. Hai khoảng [01/01,01/07) và [01/07,01/01 năm sau) xử lý biên thế nào? Nếu nguồn chỉ ghi ngày cần xác nhận gì?
3. Sửa riêng MED có tự đổi SURG không? Cần kiểm quan hệ nguồn nào?
4. Nhập sửa đổi muộn tạo hai câu hỏi lịch sử nào? Dữ liệu đã biết có chứng minh quyết định đúng không?
5. Vì sao bổ sung có thể giữ điều khoản cũ nhưng phải đọc lại sổ hạn mức?
6. Khoảng trống/chồng lấn có tự chứng minh có hay không bảo hiểm không?
7. Vì sao không sửa trực tiếp số đã trả khi thay đổi hợp lệ làm kết quả mới khác đi?

<details>
<summary>Gợi ý trả lời câu hỏi tự kiểm tra</summary>

1. Thiếu phạm vi hợp đồng/người/quyền lợi, mốc chọn, chấp thuận, quan hệ nguồn và chuyển tiếp. Mã lớn hơn không giải quyết những thiếu sót đó.
2. 01/07 không thuộc khoảng trước nhưng thuộc khoảng sau. Cần chốt cách hiểu ngày, độ chính xác và múi giờ/lịch; không gán giờ cho chứng cứ chưa rõ.
3. Không tự đổi SURG. Xác định phần thêm/thay/bỏ, phần kế thừa và căn cứ ưu tiên; chưa rõ thì chuyển xác nhận.
4. Một là thỏa thuận cho sự kiện theo nguồn xác minh; hai là dữ liệu hệ thống từng biết ở thời điểm quá khứ. Câu hai không chứng minh câu một đã được xử lý đúng.
5. Sự kiện/thỏa thuận có thể không đổi, còn chứng cứ, phân bổ và thanh toán hồ sơ khác đã đổi. Dùng số dư cũ có thể cấp trùng; đổi bản theo ngày bổ sung là lỗi khác.
6. Khoảng trống có thể thiếu dữ liệu, sai lớp hoặc gián đoạn thật. Chồng lấn có thể bình thường giữa nguồn gốc/sửa đổi hoặc khác người/quyền lợi, nhưng xung đột khi hai kết quả cùng phạm vi không rõ quan hệ. Kiểm lớp, khóa, nguồn, hai trục thời gian.
7. Giữ sự thật về quyết định, thông báo và tiền đã thực hiện. Kết quả mới có căn cứ, thẩm quyền, liên kết và chênh lệch riêng; số âm không tự thành lệnh thu hồi. Sửa gốc làm mất kiểm toán và dễ thanh toán lặp.

</details>

## 9. Checklist rà soát bản đặc tả phiên bản

- [ ] Phân biệt lịch bán mới với hiệu lực hợp đồng đã phát hành.
- [ ] Khóa phạm vi gồm hợp đồng, người/đối tượng và quyền lợi cần thiết.
- [ ] Mỗi bản dẫn tới nguồn và căn cứ chấp thuận.
- [ ] Phần thêm/thay/bỏ và kế thừa đã rõ.
- [ ] Mốc chọn được định nghĩa theo điều khoản quyền lợi.
- [ ] Ban hành, chấp thuận, hiệu lực, ghi nhận, sự kiện và tiếp nhận không gộp.
- [ ] Khoảng có quy ước biên, độ chính xác và múi giờ/lịch.
- [ ] Thử ngay trước, đúng tại và ngay sau mốc chuyển.
- [ ] Không tự lấp thiếu ánh xạ hay giải xung đột bằng bản gần nhất.
- [ ] Đề nghị/dự thảo hồi tố không tự kích hoạt.
- [ ] Ghi nhận muộn/sửa sai giữ lịch sử và đánh giá tác động.
- [ ] Bổ sung/trùng gắn hồ sơ/sự kiện gốc sau xác minh.
- [ ] Mã phiên bản không tự sinh hạn mức/kỳ mới.
- [ ] Tổng quyền lợi và chênh lệch không trừ hai lần khoản đã chi.
- [ ] Sổ gồm số đã chi/phân bổ đúng thời điểm tái xét.
- [ ] Bên mua, người được bảo hiểm, người thụ hưởng, người nhận kiểm riêng.
- [ ] Quyết định nguồn, điều chỉnh và thanh toán truy nguyên độc lập.
- [ ] Phân biệt “nguồn áp dụng hiện nay” và “hệ thống đã biết lúc trước”.

## 10. Ghi nhớ

Quản lý phiên bản là quản lý thỏa thuận có phạm vi và thời gian, không chỉ nhiều tập tin. Chọn đúng nguồn cho sự kiện, giải quan hệ sửa đổi và giữ riêng lịch sử ghi nhận giúp kết quả giải thích được.

Phiên bản đúng chưa đủ bảo đảm tiền đúng: còn chứng cứ, tư cách, người nhận và sổ hạn mức. Bảo toàn lịch sử không cấm sửa sai; nó cho phép sửa có căn cứ mà không tạo một sự thật giả về quá khứ.

## Tài liệu tham khảo

Các trang đã mở đối chiếu ngày 17/12/2026. Mã, khoảng và phép tính 2027 trong bài là tình huống học tập, không trích từ sản phẩm của nguồn.

1. [AIA Việt Nam — Thông báo điều chỉnh nội dung Quy tắc và Điều khoản của Sản phẩm Bảo hiểm](https://www.aia.com.vn/vi/ve-chung-toi/truyen-thong/thong-bao/thong-bao-dieu-chinh-quy-tac-dieu-khoan-spbh.html): ví dụ phạm vi sản phẩm và mốc áp dụng, cần đối chiếu hợp đồng cụ thể.
2. [NAIC — What is an Insurance Endorsement or Rider?](https://content.naic.org/article/consumer-insight-what-insurance-endorsement-or-rider): sửa đổi hợp đồng và việc đọc cùng nguồn gốc; bối cảnh Hoa Kỳ, không thay căn cứ tại Việt Nam.
3. [Microsoft Learn — Temporal tables](https://learn.microsoft.com/en-us/sql/relational-databases/tables/temporal/overview?view=sql-server-ver17): lịch sử dữ liệu system-versioned và thời gian giao dịch, hỗ trợ phân biệt hiệu lực nghiệp vụ; không phải hướng dẫn pháp lý hoặc yêu cầu lựa chọn công nghệ.
