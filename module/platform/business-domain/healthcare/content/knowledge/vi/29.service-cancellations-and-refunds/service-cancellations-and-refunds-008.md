# Xử lý hoàn tiền đang chờ, thất bại và xác nhận lại không hoàn trùng

> **Trọng tâm bài học:** Phân tích hồ sơ hoàn đang chờ hoặc thất bại bằng cách tách nghĩa vụ đã duyệt, kết quả của tham chiếu nguồn và kết luận đối chiếu nội bộ. **Nguyên tắc cốt lõi:** Mỗi phần tiền chỉ được tính một lần theo bằng chứng hợp lệ; xác nhận lại cùng hồ sơ không tạo nghĩa vụ mới, còn thất bại của tham chiếu không xóa nghĩa vụ chưa hoàn thành.

## Mục tiêu học tập

1. Phân biệt quyền được hoàn, kết quả từ nguồn và kết quả đối chiếu nội bộ trong một hồ sơ cụ thể.
2. Xác định thông tin còn thiếu hoặc mâu thuẫn trong bộ bằng chứng đang chờ, thất bại hay đến muộn.
3. Tính A, C, H, R và tách tiền hoàn đã xác nhận khỏi phần giảm phải thu của từng bên trả.
4. Thiết kế quy tắc bảo vệ nghĩa vụ, quyền xác nhận và bàn giao để hai hồ sơ không cùng nhận một phần tiền.
5. Lập tiêu chí nghiệm thu cho xác nhận lặp, bằng chứng cũ đến muộn và đính chính kết quả có lưu vết.

## 1. Phạm vi và vấn đề nghiệp vụ

Một dịch vụ đã hủy có thể được duyệt hoàn tiền nhưng khoản hoàn vẫn đang chờ xử lý. Nhân viên ở ca sau không thấy kết quả mới, người bệnh tiếp tục hỏi, còn một màn hình khác lại hiển thị thông tin cũ. Nếu mỗi lần hỏi được xem là một yêu cầu hoàn mới, cơ sở có thể ghi nhận hoặc thực hiện hoàn nhiều lần cho cùng một nghĩa vụ.

Bài học tập trung vào phân tích nghiệp vụ của cơ sở y tế: xác định đúng khoản phải hoàn, đọc bằng chứng trạng thái, bàn giao hồ sơ chưa kết thúc, xử lý ngoại lệ và kiểm soát hoàn trùng. Các mã, số tiền, báo cáo và kết quả nhà cung cấp bên dưới đều **giả lập**. Không có giao dịch thật, thao tác trên hệ thống thanh toán, mã tích hợp, cơ chế gửi lại giao dịch hay hướng dẫn ngân hàng. Bài không hướng dẫn chẩn đoán, điều trị, bút toán thuế hoặc diễn giải pháp luật.

Trong bài, **xác nhận lại** là rà soát và đối chiếu bằng chứng của khoản hoàn đã có. Hoạt động này không tạo ra một khoản hoàn mới, không thay người nhận, không tự thay số tiền và không tự mở lại một tham chiếu đã chốt kết quả.

## 2. Phải xác định đúng đối tượng trước khi đọc trạng thái

### 2.1. Chuỗi liên kết trong nghiệp vụ y tế

| Đối tượng | Vai trò trong ca hoàn tiền | Điều không được suy ra |
|---|---|---|
| Hồ sơ người bệnh | Xác định chủ thể của dịch vụ qua mã nội bộ | Hai hồ sơ nghi trùng không có nghĩa là hai người khác nhau hoặc được hoàn hai lần |
| Lịch hẹn | Ghi nhận kế hoạch đến cơ sở | Hủy lịch không tự chứng minh dịch vụ đã hủy hoặc phát sinh quyền hoàn |
| Lượt khám | Gom diễn biến vận hành của một lần tiếp nhận | Đóng lượt không tự đóng các hồ sơ hoàn đang chờ |
| Chỉ định hoặc yêu cầu dịch vụ | Xác định dòng dịch vụ được duyệt hủy | Không dùng trạng thái của cả lượt để suy ra mọi dòng đều được hoàn |
| Kết quả dịch vụ | Chứng cứ về tiến độ hoặc phiên bản kết quả theo phạm vi được phép đọc | Điều chỉnh kết quả không tự động tạo quyền hoàn và không xóa dấu vết tài chính |
| Khoản thu và phân bổ người trả | Cho biết ai đã trả bao nhiêu cho dòng nào | Phần bảo hiểm dự kiến chịu không đồng nghĩa đã thu được tiền của bảo hiểm |
| Hồ sơ hoàn | Theo dõi một nghĩa vụ hoàn đã xác định phạm vi | Một lần người bệnh hỏi tình trạng không phải một nghĩa vụ mới |
| Tham chiếu nhà cung cấp | Liên kết khoản hoàn được nguồn thanh toán báo cáo | Chỉ có mã tham chiếu chưa đủ chứng minh hoàn thành |

Nếu phát hiện hồ sơ người bệnh trùng, giữ nguyên liên kết đến khoản thu và hồ sơ hoàn trong quá trình rà soát. Gộp hồ sơ cần quyết định có thẩm quyền và lưu vết riêng; không xóa hồ sơ hoàn cũ rồi lập lại để “làm sạch” dữ liệu. Hai lịch hẹn trùng chỉ là tín hiệu cần kiểm tra, không phải căn cứ cộng gấp đôi số tiền phải hoàn.

### 2.2. Tách ba lớp thông tin

Một nhãn “thất bại” không thể trả lời đồng thời cả ba câu hỏi sau:

| Lớp | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Nghĩa vụ nghiệp vụ | Khoản nào đã được duyệt phải trả lại cho bên nào? | Cơ sở còn nghĩa vụ hoàn 400.000 đồng cho bên đã nộp phần người bệnh |
| Kết quả từ nguồn | Tham chiếu cụ thể đang có kết luận gì? | Nguồn giả lập báo đang chờ hoặc báo thất bại |
| Đối chiếu nội bộ | Bằng chứng đã khớp đúng khoản thu, số tiền, bên trả và phạm vi chưa? | Chưa khớp báo cáo, đã khớp hoặc có mâu thuẫn |

Vì vậy có thể tồn tại một hồ sơ **đã duyệt hoàn**, tham chiếu **thất bại được xác nhận**, trong khi nghĩa vụ **vẫn chưa hoàn thành**. Ngược lại, một nguồn báo hoàn thành nhưng sai số tiền hoặc sai khoản thu vẫn chưa đủ điều kiện đóng đối chiếu nội bộ.

Phản hồi “người nhận đã thấy tiền” là một thông tin riêng. Không biến nhãn thành công của nhà cung cấp thành lời khẳng định người nhận chắc chắn đã nhận được tiền. Tên trạng thái và mức bảo đảm phải được định nghĩa theo nguồn áp dụng; không ánh xạ chỉ dựa vào từ ngữ giống nhau.

## 3. Hồ sơ tối thiểu phục vụ xác nhận lại

Mỗi hồ sơ cần cho phép người có quyền lần theo chuỗi **dòng hủy → quyết định hoàn → khoản thu đã phân bổ → tham chiếu nguồn → bằng chứng → kết luận đối chiếu**.

| Nhóm thông tin | Trường nghiệp vụ cần có | Mục đích |
|---|---|---|
| Nhận diện | Mã hồ sơ hoàn, cơ sở, mã lượt, mã dòng dịch vụ, mã khoản thu | Không tìm theo tên người bệnh rồi lựa chọn bằng cảm tính |
| Phạm vi được duyệt | Lý do hủy, phiên bản quyết định, người duyệt, số tiền, đơn vị tiền | Không vượt nội dung đã được chấp thuận |
| Phân bổ bên trả | Bên đã nộp, phần đã thu, phần chưa thu, phần giảm phải thu | Không dùng tiền hoàn cho người bệnh để xử lý công nợ bảo hiểm |
| Liên kết nguồn | Tên nguồn giả lập, mã khoản thu nguồn, mã tham chiếu hoàn | Cùng mã hoàn nhưng khác nguồn vẫn cần phân biệt |
| Bằng chứng | Mã bằng chứng, trạng thái gốc, số tiền, thời điểm hiệu lực, thời điểm tiếp nhận, phiên bản báo cáo | Phân biệt diễn biến mới với tài liệu cũ đến muộn |
| Kết luận | Người rà soát, thời điểm, số tiền được xác nhận, còn vướng gì | Mỗi kết luận phải có căn cứ, không chỉ có dấu chọn |
| Bàn giao | Người phụ trách, mốc rà soát tiếp theo, điểm cần xác minh | Tránh hồ sơ đang chờ bị bỏ quên khi đổi ca |

Không đưa số tài khoản, dữ liệu thẻ, tài liệu nhận dạng thật, chẩn đoán hoặc kết quả chuyên môn vào bảng thực hành. Màn hình thu ngân chỉ cần mã dịch vụ và lý do vận hành đã được phê duyệt, không cần xem toàn bộ hồ sơ sức khỏe.

**Tham chiếu đã chốt** trong mô hình bài học là tham chiếu có kết luận nguồn đã được người có quyền đối chiếu với bộ bằng chứng tương ứng. Khóa kết luận không có nghĩa xóa lịch sử hoặc bảo đảm không bao giờ có đính chính. Khi xuất hiện bằng chứng đính chính đáng tin cậy, mở hồ sơ ngoại lệ có liên kết đến kết luận cũ; không âm thầm sửa kết quả, cũng không tự phát sinh hoàn bổ sung.

## 4. Từ điển trạng thái nội bộ của bài học

Các nhãn dưới đây là quy ước giả lập để luyện phân tích, không phải mã chuẩn FHIR hoặc trạng thái bắt buộc của một nhà cung cấp thật.

| Nhãn theo dõi | Ý nghĩa có giới hạn | Việc nghiệp vụ được phép kết luận | Điều phải ngăn |
|---|---|---|---|
| Chưa đủ thông tin | Thiếu hoặc không xác định được kết quả của đúng tham chiếu | Tiếp tục bảo vệ nghĩa vụ, phân công đối chiếu | Tự coi là chưa từng có khoản hoàn |
| Đang chờ | Có bằng chứng nguồn đang xử lý, chưa có kết luận đủ điều kiện đối chiếu | Duy trì hồ sơ mở, theo dõi theo mốc nội bộ | Lập thêm hồ sơ độc lập cho cùng phần tiền |
| Thất bại đã xác nhận | Bằng chứng đã khớp cho thấy tham chiếu đó không hoàn thành theo định nghĩa của nguồn | Ghi nhận kết quả thất bại của tham chiếu; nghĩa vụ còn tồn tại | Đóng nghĩa vụ hoặc tự coi có quyền hoàn thêm ngay |
| Thành công theo nguồn | Nguồn có kết luận thành công của đúng tham chiếu | Đưa vào bước đối chiếu, chưa khẳng định người nhận đã thấy tiền | Tự đóng hồ sơ chỉ vì có một nhãn thành công |
| Đã đối chiếu khoản hoàn | Bằng chứng nguồn và bảng đối chiếu khớp phạm vi, số tiền, bên trả; đã được xác nhận nội bộ | Tính một lần vào số tiền hoàn đã xác nhận của hồ sơ | Cộng lại khi mở màn hình hoặc xác nhận lần nữa |
| Ngoại lệ cần làm rõ | Có mâu thuẫn về mã, số tiền, phiên bản hoặc kết quả | Giữ toàn bộ bằng chứng và chuyển người có thẩm quyền | Chọn tài liệu thuận tiện nhất để kết thúc hồ sơ |

Một lỗi hiển thị, mất kết nối trong giao diện giả lập hoặc việc không thấy bản ghi mới **không đủ** để gọi là thất bại đã xác nhận. Tương tự, lời nhắn của người bệnh rằng chưa thấy tiền là lý do cần tra soát, không tự chứng minh nhà cung cấp đã thất bại.

### 4.1. Luồng quan sát và đối chiếu

```mermaid
flowchart TD
    A["Hồ sơ hoàn đã có quyết định và liên kết khoản thu"] --> B["Rà soát bộ bằng chứng của tham chiếu đã có"]
    B --> C{"Bằng chứng đủ và khớp?"}
    C -->|Chưa đủ hoặc mâu thuẫn| D["Giữ hồ sơ mở và chuyển ngoại lệ"]
    C -->|Khớp| E{"Kết quả nguồn giả lập"}
    E -->|Đang chờ| F["Theo dõi cùng hồ sơ và bảo vệ phần tiền"]
    E -->|Thất bại| G["Chốt kết quả tham chiếu; nghĩa vụ còn mở"]
    E -->|Thành công| H["Đối chiếu bảng phân bổ và số tiền"]
    H --> I{"Đã được xác nhận trước đó?"}
    I -->|Có| J["Hiển thị kết luận đã có; không cộng thêm"]
    I -->|Chưa| K["Ghi kết luận đối chiếu một lần"]
    F --> B
```

Đây là luồng xử lý thông tin và trách nhiệm, không phải luồng thực thi hoàn tiền. Nhánh thất bại kết thúc ở kết luận của tham chiếu và bàn giao nghĩa vụ còn mở. Quyết định phương án giải quyết tiếp thuộc quy trình được phê duyệt riêng; bài không mô tả cách gửi lại, đổi kênh hay thực hiện giao dịch.

## 5. Kiểm soát không hoàn trùng ở cấp nghiệp vụ

### 5.1. Một nghĩa vụ không được cấp cho hai hồ sơ độc lập

Phạm vi chống trùng phải gắn với quyết định hoàn, dòng hủy, phần thu đã phân bổ và bên đã nộp. Không chỉ so số tiền: hai khoản hoàn khác nhau có thể cùng giá trị. Không chỉ so người bệnh: một người có thể có nhiều khoản thu hợp lệ, còn người nộp tiền có thể là một chủ thể khác theo hồ sơ được phê duyệt.

Trong tình huống giả lập, một dòng dịch vụ bị hủy được duyệt trả lại phần đã thu cho người bệnh. Hồ sơ mở tại quầy, cuộc gọi hỏi tình trạng và phiếu hỗ trợ sau đó đều phải liên kết về nghĩa vụ này. Chúng có thể là nhiều **lượt trao đổi**, nhưng chỉ có một phần tiền được phân bổ cho nghĩa vụ đó.

### 5.2. Phân biệt nghĩa vụ còn lại và phần có thể xét cho yêu cầu khác

Dùng bốn đại lượng cho cùng một phạm vi đã duyệt, cùng bên trả và cùng đơn vị tiền:

- **A**: Tổng số tiền đã thực thu được duyệt phải hoàn trong mô hình, không bao gồm giảm công nợ chưa thu.
- **C**: Tổng khoản hoàn đã được xác nhận qua đối chiếu, mỗi khoản chỉ tính một lần.
- **H**: Phần đang được bảo vệ bởi hồ sơ chưa giải quyết xong, như đang chờ hoặc thất bại đang được rà soát tiếp. Đây là phân bổ theo dõi nội bộ, không phải tiền bị phong tỏa ở ngân hàng.
- **R = A − C**: Nghĩa vụ hoàn chưa hoàn thành theo số liệu được xác nhận.

Trong mô hình, phần còn có thể xét phân bổ cho một đề nghị độc lập là **A − C − H**, với điều kiện các số liệu không âm và các phần không chồng lấn. Nếu dữ liệu cho kết quả âm hoặc chồng lấn, đó là ngoại lệ cần xử lý, không phải lý do âm thầm sửa về số không.

Ví dụ: A = 400.000, C = 0, H = 400.000 thì R vẫn là 400.000 nhưng không có phần tiền tự do để duyệt thêm cho một hồ sơ khác. Khi tham chiếu bị xác nhận thất bại, cơ sở vẫn còn nợ nghĩa vụ 400.000; trong bài, H vẫn giữ 400.000 cho đến khi người có thẩm quyền kết luận phương án tiếp theo. Không tự giải phóng phần này vì một nhãn thất bại.

Khi đối chiếu xác nhận đủ 400.000, C = 400.000 và H = 0, nên R = 0. Xác nhận lại bằng chứng cũ không làm C thành 800.000. Những đại lượng này phục vụ mô hình kiểm soát nghiệp vụ, không thay thế sổ kế toán hoặc hướng dẫn hạch toán.

### 5.3. Những bất biến phải nghiệm thu

1. Một bằng chứng lặp không tạo thêm giá trị hoàn đã xác nhận.
2. Một khoản hoàn có nhiều phiên bản trạng thái vẫn được tính theo kết luận hợp lệ của khoản đó, không cộng từng dòng báo cáo.
3. Không có hai hồ sơ chưa giải quyết cùng giữ một phần tiền được duyệt cho cùng phạm vi.
4. Thất bại của tham chiếu không xóa quyền được hoàn đã được duyệt.
5. Xác nhận nguồn thành công không làm thay đổi số tiền hoặc bên nhận đã duyệt.
6. Thông tin cũ đến sau không tự ghi đè kết luận mới hơn; bằng chứng đính chính thật sự được xử lý qua ngoại lệ có lưu vết.
7. Việc sửa phân bổ hoặc kết luận đã chốt phải có người chịu trách nhiệm, căn cứ và lịch sử trước/sau.

## 6. Sản phẩm mẫu: dịch vụ đã thu một phần từ người bệnh

### 6.1. Dữ kiện ban đầu

Cơ sở giả lập **CS-MAU-08** có hồ sơ **NB-MAU-08**, lịch hẹn **LH-MAU-08**, lượt khám **LK-MAU-08**. Hai dòng dịch vụ có phân bổ nội bộ như sau. Đơn vị là đồng Việt Nam giả lập; không có phí phát sinh, chiết khấu hoặc chênh lệch làm tròn trong ca này.

| Dòng dịch vụ | Tổng giá trị | Người bệnh chịu | Bảo hiểm chịu theo phân bổ giả lập | Thực thu từ người bệnh | Thực thu bảo hiểm |
|---|---:|---:|---:|---:|---:|
| DV-MAU-A, được duyệt hủy | 1.000.000 | 400.000 | 600.000 | 400.000 | 0 |
| DV-MAU-B, giữ nguyên | 500.000 | 200.000 | 300.000 | 200.000 | 0 |
| **Tổng ban đầu** | **1.500.000** | **600.000** | **900.000** | **600.000** | **0** |

Khoản thu **PT-MAU-08** là 600.000, có phân bổ rõ 400.000 cho A và 200.000 cho B. Quyết định hủy **QDH-MAU-08**, phiên bản 1, đã được người có thẩm quyền phê duyệt theo chính sách giả lập của cơ sở:

- Hủy toàn bộ dòng A; chưa có dịch vụ thực hiện hoặc kết quả cần xử lý trong ca này.
- Giảm phần người bệnh phải chịu 400.000 và phần bảo hiểm phải chịu 600.000 của A.
- Duyệt hoàn 400.000 đã thu cho bên nộp phần người bệnh, theo thông tin đã được phê duyệt trong hồ sơ; không có thay đổi người nhận trong bài.
- Phần 600.000 của bảo hiểm chưa thu chỉ được giảm phải thu trong bảng phân bổ giả lập. **Không có khoản tiền 600.000 để hoàn cho bảo hiểm.**

Không suy ra chính sách hoàn từ lý do hủy. Quyết định hợp lệ là đầu vào đã cho của bài; nếu thiếu quyết định thì chưa đủ cơ sở xét hoàn.

### 6.2. Bộ bằng chứng đóng của nhánh P: đang chờ rồi được xác nhận

Bài chỉ sử dụng các bản báo cáo mẫu dưới đây, đã được chuẩn bị cho học tập. Không truy cập nhà cung cấp thật và không tạo thêm giao dịch. Mọi phiên bản E1–E5 đều liên quan đến cùng tham chiếu **NGUON-MAU/PX-008-P**, cùng khoản thu nguồn **THU-NGUON-08** và cùng hồ sơ hoàn **HT-MAU-08-P**.

Các mốc K1, K2, K3 thể hiện thứ tự hiệu lực trong bộ dữ liệu giả lập, không phải cam kết thời gian xử lý. Hai cột hiệu lực và tiếp nhận được tách riêng để luyện xử lý tài liệu đến muộn.

| Bằng chứng | Mốc hiệu lực | Mốc tiếp nhận | Nội dung đã cho | Ý nghĩa để đối chiếu |
|---|---|---|---|---|
| E1, báo cáo phiên bản 1 | K1 | K1 | Đang chờ, 400.000 | Giữ hồ sơ mở và bảo vệ phần 400.000 |
| E2, báo cáo phiên bản 2 | K2 | K2 | Vẫn đang chờ, 400.000 | Cập nhật lần rà soát; không thêm một khoản hoàn |
| E3, báo cáo phiên bản 3 | K3 | K3 | Nguồn xác nhận hoàn thành theo định nghĩa mẫu, 400.000 | Đủ để bắt đầu đối chiếu kết quả nguồn, chưa chứng minh người nhận đã thấy tiền |
| E4, bản lặp nguyên E3 | K3 | Sau K3 | Cùng mã bằng chứng gốc, tham chiếu, phiên bản và số tiền | Không cộng tiền lần nữa |
| E5, bản E1 đến muộn | K1 | Sau K3 | Trạng thái đang chờ cũ | Giữ trong lịch sử, không hạ kết luận về đang chờ |

Bảng đối chiếu mẫu **DC-MAU-08**, phiên bản 1, tại K3 khớp E3 với PT-MAU-08, phần hoàn của A là 400.000, đơn vị tiền, bên nộp và quyết định QDH-MAU-08. Người đối chiếu có quyền xác nhận kết quả này. Bộ dữ liệu **không chứa xác nhận người nhận đã thấy tiền**; trường phản hồi người nhận phải ghi “chưa có thông tin”, không tự điền “đã nhận”.

### 6.3. Diễn biến cần phân tích

**Tại K1:** Hồ sơ HT-MAU-08-P có A = 400.000, C = 0, H = 400.000. Một yêu cầu hỏi tình trạng ở quầy được liên kết vào hồ sơ này. Thông tin người xem có quyền được thấy là “đang chờ, 400.000, mốc đối chiếu K1, đơn vị phụ trách”, không phải “đã trả xong”.

**Tại K2:** Một nhân viên khác tiếp nhận yêu cầu hỏi lại. Nhân viên không lập một nghĩa vụ hoàn mới. Bản E2 chỉ cho biết cùng khoản hoàn vẫn đang chờ. Số tiền A, C, H không đổi. Nếu hồ sơ chưa rõ ai phụ trách hoặc không có mốc rà soát tiếp theo, đó là lỗi bàn giao dù số tiền chưa sai.

**Tại K3:** Người đối chiếu so E3 và DC-MAU-08 với phạm vi đã được duyệt. Kết quả khớp 400.000 được ghi nhận một lần, cùng người xác nhận và bằng chứng. C = 400.000, H = 0, R = 0. Hồ sơ có thể được đánh dấu “đã đối chiếu khoản hoàn 400.000” theo quy ước bài học, nhưng không khẳng định người nhận đã thấy tiền.

**Sau K3:** E4 không làm phát sinh khoản hoàn thứ hai. E5 không đưa hồ sơ về đang chờ. Lượt rà soát mới chỉ ghi rằng bằng chứng đã được đối chiếu với kết luận cũ, số tiền phát sinh mới bằng 0. Nếu sau đó xuất hiện báo cáo đính chính có căn cứ trái với E3, chuyển sang ngoại lệ; không xem mọi thông tin đến sau là bản lặp và cũng không tự trả thêm tiền.

### 6.4. Kiểm tra tổng sau hủy và sau xác nhận

| Đại lượng | Sau duyệt hủy, còn chờ hoàn | Sau đối chiếu xác nhận 400.000 |
|---|---:|---:|
| Giá trị dịch vụ còn giữ | 500.000 | 500.000 |
| Người bệnh còn chịu | 200.000 | 200.000 |
| Bảo hiểm còn chịu, chưa thu | 300.000 | 300.000 |
| Tổng thực thu ban đầu | 600.000 | 600.000 |
| Hoàn đã xác nhận trong mô hình | 0 | 400.000 |
| Thực thu ròng theo số hoàn đã xác nhận | 600.000 | 200.000 |
| Nghĩa vụ hoàn chưa hoàn thành R | 400.000 | 0 |

Ở cột đang chờ, 600.000 không được diễn giải toàn bộ là tiền thu tương ứng dịch vụ còn giữ: trong đó có 400.000 nghĩa vụ hoàn chưa hoàn thành. Sau đối chiếu, 200.000 thực thu ròng cộng 300.000 bảo hiểm còn phải thu khớp 500.000 dịch vụ còn giữ. Không cộng phần giảm phải thu 600.000 của bảo hiểm vào tiền đã hoàn.

### 6.5. Phiếu kết luận đầu ra và lý do thiết kế

Phiếu dưới đây là sản phẩm BA hoàn chỉnh của nhánh P sau khi rà soát hết E1–E5. Đây là bản kết luận từ bộ bằng chứng đóng, không phải lệnh thực hiện hoàn tiền.

| Nội dung phiếu KL-MAU-08-P, phiên bản 1 | Giá trị kết luận mẫu |
|---|---|
| Chuỗi truy nguyên | CS-MAU-08 → NB-MAU-08 → LK-MAU-08 → DV-MAU-A → QDH-MAU-08/v1 → PT-MAU-08 → HT-MAU-08-P |
| Phạm vi được duyệt | Hoàn phần thực thu 400.000 VND giả lập của A cho bên nộp phần người bệnh đã được duyệt; B không thay đổi |
| Tham chiếu và căn cứ | NGUON-MAU/PX-008-P; THU-NGUON-08; E3/v3 tại K3 và DC-MAU-08/v1 đã khớp |
| Kết luận đối chiếu | Đã đối chiếu khoản hoàn 400.000; A = 400.000, C = 400.000, H = 0, R = 0 |
| Bản lặp và bản cũ | E4 liên kết E3, tiền phát sinh mới bằng 0; E5 có hiệu lực K1, lưu lịch sử và không làm lùi kết luận |
| Phân bổ sau hủy | Người bệnh còn chịu 200.000; bảo hiểm còn chịu và chưa thu 300.000; giảm phải thu bảo hiểm 600.000, không hoàn tiền bảo hiểm |
| Phản hồi người nhận | Chưa có thông tin; không suy từ kết quả nguồn thành “đã thấy tiền” |
| Người chịu trách nhiệm | Vai trò nhân sự đối chiếu có quyền, mã giả lập NV-DC-08; ghi xác nhận tại K3 và lượt rà soát sau K3 |
| Bảo toàn lịch sử và ngoại lệ | Giữ E1–E5 cùng kết luận này; tài liệu đính chính mâu thuẫn phải có hồ sơ ngoại lệ liên kết, không tự sửa C hoặc thực hiện khoản hoàn mới |

Ba quyết định thiết kế cần giải thích được khi nghiệm thu:

1. **Chốt theo phạm vi và chuỗi liên kết, không theo tên hoặc số tiền giống nhau.** Điều này bảo vệ đúng 400.000 của A, không đụng 200.000 đã thu của B và không tạo nghĩa vụ thứ hai khi có lịch hẹn hoặc hồ sơ người bệnh nghi trùng.
2. **Tách kết quả nguồn, đối chiếu và phản hồi người nhận.** Phiếu chỉ khẳng định điều E3 cùng DC-MAU-08 chứng minh; mức bảo đảm không bị nâng lên thành lời hứa về tiền đã đến người nhận.
3. **Giữ phiên bản và hai mốc thời gian.** E4 không làm tăng C, E5 không làm lùi kết luận, nhưng tài liệu thực sự đính chính vẫn có đường xử lý ngoại lệ, người chịu trách nhiệm và dấu vết trước/sau.

Nhánh biên thay thế là F ở mục 7: cùng nghĩa vụ 400.000 nhưng C = 0, H = 400.000 và R = 400.000 sau kết luận thất bại. Không ghép số liệu F vào phiếu P. Nếu nhánh P có đính chính thiếu thông tin hoặc sai số tiền, áp dụng ma trận mục 8 thay vì dùng phiếu mẫu để ép kết quả khớp.

## 7. Nhánh F độc lập: thất bại đã được xác nhận

Nhánh F là **phương án thay thế để luyện tập**, không xảy ra nối tiếp nhánh P và không được cộng số tiền hai nhánh. Dùng lại giá trị 400.000 được duyệt hoàn nhưng hồ sơ là **HT-MAU-08-F**, tham chiếu giả lập **NGUON-MAU/PX-008-F**. Bộ dữ liệu đóng gồm:

- **F1:** K1, nguồn báo đang chờ 400.000.
- **F2:** K2, báo cáo đính kèm đúng tham chiếu, đúng khoản thu nguồn, xác nhận kết quả thất bại; theo định nghĩa của mẫu, chưa có khoản hoàn hoàn thành cho tham chiếu này.
- **F3:** K2, bảng đối chiếu mẫu xác nhận F2 khớp phạm vi, số tiền; không có khoản hoàn đã xác nhận khác cho nghĩa vụ này.
- Không có bằng chứng về giao dịch mới hoặc kết quả xử lý tiếp sau K2.

Kết luận đúng tại K2 gồm hai phần: **tham chiếu PX-008-F đã được chốt thất bại theo bộ bằng chứng**, và **cơ sở vẫn còn nghĩa vụ hoàn 400.000**. C = 0, R = 400.000; hồ sơ giữ H = 400.000 trong diện đang giải quyết để tránh phân bổ trùng. Người phụ trách cần nhận bàn giao vấn đề và mốc xem xét tiếp theo do quy định nội bộ xác định.

Không ghi “đã hoàn xong” vì khoản thu ban đầu vẫn tồn tại. Không ghi “được hoàn thêm 400.000” vì đó vẫn là cùng nghĩa vụ. Không mở lại tham chiếu đã chốt để sửa thành thành công. Không mô tả thất bại là lỗi của người bệnh khi bằng chứng không cung cấp nguyên nhân đó.

Nếu chỉ có một dòng lỗi trên màn hình mà chưa có F2 và F3, kết luận phải là **chưa đủ thông tin**, không phải thất bại đã xác nhận. Hướng giải quyết tiếp theo cần được người có thẩm quyền xem xét trong quy trình riêng, sau khi rà soát toàn bộ nghĩa vụ và các khoản liên quan; bài không cấp phép thực hiện giao dịch hoặc hướng dẫn gửi lại.

## 8. Ma trận xử lý bằng chứng và ngoại lệ

| Tình huống quan sát | Kết luận phù hợp | Trách nhiệm tiếp theo |
|---|---|---|
| Cùng tham chiếu, đang chờ, chưa có thông tin khác | Nghĩa vụ mở; bảo vệ phần tiền; không tăng số hoàn đã xác nhận | Người phụ trách theo dõi theo mốc nội bộ |
| Không thấy kết quả mới hoặc chỉ có lỗi hiển thị | Chưa đủ bằng chứng về kết quả | Nhân sự đối chiếu rà soát nguồn bằng chứng được phép sử dụng |
| Nhãn thành công nhưng không có số tiền hoặc không rõ khoản thu | Chưa đủ điều kiện xác nhận khoản hoàn | Làm rõ liên kết, không chọn khoản thu theo số tiền gần giống |
| Thành công 400.000, nhưng quyết định chỉ duyệt 350.000 | Ngoại lệ vượt phạm vi; không tự sửa quyết định để khớp | Người kiểm soát rà soát và lưu dấu vết sai lệch |
| Bản thành công giống hệt bản đã đối chiếu | Bằng chứng lặp; tiền phát sinh mới bằng 0 | Hiển thị kết luận đã có, ghi nhận lượt rà soát nếu cần |
| Bản đang chờ cũ đến sau bản đã đối chiếu | Giữ lịch sử; không làm lùi kết luận | Phân biệt thời điểm hiệu lực với tiếp nhận |
| Hai tài liệu khác nhau cùng tự nhận là kết luận mới nhất | Mâu thuẫn chưa giải quyết | Giữ cả hai, chuyển người có thẩm quyền xác minh |
| Nguồn đính chính kết quả đã chốt | Ngoại lệ có liên kết đến kết luận trước | Không xóa lịch sử, không tự ghi nhận thêm hoặc đảo số liệu |
| Người bệnh nói chưa nhận dù nguồn báo thành công | Ghi riêng phản hồi người nhận; mở tra soát theo phạm vi được phép | Không tự coi là thất bại và không tạo khoản hoàn mới |
| Hai hồ sơ người bệnh được xác định là trùng | Rà soát các liên kết và nghĩa vụ đang mở | Không gộp tiền hoặc xóa hồ sơ hoàn chỉ dựa trên tên trùng |

Mốc quá hạn rà soát là tín hiệu cần người phụ trách hành động, không tự biến trạng thái đang chờ thành thất bại. Cơ sở phải quy định mốc theo dõi, giờ làm việc và cấp nhận bàn giao; bài không áp đặt thời hạn thật hoặc thời điểm tiền chắc chắn tới người nhận.

## 9. Vai trò, quyền truy cập và bàn giao

| Vai trò giả lập | Quyền cần thiết | Giới hạn |
|---|---|---|
| Tiếp nhận hoặc hỗ trợ | Xem tình trạng tóm tắt, ghi lượt hỏi, liên kết hồ sơ có sẵn | Không thay số tiền, bên nhận hoặc xác nhận đã hoàn |
| Thu ngân | Xem khoản thu và phân bổ liên quan, kiểm tra có hồ sơ đang mở | Không tự đánh dấu thành công từ lời nói hoặc ảnh chụp không được đối chiếu |
| Nhân sự đối chiếu | Xem bằng chứng nguồn và bảng phân bổ cần thiết, lập kết luận trong thẩm quyền | Không sửa quyết định duyệt hủy để làm khớp chênh lệch |
| Người kiểm soát hoặc phê duyệt | Rà soát sai lệch, phê duyệt điều chỉnh trong phạm vi được giao | Không xóa kết luận cũ hoặc tự phê duyệt phần việc trái quy tắc phân tách trách nhiệm |
| Kiểm tra nội bộ | Đọc lịch sử và căn cứ theo quyền được cấp | Không thay lịch sử bằng bản tổng hợp không có nguồn |

Một lần bàn giao hồ sơ đang chờ cần có: mã hồ sơ, số tiền còn nghĩa vụ, kết luận gần nhất, bằng chứng đã xem, phần chưa rõ, người nhận trách nhiệm và mốc rà soát tiếp theo. Đóng phiếu hỗ trợ vì đã trả lời câu hỏi không đồng nghĩa đóng hồ sơ hoàn. Ngược lại, một hồ sơ hoàn đã đối chiếu không cấm ghi thêm lượt người bệnh hỏi tình trạng; lượt hỏi chỉ không được biến thành giao dịch mới.

Nhật ký cần phân biệt **đã xem**, **đã đối chiếu**, **đã phê duyệt** và **đã điều chỉnh**. Một nút tên “Xác nhận lại” mà không nêu rõ tác dụng dễ khiến nhân viên hiểu nhầm. Thiết kế nghiệp vụ nên mô tả rõ “rà soát kết quả của tham chiếu hiện có, không phát sinh khoản hoàn”, hiển thị số tiền phát sinh mới bằng 0 khi chỉ đọc lại kết luận đã chốt.

## 10. Tiêu chí nghiệm thu

### 10.1. Các ca nghiệm thu chính

| Dữ kiện đầu vào | Kết quả cần quan sát |
|---|---|
| E1, sau đó một lượt hỏi tình trạng mới | Vẫn một hồ sơ HT-MAU-08-P; A = 400.000, C = 0, H = 400.000 |
| E2 được đọc ở một ca trực khác | Không có nghĩa vụ hoàn mới; có người phụ trách và mốc rà soát tiếp |
| E3 và DC-MAU-08 đã khớp, được người có quyền xác nhận | C = 400.000, H = 0, R = 0; liên kết căn cứ được lưu |
| E4 được rà soát hai lần | C vẫn 400.000; mỗi lần tiền phát sinh mới bằng 0 |
| E5 đến sau K3 | Không lùi về đang chờ; lịch sử giữ cả hiệu lực K1 và tiếp nhận sau K3 |
| Chỉ có F1 và một thông báo lỗi hiển thị | Chưa đủ thông tin để chốt thất bại; không giải phóng phần bảo vệ |
| Có F2 và F3 theo nhánh F | Chốt thất bại của PX-008-F; nghĩa vụ 400.000 vẫn mở; không khẳng định đã hoàn |
| Phần bảo hiểm 600.000 của A chưa được thu | Giảm phải thu theo quyết định; không xuất hiện tiền hoàn bảo hiểm |
| Người hỗ trợ không có quyền xác nhận đối chiếu | Chỉ ghi lượt hỏi và xem tóm tắt; không thay C hoặc quyết định hoàn |

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Cộng E1, E2, E3 thành 1.200.000 đã hoàn | Nhầm các phiên bản trạng thái với ba khoản hoàn; báo cáo vượt nghĩa vụ | Tổng hợp theo khoản hoàn và kết luận hợp lệ: nhánh P chỉ có C = 400.000 sau đối chiếu E3 |
| Dòng A hủy nên ghi ngay “hoàn xong” | Đồng nhất vòng đời dịch vụ với vòng đời hoàn; nghĩa vụ chưa đáp ứng biến mất | Ghi riêng quyết định hủy và hồ sơ hoàn; tại K1, A đã hủy nhưng R vẫn 400.000 |
| Có kết luận thất bại nên đóng nghĩa vụ và bỏ H | Nhầm kết quả của tham chiếu với quyền được hoàn; hồ sơ mới có thể nhận trùng phần tiền | Nhánh F giữ C = 0, R = H = 400.000; chốt tham chiếu nhưng bàn giao nghĩa vụ còn mở |
| Nhấn xác nhận lại hoặc đọc E4 làm C tăng thành 800.000 | Không phân biệt lượt rà soát với khoản hoàn đã xác nhận; báo cáo ghi nhận hai lần | Hiển thị kết luận đã có, liên kết bằng chứng lặp và ghi tiền phát sinh mới bằng 0; C vẫn 400.000 |
| Người bệnh nói chưa nhận nên coi nguồn thất bại và lập khoản khác | Trộn phản hồi người nhận với kết quả nguồn; vừa kết luận thiếu căn cứ vừa có nguy cơ hoàn trùng | Ghi phản hồi riêng, liên kết vào hồ sơ tra soát có trách nhiệm; không tự đổi C, bên nhận hoặc số tiền |
| E5 nhận sau K3 nên đưa hồ sơ về đang chờ | Chọn tài liệu theo giờ tiếp nhận thay vì hiệu lực và phiên bản; kết luận bị lùi sai | Lưu hiệu lực K1 và lần nhận sau K3; giữ kết luận E3, chỉ mở ngoại lệ nếu có đính chính cần xác minh |
| Xóa báo cáo sai hoặc ghi đè kết luận để khớp tổng | Muốn làm sạch báo cáo nhưng làm mất căn cứ và trách nhiệm sửa sai | Giữ bản cũ, liên kết hồ sơ ngoại lệ, ghi nội dung trước/sau và người phê duyệt điều chỉnh trong thẩm quyền |
| Đóng lượt khám hoặc phiếu hỗ trợ thì bỏ hồ sơ hoàn khỏi danh sách | Dùng chung vòng đời cho các đối tượng khác nhau; hồ sơ đang chờ không còn người theo dõi | Duy trì vòng đời hồ sơ hoàn độc lập; trước bàn giao kiểm tra nghĩa vụ, người phụ trách và mốc rà soát dù lượt đã đóng |

## Bài thực hành

Bốn bài độc lập, tăng dần từ phân loại bằng chứng đến thiết kế kiểm soát ngoại lệ. Số tiền đều là VND giả lập; mỗi bài dùng bộ bằng chứng đóng đã nêu, không cộng gộp giữa các bài và không đề xuất giao dịch mới.

### Bài 1: Phân biệt thất bại và thiếu thông tin

**Đầu vào:** Hai hồ sơ X và Y độc lập, mỗi hồ sơ có A = H = 400.000, C = 0. X có F1 báo đang chờ, sau đó chỉ có dòng “không hiển thị được kết quả”. Y có F1 và đủ F2 xác nhận thất bại đúng tham chiếu, đúng khoản thu nguồn; F3 đã đối chiếu khớp số tiền, phạm vi và xác nhận không có khoản hoàn đã xác nhận khác. Không có bằng chứng tiếp theo.

**Đầu ra:** Lập bảng X/Y gồm kết luận về tham chiếu, A/C/H/R, điều không được kết luận và danh mục thông tin phải bàn giao. Giải thích vì sao một lỗi hiển thị khác với thất bại đã xác nhận.

### Bài 2: Phân bổ bên trả

**Đầu vào:** Dòng A bị hủy có giá 1.000.000, người bệnh chịu và đã nộp 400.000; bảo hiểm chịu 600.000 nhưng chưa nộp. Quyết định hợp lệ giảm toàn bộ giá trị A và duyệt hoàn đúng 400.000 đã thu. Dòng B giữ nguyên, người bệnh chịu và đã nộp 200.000, bảo hiểm còn phải thu 300.000. Một bản tổng hợp ghi “đã hoàn 1.000.000 cho A”. Xét riêng hai ảnh chụp số liệu: đang chờ, chưa có hoàn xác nhận; và sau đối chiếu xác nhận đủ 400.000.

**Đầu ra:** Chỉ ra sai sót của bản tổng hợp; lập bảng hai thời điểm với C, R, phần giảm phải thu bảo hiểm của A và thực thu ròng. Kiểm tra tổng còn phải thu và thực thu ròng sau đối chiếu khớp giá trị B.

### Bài 3: Xác nhận lặp và bằng chứng cũ đến muộn

**Đầu vào:** Nhánh P có A = 400.000. E3/v3 hiệu lực K3 đã khớp DC-MAU-08, được người có quyền xác nhận đủ 400.000. Sau đó nhân viên thứ nhất đọc E4 là bản lặp nguyên E3; nhân viên thứ hai đọc E5 là bản đang chờ E1/v1 hiệu lực K1 đến muộn. Không có đính chính mới hoặc phản hồi người nhận.

**Đầu ra:** Lập hai dòng kết quả cho lần đọc E4 và E5: kết luận nguồn đang có hiệu lực, C/H/R, tiền phát sinh mới và cách lưu lịch sử. Viết một tiêu chí Given–When–Then cho mỗi lần đọc, bao gồm thông tin được và không được khẳng định với người bệnh.

### Bài 4: Thiết kế xử lý bằng chứng đính chính

**Đầu vào:** Nhánh P đã đối chiếu E3 tại K3: A = C = 400.000, H = R = 0. Tài liệu D-MAU-08 đến sau, tự nhận đính chính E3 và nêu cùng PX-008-P, nhưng thiếu mã khoản thu nguồn; tính xác thực và liên kết chưa được xác minh. Không có bằng chứng đủ để thay kết luận cũ, không có giao dịch tiếp theo trong dữ liệu.

**Đầu ra:** Lập phiếu ngoại lệ có thông tin đủ/thiếu, kết luận tạm thời, vai trò xử lý, bảy nội dung bàn giao và lịch sử cần giữ. Viết ba tiêu chí Given–When–Then để kiểm tra không tự sửa kết luận, không phát sinh khoản hoàn khác và không vượt quyền truy cập. Không tự hạ kết luận thành thất bại hoặc suy diễn nội dung tài liệu thiếu.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

### Bài 1

| Hồ sơ | Kết luận về tham chiếu | A / C / H / R | Không được kết luận |
|---|---|---|---|
| X | Bằng chứng cuối có đủ căn cứ vẫn là đang chờ; chưa đủ thông tin về kết quả tiếp theo | 400.000 / 0 / 400.000 / 400.000 | Không chốt thất bại từ lỗi hiển thị, không giải phóng H |
| Y | Tham chiếu được chốt thất bại theo F2 và F3, nghĩa vụ chưa hoàn thành | 400.000 / 0 / 400.000 / 400.000 | Không ghi đã hoàn xong hoặc được hoàn thêm một khoản 400.000 |

Mỗi bàn giao ghi đủ mã hồ sơ, số tiền còn nghĩa vụ, kết luận gần nhất, bằng chứng đã xem, phần chưa rõ, người nhận trách nhiệm và mốc rà soát tiếp theo theo quy định nội bộ. Với X, phần chưa rõ là kết quả nguồn sau F1; với Y, là phương án xử lý nghĩa vụ còn mở cần người có thẩm quyền xem xét riêng. F2/F3 là bằng chứng có liên kết và đã được đối chiếu; lỗi hiển thị chỉ mô tả việc không nhìn thấy dữ liệu, không chứng minh kết quả nguồn.

### Bài 2

Bản tổng hợp sai vì gộp tiền thực thu với giảm công nợ chưa thu. Chỉ 400.000 của A là tiền thực thu được duyệt hoàn; 600.000 bảo hiểm của A là giảm phải thu, không phải tiền đã hoàn.

| Thời điểm | C | R | Giảm phải thu bảo hiểm của A | Thực thu ròng theo C |
|---|---:|---:|---:|---:|
| Đang chờ | 0 | 400.000 | 600.000 | 600.000 |
| Đã đối chiếu đủ khoản hoàn | 400.000 | 0 | 600.000 | 200.000 |

Sau đối chiếu, 200.000 thực thu ròng cộng 300.000 bảo hiểm còn phải thu của B bằng 500.000 giá trị B. Khi còn chờ, 600.000 thực thu ròng theo C vẫn bao gồm 400.000 nghĩa vụ hoàn chưa hoàn thành, nên không được coi toàn bộ là phần đã giữ hợp lệ cho B. Phần người bệnh giảm 400.000 được xử lý qua nghĩa vụ hoàn của tiền đã thu, không cộng lần nữa vào giảm phải thu bảo hiểm.

### Bài 3

| Lượt đọc | Kết luận nguồn có hiệu lực trong dữ liệu | C / H / R | Tiền phát sinh mới | Lưu lịch sử |
|---|---|---|---:|---|
| E4 | E3/v3 tại K3, đã đối chiếu | 400.000 / 0 / 0 | 0 | Gắn E4 về bằng chứng gốc E3, ghi nhận lượt rà soát, không tạo giá trị hoàn mới |
| E5 | E3/v3 tại K3, không đổi vì E5 có hiệu lực K1 | 400.000 / 0 / 0 | 0 | Giữ cả mốc hiệu lực K1 và mốc tiếp nhận sau K3, không coi E5 là đính chính |

- **Given** E3 đã đối chiếu đủ 400.000; **When** người có quyền rà soát E4 lặp nguyên E3; **Then** C vẫn 400.000 và tiền phát sinh mới bằng 0; tóm tắt ghi đã đối chiếu khoản hoàn, phản hồi người nhận vẫn “chưa có thông tin”.
- **Given** kết luận E3 có hiệu lực K3; **When** đọc E5/v1 hiệu lực K1 đến muộn; **Then** giữ E3, lưu E5 vào lịch sử và không đổi thành đang chờ; không khẳng định người nhận đã thấy tiền.

Lý do là lượt đọc và dòng trạng thái không phải khoản hoàn mới. Bằng chứng cũ đến muộn không có giá trị tự động ghi đè một kết luận có hiệu lực sau nó.

### Bài 4

Phiếu ngoại lệ liên kết HT-MAU-08-P, PX-008-P, E3, DC-MAU-08 và kết luận K3. Thông tin đã có là mã tài liệu D-MAU-08, nội dung tự nhận đính chính, tham chiếu được nêu và lần tiếp nhận; thông tin chưa đủ là mã khoản thu nguồn, căn cứ xác thực và liên kết đáng tin cậy đến khoản đang đối chiếu. Không tự điền dữ kiện thiếu.

Kết luận tạm thời là **ngoại lệ cần làm rõ; chưa đủ căn cứ thay kết luận cũ**, không phải “đã chứng minh thất bại”. Giữ số liệu được xác nhận hiện có A = C = 400.000, H = R = 0 và hiển thị rõ ngoại lệ đang mở. C không bị ghi đè từ tài liệu chưa đủ căn cứ; không coi số liệu cũ là bằng chứng vấn đề đính chính đã được giải quyết.

Nhân sự đối chiếu tiếp nhận theo quyền; người kiểm soát có thẩm quyền xem xét việc xác minh hoặc điều chỉnh. Nhân viên hỗ trợ chỉ thấy tóm tắt và ghi lượt hỏi. Bàn giao bảy nội dung: mã hồ sơ; số tiền nghĩa vụ theo kết luận hiện có là 0 kèm cảnh báo đang có ngoại lệ liên quan 400.000; kết luận K3; bộ bằng chứng đã xem; thông tin còn thiếu; người nhận trách nhiệm; mốc rà soát nội bộ. Giữ E1–E5, E3 và DC-MAU-08 bản gốc, quyết định hoàn, kết luận cũ, D-MAU-08, vai trò/người thao tác và lịch sử trước/sau nếu về sau được duyệt điều chỉnh.

1. **Given** D-MAU-08 thiếu liên kết khoản thu; **When** người có quyền rà soát; **Then** lập ngoại lệ liên kết kết luận cũ và không tự đổi C hoặc trạng thái nguồn đã chốt, vì dữ kiện chưa đủ chứng minh đính chính.
2. **Given** hồ sơ đã đối chiếu 400.000 và ngoại lệ còn mở; **When** có thêm lượt hỏi về D-MAU-08; **Then** lượt hỏi gắn cùng hồ sơ, tiền phát sinh mới bằng 0, không mở khoản hoàn thay thế, vì lượt hỏi không tạo nghĩa vụ mới.
3. **Given** nhân viên hỗ trợ không có quyền xác nhận; **When** mở tóm tắt ngoại lệ; **Then** chỉ xem tình trạng cần thiết và ghi lượt hỏi, không thay C, người nhận hoặc quyết định; nhật ký ghi đúng vai trò, vì quyền hỗ trợ khác quyền đối chiếu/phê duyệt.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “đã duyệt hoàn” và “đã đối chiếu khoản hoàn” phải là hai kết luận khác nhau?
2. Cùng người bệnh, cùng số tiền nhưng khác dòng dịch vụ có đủ để kết luận là hồ sơ hoàn trùng không?
3. Khi A = 400.000, C = 0 và H = 400.000, tại sao R = 400.000 nhưng phần có thể xét phân bổ độc lập bằng 0?
4. Khi nào bản nhận sau có thể cần mở ngoại lệ thay vì bị coi là bản cũ đến muộn?
5. Nguồn báo thành công có chứng minh người nhận đã thấy tiền hoặc bảo hiểm đã thực nộp không?
6. Nếu phiếu hỗ trợ đã đóng sau khi trả lời người bệnh, hồ sơ hoàn đang chờ có được ngừng theo dõi không?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. **Duyệt hoàn xác định quyền và phạm vi phải hoàn; đối chiếu xác nhận kết quả theo bằng chứng.** Có quyết định không chứng minh khoản hoàn đã hoàn thành; phải giữ nghĩa vụ mở nếu kết quả chưa đủ căn cứ.
2. **Không.** Cần so quyết định, dòng hủy, phần khoản thu đã phân bổ, bên nộp và liên kết hồ sơ; số tiền giống nhau có thể thuộc hai nghĩa vụ hợp lệ. Tên người bệnh hay hồ sơ nghi trùng chỉ là tín hiệu rà soát.
3. **R thể hiện nghĩa vụ còn lại, còn H là phần đang được hồ sơ mở bảo vệ.** R = A − C = 400.000, nhưng A − C − H = 0 nên không còn phần chưa phân bổ cho một hồ sơ độc lập; H không phải tiền phong tỏa ở ngân hàng.
4. **Khi có dấu hiệu đính chính hoặc mâu thuẫn đáng xem xét về nội dung, phiên bản hay liên kết.** Phải giữ bằng chứng, xác minh nguồn và chuyển đúng thẩm quyền; không chỉ dựa vào giờ tiếp nhận để ghi đè hoặc bỏ qua tài liệu.
5. **Không.** Kết quả nguồn của một tham chiếu có phạm vi riêng; việc người nhận thấy tiền là thông tin khác, còn phần bảo hiểm đã nộp phải có bằng chứng thu và phân bổ tương ứng. Không suy diễn hai điều này từ nhãn thành công.
6. **Không.** Phiếu hỗ trợ kết thúc lượt trao đổi, không kết thúc nghĩa vụ hoàn. Hồ sơ đang chờ vẫn cần người phụ trách, bằng chứng gần nhất và mốc rà soát tiếp theo để tránh bỏ quên nghĩa vụ.

</details>

## Checklist trước khi xuất bản

- [ ] Phân biệt rõ hồ sơ người bệnh, lịch hẹn, lượt khám, dòng dịch vụ, kết quả, khoản thu và hồ sơ hoàn trong ca mẫu.
- [ ] Mỗi hồ sơ hoàn truy nguyên được quyết định/phiên bản, dòng hủy, phần thực thu, bên nộp và tham chiếu nguồn.
- [ ] Từ điển tách quyền được hoàn, kết quả nguồn và kết luận đối chiếu; không biến “thành công” thành “người nhận đã thấy tiền”.
- [ ] Bảng A/C/H/R khớp từng nhánh, không âm và không phân bổ chồng lấn; nhánh P và F được kiểm tra độc lập.
- [ ] Ca đang chờ giữ nghĩa vụ và trách nhiệm theo dõi; lỗi hiển thị không bị dùng làm bằng chứng thất bại.
- [ ] Ca thất bại được xác nhận chốt đúng tham chiếu nhưng giữ nghĩa vụ còn mở, không tự bỏ H hay tạo khoản hoàn khác.
- [ ] Đọc E4 nhiều lần vẫn có C = 400.000 và tiền phát sinh mới bằng 0; E5 không làm lùi kết luận E3.
- [ ] Tài liệu đính chính hoặc sai số tiền đi vào ngoại lệ có liên kết, người phụ trách và lịch sử trước/sau; không xóa bằng chứng cũ.
- [ ] Phần bảo hiểm chưa thu chỉ giảm phải thu; tổng thực thu ròng 200.000 cộng phải thu 300.000 khớp dịch vụ còn giữ 500.000.
- [ ] Nhân viên hỗ trợ không đổi C, bên nhận hoặc quyết định; quyền xem bằng chứng và nhật ký giới hạn theo vai trò.
- [ ] Bàn giao đủ bảy nội dung ở mục 9 và không ngừng theo dõi hồ sơ hoàn chỉ vì đóng lượt khám/phiếu hỗ trợ.
- [ ] Bài chỉ dùng dữ liệu giả lập và bằng chứng đóng; không có giao dịch, gửi lại giao dịch, thông tin tài khoản thật, hướng dẫn chuyên môn y tế hoặc diễn giải pháp luật.

## Tài liệu tham khảo

- [Stripe Support: Understanding refund statuses](https://support.stripe.com/questions/understanding-refund-statuses?locale=en-GB) — Tra cứu phân biệt ý nghĩa nhãn trạng thái phía nguồn và việc người nhận đã thấy tiền. Chỉ dùng khái niệm, không sử dụng thao tác, thời hạn hay hướng dẫn xử lý thanh toán trong nguồn.
- [HL7 Terminology 5.5.0: Payment Status Codes](https://terminology.hl7.org/5.5.0/CodeSystem-paymentstatus.html) — Tra cứu sự khác nhau giữa “đã gửi” và “đã được bên nhận nhận”. Đây là phiên bản cố định của bộ mã mẫu, không phải bộ trạng thái hoàn tiền đầy đủ và không ánh xạ tự động sang nhãn nội bộ của bài.
- [HL7 FHIR R4: PaymentReconciliation, Scope and Usage; Boundaries and Relationships](https://hl7.org/fhir/R4/paymentreconciliation.html) — Tham khảo nguyên tắc liên kết khoản tiền với các hạng mục được phân bổ để đối chiếu; phân biệt quyết định quyền lợi với bằng chứng thanh toán. Phạm vi gốc là đối chiếu khoản thanh toán của bên chi trả, không phải quy trình hoàn tiền người bệnh của bài.
- [HL7 FHIR R4: AuditEvent, Background and Context](https://hl7.org/fhir/R4/auditevent.html) — Tham khảo mục đích lưu vết sự kiện, chủ thể, kết quả và giới hạn truy cập nhật ký. Nhật ký giúp kiểm tra trách nhiệm nhưng tự nó không chứng minh tiền đã được người nhận nhận.

Các nguồn hỗ trợ phân biệt khái niệm, không cung cấp chỉ dẫn thực hiện trong bài. Bộ trạng thái đang chờ/thất bại/xác nhận, dữ kiện K1–K3, phần bảo vệ H và điều kiện nghiệm thu là mô hình học tập do bài quy định, không phải cam kết của nhà cung cấp thật hoặc quy tắc pháp lý. Khi phân tích một cơ sở thực tế, BA cần làm rõ định nghĩa trạng thái, phạm vi bằng chứng và thẩm quyền trong quy trình đã được phê duyệt trước khi thiết kế chi tiết.
