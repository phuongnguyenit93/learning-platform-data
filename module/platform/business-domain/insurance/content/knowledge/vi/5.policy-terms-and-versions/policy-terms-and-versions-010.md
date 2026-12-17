# Khoảng trống và khoảng chồng lấn hiệu lực giữa các phiên bản

> Không tìm thấy phiên bản trong hệ thống chưa đủ để kết luận khách hàng không được bảo hiểm; tìm thấy hai phiên bản cũng chưa có nghĩa khách hàng được cộng quyền lợi của cả hai. Khi phân tích khoảng hiệu lực, phải xác định đúng hợp đồng, người, quyền lợi, nội dung được sửa và mốc thời gian, rồi tách lỗi dữ liệu khỏi tình trạng cam kết thật.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Nhận diện khoảng tiếp giáp, khoảng trống và khoảng chồng lấn bằng quy ước biên được xác nhận.
- Xác định khóa so sánh phù hợp để không coi hai người, hai quyền lợi hoặc một điều khoản gốc cùng sửa đổi hợp lệ là hai phiên bản xung đột.
- Phân biệt khoảng trống dữ liệu, gián đoạn bảo vệ có căn cứ và phạm vi không cần liên tục.
- Đặc tả luồng xác minh, sửa dữ liệu và tái xét hồ sơ mà không chọn ngầm phiên bản mới nhất.
- Kiểm thử sự kiện sát biên, hồ sơ bổ sung, yêu cầu trùng và nhiều hồ sơ dùng chung một hạn mức khi phiên bản thay đổi.
- Bàn giao được bảng khoảng hiệu lực, danh sách vấn đề và kết quả kỳ vọng có thể truy nguyên về tài liệu nguồn.

Các mã hợp đồng, phiên bản, ngày, người và số tiền trong bài là **dữ liệu học tập giả định**. Quy ước khoảng nửa mở dùng để diễn đạt đặc tả, không tự thay thế câu chữ, thời điểm bắt đầu bảo vệ hoặc điều kiện có hiệu lực của một hợp đồng thật. Bài không đặt ra quy tắc pháp lý chung về việc bên nào phải được chi trả khi nguồn đang mâu thuẫn.

## 1. Phải biết đang so sánh cái gì trước khi so ngày

### 1.1. Một hợp đồng không chỉ có một lịch phiên bản

Một hợp đồng có thể có đồng thời:

- Phiên bản quy tắc sản phẩm áp dụng cho nhóm hợp đồng.
- Lịch tham gia của từng người được bảo hiểm.
- Lịch số tiền, khấu trừ hoặc giới hạn của từng quyền lợi.
- Lịch chỉ định người thụ hưởng.
- Các xác nhận sửa đổi có phạm vi riêng.
- Lịch ghi nhận, phê duyệt và đưa dữ liệu vào hệ thống.

Hai dòng đều ghi cùng mã hợp đồng và cùng khoảng tháng 7 chưa đủ chứng minh chồng lấn sai. Một dòng có thể nói về quyền lợi điều trị của Lan; dòng kia nói về trợ cấp nằm viện của Bình. Một bản sửa đổi có thể chỉ thay số tiền, trong khi định nghĩa và loại trừ của bản gốc vẫn được dùng.

NAIC mô tả endorsement/rider là một cách thay đổi nội dung hợp đồng và trở thành thành phần của bộ hợp đồng. Điểm hữu ích cho phân tích là phải giữ tài liệu sửa đổi và xác định phần bị tác động, không xem mọi tài liệu mới là một bản thay thế toàn bộ. Nguồn này thuộc bối cảnh Hoa Kỳ, không xác lập thứ tự áp dụng cho hợp đồng Việt Nam. [Nguồn: NAIC, Adding an Endorsement or Rider](https://content.naic.org/article/what-you-need-know-about-adding-endorsement-or-rider-existing-insurance-policy).

### 1.2. Khóa so sánh phải có ý nghĩa nghiệp vụ

Trước một phép kiểm tra, ghi rõ **khóa so sánh** và **loại quan hệ được phép tồn tại**.

| Thành phần khóa hoặc phạm vi | Câu hỏi cần trả lời |
|---|---|
| Hợp đồng và kỳ bảo hiểm | Đang kiểm trong một kỳ hay đang nối hai kỳ khác nhau? |
| Người hoặc đối tượng được bảo hiểm | Lan, Bình, một xe hay một tài sản cụ thể? |
| Quyền lợi hoặc nhóm điều khoản | MED, SURG, người thụ hưởng, hay giới hạn chung? |
| Nội dung bị thay đổi | Khấu trừ, số tiền, phạm vi, hay toàn bộ cấu hình đã hợp thành? |
| Tư cách và trạng thái tài liệu | Bản đã chấp thuận, dự thảo, bị hủy hay bản sao? |
| Mốc và độ chính xác thời gian | Theo ngày, giờ, múi giờ nào? |
| Quan hệ giữa các nguồn | Thay thế nhau, bổ sung nhau, hay hai lớp bảo vệ cùng tồn tại có chủ đích? |

Với một thuộc tính chỉ được có **một giá trị được xác định** tại một thời điểm, hai dòng cùng khóa và cùng bao phủ thời điểm đó cần được kiểm tra. Nhưng hai nguồn cùng có hiệu lực có thể ghép thành một cấu hình duy nhất, chứ không phải hai giá trị cạnh tranh.

Ví dụ:

| Dòng nguồn | Phạm vi | Từ 01/07 |
|---|---|---|
| Quy tắc gốc | Định nghĩa chi phí được bảo hiểm, loại trừ, công thức | Vẫn áp dụng |
| Xác nhận E01 | Chỉ thay khấu trừ MED của Lan từ 1 thành 2 | Áp dụng cùng quy tắc gốc |
| Yêu cầu Y02 | Đề nghị tăng MED nhưng chưa được chấp thuận | Không tự đưa vào cấu hình đã có hiệu lực |

E01 và quy tắc gốc cùng bao phủ tháng 7 không tự tạo một xung đột. Cấu hình hợp thành phải dùng đúng phần được sửa và giữ những phần không bị sửa. Y02 chưa chấp thuận không được coi là phiên bản thứ ba đang có hiệu lực chỉ vì hệ thống đã lưu ngày đề nghị.

### 1.3. Phạm vi thay đổi có thể khác nhau giữa các sản phẩm

Thông báo điều chỉnh quy tắc của AIA Việt Nam có phần nêu phạm vi áp dụng cho hợp đồng hiện hữu và hợp đồng mới, đồng thời có phần khác chỉ áp dụng cho việc mua mới kể từ mốc hiệu lực. Ví dụ này cho thấy ngày thay đổi phải đọc cùng **đối tượng và phạm vi áp dụng**; không thể cập nhật toàn bộ hợp đồng chỉ từ ngày công bố. [Nguồn: Thông báo điều chỉnh Quy tắc và Điều khoản](https://www.aia.com.vn/vi/ve-chung-toi/truyen-thong/thong-bao/thong-bao-dieu-chinh-quy-tac-dieu-khoan.html).

Vì vậy, một kiểm tra “mọi phiên bản của sản phẩm không được trùng thời gian” thường quá rộng. Cần kiểm tra trên lịch áp dụng đã xét đúng nhóm hợp đồng hoặc đối tượng, không ép mọi phiên bản bán mới và hợp đồng cũ vào một dòng duy nhất.

## 2. Biên thời gian quyết định có thật sự trống hay chồng

### 2.1. Chốt quy ước trước khi vẽ thanh thời gian

Bài sử dụng khoảng nửa mở:

```text
[start, end)

Một thời điểm t thuộc khoảng khi:
start <= t < end

Dấu [ : có bao gồm mốc bắt đầu.
Dấu ) : không bao gồm mốc kết thúc.
```

Hai khoảng sau tiếp giáp mà không tạo khoảng trống và không cùng chứa mốc chuyển tiếp:

```text
V1 = [01/01/2027 00:00, 01/07/2027 00:00)
V2 = [01/07/2027 00:00, 01/01/2028 00:00)

Mốc 01/07/2027 00:00 thuộc V2, không thuộc V1.
```

Tài liệu PostgreSQL phân biệt biên được bao gồm và không được bao gồm; các kiểu khoảng giúp biểu diễn việc chứa một điểm, giao nhau và tiếp giáp. Đó là công cụ kỹ thuật để hiện thực quy ước đã chốt, không phải nguồn quyết định ngày hiệu lực bảo hiểm. [Nguồn: PostgreSQL, Range Types](https://www.postgresql.org/docs/current/rangetypes.html).

**Không tự thêm giờ vào hợp đồng chỉ có ngày.** Nếu nguồn chỉ ghi “đến hết ngày 30/06”, nhóm cần xác nhận cách chuyển sang mô hình lưu ngày hoặc thời điểm. Với mô hình ngày theo giả định đã chốt, có thể biểu diễn đến trước ngày 01/07. Nếu nguồn quy định giờ cụ thể, phải giữ giờ và múi giờ tương ứng; không cắt về đầu ngày cho thuận tiện.

Không sửa lỗi bằng cách lấy mốc kết thúc thành “23:59:59.999”. Cách đó gắn nghiệp vụ vào độ chính xác của một hệ thống và có thể bỏ lọt giá trị có độ chính xác khác. Cần thống nhất ý nghĩa biên thay vì tự tạo “thời điểm cuối cùng” tùy công nghệ.

### 2.2. Ba quan hệ cơ bản trong cùng một phạm vi

Với hai khoảng nửa mở đã xác nhận hợp lệ, gọi khoảng thứ nhất là A và thứ hai là B.

| Quan hệ | Ví dụ | Ý nghĩa khi sắp theo thời điểm bắt đầu |
|---|---|---|
| Tiếp giáp | A kết thúc 01/07, B bắt đầu 01/07 | Không có điểm nào ở giữa hai khoảng |
| Có khoảng trống | A kết thúc 01/07, B bắt đầu 03/07 | Khoảng từ 01/07 đến trước 03/07 chưa được bao phủ bởi hai khoảng này |
| Có phần giao | A kết thúc 01/07, B bắt đầu 20/06 | Từ 20/06 đến trước 01/07 có cả hai dòng bao phủ |

Điều kiện giao nhau cho hai khoảng không rỗng:

```text
A.start < B.end
và
B.start < A.end
```

Hai điều kiện phải đồng thời đúng. Dùng dấu “nhỏ hơn hoặc bằng” cho khoảng nửa mở sẽ báo sai hai khoảng tiếp giáp là chồng lấn.

Cần xét riêng khoảng không có mốc kết thúc, dữ liệu thiếu mốc, giá trị vô hạn và trạng thái hủy. “Chưa biết ngày kết thúc” không nhất thiết đồng nghĩa với “có hiệu lực vô hạn”. Người phân tích phải tách thiếu thông tin khỏi giá trị có chủ đích.

### 2.3. Các loại chồng lấn khác nhau

- **Giao một phần:** V2 bắt đầu trước khi V1 kết thúc.
- **Bao chứa:** V1 bao phủ cả một khoảng ngắn V2 nằm bên trong.
- **Trùng hoàn toàn:** Hai dòng có cùng biên, cùng nội dung nhưng khác mã nhập.
- **Cùng biên, khác giá trị:** Hai nguồn cùng nói về khấu trừ MED của Lan nhưng cho hai giá trị không tương thích.
- **Giao do độ chính xác:** Một nơi lưu ngày, một nơi lưu thời điểm, phép chuyển đổi chưa được chốt.
- **Giao có chủ đích:** Hai lớp bảo vệ hoặc quy tắc gốc và sửa đổi cần hợp thành; phải có căn cứ mô tả cách kết hợp.

Trùng hoàn toàn có thể là bản sao nhập liệu, nhưng không được xóa ngay nếu mỗi dòng có bằng chứng, tham chiếu quyết định hoặc nguồn gửi khác nhau. Có thể hợp nhất cách sử dụng mà vẫn bảo toàn dấu vết nguồn sau khi xác minh.

## 3. Khoảng trống dữ liệu không đồng nghĩa với khoảng trống bảo vệ

### 3.1. Tách ba câu hỏi

1. **Nguồn hợp đồng nói gì?** Có căn cứ cho bảo vệ liên tục, gián đoạn hay chấm dứt?
2. **Hệ thống đang biểu diễn thế nào?** Có thiếu dòng, sai ngày, sai khóa hoặc chưa nhận bản sửa đổi?
3. **Hồ sơ cần quyết định điều gì?** Tính quyền lợi tại một ngày sự kiện cụ thể hay kiểm tra toàn bộ lịch?

Không tìm thấy dòng phiên bản là phát hiện về dữ liệu. Kết luận “không được bảo hiểm” cần căn cứ nghiệp vụ tương ứng, không được suy ra chỉ từ kết quả truy vấn rỗng.

| Trường hợp | Phân loại ban đầu | Hướng xử lý |
|---|---|---|
| Nguồn xác nhận liên tục, dữ liệu bị thiếu một ngày | Nghi vấn lỗi biểu diễn hoặc thiếu nguồn đã nhập | Xác minh và sửa theo nguồn, đánh giá hồ sơ chịu tác động |
| Nguồn xác nhận chấm dứt rồi tham gia lại | Gián đoạn có căn cứ cần giữ đúng | Không tự lấp khoảng trống; xét sự kiện theo điều kiện liên quan |
| Không có đủ tài liệu về mốc nối | Chưa xác định | Ghi vấn đề, tiếp tục thu thập và chặn quyết định tự động ở phần chưa rõ |
| Hai kỳ hợp đồng độc lập không được hứa nối tiếp | Phạm vi không mặc định liên tục | Kiểm tra theo từng kỳ; không báo lỗi chỉ vì giữa hai kỳ có khoảng cách |
| Danh mục bán mới đã đóng nhưng hợp đồng cũ vẫn được phục vụ | Hai vòng đời khác nhau | Không dùng lịch bán mới làm lịch trách nhiệm của hợp đồng cũ |

### 3.2. Kiểm tra khoảng trống trên một miền kỳ vọng

Muốn nói “thiếu ngày 01/07”, phải biết kỳ vọng bao phủ từ đâu đến đâu.

Ví dụ miền kiểm tra là:

```text
Hợp đồng HD-27 / Lan / MED / kỳ 2027
Kỳ vọng dữ liệu phục dựng đầy đủ:
[01/01/2027, 01/01/2028)
```

Một dòng kết thúc đúng 01/01/2028 không cần nối sang năm sau nếu nhiệm vụ chỉ kiểm kỳ 2027. Ngược lại, lịch bắt đầu 02/01 sẽ thiếu đầu kỳ nếu nguồn xác nhận có bảo vệ từ 01/01.

Không chỉ kiểm khoảng giữa các dòng. Còn cần kiểm:

- Thiếu ở đầu miền kỳ vọng.
- Thiếu ở cuối miền kỳ vọng.
- Khoảng trong miền bị gắn nhầm người hoặc quyền lợi.
- Khoảng bị loại khỏi truy vấn vì trạng thái nhập sai.
- Phạm vi ngoài kỳ được đưa vào so sánh nhầm.

Nếu miền kỳ vọng cũng đang chưa rõ, kết quả đúng là “chưa đủ căn cứ để đánh giá tính liên tục”, không phải một bảng PASS giả.

### 3.3. Đừng ghép nhầm các mốc của sự kiện

Hợp đồng có thể định nghĩa ngày tai nạn, ngày khởi phát, ngày điều trị hoặc mốc kích hoạt khác cho từng quyền lợi. Phải dùng đúng mốc được đặc tả.

Nếu sự kiện xảy ra trong một khoảng thời gian chưa xác định, chẳng hạn từ 23:00 ngày 30/06 đến 02:00 ngày 01/07, mà hai phía có quy tắc khác nhau, không được tùy chọn ngày nhận hồ sơ hoặc lấy trung điểm. Cần:

1. Ghi độ bất định và nguồn chứng cứ.
2. Xác định quyền lợi nào dùng mốc nào.
3. Tìm thông tin bổ sung hoặc chuyển thẩm quyền theo quy trình.
4. Nêu những kết quả nào đang phụ thuộc vào mốc chưa chốt.

Sự kiện kéo dài qua biên cũng không tự được chia đôi hoặc tính hai lần khấu trừ. Cách gom sự kiện, đợt điều trị và thời kỳ phải lấy từ điều khoản của sản phẩm.

## 4. Phát hiện và xử lý mà không tạo thêm lịch sử giả

### 4.1. Các bước kiểm tra có thể bàn giao

1. **Chốt phạm vi và miền kỳ vọng.** Xác nhận hợp đồng, người, quyền lợi, kỳ và loại thuộc tính.
2. **Chuẩn hóa ý nghĩa biên.** Chốt độ chính xác và múi giờ; giữ nguyên nguồn gốc trước chuyển đổi.
3. **Chọn đúng các nguồn được dùng.** Tách dự thảo, hủy và bản sao; không xóa dấu vết.
4. **Hợp thành nguồn bổ sung.** Xác định điều nào được thay, điều nào còn áp dụng.
5. **Phát hiện vùng không có hoặc có nhiều giá trị cạnh tranh.**
6. **Phân loại nguyên nhân.** Dữ liệu, phạm vi, nguồn mâu thuẫn hoặc gián đoạn có căn cứ.
7. **Chốt xử lý bằng chứng.** Ai xác nhận, thay gì, ảnh hưởng hồ sơ nào?
8. **Sửa có kiểm soát và tái xét.** Không ghi đè quyết định cũ hoặc tự trả thêm tiền.

```mermaid
flowchart TD
    A["Chốt hợp đồng người quyền lợi và kỳ"] --> B["Xác nhận biên và mốc sự kiện"]
    B --> C["Thu thập nguồn và trạng thái chấp thuận"]
    C --> D["Hợp thành các sửa đổi đúng phạm vi"]
    D --> E["Phát hiện khoảng trống hoặc giá trị cạnh tranh"]
    E --> F{"Đủ bằng chứng để kết luận?"}
    F -->|"Chưa"| G["Ghi vấn đề và xác minh theo thẩm quyền"]
    G --> C
    F -->|"Đủ"| H["Giữ nguyên hoặc sửa lịch có căn cứ"]
    H --> I["Xác định hồ sơ chịu tác động"]
    I --> J["Tái xét và kiểm hạn mức dùng chung"]
    J --> K["Phê duyệt thông báo và kiểm soát thanh toán"]
```

### 4.2. Quét lịch bằng phần đã được bao phủ, không chỉ dòng trước

Một bẫy khi rà nhiều khoảng:

```text
A = [01/01, 01/10)
B = [01/03, 01/04)
C = [01/05, 01/12)
```

Nếu chỉ so B kết thúc 01/04 với C bắt đầu 01/05, có thể báo một khoảng trống giả. A vẫn bao phủ toàn bộ tháng 4. Để kiểm **độ bao phủ**, sau khi sắp theo đầu khoảng, phải theo dõi mốc kết thúc xa nhất của phần đã đi qua, không chỉ mốc của dòng ngay trước.

Tuy vậy, cách quét độ bao phủ không thay thế kiểm xung đột nội dung. Trong ví dụ, B và C vẫn có phần giao với A. Có thể không có lỗ hổng thời gian nhưng còn nhiều giá trị cạnh tranh.

Hai đầu ra cần tách:

- **Bản đồ bao phủ:** thời điểm nào có ít nhất một nguồn phù hợp?
- **Bản đồ lựa chọn nội dung:** thời điểm nào có đúng một cấu hình được xác định sau hợp thành và xử lý xung đột?

Một ràng buộc kỹ thuật không chồng lấn có thể giúp giữ dữ liệu, nhưng nếu khóa quá rộng sẽ chặn sửa đổi hợp lệ; nếu khóa quá hẹp sẽ bỏ lọt xung đột. Quyết định khóa và quan hệ vẫn thuộc đặc tả nghiệp vụ, không được giao cho chỉ số cơ sở dữ liệu tự quyết định.

### 4.3. Bản ghi vấn đề cần đủ cho người tiếp theo xử lý

| Trường | Nội dung cần có |
|---|---|
| Mã vấn đề | Theo dõi một lỗi mà không mở trùng |
| Phạm vi so sánh | Hợp đồng, người, quyền lợi, kỳ, thuộc tính |
| Khoảng bị tác động | Biên bắt đầu/kết thúc và quy ước bao gồm |
| Các dòng và nguồn liên quan | Mã phiên bản, xác nhận, trạng thái, vị trí điều khoản |
| Dữ kiện đã biết | Không trộn dữ kiện với giả thuyết |
| Điều chưa rõ | Mốc, phạm vi hoặc thẩm quyền cần xác nhận |
| Hồ sơ chịu ảnh hưởng | Đang xét, đã từ chối, đã chi hoặc đang giữ chỗ |
| Biện pháp tạm thời | Quyết định nào bị chặn, phần nào vẫn tiếp tục |
| Người xác nhận và quyết định sửa | Dấu vết phê duyệt, lý do, mốc ghi nhận |
| Kiểm tra sau sửa | Lịch mới, phép tính, hạn mức, người nhận và đối soát |

Không thay toàn bộ lịch sử để làm bảng “hết lỗi”. Giữ được bản dữ liệu trước sửa, nguồn xác minh, quyết định sửa và các lần tính trước đó. Nếu bản sửa có hiệu lực trong quá khứ, cần phân biệt mốc nghiệp vụ với mốc hệ thống biết việc sửa.

## 5. Ví dụ hoàn chỉnh: sửa khoảng lỗi trước khi tính hồ sơ bổ sung

### 5.1. Bộ dữ kiện giả định

Đơn vị tiền là **triệu đồng**. Hợp đồng giả định HD-27 có kỳ từ 01/01/2027 đến hết 31/12/2027. Trong bài, thời gian được quản lý ở cấp ngày và thống nhất dùng khoảng nửa mở.

- Bên mua bảo hiểm: Minh.
- Người được bảo hiểm đang xét: Lan.
- Thu được chỉ định cho quyền lợi tử vong, không mặc nhiên là người nhận MED.
- Theo điều kiện giả định của MED, Lan là người nhận khoản hoàn trả; chuyển cho người khác phải có hồ sơ đại diện hoặc ủy quyền được xác minh.
- MED và SURG của Lan dùng chung hạn mức **30 cho cả kỳ 2027**. Thay phiên bản trong kỳ không cấp lại 30.
- Bài xét sự kiện theo ngày xảy ra; các điều kiện bảo hiểm khác và tính hợp lệ của chi phí trong nhánh chính đều đã được xác minh.

Bộ nguồn đã chấp thuận xác nhận các cấu hình:

| Cấu hình hợp thành | Khoảng đúng theo nguồn | Khấu trừ MED mỗi sự kiện | Trần MED mỗi sự kiện | Hạn mức chung MED/SURG |
|---|---|---:|---:|---:|
| V1 | [01/01/2027, 01/07/2027) | 1 | 20 | 30/kỳ |
| V2, theo E01 | [01/07/2027, 01/10/2027) | 2 | 25 | 30/kỳ, không cấp lại |
| V3, theo E02 | [01/10/2027, 01/01/2028) | 2 | 28 | 30/kỳ, không cấp lại |

E01 đã chấp thuận mốc 01/07, E02 đã chấp thuận mốc 01/10. Các sửa đổi áp dụng cho đúng MED của Lan; không thay người nhận và không thay năm bảo hiểm. Công thức trong ca này được giả định rõ:

```text
Căn cứ sau khấu trừ = max(chi phí hợp lệ cộng dồn cùng sự kiện - khấu trừ, 0)

Tổng quyền lợi của hồ sơ =
min(căn cứ sau khấu trừ,
    trần sự kiện,
    hạn mức kỳ trừ khoản của các hồ sơ khác đang chiếm dụng)

Khoản chi thêm =
max(tổng quyền lợi mới - khoản đã chi cho chính hồ sơ, 0)
```

Các công thức chỉ đúng trong điều kiện giả định đã nêu. Đối với hợp đồng thật, cần xác nhận thứ tự tính, cơ chế giữ chỗ và cách tính lại khi các hồ sơ cạnh tranh cùng quỹ.

### 5.2. Hai lỗi trong dữ liệu phục dựng

Hệ thống đang lưu:

| Dòng | Khoảng đang lưu | Giá trị | Phát hiện |
|---|---|---|---|
| V1 | [01/01, 01/07) | Đúng V1 | Chưa thấy lỗi biên |
| V2 | [02/07, 01/10) | Đúng V2 | Bắt đầu chậm một ngày so E01 |
| V3 | [20/09, 01/01/2028) | Đúng V3 | Bắt đầu sớm so E02 |

Có hai vùng cần xử lý:

1. **Khoảng trống dữ liệu [01/07, 02/07).** Đây không phải bằng chứng không bảo vệ ngày 01/07, vì E01 xác nhận V2 áp dụng từ ngày đó.
2. **Khoảng hai giá trị cạnh tranh [20/09, 01/10).** V2 và V3 cùng được truy vấn ra cho cùng khấu trừ/trần MED của Lan. Nguồn E02 cho thấy mốc V3 đúng là 01/10, nên không được chọn V3 chỉ vì có số thứ tự lớn hơn.

Các hồ sơ ngày 25/09 trong ví dụ phải dùng trần V2 là 25 sau khi xác minh nguồn. Hai dòng không tạo trần 25 + 28 = 53 và cũng không làm phát sinh hai lần khấu trừ.

Sản phẩm bàn giao của việc sửa không chỉ là ba dòng đẹp hơn. Cần có:

- Biên cũ, biên mới, nguồn E01/E02 và phê duyệt sửa.
- Thời điểm sửa được ghi nhận.
- Danh sách hồ sơ có sự kiện ngày 01/07 hoặc trong khoảng 20/09–30/09.
- Danh sách quyết định trước đó cần kiểm tra lại.
- Bằng chứng các phần không bị sửa vẫn được giữ nguyên.

### 5.3. Hồ sơ A bị vướng khoảng trống

Hồ sơ A có sự kiện ngày **01/07/2027**, tiếp nhận ngày **10/07/2027**, chi phí hợp lệ lần đầu **11**.

Tại thời điểm xem xét sau khi sửa lịch:

- Các hồ sơ khác của Lan đã chi **12** trong hạn mức chung kỳ 2027.
- Hồ sơ B khác sự kiện đã được phân bổ giữ chỗ **4**, chưa thanh toán.
- Không có khoản khác đang chiếm dụng quỹ.
- Khoản 12 và khoản giữ chỗ 4 được kiểm chứng là không bao gồm A.

Quyết định đúng về nguồn: **A dùng V2**. Không dùng ngày tiếp nhận 10/07 để né lỗi; dù kết quả tình cờ ra V2, cách chọn đó sẽ sai với hồ sơ sự kiện cũ.

```text
Chi phí sau khấu trừ V2 = max(11 - 2, 0) = 9
Trần sự kiện V2 = 25
Quỹ khả dụng trước A = 30 - 12 - 4 = 14

Tổng A được duyệt = min(9, 25, 14) = 9
```

Giả định 9 đã được thanh toán cho Lan. Sổ hạn mức tại thời điểm đó:

| Khoản | Đã chi | Giữ chỗ chưa chi |
|---|---:|---:|
| Hồ sơ khác | 12 | 0 |
| Hồ sơ A | 9 | 0 |
| Hồ sơ B | 0 | 4 |
| Tổng | 21 | 4 |

Phần chưa chiếm dụng là **30 - 21 - 4 = 5**. Khi B được thanh toán từ khoản giữ chỗ 4, phải chuyển 4 từ giữ chỗ sang đã chi, không trừ 4 lần thứ hai.

### 5.4. Chứng từ bổ sung không đổi phiên bản sự kiện

Ngày 05/10, Lan nộp thêm chi phí hợp lệ **8** cho cùng sự kiện A. Cùng lúc đó, V3 đã bắt đầu áp dụng cho sự kiện mới từ 01/10. Nhánh chính giả định B vẫn giữ chỗ 4 và không có thay đổi quỹ khác.

A vẫn dùng V2 vì sự kiện ngày 01/07. Đợt nộp ngày 05/10 không tạo sự kiện mới, không được dùng trần V3 và không thêm khấu trừ.

```text
Chi phí hợp lệ cộng dồn A = 11 + 8 = 19
Sau khấu trừ V2 một lần = 19 - 2 = 17
Trần sự kiện V2 = 25

Phần quỹ dành được cho tổng A =
30 - 12 của các hồ sơ khác - 4 đang giữ cho B = 14

Tổng quyền lợi A sau bổ sung = min(17, 25, 14) = 14
Đã trả cho chính A = 9
Chi thêm = 14 - 9 = 5
```

Sau khi chi thêm 5, sổ là **đã chi 26, giữ chỗ 4, khả dụng 0**. Không lấy quỹ khả dụng 5 làm trần cho **tổng** A rồi trừ tiếp 9; đó là đếm trừ khoản của chính A hai lần.

### 5.5. Các nhánh độc lập cần giữ tách biệt

**Nhánh B được giải phóng trước khi quyết định bổ sung A.** Giả định khoản giữ chỗ 4 của B được giải phóng hợp lệ, không có sử dụng khác. Không cộng nhánh này vào kết quả chính:

```text
Quỹ cho tổng A = 30 - 12 = 18
Tổng A = min(17, 25, 18) = 17
Chi thêm A = 17 - 9 = 8

Tổng đã chi sau đó = 12 + 17 = 29
Còn khả dụng = 1
```

Không phải việc chuyển sang V3 làm A được thêm 8; nguyên nhân là quỹ đang bị giữ cho B đã được giải phóng trước quyết định mới.

**Nhánh gửi lại chứng từ.** Nếu bộ 8 ngày 05/10 thực chất chỉ là bản gửi lại chứng từ đã tính trong 11, không tăng tổng chi phí. Cần đối chiếu người, sự kiện, hóa đơn và lịch sử sử dụng. Tên tập tin khác không tạo khoản mới; tên tập tin giống cũng không đủ chứng minh trùng.

**Nhánh chưa xác minh được E01.** Nếu chỉ có dữ liệu lỗi mà chưa có bằng chứng về mốc 01/07, không tự lấp bằng V1 hoặc V2. Ghi vấn đề và chặn việc tự động tính theo nguồn chưa chốt; vẫn tiếp nhận, liên kết chứng từ và xử lý các phần độc lập theo quy trình.

**Nhánh đã quyết định sai trước khi sửa.** Nếu A đã bị từ chối vì truy vấn không thấy phiên bản, hoặc đã tính theo V1, cần mở việc tái xét có căn cứ và thẩm quyền. Giữ quyết định cũ để giải thích vì sao thay đổi; không sửa lịch sử thành “ngay từ đầu đã tính đúng”. Khoản phải trả thêm, điều chỉnh hoặc xử lý khác chỉ được thực hiện sau quyết định thích hợp, không phát lệnh từ thao tác sửa ngày.

### 5.6. Những điểm phân tích rút ra

1. Kiểm tra khoảng phải có khóa và miền kỳ vọng. Lịch của một sản phẩm không thay cho lịch MED của Lan.
2. Khoảng trống đang lưu là lỗi dữ liệu trong ca này vì nguồn xác nhận liên tục; không được suy rộng rằng mọi khoảng trống đều phải lấp.
3. V2 và V3 giao nhau không cấp hai quyền lợi. Phần nguồn có giá trị tại sự kiện phải được xác minh.
4. Sửa biên không làm mới hạn mức chung, không đổi người nhận và không biến chứng từ bổ sung thành sự kiện mới.
5. Quy tắc lịch sử và sổ sử dụng tại lúc xét là hai đầu vào khác nhau; phải giữ đúng cả hai.
6. Các hồ sơ đã quyết định có thể bị tác động. Sửa danh mục mà không tìm hồ sơ liên quan sẽ để lại sai sót đã phát sinh.

### 5.7. Bộ tiêu chí nghiệm thu đầu-cuối

Bảng dưới là sản phẩm bàn giao cho ca HD-27, Lan, MED kỳ 2027. Mỗi dòng phải để lại căn cứ, kết quả và dấu vết kiểm tra, không chỉ thông báo thao tác thành công. Số tiền vẫn tính bằng triệu đồng. Các nhánh B còn giữ chỗ và B được giải phóng là hai ảnh chụp độc lập; không chạy nối tiếp rồi cộng cả hai khoản bổ sung.

| Mã | Cho trước (Given) | Khi (When) | Thì: kết quả và bằng chứng đạt (Then) |
|---|---|---|---|
| AC01 — Phạm vi so sánh | Có MED của Lan, SURG của Bình và xác nhận chỉ sửa cách nộp chứng từ | Kiểm tra lịch khấu trừ MED của Lan | Không báo các nguồn khác người, quyền lợi hoặc thuộc tính là giá trị khấu trừ cạnh tranh; bản ghi kiểm tra lưu rõ khóa và miền kỳ vọng |
| AC02 — Khoảng trống dữ liệu | V2 đang lưu từ 02/07, E01 đã chấp thuận hiệu lực từ 01/07 | Xác minh sự kiện A ngày 01/07 và sửa lịch theo phê duyệt | Vùng thiếu [01/07, 02/07) được phân loại là lỗi dữ liệu trong ca này; V2 bắt đầu 01/07, không từ chối A chỉ vì truy vấn ban đầu rỗng; lưu biên trước/sau và E01 |
| AC03 — Phần giao sai | V2 đang kết thúc 01/10, V3 đang bắt đầu 20/09, E02 xác nhận V3 từ 01/10 | Sửa nguồn hợp thành và tra sự kiện ngày 25/09 | Chỉ V2 áp cho trần MED tại mốc đó: 25, không phải 28 hoặc 53; không cộng hai cấu hình, không tính hai khấu trừ; E02 và quyết định sửa có thể mở lại |
| AC04 — Mốc chuyển tiếp | Nguồn đúng là V1 kết thúc 01/07 và V2 bắt đầu 01/07 theo khoảng nửa mở | Tra đúng ngày 01/07 trong mô hình ngày đã chốt | Mốc này chỉ thuộc V2; không bị thiếu và không thuộc cả V1/V2. Đối chiếu tiếp mốc 01/10: chỉ thuộc V3, không thuộc V2 |
| AC05 — Xét và thanh toán lần đầu | A có chi phí hợp lệ 11; quỹ chung 30; hồ sơ khác đã chi 12, B giữ chỗ 4; vai trò và người nhận đã xác minh | Duyệt A theo V2 và thực hiện khoản duyệt | A được 9; sau trả cho Lan, sổ đã chi 21, giữ chỗ 4, khả dụng 5. Minh là bên mua và Thu được chỉ định cho quyền lợi tử vong không tự thay Lan thành người nhận MED |
| AC06 — Bổ sung trong nhánh chính | A đã trả 9; có thêm 8 chi phí hợp lệ cùng sự kiện; B vẫn giữ chỗ 4; không thay đổi quỹ khác | Xét chứng từ ngày 05/10 sau khi V3 đã bắt đầu | A vẫn dùng V2, chi phí lũy kế 19, khấu trừ một lần 2, tổng A 14, chi thêm 5; sổ sau trả là đã chi 26, giữ chỗ 4, khả dụng 0; quyết định mới liên kết lần trước |
| AC07 — Giải phóng cạnh tranh | B được giải phóng hợp lệ trước quyết định bổ sung; giữ nguyên các dữ kiện khác của A | Tính nhánh độc lập này thay cho AC06 | Quỹ dành cho tổng A là 18; tổng A 17, chi thêm 8; sổ đã chi 29, giữ chỗ 0, khả dụng 1. Không trả thêm 5 rồi lại trả 8; không ghi rằng V3 cấp thêm hạn mức |
| AC08 — Gửi lại chứng từ | Bộ giấy gửi ngày 05/10 chỉ lặp lại chứng từ đã tính trong chi phí 11 | Đối chiếu hóa đơn, sự kiện, người và lịch sử sử dụng | Không cộng thêm 8, không tạo sự kiện hoặc khấu trừ mới, không phát sinh khoản chi chỉ vì đổi tên tập tin; lưu liên kết và kết quả kiểm chứng trùng |
| AC09 — Thiếu nguồn hoặc quyết định cũ sai | Chưa xác minh được E01, hoặc A từng bị từ chối/tính sai do lịch lỗi | Tiếp nhận hồ sơ và đánh giá tác động | Chưa đủ nguồn thì chặn tự động chọn cấu hình, không tự lấp bằng V1/V2. Khi nguồn và thẩm quyền đã chốt, tìm hồ sơ chịu tác động, mở tái xét liên kết quyết định cũ; không ghi đè lịch sử hoặc tự phát lệnh tiền từ sửa ngày |
| AC10 — Thanh toán thử lại và chuyển giữ chỗ | Một quyết định đã có lệnh thanh toán, hoặc B đã được giữ chỗ 4 | Kênh nhận gửi lại cùng yêu cầu thanh toán, hoặc B chuyển sang đã chi | Kiểm tra định danh quyết định/lệnh và kết quả đối soát để không trả lại cùng nghĩa vụ; khi B thực sự được trả, chuyển 4 từ giữ chỗ sang đã chi, không ghi cả hai như hai khoản chiếm dụng. Không có hạn mức mới chỉ vì có V3 |

Đối với dữ liệu thật, các tiêu chí về nguồn và thẩm quyền phải được chốt trước tiêu chí về tiền. Bộ kiểm thử không cho phép “làm hết lỗi lịch” bằng cách kéo dài bảo vệ, chọn giá trị cao nhất hoặc bỏ các hồ sơ đang giữ chỗ. Một lần sửa hợp lệ chỉ thay phần có căn cứ; việc tái xét, thông báo và thanh toán vẫn cần đầu ra được kiểm soát riêng.

## 6. Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả | Cách sửa cụ thể |
|---|---|---|
| So mọi dòng theo mã hợp đồng | Báo chồng lấn giữa hai người hoặc hai quyền lợi khác nhau | Chốt khóa so sánh đến đối tượng, quyền lợi và nội dung bị sửa |
| Coi bản gốc và phụ lục là hai bản thay thế hoàn toàn | Báo xung đột giả hoặc làm mất điều khoản không đổi | Hợp thành nguồn theo phạm vi sửa đã xác nhận |
| Truy vấn không có dòng rồi từ chối quyền lợi | Nhầm lỗi dữ liệu với tình trạng không bảo vệ | Kiểm nguồn và phân loại khoảng trống trước kết luận |
| Dùng bản số lớn nhất hoặc nhập gần nhất | Áp điều khoản mới cho sự kiện cũ | Chọn theo phạm vi và mốc có hiệu lực; giữ riêng ngày ghi nhận |
| Dùng hai biên đóng mà không xác định ý nghĩa | Một mốc bị tính cho hai phiên bản | Thống nhất biên, độ chính xác và cách chuyển từ câu chữ hợp đồng |
| Thêm “23:59:59.999” để nối ngày | Tạo lỗ hổng tùy độ chính xác hệ thống | Dùng quy ước khoảng đã xác nhận, không tự đoán đơn vị nhỏ nhất |
| Chỉ so dòng trước khi tìm lỗ hổng | Báo khoảng trống giả khi có khoảng bao chứa | Quét độ bao phủ bằng mốc xa nhất, đồng thời kiểm giao riêng |
| Tự kéo dài bản cũ hoặc lùi bản mới | Tạo cam kết không có căn cứ | Lập vấn đề, xác minh nguồn và phê duyệt trước sửa |
| Reset quỹ khi đổi V1 sang V2 | Nhiều hồ sơ vượt hạn mức chung kỳ | Giữ khóa hạn mức theo điều kiện sản phẩm, không theo mã phiên bản tùy tiện |
| Tính bổ sung theo ngày nhận giấy mới | Sai trần, thêm khấu trừ hoặc trả trùng | Gắn về sự kiện gốc, tính lũy kế và trừ khoản đã chi đúng một lần |
| Ghi đè quyết định cũ sau sửa dữ liệu | Mất khả năng giải thích khiếu nại và đối soát | Lưu lịch sử và liên kết lần tái xét với quyết định trước |
| Chặn mọi nghiệp vụ của hợp đồng khi chỉ một phần chưa rõ | Làm đình trệ cả phần không bị ảnh hưởng | Xác định chính xác quyết định bị chặn và phần vẫn được tiếp tục |

## 7. Bài thực hành

Các bài là **ca độc lập**. Không chuyển số dư hoặc kết quả từ bài này sang bài khác.

### Bài 1: Phân loại quan hệ và chốt phạm vi

Với cùng HD-X, Lan, MED và khấu trừ, hệ thống có hai dòng đã chấp thuận:

- R1: [01/01/2027, 01/07/2027).
- R2: [03/07/2027, 01/01/2028).

Một dòng thứ ba là SURG của Bình, [01/06/2027, 01/01/2028). Một xác nhận khác chỉ bổ sung cách nộp chứng từ từ 01/06, không sửa khấu trừ.

Lập bảng chỉ ra:

1. Khoảng trống giữa R1/R2 theo quy ước nửa mở.
2. Hai nguồn không được coi là phiên bản khấu trừ MED cạnh tranh và lý do.
3. Điều cần xác minh trước khi kết luận sự kiện ngày 02/07 không được bảo hiểm.
4. Hai loại đầu ra cần kiểm riêng: bao phủ và lựa chọn nội dung.

### Bài 2: Phát hiện chồng lấn bao chứa

Cùng một khóa và một thuộc tính được kỳ vọng có một giá trị, lịch có:

| Dòng | Khoảng |
|---|---|
| A | [01/01/2027, 01/10/2027) |
| B | [01/03/2027, 01/04/2027) |
| C | [01/05/2027, 01/12/2027) |

Miền kiểm tra là [01/01/2027, 01/01/2028). Chưa có căn cứ xác nhận dòng nào thay dòng nào.

- Tìm các vùng giao nhau.
- Cho biết có khoảng trống tháng 4 không.
- Tìm phần miền kỳ vọng chưa được bao phủ.
- Nêu vì sao không chọn C cho mọi thời điểm sau 01/05 chỉ vì C là dòng nhập gần nhất.

### Bài 3: Tính bổ sung sau khi sửa khoảng trống

Đơn vị tiền là **triệu đồng**. Ca độc lập này đã xác minh đủ phạm vi, chi phí và người nhận; nguồn xác nhận liên tục:

- V1: [01/01/2027, 01/07/2027), khấu trừ 1.
- V2: [01/07/2027, 01/01/2028), khấu trừ 2.
- Dữ liệu đã sửa lỗi từng ghi V2 từ 02/07.
- Hồ sơ A có sự kiện 01/07, tổng chi phí hợp lệ ban đầu 12; trần sự kiện 25, hạn mức năm 40.
- Các hồ sơ khác đã chi 15 và đang giữ chỗ 5; không khoản nào trong đó thuộc A.
- Sau quyết định lần đầu đúng, A đã được trả đủ khoản đó. Sau đó thêm 8 chi phí hợp lệ cho cùng sự kiện.
- Không có thay đổi nào khác trong quỹ; công thức là sau khấu trừ, rồi trần sự kiện, rồi quỹ dùng chung.

Tính số lần đầu, tổng A sau bổ sung, chi thêm, tổng đã chi, tổng giữ chỗ và khả dụng. Giải thích vì sao ngày bổ sung không đổi khấu trừ.

### Bài 4: Đặc tả xử lý chưa đủ căn cứ

Hai dòng cho cùng quyền lợi đều bao phủ ngày 20/09. Một dòng ghi trần 25, một dòng ghi trần 28. Bản 28 được nhập ngày 25/09 nhưng không tìm thấy xác nhận đã chấp thuận mốc bắt đầu; cả hai dòng đang được gắn trạng thái “đang áp dụng”. Hồ sơ có sự kiện ngày 20/09, khách hàng nộp ngày 05/10. Các ngày trong bài này cùng thuộc năm 2027.

Soạn bản ghi vấn đề gồm:

- Dữ kiện đã biết, điều còn thiếu và phạm vi bị ảnh hưởng.
- Cách xử lý tạm thời đối với việc chọn trần.
- Nguồn và người xác nhận cần có.
- Cách tìm hồ sơ đã quyết định có thể bị ảnh hưởng.
- Ba kiểm tra sau khi có quyết định sửa hợp lệ, bao gồm kiểm soát hạn mức hoặc thanh toán.

<details>
<summary>Gợi ý đối chiếu bài thực hành</summary>

**Bài 1**

| Hạng mục yêu cầu | Kết quả đối chiếu | Vì sao và bằng chứng cần giữ |
|---|---|---|
| 1. Khoảng trống giữa R1/R2 | [01/07/2027, 03/07/2027), gồm 01/07 và 02/07 trong mô hình ngày | R1 không chứa biên cuối 01/07, còn R2 chỉ bắt đầu 03/07 |
| 2. Nguồn không cạnh tranh | SURG của Bình; xác nhận về cách nộp chứng từ | Dòng đầu khác người và quyền lợi; dòng sau khác thuộc tính đang xét. Không gộp chúng thành các giá trị khấu trừ MED của Lan |
| 3. Việc phải xác minh trước kết luận về 02/07 | Bộ nguồn, mốc chấm dứt/bắt đầu, phê duyệt sửa đổi, tư cách tham gia và khả năng thiếu dữ liệu | Hai dòng đã chấp thuận trong hệ thống chưa chứng minh mọi nguồn áp dụng đã được nhập đủ; truy vấn rỗng không thay kết luận quyền lợi |
| 4. Hai đầu ra riêng | Bản đồ bao phủ; bản đồ lựa chọn nội dung | Bản đồ đầu trả lời thời điểm có nguồn phù hợp hay không; bản đồ sau trả lời có một cấu hình được xác định sau hợp thành và xử lý xung đột hay chưa |

Bảng chưa tự kết luận có hoặc không có bảo hiểm ngày 02/07: đó là vấn đề phải xác minh theo nguồn của chính hợp đồng, không được giải bằng cách kéo dài R1 hoặc lùi R2 tùy ý.

**Bài 2**

A giao B tại [01/03, 01/04), A giao C tại [01/05, 01/10). B và C không giao nhau. Không có khoảng trống tháng 4 vì A bao phủ tháng đó. Hợp các khoảng bao phủ đến trước 01/12; phần thiếu trong miền kỳ vọng là [01/12/2027, 01/01/2028).

Nhập gần nhất là thông tin ghi nhận, không xác nhận thứ tự ưu tiên hoặc mốc tác động nghiệp vụ. Cần nguồn về quan hệ giữa A/B/C. Không tự giải xung đột bằng “last write wins”; có thể dữ liệu sai, nguồn bổ sung hoặc những phiên bản thực sự cạnh tranh cần làm rõ.

**Bài 3**

A dùng V2 do sự kiện 01/07 sau khi nguồn và dữ liệu đã được xác minh.

```text
Lần đầu:
  Sau khấu trừ = 12 - 2 = 10
  Quỹ khả dụng = 40 - 15 - 5 = 20
  Duyệt A = min(10, 25, 20) = 10

Sau bổ sung:
  Chi phí lũy kế = 12 + 8 = 20
  Sau khấu trừ một lần = 20 - 2 = 18
  Quỹ cho tổng A = 40 - 15 - 5 = 20
  Tổng A = min(18, 25, 20) = 18
  Chi thêm A = 18 - 10 = 8

Sau thanh toán bổ sung:
  Tổng đã chi = 15 + 18 = 33
  Giữ chỗ khác = 5
  Khả dụng = 40 - 33 - 5 = 2
```

Ngày nhận bổ sung không đổi ngày sự kiện. Khấu trừ giả định theo sự kiện nên chỉ áp một lần. Nếu chứng từ là bản trùng, phải xác minh và không cộng 8 như dữ kiện của nhánh này. Không lấy 10 khả dụng sau lần đầu làm trần tổng A rồi tiếp tục trừ 10 đã chi.

**Bài 4**

Phạm vi vấn đề phải chỉ ra hợp đồng, người, quyền lợi, thuộc tính trần và vùng hai dòng cùng chứa ngày 20/09. Đã biết hai giá trị và ngày nhập; chưa biết nguồn chấp thuận, mốc hiệu lực và quan hệ sửa đổi. Ngày tiếp nhận 05/10 không giải quyết được xung đột của sự kiện 20/09.

Tạm dừng việc tự động chọn trần từ hai dòng đó; không tự áp 25, 28 hoặc 53. Vẫn có thể tiếp nhận, liên kết chứng từ và xử lý phần độc lập. Cần bộ hợp đồng, xác nhận sửa đổi, lịch sử chấp thuận và người có thẩm quyền về sản phẩm/nghiệp vụ xác nhận theo phân công.

Tìm hồ sơ có sự kiện hoặc mốc kích hoạt nằm trong vùng bị tác động, cùng người/quyền lợi/thuộc tính, bao gồm cả đang xét, đã từ chối, đã chi và giữ chỗ. Sau sửa cần kiểm: lịch có đúng nguồn và không còn giá trị cạnh tranh chưa xử lý; phép tính/tái xét liên kết quyết định cũ và dùng đúng quỹ; thanh toán không được phát hai lần hoặc đếm giữ chỗ và đã chi hai lần. Lưu kết quả phê duyệt trước mọi điều chỉnh tiền.

</details>

## 8. Câu hỏi tự kiểm tra

1. Hai dòng cùng mã hợp đồng và cùng chứa ngày 01/07 có chắc là chồng lấn sai không?
2. Vì sao [01/01, 01/07) và [01/07, 01/10) không tạo lỗ hổng tại ngày 01/07 theo quy ước đã dùng?
3. Khi truy vấn không có phiên bản cho ngày sự kiện, cần phân biệt những loại tình huống nào?
4. Tại sao chỉ so mốc kết thúc của dòng ngay trước có thể báo lỗ hổng giả?
5. Tại sao sửa ngày hiệu lực không đồng nghĩa với cấp lại hạn mức hoặc phát lệnh trả thêm?
6. Một chứng từ bổ sung sau khi V3 bắt đầu có thể tự làm sự kiện cũ chuyển sang V3 không?

<details>
<summary>Gợi ý trả lời câu hỏi tự kiểm tra</summary>

1. Không. Cần cùng người/đối tượng, quyền lợi, nội dung và quan hệ áp dụng. Hai nguồn bổ sung có thể hợp thành một cấu hình; hai người hoặc hai quyền lợi khác nhau có thể cùng hiệu lực bình thường.
2. Biên cuối 01/07 không thuộc khoảng đầu, nhưng biên đầu 01/07 thuộc khoảng sau. Mốc chuyển tiếp có đúng một nơi chứa, nếu nguồn và độ chính xác thời gian thực sự tuân theo quy ước đó.
3. Lỗi hoặc thiếu dữ liệu, gián đoạn bảo vệ có căn cứ, phạm vi không được kỳ vọng liên tục, nguồn chưa đủ rõ và truy vấn sai phạm vi. Không dùng truy vấn rỗng làm kết luận cuối cùng về quyền lợi.
4. Một khoảng dài xuất hiện sớm có thể bao phủ khoảng giữa các dòng ngắn về sau. Cần theo dõi mốc bao phủ xa nhất khi quét, đồng thời kiểm vùng nhiều giá trị cạnh tranh riêng.
5. Lịch điều khoản, sổ sử dụng hạn mức, quyết định hồ sơ và thanh toán là các lớp liên quan nhưng khác nhau. Sửa lịch cần xác định hồ sơ chịu tác động và tái xét; số tiền, người nhận và giao dịch phải qua kiểm soát tương ứng.
6. Không. Cần dùng mốc kích hoạt và phiên bản được xác định cho sự kiện theo điều kiện của quyền lợi. Bổ sung có thể làm thay đổi chi phí hoặc chứng cứ được xác minh; không tự thay ngày sự kiện, tạo hạn mức mới hay thêm khấu trừ.

</details>

## 9. Checklist rà soát đặc tả khoảng hiệu lực

- [ ] Khóa so sánh xác định đúng hợp đồng, kỳ, người/đối tượng, quyền lợi và nội dung.
- [ ] Đã tách nguồn thay thế khỏi nguồn bổ sung hợp lệ.
- [ ] Miền kỳ vọng được xác nhận trước khi báo thiếu đầu kỳ, giữa kỳ hoặc cuối kỳ.
- [ ] Quy ước biên, độ chính xác và múi giờ được nêu rõ.
- [ ] Không tự thêm giờ hoặc độ chính xác mà tài liệu nguồn chưa xác định.
- [ ] Đã kiểm khoảng rỗng, mốc đảo ngược, mốc chưa biết và khoảng chưa có điểm kết thúc.
- [ ] Dự thảo, bị hủy và bản sao được xử lý có căn cứ, không xóa dấu vết nguồn.
- [ ] Đã kiểm giao một phần, bao chứa, trùng hoàn toàn và giao do phạm vi khác nhau.
- [ ] Kiểm bao phủ không nhầm với kiểm có duy nhất cấu hình hợp lệ.
- [ ] Không tự chọn bản mới nhất, bản có lợi hơn hoặc bản được nhập gần nhất.
- [ ] Sự kiện sát biên, kéo dài hoặc chưa rõ mốc được đặc tả thành nhánh riêng.
- [ ] Việc sửa có phê duyệt, biên trước/sau, lý do và mốc ghi nhận.
- [ ] Có danh sách hồ sơ đã quyết định hoặc đang giữ chỗ chịu tác động.
- [ ] Bổ sung và trùng được kiểm theo sự kiện/chứng từ gốc, không theo tên tập tin đơn thuần.
- [ ] Hạn mức chung được bảo toàn qua thay phiên bản; giữ chỗ và đã chi không bị tính hai lần.
- [ ] Người nhận và lệnh thanh toán được kiểm riêng sau quyết định quyền lợi.
- [ ] Các ca độc lập không cộng dồn số dư hoặc kết quả.
- [ ] Có thể giải thích kết quả từ sự kiện đến nguồn, phiên bản, phép tính và quyết định.

## 10. Ghi nhớ

Khoảng trống và chồng lấn là tín hiệu cần phân tích, không phải quy tắc chi trả. Một dòng thời gian đúng phải vừa phản ánh nguồn hợp đồng, vừa cho phép giải thích vì sao một cấu hình được dùng tại sự kiện cụ thể.

Đầu ra tốt không chỉ làm các thanh phiên bản nối liền. Nó chỉ rõ đâu là gián đoạn có căn cứ, đâu là dữ liệu thiếu, đâu là nguồn có thể hợp thành và đâu là xung đột chưa được giải quyết. Sau sửa, phải bảo toàn lịch sử, kiểm hồ sơ bị tác động và giữ đúng quỹ dùng chung.

## Tài liệu tham khảo

Các nguồn được mở đối chiếu ngày 17/12/2026. Chúng hỗ trợ cách đọc phạm vi sửa đổi và biểu diễn khoảng; toàn bộ ca HD-27, mã E01/E02 và số tiền trong bài do bài học tự đặt.

1. [AIA Việt Nam — Thông báo điều chỉnh Quy tắc và Điều khoản các sản phẩm bảo hiểm](https://www.aia.com.vn/vi/ve-chung-toi/truyen-thong/thong-bao/thong-bao-dieu-chinh-quy-tac-dieu-khoan.html): ví dụ về ngày hiệu lực đi cùng nhóm hợp đồng và phạm vi thay đổi. Không áp dụng thông báo này cho sản phẩm khác.
2. [NAIC — What You Need to Know About Adding an Endorsement or Rider to an Existing Insurance Policy](https://content.naic.org/article/what-you-need-know-about-adding-endorsement-or-rider-existing-insurance-policy): vai trò tài liệu sửa đổi trong bộ hợp đồng; bối cảnh Hoa Kỳ, không thay cho nguồn áp dụng tại Việt Nam.
3. [PostgreSQL — Range Types, mục 8.17](https://www.postgresql.org/docs/current/rangetypes.html): biểu diễn biên bao gồm/không bao gồm và các quan hệ khoảng; tham khảo kỹ thuật, không quyết định hiệu lực bảo hiểm.
