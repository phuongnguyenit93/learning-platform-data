# Giới hạn số ca bằng đại diện có lý do thay vì chọn dữ liệu tùy tiện

> **Mục tiêu học tập:** Sau bài này, người học có thể (1) giải thích vì sao kiểm thử không thể thử mọi giá trị và mọi tổ hợp trong nhiều bài toán; (2) phân biệt việc chọn đại diện có căn cứ với việc lấy một vài dữ liệu ngẫu nhiên hoặc thuận tiện; (3) phân vùng đầu vào thành các lớp tương đương và chọn giá trị đại diện cho từng lớp; (4) dùng phân tích giá trị biên để chọn các điểm dễ bộc lộ lỗi; (5) kết hợp điều kiện bằng bảng quyết định, pairwise và kỹ thuật tổ hợp khi phù hợp; (6) ưu tiên ca theo rủi ro, tần suất và khả năng phát hiện; (7) ghi lại lý do chọn và loại bỏ ca để có thể review; và (8) nhận biết khi nào việc giảm số ca làm mất bằng chứng quan trọng, cần kiểm tra sâu hơn hoặc không được phép lấy mẫu.

Bài thuộc chương **Tư duy thiết kế ca** của mô-đun **VALIDATION_TESTING_FUNDAMENTALS**. Mô-đun xây dựng nền tảng kiểm thử phần mềm từ phân biệt *error – defect – failure*, *verification – validation*, cấp độ và loại kiểm thử đến thiết kế test case, chuẩn bị dữ liệu/môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận lỗi và đánh giá mức bao phủ theo rủi ro. Bài này tập trung vào một vấn đề thực tế: khi số giá trị hoặc tổ hợp đầu vào quá lớn, **làm sao chọn ít ca hơn nhưng mỗi ca đều có lý do và vẫn giữ được bằng chứng cần thiết?**

## 1. Vì sao không thể kiểm thử mọi dữ liệu?

Một chức năng thường nhận nhiều đầu vào:
- số lượng;
- giá trị tiền;
- ngày giờ;
- trạng thái;
- loại người dùng;
- quyền;
- ngôn ngữ;
- cấu hình;
- dữ liệu liên quan;
- trạng thái của hệ thống hoặc dịch vụ ngoài.

Ngay cả một trường số nguyên 32-bit cũng có hàng tỷ giá trị. Một biểu mẫu có 8 trường, mỗi trường chỉ có 5 lựa chọn, đã có 390.625 tổ hợp. Nếu thêm vai trò, trình duyệt, trạng thái mạng và dữ liệu lịch sử, số tổ hợp tăng rất nhanh.

Kiểm thử toàn bộ miền đầu vào thường không khả thi về thời gian, chi phí, dữ liệu, môi trường và khả năng đọc kết quả. Tuy nhiên, giảm số ca bằng cách chọn vài giá trị bất kỳ cũng không tạo ra bằng chứng đáng tin. Những giá trị thuận tiện như 1, 2, 3 hoặc “một user bình thường” có thể bỏ qua đúng nơi defect thường xuất hiện: ranh giới, trạng thái đặc biệt, điều kiện kết hợp hoặc dữ liệu bất thường.

Mục tiêu của thiết kế ca là **chọn tập đại diện có căn cứ từ mô hình hành vi và rủi ro**. Mỗi ca được chọn cần trả lời được:
- Nó đại diện cho lớp dữ liệu, điều kiện hoặc tổ hợp nào?
- Vì sao lớp/tổ hợp đó có thể có hành vi khác?
- Nó kiểm tra quy tắc hoặc rủi ro nào?
- Nếu bỏ ca này, bằng chứng nào sẽ mất?
- Có ca nào khác đã bao phủ cùng mục tiêu mà không cần lặp lại?

### 1.1. Giảm số lượng không phải mục tiêu độc lập

Một bộ test nhỏ hơn không tự động tốt hơn. Nếu bỏ các ca quan trọng để đạt một con số đẹp, coverage có thể giảm và defect nghiêm trọng bị bỏ sót.

Một tập test có chất lượng cần cân bằng:
- **Tính đại diện:** mỗi lớp hoặc điều kiện quan trọng có bằng chứng.
- **Khả năng phát hiện:** ca có thể làm lộ defect liên quan.
- **Tính độc lập:** expected result và dữ liệu có căn cứ rõ.
- **Tính hiệu quả:** không lặp lại vô ích các ca có cùng mục tiêu.
- **Khả năng bảo trì:** lý do chọn ca có thể hiểu và cập nhật khi quy tắc thay đổi.

### 1.2. Ví dụ chọn tùy tiện và chọn có lý do

Yêu cầu: khách được đặt tối đa 5 lịch đang hoạt động.

Chọn tùy tiện:
- kiểm tra khách có 1 lịch;
- kiểm tra khách có 2 lịch;
- kiểm tra khách có 3 lịch.

Ba ca này đều ở phía dưới giới hạn và có thể không phát hiện lỗi điều kiện lớn hơn thay vì lớn hơn hoặc bằng.

Chọn có căn cứ:
- 4 lịch: vẫn được phép tạo lịch thứ 5;
- 5 lịch: đã đạt giới hạn, phải từ chối lịch thứ 6;
- 6 lịch: dữ liệu vượt giới hạn (nếu trạng thái này có thể tồn tại do migration hoặc dữ liệu cũ), hệ thống phải xử lý theo chính sách;
- 0 lịch: kiểm tra trạng thái ban đầu và nhánh không có lịch.

Các giá trị được chọn vì chúng kiểm tra phía dưới, tại và phía trên ranh giới, cùng trạng thái ban đầu. Nếu miền dữ liệu không cho phép 6 lịch tồn tại, ca 6 có thể chuyển thành kiểm tra dữ liệu bất hợp lệ hoặc được loại với lý do rõ.

## 2. Mô hình hóa miền đầu vào trước khi chọn dữ liệu

Không thể chọn đại diện tốt nếu chưa hiểu miền hợp lệ và quy tắc. Trước tiên cần xác định:
- kiểu dữ liệu và miền giá trị;
- giá trị bắt buộc hay tùy chọn;
- giới hạn min/max;
- định dạng và đơn vị;
- điều kiện giữa các trường;
- trạng thái trước và sau thao tác;
- ngoại lệ và giá trị không hợp lệ;
- hành vi khi dữ liệu thiếu, null hoặc sai định dạng.

### 2.1. Phân biệt miền cú pháp và miền nghiệp vụ

**Miền cú pháp** nói input có đúng kiểu hoặc định dạng không. **Miền nghiệp vụ** nói input có được phép theo quy tắc sản phẩm không.

Ví dụ trường số điện thoại:
- Cú pháp: chuỗi có định dạng được chấp nhận.
- Nghiệp vụ: số thuộc quốc gia được hỗ trợ, chưa bị khóa, có thể dùng cho tài khoản này.

Một chuỗi có thể đúng cú pháp nhưng không hợp lệ về nghiệp vụ. Test cần chọn đại diện cho cả hai lớp.

### 2.2. Xác định điều kiện và trạng thái có ảnh hưởng

Ví dụ đặt lịch:
- người dùng đã đăng nhập hay chưa;
- có quyền đặt cho người khác hay không;
- slot còn trống hay đã kín;
- lịch có bị hủy hay không;
- có giao dịch thanh toán đang chờ;
- provider có phản hồi hay timeout;
- người dùng đã đạt giới hạn lịch đang hoạt động chưa.

Không nên chỉ chọn giá trị của từng trường riêng lẻ. Hành vi có thể phụ thuộc vào trạng thái và quan hệ giữa các điều kiện.

### 2.3. Dùng test basis để xác định miền

Nguồn có thể gồm:
- requirement và acceptance criteria;
- API schema/contract;
- bảng quyết định;
- state machine;
- policy và quy định;
- dữ liệu lịch sử đã được xác minh;
- defect/incident trước đây;
- giới hạn kỹ thuật và cấu hình được duyệt.

Nếu test basis mâu thuẫn hoặc mơ hồ, cần ghi câu hỏi và xác nhận trước khi kết luận một giá trị là hợp lệ hay không hợp lệ.

## 3. Phân vùng tương đương (Equivalence Partitioning)

**Phân vùng tương đương** chia miền đầu vào thành các nhóm mà các giá trị trong cùng nhóm được kỳ vọng có hành vi tương tự đối với mục tiêu đang kiểm. Thay vì thử mọi giá trị, tester chọn một hoặc một số đại diện từ mỗi lớp.

Các lớp không phải thuộc tính cố định của trường dữ liệu; chúng phụ thuộc vào quy tắc và mục tiêu test.

### 3.1. Ví dụ trường tuổi

Yêu cầu: người dùng từ 18 đến 65 tuổi được đăng ký dịch vụ.

Có thể phân lớp:

| Lớp | Miền | Hành vi mong đợi | Đại diện ban đầu |
|---|---|---|---:|
| E1 | Tuổi nhỏ hơn 18 | Từ chối | 16 |
| E2 | Từ 18 đến 65 | Chấp nhận | 30 |
| E3 | Tuổi lớn hơn 65 | Từ chối | 70 |
| E4 | Không phải số/ngày sinh không parse được | Validation error | "abc" |
| E5 | Thiếu giá trị/null | Xử lý theo required rule | null |

Giá trị 30 đại diện cho lớp hợp lệ; không cần thử 30, 31, 32... nếu các giá trị đó thực sự có cùng hành vi đối với quy tắc này. Tuy nhiên, lớp hợp lệ vẫn cần thêm test biên để kiểm tra điểm 18 và 65.

### 3.2. Lớp hợp lệ và lớp không hợp lệ

Không nên chỉ tạo một lớp "invalid" khổng lồ. Các loại không hợp lệ có thể kích hoạt xử lý khác nhau:
- nhỏ hơn min;
- lớn hơn max;
- sai kiểu;
- sai định dạng;
- thiếu trường;
- null;
- không tồn tại trong danh mục;
- không có quyền;
- trạng thái không cho phép.

Ví dụ API trả 400 cho sai cú pháp, 422 cho vi phạm quy tắc nghiệp vụ và 403 cho thiếu quyền. Nếu gộp tất cả thành một lớp invalid, test có thể bỏ sót mapping lỗi hoặc kiểm soát truy cập.

### 3.3. Lớp tương đương phụ thuộc vào mục tiêu

Với mục tiêu kiểm tra tính toán phí, hai tài khoản khác nhau có thể tương đương nếu cùng loại khách, vùng và trạng thái. Với mục tiêu kiểm tra phân quyền, hai tài khoản thuộc hai tenant khác nhau lại không tương đương.

Do đó hãy hỏi: **tương đương đối với hành vi nào?** Không được phân lớp chỉ dựa trên vẻ ngoài giống nhau.

### 3.4. Khi một lớp cần nhiều đại diện

Một lớp rộng có thể chứa các trường hợp có rủi ro khác nhau:
- đầu lớp và giữa lớp;
- giá trị thường gặp và giá trị cực trị;
- dữ liệu cũ và dữ liệu mới;
- locale khác nhau;
- trạng thái cache;
- vai trò hoặc tenant khác nhau.

Có thể chọn thêm đại diện khi có bằng chứng rằng các phần của lớp không thực sự đồng nhất, hoặc khi lịch sử defect cho thấy một vùng thường gặp lỗi.

## 4. Phân tích giá trị biên (Boundary Value Analysis)

Defect thường xuất hiện ở điểm ranh giới vì code dùng sai toán tử, làm tròn sai, lệch đơn vị hoặc xử lý sai trạng thái chuyển tiếp.

**Boundary Value Analysis (BVA)** chọn các giá trị tại và xung quanh giới hạn của một miền.

### 4.1. Ví dụ khoảng tuổi từ 18 đến 65

Các điểm nên xem:
- 17: ngay dưới min;
- 18: đúng min;
- 19: ngay trên min;
- 64: ngay dưới max;
- 65: đúng max;
- 66: ngay trên max.

| Giá trị | Vai trò | Expected |
|---:|---|---|
| 17 | min - 1 | Từ chối |
| 18 | min | Chấp nhận |
| 19 | min + 1 | Chấp nhận |
| 64 | max - 1 | Chấp nhận |
| 65 | max | Chấp nhận |
| 66 | max + 1 | Từ chối |

Đây là bộ kiểm tra biên hai phía thường dùng. Với số thực, ngày giờ hoặc miền có khoảng cách không đơn giản, cần xác định đơn vị nhỏ nhất và quy tắc so sánh trước khi chọn "ngay dưới" hoặc "ngay trên".

### 4.2. Giá trị biên không chỉ là min và max

Các ranh giới có thể là:
- ngày hết hạn;
- thời điểm bắt đầu hiệu lực;
- ngưỡng miễn phí;
- số lần thử tối đa;
- số item tối đa trong giỏ;
- độ dài chuỗi;
- kích thước file;
- số kết nối;
- số trang;
- trạng thái chuyển từ pending sang expired.

Ví dụ coupon hết hạn lúc 00:00 UTC ngày 1/7. Test cần xác định:
- 1 ms trước thời điểm hết hạn;
- đúng thời điểm hết hạn;
- 1 ms sau thời điểm hết hạn.

Expected phụ thuộc vào chính sách: hết hạn tại thời điểm đó hay vẫn còn hiệu lực đến hết ngày. Nếu không có timezone hoặc semantics rõ, chưa thể chốt expected.

### 4.3. BVA một chiều và nhiều chiều

BVA hai giá trị thường kiểm tra giá trị tại biên và ngay ngoài biên. BVA ba giá trị bổ sung điểm ngay bên trong biên. Cách gọi có thể khác nhau giữa tài liệu; cần mô tả rõ bộ điểm đang dùng.

Khi có nhiều biến số, ví dụ subtotal và số lượt coupon, không nên mặc định chỉ kiểm biên từng biến riêng. Tương tác giữa hai biên có thể tạo defect. Có thể dùng bảng quyết định hoặc chọn tổ hợp có rủi ro cao.

### 4.4. Ranh giới của dữ liệu rời rạc và liên tục

- Số nguyên: min-1, min, min+1 thường rõ.
- Số thập phân: phải xác định precision/scale và bước nhỏ nhất được chấp nhận.
- Ngày: trước, đúng ngày và sau ngày theo timezone.
- Chuỗi: độ dài tối đa, ký tự Unicode, byte length và normalization.
- File: giới hạn theo byte, không chỉ số ký tự.
- Tỷ lệ: 0%, 100%, giá trị vượt miền và cách làm tròn.

Ví dụ một chuỗi có 10 ký tự Unicode có thể chiếm nhiều hơn 10 byte. Nếu giới hạn API tính theo byte, test dùng 10 ký tự ASCII không đại diện cho trường hợp Unicode.

## 5. Kết hợp phân vùng tương đương và giá trị biên

Hai kỹ thuật bổ sung nhau:
- phân vùng tương đương giảm số giá trị bằng cách nhóm hành vi tương tự;
- BVA tập trung vào điểm dễ phát sinh lỗi ở ranh giới của các lớp.

Quy trình gợi ý:
1. Xác định miền hợp lệ/không hợp lệ.
2. Chia thành các lớp có hành vi khác nhau.
3. Chọn đại diện cho từng lớp.
4. Xác định ranh giới của mỗi lớp.
5. Bổ sung điểm ngay trước, tại và sau ranh giới theo đơn vị phù hợp.
6. Kiểm tra các điều kiện kết hợp có rủi ro.
7. Ghi rõ lớp nào đã được bao phủ và lớp nào chưa.

Ví dụ trường số lượng sản phẩm từ 1 đến 20:
- lớp hợp lệ: 1..20;
- lớp không hợp lệ dưới min: nhỏ hơn 1;
- lớp không hợp lệ trên max: lớn hơn 20;
- đại diện lớp hợp lệ: 10;
- điểm biên: 0, 1, 2, 19, 20, 21;
- dữ liệu thiếu, null hoặc sai kiểu được xét riêng nếu contract cho phép nhận các input đó.

Chỉ chọn 10 mà không kiểm 1 và 20 có thể bỏ sót lỗi biên. Chỉ kiểm các điểm biên mà không kiểm đại diện ở giữa có thể bỏ sót lỗi trong lớp hợp lệ nếu logic nội bộ chia nhánh khác.

## 6. Bảng quyết định khi nhiều điều kiện kết hợp

Khi kết quả phụ thuộc nhiều điều kiện, bảng quyết định giúp nhìn rõ các tổ hợp có ý nghĩa và tránh chọn dữ liệu ngẫu nhiên.

### 6.1. Ví dụ áp dụng coupon

Quy tắc:
- coupon còn hạn;
- khách chưa dùng hết lượt;
- đơn đạt ngưỡng;
- sản phẩm không bị loại trừ.

Chỉ khi tất cả điều kiện đều đúng thì coupon được áp dụng.

| Rule | Còn hạn | Còn lượt | Đạt ngưỡng | Sản phẩm hợp lệ | Expected |
|---|---|---|---|---|---|
| R1 | Có | Có | Có | Có | Áp dụng |
| R2 | Không | Có | Có | Có | Từ chối |
| R3 | Có | Không | Có | Có | Từ chối |
| R4 | Có | Có | Không | Có | Từ chối |
| R5 | Có | Có | Có | Không | Từ chối |

Đây là một bộ rule đại diện để xác minh từng điều kiện độc lập trong bối cảnh các điều kiện còn lại đúng. Nó chưa bao phủ mọi tương tác hoặc mọi kết hợp lỗi đồng thời.

### 6.2. Khi nào cần kiểm tra nhiều điều kiện cùng sai?

Nếu yêu cầu quy định thứ tự ưu tiên thông báo lỗi, cần test các trường hợp nhiều điều kiện cùng sai. Ví dụ coupon vừa hết hạn vừa không đủ ngưỡng: hệ thống phải trả lỗi nào? Nếu contract không quan tâm thứ tự, có thể chỉ cần xác minh bị từ chối và không có side effect.

Không nên tự động sinh mọi tổ hợp nếu nhiều tổ hợp không tạo hành vi khác nhau. Nhưng nếu hệ thống có thứ tự validation, mỗi nhánh ưu tiên có thể cần ca riêng.

### 6.3. Bảng quyết định giúp tìm thiếu yêu cầu

Khi điền bảng, các ô trống thường lộ ra câu hỏi:
- Nếu khách đã dùng hết lượt nhưng coupon hết hạn thì message nào ưu tiên?
- Nếu sản phẩm vừa bị loại trừ vừa đạt ngưỡng thì có áp coupon không?
- Nếu không có dữ liệu khách hàng thì xử lý thế nào?

Bảng không chỉ tạo test; nó còn là công cụ làm rõ yêu cầu.

## 7. Giảm tổ hợp bằng pairwise và combinatorial testing

Khi có nhiều tham số, số tổ hợp tăng theo tích các lựa chọn. **Combinatorial testing** chọn tập hợp nhỏ hơn nhưng vẫn bao phủ các tương tác có độ sâu nhất định.

### 7.1. Pairwise testing là gì?

**Pairwise testing** (kiểm thử từng cặp) thiết kế tập ca sao cho mọi cặp giá trị của mọi cặp tham số đều xuất hiện ít nhất một lần trong tập test.

Ví dụ biểu mẫu có:
- Browser: Chrome, Firefox, Safari;
- Role: Admin, Member;
- Locale: vi, en;
- Payment: Card, Wallet.

Kiểm thử toàn bộ có 24 tổ hợp. Pairwise có thể tạo một tập nhỏ hơn nhiều mà vẫn đảm bảo mỗi cặp giá trị giữa hai tham số xuất hiện. Tuy nhiên, không thể kết luận mọi defect đều được phát hiện bởi pairwise. Nó tập trung vào tương tác từng cặp và có thể bỏ sót lỗi chỉ xuất hiện khi ba hoặc nhiều điều kiện kết hợp.

### 7.2. Khi nào pairwise phù hợp?

- Nhiều tham số cấu hình có số lựa chọn hữu hạn.
- Rủi ro tương tác chủ yếu ở từng cặp.
- Không có yêu cầu bắt buộc kiểm toàn bộ tổ hợp.
- Có thể xác định tổ hợp không hợp lệ và ràng buộc.
- Mục tiêu là giảm số ca nhưng vẫn có độ bao phủ tương tác có chủ đích.

Ví dụ ma trận browser × role × locale có thể dùng pairwise để chọn tập ban đầu, sau đó bổ sung ca cụ thể cho browser/role/locale có rủi ro cao.

### 7.3. Khi pairwise chưa đủ

Cần tăng mức tổ hợp khi:
- defect lịch sử phụ thuộc ba hoặc nhiều tham số;
- có trạng thái bảo mật nhạy cảm;
- các tham số có tương tác chặt;
- một tổ hợp cụ thể có hậu quả nghiêm trọng;
- có quy định hoặc contract yêu cầu tổ hợp bắt buộc.

Có thể dùng:
- 3-way hoặc t-way testing;
- bảng quyết định cho logic nghiệp vụ;
- exhaustive testing trên miền nhỏ;
- test theo rủi ro;
- exploratory testing bổ sung.

### 7.4. Ràng buộc và tổ hợp không hợp lệ

Ví dụ hệ thống hỗ trợ:
- Wallet chỉ dùng được trên mobile;
- Safari không hỗ trợ một extension nội bộ;
- role Guest không được dùng payment method doanh nghiệp.

Không nên tạo test cho tổ hợp không thể xảy ra rồi báo fail sản phẩm. Cần ghi constraint, loại tổ hợp không hợp lệ khỏi generator và kiểm tra chính constraint đó nếu nó thuộc yêu cầu.

### 7.5. Kiểm chứng pairwise coverage

Một bảng test nhỏ nhìn có vẻ đa dạng chưa chắc đã bao phủ mọi cặp. Khi dùng pairwise:
1. Liệt kê tham số và toàn bộ mức của mỗi tham số.
2. Ghi các constraint làm một số tổ hợp không hợp lệ.
3. Dùng thuật toán hoặc công cụ covering array để tạo tập.
4. Xác minh mọi cặp giá trị hợp lệ đều xuất hiện.
5. Lưu cấu hình generator và kết quả kiểm tra coverage.
6. Bổ sung các tổ hợp có rủi ro cao mà pairwise không bảo đảm.

Không được tuyên bố pairwise coverage đạt chỉ vì số test đã giảm hoặc vì các hàng trông khác nhau.

## 8. Chọn đại diện theo rủi ro

Kỹ thuật phân lớp và tổ hợp cho biết cách giảm số ca có hệ thống. Phân tích rủi ro giúp quyết định lớp hoặc tổ hợp nào cần thêm test.

Có thể xem xét:
- xác suất xảy ra defect;
- mức độ tác động nếu defect xảy ra;
- số người dùng hoặc giao dịch bị ảnh hưởng;
- khả năng phát hiện trước khi đến người dùng;
- khả năng phục hồi;
- yêu cầu bảo mật, pháp lý hoặc hợp đồng;
- lịch sử lỗi;
- độ phức tạp và số dependency.

### 8.1. Ví dụ ưu tiên

Một API tạo lịch có các trường:
- ngày;
- bác sĩ;
- khung giờ;
- tenant;
- payment method;
- locale.

Rủi ro cao:
- hai người cùng đặt một slot;
- người dùng tenant A truy cập lịch tenant B;
- payment timeout dẫn đến giao dịch trùng;
- timezone chuyển ngày làm đặt sai lịch.

Rủi ro thấp hơn có thể là một nhãn phụ hiển thị sai ở locale ít dùng, tùy tác động sản phẩm.

Vì vậy, dù pairwise đã bao phủ các cặp tham số, nhóm vẫn bổ sung test concurrency cho slot, tenant isolation và timeout/idempotency. Pairwise không thay thế test theo rủi ro.

### 8.2. Ma trận lý do chọn test

| Rủi ro | Đại diện/ca được chọn | Vì sao cần |
|---|---|---|
| Đặt lịch trùng | Nhiều request cùng một slot | Kiểm invariant đồng thời |
| Sai timezone | Thời điểm sát nửa đêm và DST nếu hỗ trợ | Ranh giới ngày giờ |
| Vượt giới hạn | Giá trị limit-1, limit, limit+1 | Lỗi toán tử và biên |
| Sai quyền tenant | User A truy cập dữ liệu B | Cô lập dữ liệu |
| Provider timeout | Response đến sau timeout và retry | Trạng thái không xác định, duplicate |
| Locale | Một số locale hỗ trợ có khác biệt sorting/format | Hành vi phụ thuộc locale |

Ghi lý do giúp reviewer hiểu vì sao test được chọn, và giúp nhóm cập nhật khi rủi ro thay đổi.

## 9. Dùng dữ liệu lịch sử và defect để chọn đại diện

Dữ liệu sử dụng thực tế và defect cũ có thể cung cấp tín hiệu về nơi cần kiểm tra.

### 9.1. Tần suất sử dụng

Một luồng được sử dụng nhiều có thể có rủi ro tác động lớn khi lỗi. Nhưng không nên chỉ kiểm các luồng phổ biến; chức năng ít dùng nhưng quan trọng như hoàn tiền, khôi phục tài khoản hoặc quản trị quyền có thể có hậu quả cao.

### 9.2. Phân bố dữ liệu thực tế

Analytics hoặc log có thể giúp xác định:
- giá trị phổ biến;
- phân bố kích thước;
- loại thiết bị;
- locale;
- trạng thái;
- tỷ lệ lỗi;
- thời điểm tải cao.

Dùng dữ liệu để chọn representative values, nhưng phải bảo vệ thông tin cá nhân, bí mật và dữ liệu nhạy cảm. Có thể tổng hợp, ẩn danh hoặc tạo dữ liệu tổng hợp.

### 9.3. Defect history

Nếu các lỗi trước đây thường xảy ra ở:
- giá trị đúng ngưỡng;
- dữ liệu Unicode;
- request lặp;
- trạng thái timeout;
- account có nhiều tenant;
- bản ghi lịch sử lâu năm;

thì các vùng đó cần được đại diện trong suite. Một defect đã sửa nên tạo regression case phù hợp, không chỉ được ghi trong báo cáo.

### 9.4. Tránh thiên lệch dữ liệu

Dữ liệu production có thể thiên về:
- khách hàng lớn;
- một quốc gia;
- một loại thiết bị;
- một giờ cao điểm;
- dữ liệu mới;
- hành vi của người dùng thường xuyên.

Nếu chỉ dùng dữ liệu phổ biến, nhóm có thể bỏ qua người dùng ít gặp nhưng vẫn nằm trong contract. Kết hợp dữ liệu thường gặp, biên, ngoại lệ và dữ liệu tổng hợp có kiểm soát.

## 10. Khi nào không nên giảm số ca?

Có những vùng không phù hợp với cách chọn ít đại diện:
- yêu cầu pháp lý hoặc audit đòi hỏi bằng chứng cụ thể;
- chức năng thanh toán, tài chính hoặc quyền có hậu quả cao;
- invariant dữ liệu nghiêm trọng;
- miền input nhỏ, có thể exhaustive với chi phí thấp;
- defect chỉ xảy ra ở tổ hợp cụ thể đã biết;
- thuật toán có không gian trạng thái nhỏ nhưng rủi ro cao;
- migration phá hủy hoặc thao tác không thể đảo ngược;
- kiểm soát an toàn hoặc bảo mật bắt buộc.

Trong các trường hợp này có thể:
- chạy exhaustive trên miền hữu hạn;
- tăng interaction strength từ pairwise lên t-way;
- dùng formal methods hoặc model-based testing nếu phù hợp;
- bổ sung independent review;
- kiểm tra nhiều môi trường;
- yêu cầu phê duyệt rủi ro rõ ràng.

**Giảm số ca không được làm mất các kiểm tra bắt buộc hoặc che rủi ro không chấp nhận được.**

### 10.1. Ví dụ exhaustive vẫn hợp lý

Một parser xử lý enum trạng thái có đúng 6 giá trị và mỗi trạng thái có một transition rõ. Kiểm tra toàn bộ 6 giá trị có thể rẻ hơn việc tạo kỹ thuật sampling. Không nên dùng pairwise hoặc chọn một đại diện khi toàn bộ miền nhỏ và quan trọng.

### 10.2. Ví dụ phải tăng tương tác

Một hệ thống phân quyền có:
- 4 role;
- 3 tenant type;
- 5 resource state;
- 3 operation.

Tổng tổ hợp là 180. Nếu một lỗi chỉ xảy ra khi role Support truy cập resource archived của tenant khác qua thao tác export, pairwise có thể không chọn đúng tổ hợp đó. Cần xác định các rule security cụ thể và bổ sung ca có mục tiêu; một số tổ hợp có thể cần kiểm toàn bộ.

## 11. Ghi lại lý do chọn và loại bỏ ca

Một test set có thể nhỏ nhưng phải giải thích được vì sao các ca đại diện là đủ cho mục tiêu đã nêu.

### 11.1. Thông tin nên ghi

- test basis và phiên bản;
- miền input;
- các lớp tương đương;
- giá trị đại diện và lý do;
- ranh giới được kiểm;
- tổ hợp/interaction strength;
- rủi ro được bao phủ;
- ca bị loại và lý do;
- giả định hoặc constraint;
- phần chưa kiểm;
- người review/chấp nhận;
- thời điểm cần xem lại.

### 11.2. Ví dụ rationale

~~~text
Feature: Giới hạn số lịch đang hoạt động
Rule: Một khách có tối đa 5 lịch hoạt động

Equivalence classes:
- 0..4 lịch: còn khả năng tạo lịch
- 5 lịch: đã đạt giới hạn
- >5 lịch: dữ liệu ngoài miền hợp lệ, cần xử lý theo policy
- dữ liệu count thiếu/sai kiểu: validation/data integrity

Selected values:
- 0: trạng thái ban đầu
- 4: ngay dưới giới hạn
- 5: đúng giới hạn
- 6: dữ liệu vượt giới hạn
- null: dữ liệu thiếu nếu API/storage có thể gặp

Rationale:
- 4/5 kiểm toán tử và giới hạn
- 0 kiểm luồng đầu tiên
- 6 kiểm khả năng phục hồi với dữ liệu cũ/bất thường
- null kiểm validation hoặc integrity

Not selected:
- 1, 2, 3: cùng lớp hành vi với 4 cho mục tiêu giới hạn;
  không có nhánh hoặc rủi ro riêng đã biết.

Open risk:
- Concurrency nhiều request cùng tạo lịch cần test riêng.
~~~

Lý do loại 1, 2, 3 chỉ hợp lệ nếu không có điều kiện khác làm hành vi khác. Nếu có pricing tier, quyền hoặc quota theo từng mức, phải chia lớp lại.

### 11.3. Rationale phải được cập nhật

Khi yêu cầu đổi từ tối đa 5 lên tối đa 8, các lớp và đại diện cần xem lại. Không nên giữ rationale cũ vì test vẫn pass. Một rationale lỗi thời có thể khiến suite trông có vẻ đầy đủ nhưng không còn phản ánh contract.

## 12. Kết hợp kỹ thuật để xây một bộ test nhỏ nhưng có căn cứ

Không có kỹ thuật đơn lẻ phù hợp mọi bài toán. Một quy trình kết hợp có thể như sau:

1. **Đọc test basis:** xác định hành vi, miền, giới hạn và ngoại lệ.
2. **Phân vùng tương đương:** nhóm input có cùng hành vi kỳ vọng.
3. **Bổ sung BVA:** chọn giá trị sát các ranh giới.
4. **Bảng quyết định:** xác định các điều kiện kết hợp tạo kết quả khác nhau.
5. **Pairwise/t-way:** giảm tổ hợp tham số độc lập khi phù hợp.
6. **Risk-based selection:** thêm test cho hậu quả cao, defect history và hành vi hiếm nhưng quan trọng.
7. **Exhaustive khi khả thi:** không giảm nếu miền nhỏ hoặc yêu cầu bắt buộc.
8. **Review rationale:** kiểm tra có lớp/rủi ro nào bị bỏ trống.
9. **Lưu test set và traceability:** biết ca nào đại diện cho điều gì.
10. **Cập nhật theo defect:** thêm regression case khi phát hiện lớp hoặc tổ hợp bị bỏ sót.

### 12.1. Sơ đồ lựa chọn

~~~mermaid
flowchart TD
  A["Đọc yêu cầu và xác định miền input"] --> B["Có nhiều giá trị hoặc tổ hợp?"]
  B -- "Không" --> C["Kiểm tra toàn bộ nếu chi phí hợp lý"]
  B -- "Có" --> D["Chia lớp tương đương"]
  D --> E["Chọn đại diện và giá trị biên"]
  E --> F["Có nhiều điều kiện kết hợp?"]
  F -- "Có" --> G["Decision table / pairwise / t-way"]
  F -- "Không" --> H["Risk review"]
  G --> H
  H --> I{"Rủi ro cao hoặc yêu cầu bắt buộc?"}
  I -- "Có" --> J["Bổ sung test sâu hoặc exhaustive"]
  I -- "Không" --> K["Review rationale và coverage"]
  J --> K
  C --> K
  K --> L["Chốt test set và ghi phần chưa kiểm"]
~~~

## 13. Ví dụ xuyên suốt: chọn ca cho chức năng chuyển tiền

### 13.1. Yêu cầu

Một người dùng có thể chuyển tiền khi:
- tài khoản đang hoạt động;
- số dư khả dụng đủ;
- số tiền chuyển từ 10.000 đến 50.000.000 VND;
- tài khoản nhận hợp lệ;
- giao dịch không vượt hạn mức ngày;
- xác thực giao dịch hợp lệ.

Nếu mọi điều kiện đúng, giao dịch được ghi nhận một lần và số dư được cập nhật chính xác. Nếu không đủ điều kiện, không được trừ tiền.

### 13.2. Phân vùng và biên

| Điều kiện | Lớp/biên đại diện |
|---|---|
| Số tiền | Dưới 10.000; 10.000; giá trị giữa; 50.000.000; trên 50.000.000 |
| Số dư | Nhỏ hơn số tiền; bằng số tiền; lớn hơn số tiền |
| Tài khoản | Active; locked; closed; không tồn tại |
| Tài khoản nhận | Hợp lệ; không tồn tại; bị khóa nếu contract có quy tắc |
| Hạn mức ngày | Còn hạn mức; vừa chạm giới hạn; vượt giới hạn |
| Xác thực | Hợp lệ; sai; hết hạn; thiếu |

### 13.3. Không nhân tất cả tổ hợp một cách máy móc

Số lớp có thể tạo ra nhiều tổ hợp. Một bộ cơ bản có thể:
- kiểm happy path với số tiền ở giữa miền;
- kiểm amount tại min và max;
- kiểm ngay ngoài min/max;
- kiểm balance bằng và nhỏ hơn amount;
- kiểm tài khoản locked/closed;
- kiểm người nhận không hợp lệ;
- kiểm hạn mức đúng và vượt;
- kiểm xác thực sai/hết hạn;
- kiểm retry cùng idempotency key;
- kiểm đồng thời hai giao dịch có thể tiêu cùng số dư.

Một số điều kiện cần kết hợp có mục tiêu:
- số dư vừa đủ và amount tại min;
- amount tại max và hạn mức ngày còn đúng bằng;
- tài khoản locked nhưng token hợp lệ;
- timeout sau khi ngân hàng đã ghi nhận giao dịch;
- hai request đồng thời từ cùng tài khoản.

Các tổ hợp này được chọn vì có thể tạo hành vi khác hoặc hậu quả lớn. Pairwise có thể giúp phủ phần tương tác thông thường, nhưng không thay thế các kịch bản tài chính/concurrency bắt buộc.

### 13.4. Ví dụ test set theo mục tiêu

| Test set | Ca trọng tâm | Quyết định hỗ trợ |
|---|---|---|
| Pre-merge fast | Happy path, amount min, invalid auth | Build có đủ điều kiện kiểm tiếp? |
| Transfer rule regression | Min/max, balance, account state, daily limit | Quy tắc chuyển tiền còn đúng? |
| Security | Locked account, auth invalid/expired, recipient access | Quyền và xác thực có được thực thi? |
| Reliability/integration | Timeout, retry, idempotency, provider response | Giao dịch có nhất quán khi lỗi? |
| Concurrency/data integrity | Hai transfer cùng tiêu số dư | Số dư không bị âm hoặc ghi trùng? |
| Release readiness | Tập rủi ro cao từ các suite trên | Có đủ bằng chứng để release? |

### 13.5. Phần chưa kiểm phải được công khai

Ví dụ nhóm chưa test:
- tất cả browser;
- mọi locale;
- mọi giá trị amount;
- mọi tổ hợp tài khoản và trạng thái;
- mọi dạng lỗi của provider.

Báo cáo cần nói test set đã chọn, lý do, phần chưa kiểm và rủi ro còn lại. Không kết luận "đã bao phủ mọi trường hợp" chỉ vì các lớp đại diện đã pass.

## 14. Bài thực hành: giảm số ca cho biểu mẫu đặt lịch

### Bối cảnh

Biểu mẫu đặt lịch có các trường:
- Tuổi: 18–65;
- Loại khách: mới hoặc hiện tại;
- Kênh: web hoặc mobile;
- Locale: vi hoặc en;
- Thanh toán: card hoặc wallet;
- Slot: còn trống hoặc đã kín.

Nếu lấy tích các lựa chọn, có 768 tổ hợp: 48 giá trị tuổi nguyên từ 18 đến 65 nhân với 2 lựa chọn ở mỗi trường còn lại. Nhưng không phải mọi tổ hợp đều cần một test riêng.

### 14.1. Nhiệm vụ

1. Chia tuổi thành lớp hợp lệ và không hợp lệ, thêm các điểm biên.
2. Xác định lớp hành vi cho slot còn trống/đã kín.
3. Chọn các ca để kiểm khách mới và khách hiện tại.
4. Đề xuất pairwise cho kênh, locale và phương thức thanh toán.
5. Xác định tổ hợp rủi ro cao cần bổ sung ngoài pairwise.
6. Ghi rationale cho ít nhất ba giá trị không chọn.
7. Nêu các điều kiện cần exhaustive hoặc kiểm tra sâu.
8. Viết báo cáo ngắn về coverage và phần chưa kiểm.

### 14.2. Gợi ý đáp án

**Tuổi:** dưới 18, 18, đại diện giữa miền, 65, trên 65; kiểm thêm thiếu/sai định dạng nếu API nhận được.

**Slot:** còn trống cho phép tiếp tục; đã kín từ chối hoặc đề xuất slot khác theo contract. Kiểm hai request đồng thời cùng slot nếu tính duy nhất là invariant.

**Khách mới/hiện tại:** có thể ảnh hưởng hồ sơ, ưu đãi hoặc xác thực; không gộp nếu hành vi khác. Chọn ít nhất một ca mỗi lớp và bổ sung biên/rủi ro nếu chính sách khác nhau.

**Pairwise:** dùng covering array hoặc công cụ phù hợp cho Channel × Locale × Payment; xác minh tất cả cặp hợp lệ được phủ và loại tổ hợp không hỗ trợ theo constraint đã xác nhận.

**Tổ hợp rủi ro cao:** mobile + wallet + slot vừa hết; khách hiện tại + slot kín; request lặp khi mạng chập chờn; locale/timezone qua ngày; hai người cùng đặt một slot.

**Rationale loại giá trị:** các tuổi 25, 26, 27 có thể cùng lớp hành vi hợp lệ ở giữa miền nếu không có quy tắc riêng theo tuổi; chỉ cần đại diện đã chọn. Các giá trị 18 và 65 vẫn phải giữ vì là biên. Không loại 18 hoặc 65 chỉ để giảm số ca.

**Exhaustive hoặc kiểm sâu:** enum trạng thái nhỏ; tất cả quyền bắt buộc; concurrency slot; các tổ hợp liên quan thanh toán và dữ liệu cá nhân theo policy.

**Báo cáo:** nêu số lớp, giá trị đại diện, điểm biên, pairwise parameters, ca bổ sung theo risk, tổ hợp bị loại theo constraint và phần chưa kiểm.

### Câu hỏi tự kiểm tra

1. Vì sao không thể kiểm thử mọi giá trị trong nhiều miền đầu vào?
2. Phân vùng tương đương dựa trên nguyên tắc nào?
3. Vì sao lớp "invalid" có thể cần chia thành nhiều lớp?
4. Boundary Value Analysis bổ sung điều gì cho phân vùng tương đương?
5. Khi nào bảng quyết định hữu ích?
6. Pairwise testing bảo đảm điều gì và không bảo đảm điều gì?
7. Khi nào cần 3-way/t-way hoặc exhaustive testing?
8. Vì sao phải chọn đại diện theo rủi ro chứ không chỉ tần suất?
9. Rationale của một test set cần ghi những gì?
10. Vì sao dữ liệu production phổ biến không đại diện cho toàn bộ contract?
11. Khi nào không được giảm số ca?
12. Nếu một test bị loại khỏi suite, cần biết điều gì?

**Định hướng trả lời:** (1) Số giá trị/tổ hợp tăng rất nhanh và chi phí không khả thi. (2) Các giá trị trong một lớp có hành vi dự kiến tương tự đối với mục tiêu cụ thể. (3) Sai cú pháp, thiếu dữ liệu, vượt ngưỡng, thiếu quyền có thể có kết quả khác. (4) Chọn các điểm sát và tại ranh giới dễ phát hiện lỗi toán tử/rounding. (5) Khi kết quả phụ thuộc nhiều điều kiện và cần thấy rule/tổ hợp có ý nghĩa. (6) Pairwise phủ mọi cặp giá trị giữa từng cặp tham số; không bảo đảm lỗi cần ba hay nhiều điều kiện. (7) Khi rủi ro, defect history hoặc yêu cầu bắt buộc đòi hỏi tương tác sâu; exhaustive khi miền nhỏ và chi phí hợp lý. (8) Lỗi ít gặp vẫn có thể gây tác động nghiêm trọng. (9) Test basis, lớp, đại diện, biên, risk, ca loại và phần chưa kiểm. (10) Dữ liệu thực có thể thiên lệch và không chứa ngoại lệ/biên. (11) Khi yêu cầu bắt buộc, rủi ro cao, miền nhỏ hoặc invariant nghiêm trọng. (12) Lý do loại và bằng chứng tương đương đã được ca khác bao phủ.

## 15. Checklist chọn dữ liệu đại diện có căn cứ

**Trước khi chọn**
- [ ] Test basis, phiên bản và owner đã rõ?
- [ ] Miền hợp lệ, không hợp lệ và điều kiện giữa trường được mô tả?
- [ ] Đã phân biệt miền cú pháp và miền nghiệp vụ?
- [ ] Đã nhận diện trạng thái, quyền và dependency ảnh hưởng?

**Khi chọn đại diện**
- [ ] Mỗi lớp tương đương có lý do và giá trị đại diện?
- [ ] Các lớp không hợp lệ quan trọng được tách riêng?
- [ ] Các ranh giới min/max và thời điểm chuyển trạng thái được kiểm?
- [ ] Bảng quyết định bao phủ các rule có kết quả khác nhau?
- [ ] Pairwise/t-way được dùng đúng phạm vi và constraint?
- [ ] Các tổ hợp rủi ro cao có test bổ sung?
- [ ] Exhaustive được cân nhắc khi miền nhỏ hoặc bắt buộc?

**Khi review và bảo trì**
- [ ] Có rationale cho ca được chọn và ca bị loại?
- [ ] Coverage nói rõ lớp, biên, interaction và risk?
- [ ] Phần chưa kiểm và giả định được công khai?
- [ ] Defect history được dùng để cập nhật đại diện?
- [ ] Rationale được xem lại khi requirement hoặc risk đổi?
- [ ] Test expected có căn cứ độc lập và evidence phù hợp?

---

**Ghi nhớ:** Không chọn dữ liệu chỉ vì chúng dễ nhập hoặc dễ viết test. Hãy mô hình hóa miền đầu vào, chia lớp tương đương, kiểm các giá trị biên, dùng bảng quyết định và pairwise/t-way cho các tương tác phù hợp, rồi bổ sung ca theo rủi ro và defect history. Mỗi giá trị đại diện cần có lý do; mỗi ca bị loại cần có giải thích; phần chưa kiểm cần được công khai. Khi miền nhỏ, hậu quả cao hoặc yêu cầu bắt buộc, hãy kiểm tra sâu hoặc exhaustive. **Mục tiêu là giảm trùng lặp mà vẫn giữ đủ bằng chứng cho quyết định chất lượng.**
