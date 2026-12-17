# Thu khoản nhập học và đối soát người đã hoàn tất

> **Trọng tâm bài học:** Đối soát từ giao dịch nguồn đến nghĩa vụ của từng hồ sơ để xác định đúng ai đã hoàn tất nhập học, không chỉ ai đã chuyển tiền. **Nguyên tắc cốt lõi:** Tách tiền nhận, phân bổ, điều kiện tài chính và điều kiện nhập học toàn bộ; mỗi kết luận phải truy được cơ sở đào tạo, chương trình áp dụng cho khóa và phiên bản chính sách.

## Mục tiêu học tập

- Phân biệt giao dịch nguồn, thông báo thanh toán, phân bổ nghĩa vụ và kết luận hoàn tất nhập học.
- Thiết lập bộ khoản thu theo chương trình, khóa, đợt nhập học và phiên bản chính sách của cơ sở đào tạo.
- Tính tiền đến hạn, tiền phân bổ, số dư và công nợ gia hạn mà không cộng miễn giảm vào tiền thu.
- Kiểm chứng danh sách hoàn tất bằng cả điều kiện tài chính, thời hạn và điều kiện ngoài tài chính.
- Xử lý giao dịch trùng, chưa nhận diện, nộp muộn, hoàn hoặc đảo thu bằng dấu vết có thể tái hiện.

## 1. Mục tiêu và phạm vi nghiệp vụ

Trong quy trình nhập học, thông báo “thanh toán thành công” chưa đủ để kết luận một thí sinh đã hoàn tất nhập học. Cơ sở đào tạo còn phải biết tiền thuộc hồ sơ nào, thanh toán cho khoản nào, có đáp ứng đúng chính sách áp dụng cho khóa đó không và các điều kiện ngoài tài chính đã hoàn thành chưa.

Bài học tập trung vào bốn việc:

- Xác định các khoản phải thực hiện tại thời điểm nhập học.
- Thu nhận và đối chiếu bằng chứng thanh toán với nghĩa vụ của từng hồ sơ.
- Phân loại đúng người đủ điều kiện tài chính và người hoàn tất toàn bộ nhập học.
- Xử lý thiếu tiền, thừa tiền, sai mã, miễn giảm, gia hạn và hoàn tiền mà không làm sai danh sách nhập học.

Đây là nghiệp vụ thuộc **BUSINESS_DOMAIN_EDUCATION**. Các quy trình như ghi nhận doanh thu, xuất hóa đơn hay hạch toán chi tiết cần phối hợp với bộ phận tài chính theo chính sách của cơ sở đào tạo; không thể suy ra chỉ từ tên “khoản nhập học”. Những con số và quy định dưới đây là dữ liệu học tập giả lập, không phải quy định chung của ngành giáo dục.

## 2. Phân biệt những đối tượng dễ nhầm

| Đối tượng | Ý nghĩa trong bài | Không được đồng nhất với |
|---|---|---|
| Hồ sơ nhập học | Hồ sơ của một người trúng tuyển vào một chương trình, khóa và đợt nhập học xác định | Tài khoản người dùng hoặc tên người chuyển tiền |
| Khoản phải thu | Nghĩa vụ có mã khoản, số tiền, hạn và chính sách áp dụng | Dòng tiền thực nhận tại ngân hàng |
| Giao dịch thanh toán | Một lần chuyển tiền hoặc thanh toán có định danh từ kênh thu | Một lần ngân hàng gửi thông báo về giao dịch đó |
| Phân bổ thanh toán | Gắn một phần tiền đã xác minh vào một nghĩa vụ cụ thể | Chỉ tìm thấy tên thí sinh trong nội dung chuyển khoản |
| Đủ điều kiện tài chính nhập học | Đáp ứng các yêu cầu tài chính đến hạn tại cửa kiểm soát nhập học | Đã trả toàn bộ học phí của chương trình |
| Hoàn tất nhập học | Đáp ứng cả điều kiện tài chính và các điều kiện nhập học khác | Chỉ có biên lai hoặc đã được cấp mã sinh viên sơ bộ |

Một người có thể có nhiều hồ sơ xét tuyển hoặc nhiều đề nghị nhập học. Không được cộng tiền ở hồ sơ này sang hồ sơ khác chỉ vì cùng số điện thoại hay cùng căn cước. Chuyển tiền giữa các hồ sơ phải có quy trình điều chỉnh được cơ sở đào tạo phê duyệt.

### Ranh giới với đăng ký học phần

- **Học phần** là đơn vị kiến thức trong chương trình, ví dụ “Cơ sở dữ liệu”.
- **Lớp học phần** là một lớp mở để giảng dạy học phần trong một kỳ học cụ thể.
- **Kỳ học** là khoảng tổ chức đào tạo và tính nghĩa vụ theo lịch học vụ.
- **Lần đăng ký** ghi nhận việc sinh viên đăng ký một lớp học phần ở một thời điểm, có thể phát sinh học lại.
- **Lần thi** là một lần dự thi hoặc đánh giá theo quy chế của học phần, không phải lần nộp học phí.

Khoản tạm thu lúc nhập học không tự tạo lần đăng ký học phần hay lần thi. Điều kiện tiên quyết, trùng lịch, tranh suất cuối và danh sách chờ thuộc quy trình đăng ký lớp học phần. Khi tính học phí sau đăng ký, hệ thống mới đối chiếu số tín chỉ, học lại hoặc tín chỉ được công nhận theo chương trình áp dụng cho khóa và chính sách tương ứng. Không lấy một khoản tạm thu làm bằng chứng rằng sinh viên đã đủ điều kiện học mọi lớp.

## 3. Bộ chính sách giả lập dùng xuyên suốt

Cơ sở đào tạo **An Hòa** mở đợt nhập học `NH-2027-D1` cho khóa `K2027`, chương trình Công nghệ thông tin `CNTT-K2027-v3`. Quy định tài chính nhập học là `AH-NH-2027-v2`.

| Nội dung | Quy tắc giả lập của An Hòa |
|---|---|
| Đối tượng áp dụng | Hồ sơ được nhận vào CNTT, khóa K2027, đợt NH-2027-D1 |
| Phí nhập học `NH-PHI` | 500.000 đồng; là khoản bắt buộc nếu không có quyết định miễn |
| Tạm thu học phí `HP-TU` | 3.000.000 đồng cho kỳ HK1-2027; được chuyển thành khoản đã ứng trước khi tính học phí chính thức |
| Khoản tùy chọn | Đăng ký ký túc xá 1.000.000 đồng; không chặn hoàn tất nhập học trong tình huống này |
| Hạn thực hiện | 17:00 ngày 20/08/2027, múi giờ UTC+07:00 |
| Bằng chứng thời gian | Thời điểm ghi có do ngân hàng cung cấp; không dùng thời điểm người học bấm gửi hoặc thời điểm hệ thống nhận thông báo |
| Đối soát bổ sung | Tiếp nhận dữ liệu đến 12:00 ngày 21/08/2027 để xử lý bản ghi đến chậm; không tự kéo dài hạn thanh toán |
| Miễn, giảm, gia hạn | Chỉ có hiệu lực khi quyết định đã được duyệt, đúng hồ sơ, khoản thu và thời hạn |
| Sai số thiếu tiền | 0 đồng; không tự bỏ qua chênh lệch nhỏ |
| Thanh toán quá hạn | Ghi nhận tiền thực nhận, nhưng phải được duyệt ngoại lệ trước khi xác nhận đủ điều kiện nhập học |
| Hoàn tất nhập học | Còn đề nghị nhập học hợp lệ, đã xác nhận theo học, đủ hồ sơ bắt buộc và đáp ứng điều kiện tài chính |

Chương trình đào tạo và chính sách tài chính là **hai phiên bản khác nhau**. `CNTT-K2027-v3` xác định chương trình áp dụng cho khóa; `AH-NH-2027-v2` xác định điều kiện thu tiền tại đợt nhập học. Chỉ lưu một nhãn “chính sách hiện tại” sẽ không đủ để tái hiện kết quả cũ.

Nếu An Hòa ban hành phiên bản mới, cần xác định rõ hiệu lực với hồ sơ nào: chỉ hồ sơ mới, toàn bộ hồ sơ chưa chốt hay cả những hồ sơ đã hoàn tất. Không áp dụng ngầm hồi tố bằng cách thay cấu hình và tính lại tất cả người học.

## 4. Xác lập nghĩa vụ trước khi thu

### 4.1. Một dòng nghĩa vụ cần thể hiện điều gì?

Ví dụ hồ sơ `HS-01` phải có hai dòng độc lập:

| Mã nghĩa vụ | Mã khoản | Số tiền ban đầu | Thuộc hồ sơ | Chính sách |
|---|---|---:|---|---|
| `NV-01-A` | NH-PHI | 500.000 | HS-01 | AH-NH-2027-v2 |
| `NV-01-B` | HP-TU | 3.000.000 | HS-01 | AH-NH-2027-v2 |

Mỗi dòng còn cần ghi nhận cơ sở đào tạo, chương trình, khóa, đợt nhập học, kỳ học liên quan nếu có, tiền tệ, hạn thực hiện, trạng thái hiệu lực và quyết định điều chỉnh. Việc tách dòng giúp biết người học được miễn phí nhập học nhưng vẫn phải nộp tạm thu học phí.

**Không dùng tổng tiền bằng nhau để thay thế việc kiểm tra đúng khoản.** Một triệu đồng nộp cho ký túc xá không mặc nhiên làm giảm thiếu tiền ở `HP-TU`. Nếu cho phép chuyển khoản đã thu sang nghĩa vụ khác, cần có yêu cầu, thẩm quyền và dấu vết điều chỉnh.

### 4.2. Phân biệt miễn, giảm và gia hạn

| Cơ chế | Tác động tại thời điểm nhập học | Phần phải tiếp tục theo dõi |
|---|---|---|
| Miễn phí 500.000 đồng đã duyệt | Không còn phải nộp khoản phí đó | Quyết định miễn, phạm vi, ngày hiệu lực |
| Giảm một phần | Giảm số tiền phải thực hiện theo quyết định | Số tiền còn lại và căn cứ giảm |
| Gia hạn 2.000.000 đồng học phí | Chuyển phần đó sang một hạn được duyệt khác | Công nợ 2.000.000 đồng vẫn tồn tại |
| Đơn xin miễn hoặc gia hạn đang chờ | Chưa làm thay đổi điều kiện hiện hành | Người xử lý, hạn phản hồi và kết quả xét duyệt |
| Học bổng dự kiến | Không tự coi là tiền đã nộp hay khoản được miễn | Điều kiện để học bổng trở thành nguồn bù trừ hợp lệ |

Gia hạn không phải miễn nợ. Hệ thống có thể hiển thị “đủ điều kiện tài chính nhập học theo quyết định gia hạn”, nhưng không được hiển thị “đã thanh toán hết học phí”.

## 5. Mô hình thông tin để đối soát được đến từng người

```mermaid
flowchart LR
    H["Hồ sơ nhập học"] --> D["Đề nghị nhập học và chương trình của khóa"]
    H --> N["Bộ nghĩa vụ theo phiên bản chính sách"]
    Q["Quyết định miễn, giảm, gia hạn đã duyệt"] --> N
    G["Giao dịch nguồn và bằng chứng kênh thu"] --> X["Xác minh và nhận diện chủ hồ sơ"]
    X --> P["Phân bổ theo từng nghĩa vụ"]
    N --> P
    P --> T["Đánh giá tài chính và thời hạn"]
    D --> K["Đánh giá hoàn tất tại thời điểm chốt"]
    T --> K
    E["Giấy tờ và xác nhận theo học"] --> K
    K --> C["Danh sách có phiên bản và người xác nhận"]
```

Mũi tên thể hiện quan hệ làm căn cứ đánh giá, không phải tất cả đối tượng dùng chung một trạng thái. Tiền chưa nhận diện dừng trước bước phân bổ; hồ sơ đủ tiền vẫn có thể dừng ở kiểm soát thời hạn hoặc giấy tờ.

Các định danh quan trọng:

- **Mã hồ sơ nhập học:** xác định nghĩa vụ thuộc hồ sơ nào.
- **Mã giao dịch kênh thu:** phân biệt các lần chuyển tiền thật. Khóa nhận diện phải xét cả kênh và tài khoản nhận theo quy ước của nhà cung cấp, không chỉ một chuỗi mã rời rạc.
- **Mã thông báo:** dùng theo dõi mỗi lần nhận dữ liệu; nhiều thông báo có thể mô tả cùng một giao dịch.
- **Mã phân bổ:** cho biết bao nhiêu tiền của giao dịch nào đã phục vụ nghĩa vụ nào.
- **Mã quyết định điều chỉnh:** giải thích thay đổi không xuất phát từ tiền mặt hoặc chuyển khoản.
- **Mã đợt chốt và phiên bản danh sách:** tái hiện ai được xác nhận tại thời điểm nào.

Người chuyển tiền có thể là cha mẹ, doanh nghiệp tài trợ hoặc một người khác. Tên người chuyển không phải định danh đáng tin cậy của hồ sơ. Mã hồ sơ hoặc mã thanh toán do hệ thống phát hành phải là căn cứ ưu tiên; giao dịch thiếu căn cứ được đưa vào hàng chờ xác minh.

Không lưu dữ liệu thẻ đầy đủ hay thông tin không cần thiết vào hồ sơ nhập học. Người xử lý nhập học chỉ nên thấy trạng thái và bằng chứng cần cho nhiệm vụ; quyền xem sao kê, phê duyệt hoàn tiền hay điều chỉnh phân bổ cần được giới hạn riêng.

## 6. Luồng thu và đối soát từ đầu đến cuối

### Bước 1: Chốt bộ khoản thu cho hồ sơ

Kiểm tra hồ sơ thuộc đúng cơ sở đào tạo, khóa, chương trình và đợt nhập học. Sinh bộ nghĩa vụ theo phiên bản chính sách đã chọn. Đánh giá các quyết định miễn, giảm hoặc gia hạn đã có hiệu lực.

Một hồ sơ chưa được sinh nghĩa vụ không được tự động coi là đã hoàn thành vì “không tìm thấy khoản nợ”. Cần phân biệt **không có nghĩa vụ sau khi đã đánh giá** với **chưa xác định nghĩa vụ**.

### Bước 2: Cung cấp hướng dẫn thanh toán rõ ràng

Thông báo phải cho biết:

- Mã hồ sơ và nội dung chuyển tiền hoặc mã thanh toán.
- Các khoản bắt buộc, khoản tùy chọn và tổng cần thực hiện tại thời điểm nhập học.
- Tài khoản/kênh nhận của cơ sở đào tạo, hạn và múi giờ áp dụng.
- Cách xử lý khi người khác nộp thay, nộp thiếu, nộp thừa hoặc thanh toán chưa hiển thị.
- Điều kiện xác nhận cuối cùng; ảnh chụp lệnh chuyển tiền không thay thế kết quả xác minh.

Mỗi người nộp tiền cần biết mình đang thanh toán cho hồ sơ nào. Nếu hệ thống hỗ trợ một giao dịch cho nhiều hồ sơ, phải có bản kê chia tiền được xác nhận, thay vì suy đoán theo tên gia đình.

### Bước 3: Ghi nhận bằng chứng từ từng kênh

Nguồn có thể là sao kê ngân hàng, dữ liệu cổng thanh toán hoặc chứng từ thu trực tiếp được kiểm soát. Lưu nguyên bản tham chiếu và thời điểm nguồn; sau đó chuẩn hóa tiền tệ, số tiền, định danh giao dịch và thời gian.

Thông báo của cổng thanh toán có thể được gửi lại hoặc đến sai thứ tự. Nhận hai thông báo thành công cho cùng một giao dịch chỉ tạo **một** dòng tiền. Thông báo lỗi đến sau cũng không được tự xóa một giao dịch đã xác minh thành công; phải diễn giải theo vòng đời và bằng chứng nguồn.

Với tiền mặt, cần xác định chính sách chứng từ nào đủ thẩm quyền xác nhận. Không biến một ghi chú của tư vấn tuyển sinh thành chứng từ thu hợp lệ.

### Bước 4: Đối chiếu giao dịch nguồn

Kiểm tra đồng thời:

1. Đúng tài khoản nhận và đúng cơ sở đào tạo.
2. Có giao dịch thật theo nguồn được chấp nhận.
3. Số tiền, tiền tệ và mã tham chiếu khớp.
4. Không bị nhập trùng; không có trạng thái đảo hoặc thu hồi chưa xử lý.
5. Thời điểm ghi có có đáp ứng hạn của chính sách không.

Nếu cơ sở dùng cổng thanh toán, cần tách tiền người học thanh toán với tiền nhà cung cấp chuyển về sau khi trừ phí. Ví dụ người học trả 3.500.000 đồng, cổng chuyển về 3.465.000 đồng và thu phí 35.000 đồng: không mặc nhiên ghi người học thiếu 35.000 đồng. Việc ai chịu phí phải theo chính sách được công bố; chênh lệch quyết toán giữa cổng và cơ sở cần đối soát riêng.

Trong tình huống An Hòa, kết luận cuối dựa trên bằng chứng ngân hàng đã ghi có. Một trạng thái thành công chỉ ở màn hình người học được xem là đang chờ xác minh. Cơ sở khác có thể chấp nhận bằng chứng xác nhận tức thời của cổng theo hợp đồng và chính sách riêng; không áp dụng máy móc quy tắc của An Hòa.

### Bước 5: Ghép đúng hồ sơ và phân bổ đúng nghĩa vụ

Sau khi xác minh nguồn, ghép mã thanh toán với hồ sơ. Phân bổ theo thứ tự đã công bố, chẳng hạn `NH-PHI` trước rồi `HP-TU`. Thứ tự này là quy tắc của cơ sở, không phải quy tắc mặc định cho mọi trường.

- Một nghĩa vụ có thể được thanh toán bằng nhiều giao dịch.
- Một giao dịch có thể thanh toán nhiều nghĩa vụ nếu có quy tắc phân bổ rõ ràng.
- Phần tiền thừa phải có số dư riêng, không ép vào khoản phải thu đã đủ.
- Tiền chưa xác định được chủ hồ sơ phải nằm ở tài khoản theo dõi chờ xác minh, không ghi “đã nộp” cho một người phỏng đoán.

Việc nhập cùng một tệp sao kê lần nữa hoặc nhận lại thông báo không được tạo thêm phân bổ. Cập nhật trạng thái giao dịch và phân bổ phải tránh tình huống hai người xử lý cùng dùng một khoản tiền để hoàn tất hai hồ sơ.

### Bước 6: Đánh giá điều kiện tài chính và điều kiện toàn bộ

Đánh giá điều kiện tài chính theo các nghĩa vụ đến hạn tại cửa kiểm soát nhập học, các quyết định đã duyệt và thời hạn áp dụng. Sau đó kết hợp với đề nghị nhập học, xác nhận theo học và hồ sơ giấy tờ.

Thanh toán đủ không tự khôi phục đề nghị nhập học đã hết hiệu lực và không tự cấp thêm suất. Nếu có tranh chấp suất nhập học cuối, cần cơ chế giữ/chốt suất của quy trình tuyển sinh; người chuyển tiền trước không mặc nhiên thắng trừ khi chính sách được công bố quy định như vậy.

### Bước 7: Chốt danh sách và phát hành kết quả

Danh sách phải gắn với thời điểm chốt, phạm vi và phiên bản chính sách. Chỉ sau khi các điểm chưa khớp đã được xử lý theo thẩm quyền mới xác nhận danh sách cuối.

Tư vấn tuyển sinh, bộ phận tài chính và phòng đào tạo cần dùng cùng một kết quả đã chốt, thay vì mỗi nơi lọc một bảng “đã đóng tiền” khác nhau. Nếu còn ngoại lệ, công bố rõ danh sách tạm và lý do chờ, không gọi là danh sách đã hoàn tất.

## 7. Cách tính số còn phải thực hiện

Với từng nghĩa vụ, xác định:

- **Nghĩa vụ hiện hành:** số gốc cộng/trừ các điều chỉnh nghĩa vụ đã duyệt, bao gồm miễn hoặc giảm.
- **Phần được gia hạn:** phần được phép chuyển ra khỏi cửa kiểm soát nhập học, có hạn mới và quyết định hợp lệ.
- **Phần đến hạn nhập học:** nghĩa vụ hiện hành trừ phần được gia hạn tại cửa kiểm soát này.
- **Tiền phân bổ hiệu lực:** tổng phân bổ đã xác minh, sau khi loại các phân bổ đã đảo.

```text
Còn thiếu tại cửa kiểm soát
  = max(Phần đến hạn nhập học - Tiền phân bổ hiệu lực cho phần đó, 0)
```

Phải kiểm tra từng nghĩa vụ, không chỉ lấy một tổng tiền toàn hồ sơ. Một khoản thu bắt buộc còn thiếu vẫn có thể chặn hoàn tất, dù người học có số dư ở khoản tùy chọn không được phép bù trừ.

Ví dụ một hồ sơ có 500.000 đồng phí nhập học và 3.000.000 đồng tạm thu học phí:

- Không có ưu đãi: đến hạn 3.500.000 đồng.
- Được miễn phí nhập học: đến hạn 3.000.000 đồng; 500.000 đồng miễn không phải tiền đã thu.
- Được gia hạn 2.000.000 đồng của `HP-TU`: cần 1.500.000 đồng tại cửa nhập học; vẫn còn nợ 2.000.000 đồng ở hạn mới.

### Kiểm tra bảo toàn tiền

Ở một giao dịch đã xác minh, chưa có đảo thu hoặc tranh chấp:

```text
Tiền nhận gốc
  = Tổng phân bổ còn hiệu lực
  + Số dư chưa phân bổ, bao gồm phần đang khóa chờ hoàn
  + Số đã hoàn thành công
```

Phí cổng do cơ sở chịu được theo dõi riêng, không tự làm giảm số tiền người học được ghi nhận. Miễn, giảm và gia hạn không nằm trong vế tiền nhận gốc vì không tạo dòng tiền.

Khi hoàn một khoản từng phân bổ, phải điều chỉnh phân bổ đúng một lần rồi mới xử lý tiền hoàn. Không vừa trừ trực tiếp “tiền đã trả” vừa đảo cùng phân bổ thêm lần nữa. Khi có đảo thu, cần ghi nhận giao dịch điều chỉnh liên kết với giao dịch gốc và tính lại số tiền còn hiệu lực, không xóa lịch sử.

## 8. Thiết kế trạng thái không gây hiểu nhầm

Nên theo dõi những chiều trạng thái riêng thay vì gom tất cả vào một cờ `paid = true`.

| Chiều trạng thái | Ví dụ giá trị | Câu hỏi được trả lời |
|---|---|---|
| Nghĩa vụ | Chưa xác định / đã phát sinh / đã điều chỉnh / đã hủy theo quyết định | Hồ sơ phải thực hiện những khoản nào? |
| Xác minh dòng tiền | Chờ xác minh / đã xác minh / không khớp / bị đảo | Tiền có thực và còn hiệu lực không? |
| Ghép và phân bổ | Chưa nhận diện / đã ghép / phân bổ một phần / phân bổ đủ | Tiền đang phục vụ ai, khoản gì? |
| Đáp ứng điều kiện tài chính | Chưa đủ / chờ quyết định / đáp ứng / bị chặn ngoại lệ | Hồ sơ có qua cửa tài chính nhập học không? |
| Lý do đáp ứng | Đã nộp đủ / miễn toàn bộ / gia hạn hợp lệ / kết hợp | Vì sao được xác nhận? |
| Hoàn tất toàn bộ | Chưa hoàn tất / hoàn tất / cần rà soát lại | Các điều kiện nhập học khác có còn thiếu không? |

Ví dụ: “đã xác minh 3.500.000 đồng, phân bổ đủ, bị chặn vì nộp quá hạn” là một trạng thái hợp lệ. Không cần giả vờ tiền chưa đến để thể hiện rằng người học chưa đủ điều kiện nhập học.

### Các tình huống quyết định thường gặp

| Tình huống | Xử lý tài chính | Có xác nhận hoàn tất ngay không? |
|---|---|---|
| Có ảnh chuyển tiền, chưa có nguồn xác minh | Chờ xác minh | Không |
| Hai giao dịch hợp lệ nộp một phần, cộng đủ | Phân bổ cả hai nếu đúng hồ sơ và nghĩa vụ | Có thể, nếu đúng hạn và đủ điều kiện khác |
| Giao dịch có thật nhưng sai mã hồ sơ | Giữ chờ nhận diện, xác minh trước khi ghép | Không cho hồ sơ dự đoán |
| Đơn miễn phí đang chờ duyệt | Nghĩa vụ chưa được giảm | Không nếu còn thiếu khoản bắt buộc |
| Miễn toàn bộ đã duyệt và nghĩa vụ đã được đánh giá | Đáp ứng bằng quyết định miễn | Có thể, không cần tạo giao dịch 0 đồng giả |
| Gia hạn một phần đã duyệt, phần đến hạn đã nộp đủ | Đáp ứng tại cửa nhập học, giữ nợ hạn mới | Có thể |
| Đủ tiền nhưng ghi có sau hạn | Ghi nhận tiền, chờ ngoại lệ theo chính sách | Không tự động |
| Đủ tiền và đúng hạn nhưng thiếu giấy tờ | Tài chính đáp ứng | Chưa hoàn tất toàn bộ |
| Chưa sinh bộ nghĩa vụ | Chưa xác định | Không |
| Có khoản hoàn/đảo thu tác động nghĩa vụ bắt buộc | Tính lại điều kiện, rà soát danh sách đã chốt | Không giữ cờ hoàn tất cũ một cách mù quáng |

## 9. Sản phẩm mẫu: Đối soát sáu hồ sơ

### 9.1. Dữ kiện

Tại 12:00 ngày 21/08/2027, An Hòa chốt một bản đối soát theo `AH-NH-2027-v2`. Tất cả hồ sơ dưới đây thuộc CNTT-K2027, đợt NH-2027-D1; đề nghị nhập học còn hợp lệ và đã xác nhận theo học. Không có khoản ký túc xá trong dữ liệu này.

Các khoản tiền nêu dưới đây đều đã được ngân hàng xác minh. Mọi giao dịch ghi có trước 17:00 ngày 20/08, trừ HS-06. Chưa có giao dịch hoàn tiền hoặc đảo thu.

| Hồ sơ | Dòng tiền hoặc quyết định | Điều kiện ngoài tài chính |
|---|---|---|
| HS-01 | Hai giao dịch 2.000.000 và 1.500.000 đồng. Thông báo cho giao dịch thứ hai đến hai lần, cùng mã giao dịch nguồn | Đủ giấy tờ |
| HS-02 | Nhận 3.000.000 đồng; đã có quyết định miễn 500.000 đồng phí nhập học | Đủ giấy tờ |
| HS-03 | Nhận 3.700.000 đồng, đúng mã hồ sơ | Còn thiếu giấy tờ bắt buộc |
| HS-04 | Gia đình báo đã nộp 3.500.000 đồng. Có một giao dịch 3.500.000 đồng không có mã hồ sơ, nhưng chưa có đủ chứng cứ xác nhận của HS-04 | Đủ giấy tờ |
| HS-05 | Nhận 1.500.000 đồng; đã duyệt gia hạn 2.000.000 đồng của HP-TU đến 10/09/2027 | Đủ giấy tờ |
| HS-06 | Nhận 3.500.000 đồng lúc 17:20 ngày 20/08/2027, chưa có quyết định ngoại lệ | Đủ giấy tờ |

Ở HS-04, ghi nhận trong sổ tiền chờ xác minh rằng một giao dịch có thể liên quan đến hồ sơ này, nhưng **chưa gán quyền sở hữu hay phân bổ** cho HS-04. Giả định toàn bộ tập giao dịch của tình huống chỉ gồm những khoản vừa nêu.

### 9.2. Yêu cầu đầu ra của bản đối soát

1. Có bao nhiêu tiền thực nhận, bao nhiêu đã phân bổ và bao nhiêu chưa phân bổ?
2. Hồ sơ nào đáp ứng điều kiện tài chính tại cửa nhập học?
3. Hồ sơ nào hoàn tất toàn bộ nhập học?
4. Có được tính HS-05 là đã thanh toán hết học phí không?
5. Nếu thông báo trùng của HS-01 được cộng thêm tiền, báo cáo sẽ sai bao nhiêu?

### 9.3. Sản phẩm đầu ra hoàn chỉnh

| Hồ sơ | Phân bổ hiệu lực | Số dư chưa phân bổ | Kết luận tài chính | Kết luận toàn bộ |
|---|---:|---:|---|---|
| HS-01 | 3.500.000 | 0 | Đáp ứng, đã nộp đủ đúng hạn | Hoàn tất |
| HS-02 | 3.000.000 | 0 | Đáp ứng, kết hợp nộp tiền và miễn phí | Hoàn tất |
| HS-03 | 3.500.000 | 200.000 | Đáp ứng; số thừa theo dõi riêng | Chưa hoàn tất vì thiếu giấy tờ |
| HS-04 | 0 | 3.500.000 ở sổ chờ nhận diện, chưa thuộc hồ sơ | Chưa đủ căn cứ xác nhận | Chưa hoàn tất |
| HS-05 | 1.500.000 | 0 | Đáp ứng theo quyết định gia hạn | Hoàn tất; còn nợ 2.000.000 ở hạn mới |
| HS-06 | 3.500.000 | 0 | Đủ tiền nhưng bị chặn vì quá hạn | Chờ duyệt ngoại lệ |
| **Tổng** | **15.000.000** | **3.700.000** | Không cộng quyết định miễn/gia hạn vào tiền thu | Không đếm người bằng số giao dịch |

Tổng tiền thực nhận là **18.700.000 đồng**. Trong đó, 15.000.000 đồng đã phân bổ và 3.700.000 đồng chưa phân bổ, gồm 200.000 đồng thừa đã biết chủ và 3.500.000 đồng chờ xác định chủ. Hai loại số dư này phải tách trên báo cáo.

- **4 hồ sơ đáp ứng điều kiện tài chính:** HS-01, HS-02, HS-03, HS-05.
- **3 hồ sơ hoàn tất toàn bộ:** HS-01, HS-02, HS-05.
- HS-05 chưa trả hết nghĩa vụ học phí; 2.000.000 đồng chỉ được chuyển hạn, không bị xóa.
- Có 7 giao dịch nguồn duy nhất: HS-01 có hai giao dịch, năm dòng còn lại mỗi dòng một giao dịch. Thông báo trùng không làm tăng số này.
- Cộng nhầm thông báo thứ hai của HS-01 sẽ làm tăng khống **1.500.000 đồng** tiền nhận và có thể tạo số dư thừa giả.

Phân bổ 3.500.000 đồng cho HS-06 thể hiện tiền đã được dùng cho đúng nghĩa vụ, không có nghĩa hồ sơ đã qua kiểm soát hạn. Bộ phận có thẩm quyền vẫn phải quyết định việc tiếp nhận quá hạn.

### 9.4. Căn cứ thiết kế và tiêu chí nghiệm thu

Bản chốt mẫu `AH-NH-2027-D1-R1` có thời điểm dữ liệu 12:00 ngày 21/08/2027, UTC+07:00; phạm vi An Hòa, CNTT-K2027-v3, NH-2027-D1; chính sách AH-NH-2027-v2. Dữ liệu nguồn duy nhất là tập giao dịch ở mục 9.1. Danh sách chuyển phòng đào tạo chỉ gồm HS-01, HS-02, HS-05; bảng sáu hồ sơ ở trên là bản chi tiết dành cho người có quyền đối soát.

Bốn lựa chọn thiết kế quyết định tính đúng của sản phẩm:

1. **Tách tiền và quyết định phi tiền:** HS-02 chỉ có 3.000.000 đồng thu thật; HS-05 còn nợ 2.000.000 đồng. Nhờ vậy báo cáo không tăng doanh số thu bởi miễn phí hoặc che mất công nợ gia hạn.
2. **Tách kết quả tài chính và toàn bộ:** HS-03 đáp ứng tài chính nhưng chưa vào danh sách hoàn tất vì thiếu giấy tờ. HS-06 có tiền đã phân bổ nhưng bị chặn quá hạn. Hai hồ sơ không được gộp vào cùng một nhãn “chưa đóng”.
3. **Giữ tiền chưa nhận diện ở phạm vi giao dịch:** 3.500.000 đồng nghi liên quan HS-04 chưa phải số dư của HS-04. Bảng gắn dòng này để giao việc xác minh, không cấp quyền sử dụng tiền cho hồ sơ đó.
4. **Chốt theo phiên bản thay vì sửa đè:** Dữ liệu ngân hàng được xác minh, ghép hồ sơ, phân bổ, đánh giá rồi mới chốt. Bổ sung căn cứ sau chốt tạo bản mới hoặc phụ lục, giúp tái hiện vì sao danh sách thay đổi.

| Mã | Given: Dữ kiện đã có | When: Sự kiện cần xử lý | Then: Kết quả phải kiểm chứng |
|---|---|---|---|
| AC-01 | HS-01 đã nhận đủ hai giao dịch nguồn duy nhất | Nhận lại thông báo của giao dịch 1.500.000 đồng | Giữ thu 3.500.000 đồng, không sinh thêm giao dịch hoặc phân bổ; vẫn chỉ một hồ sơ hoàn tất |
| AC-02 | HS-04 chưa đủ chứng cứ nhận diện chủ tiền | Chạy chốt R1 | Giữ 3.500.000 đồng ở sổ chờ nhận diện, không phân bổ cho HS-04 và không đưa hồ sơ vào danh sách hoàn tất |
| AC-03 | HS-05 có gia hạn đã duyệt đúng khoản HP-TU, hạn 10/09/2027 | Đánh giá cửa nhập học | Xác nhận đáp ứng theo gia hạn, giữ công nợ 2.000.000 đồng với hạn mới; không ghi đã trả hết học phí |
| AC-04 | HS-06 ghi có 17:20 và chưa có ngoại lệ | Đánh giá chính sách AH-NH-2027-v2 | Giữ phân bổ 3.500.000 đồng nhưng chặn kết luận tài chính; chuyển chờ quyết định, không sửa giờ nguồn |
| AC-05 | HS-03 đủ tiền, còn thiếu giấy tờ | Phát hành danh sách chuyển đào tạo | Không đưa HS-03 vào tập hoàn tất; vẫn thể hiện tài chính đáp ứng và số thừa 200.000 đồng |

Nhánh biên AC-01 và ngoại lệ AC-04 bảo đảm luồng đầu-cuối không chỉ chạy đúng ở trường hợp nộp một lần, đúng hạn, đủ giấy tờ. Tổng kiểm soát R1 phải thỏa 18.700.000 = 15.000.000 + 3.700.000 đồng, chưa có tiền hoàn; miễn 500.000 và gia hạn 2.000.000 đồng nằm ngoài đẳng thức tiền.

## 10. Ngoại lệ, điều chỉnh và hoàn tiền

### 10.1. Nhầm mã, nộp thay và tiền chưa xác định

Người xử lý cần đối chiếu mã tham chiếu, chứng từ nguồn, số tiền, thời gian và xác nhận theo quy trình của cơ sở. Không dựa riêng vào một ảnh chụp hoặc tên trùng để chuyển tiền khỏi hồ sơ khác.

Sau khi đủ căn cứ, tạo bản ghi ghép hoặc điều chỉnh có lý do, người đề nghị, người duyệt và liên kết giao dịch gốc. Nếu tiền đã phân bổ sai, đảo phân bổ sai rồi phân bổ lại; không sửa lặng lẽ mã hồ sơ trên giao dịch nguồn.

### 10.2. Nộp thừa

Với HS-03, 200.000 đồng thừa có thể được giữ làm số dư để dùng cho học phí kỳ đầu hoặc hoàn theo lựa chọn và chính sách được chấp nhận. Không tự mua dịch vụ tùy chọn bằng tiền thừa và không tự biến số dư thành khoản thu khác.

Nếu hoàn đúng 200.000 đồng từ số dư chưa phân bổ, 3.500.000 đồng đã phục vụ nghĩa vụ nhập học không thay đổi. Do đó điều kiện tài chính vẫn đáp ứng; điều kiện giấy tờ vẫn chưa hoàn thành.

### 10.3. Rút nhập học hoặc hủy đề nghị nhập học

Rút nhập học không tự đồng nghĩa hoàn 100% mọi khoản. Cần xác định:

1. Hồ sơ có được chấp thuận rút hoặc hủy không?
2. Từng khoản được hoàn bao nhiêu theo chính sách có phiên bản và điều kiện áp dụng nào?
3. Có cần hủy/giảm nghĩa vụ hay chỉ hoàn phần thừa?
4. Tiền hoàn về ai, có phù hợp với nguồn nộp và ủy quyền hợp lệ không?
5. Danh sách người học và hệ thống liên quan cần cập nhật trạng thái gì?

Đây là điểm cần hỏi lại chủ sở hữu quy định của cơ sở khi phân tích yêu cầu. Không suy ra quyền được hoàn từ thực tế rằng người học chưa bắt đầu học.

### 10.4. Hoàn đang chờ, hoàn thất bại và đảo thu

Khi yêu cầu hoàn đã được duyệt nhưng ngân hàng chưa hoàn xong, khóa số dư dự kiến hoàn để không tiếp tục đem phân bổ. Chỉ ghi “đã hoàn” khi có kết quả xác minh tương ứng. Hoàn thất bại phải mở lại quy trình xử lý, không làm biến mất quyền lợi hoặc số dư của người học.

Nếu một khoản đã phân bổ bị ngân hàng đảo sau khi chốt danh sách, cần:

- Ghi nhận biến động liên kết với giao dịch gốc và cập nhật hiệu lực phân bổ.
- Tính lại thiếu hụt theo nghĩa vụ và chính sách áp dụng.
- Gắn hồ sơ vào hàng chờ rà soát; ghi rõ bản danh sách trước đó từng xác nhận hoàn tất.
- Chuyển bộ phận có thẩm quyền quyết định biện pháp học vụ, không tự xóa sinh viên hoặc hủy lớp học phần.

Tác động tài chính và tác động học vụ cần phối hợp nhưng không được nhập thành một thao tác mất lịch sử.

## 11. Chốt danh sách và báo cáo đối soát

Một danh sách “đã hoàn tất” có thể phục vụ cấp mã sinh viên chính thức hoặc chuyển dữ liệu cho phòng đào tạo. Sai danh sách có thể làm người đã nộp tiền bị bỏ sót hoặc người chưa đủ điều kiện được kích hoạt sai. Vì vậy báo cáo phải tái hiện được cơ sở kết luận, không chỉ xuất tên và tổng tiền.

### 11.1. Các trường tối thiểu trong bản chốt

- Mã và phiên bản bản chốt, thời điểm lấy dữ liệu, múi giờ.
- Cơ sở đào tạo, đợt nhập học, khóa, chương trình áp dụng và phiên bản chính sách tài chính.
- Mã hồ sơ; mã sinh viên nếu đã được cấp.
- Nghĩa vụ gốc, điều chỉnh đã duyệt, phần gia hạn và số đến hạn tại cửa nhập học.
- Tiền đã xác minh, số phân bổ, số còn thiếu; số dư thừa hiển thị riêng.
- Trạng thái thời hạn, lý do đáp ứng hoặc bị chặn.
- Kết quả các điều kiện ngoài tài chính và kết luận hoàn tất toàn bộ.
- Tham chiếu quyết định ngoại lệ, người xác nhận và thời điểm xác nhận.

Không phát hành rộng sao kê kèm đầy đủ thông tin người chuyển tiền khi bên nhận chỉ cần danh sách hoàn tất. Mức chi tiết phải phù hợp với nhiệm vụ và quyền truy cập.

### 11.2. Các tổng phải kiểm tra độc lập

| Nhóm chỉ tiêu | Mục đích |
|---|---|
| Số giao dịch nguồn duy nhất và tổng tiền nhận | Phát hiện trùng hoặc thiếu giao dịch |
| Tiền đã phân bổ, tiền chờ nhận diện, tiền thừa đã biết chủ | Kiểm tra tiền đang nằm ở đâu |
| Tiền hoàn thành công, đang chờ hoàn, khoản đảo thu | Tránh nhầm tiền đã ra với tiền còn sẵn |
| Giá trị miễn/giảm và giá trị được gia hạn | Không cộng các quyết định phi tiền vào doanh số thu |
| Số hồ sơ đáp ứng tài chính và số hoàn tất toàn bộ | Không đánh đồng hai tập người |
| Số hồ sơ quá hạn, không khớp, chờ quyết định | Làm rõ việc còn phải xử lý |

Mỗi tổng phải có cùng phạm vi tiền tệ, thời điểm và cơ sở dữ liệu. Không so tổng sao kê đến hết ngày với tổng phân bổ chỉ đến buổi sáng rồi coi mọi chênh lệch là thiếu tiền.

Khi phát hiện một giao dịch đến chậm có thời điểm ghi có trước hạn, xử lý theo cửa sổ đối soát bổ sung và phát hành bản chốt mới hoặc phụ lục thay đổi. Không sửa đè bản cũ khiến người đọc không biết ai được bổ sung hoặc rút khỏi danh sách.

### 11.3. Chuyển tiếp sang học phí kỳ đầu

`HP-TU` là tạm thu, không phải học phí chính thức theo số tín chỉ. Khi sinh viên đăng ký học phần kỳ HK1-2027, số phải thu thực tế cần tính theo chương trình của khóa và chính sách học phí thích hợp, sau đó bù phần ứng trước còn hiệu lực.

Ví dụ học phí chính thức là 4.200.000 đồng và người học đã ứng trước 3.000.000 đồng thì còn 1.200.000 đồng, nếu không có điều chỉnh khác. Không thu lại toàn bộ 4.200.000 đồng và bỏ quên khoản ứng trước. Nếu học phí chính thức thấp hơn ứng trước, phần chênh lệch là số dư cần xử lý theo chính sách, không tự trở thành doanh thu mới.

## 12. Các câu hỏi nghiệp vụ phải chốt với cơ sở đào tạo

Không hỏi lại kiến thức BA chung; cần làm rõ các quyết định đặc thù của hoạt động nhập học:

1. Khoản nào bắt buộc tại thời điểm nhập học, khoản nào chỉ thu hộ, tạm thu hoặc tùy chọn?
2. Chính sách nào áp dụng cho từng chương trình, khóa, đợt và nhóm người học? Có trường hợp chuyển tiếp giữa phiên bản không?
3. Điều gì được xem là bằng chứng thu đủ: ngân hàng ghi có, cổng xác nhận hay chứng từ thu được duyệt?
4. Hạn xét theo thời điểm nào, múi giờ nào? Bản ghi đến chậm và tiền thực sự đến muộn được xử lý khác nhau ra sao?
5. Có cho phép nộp nhiều lần, nộp thay hoặc một giao dịch cho nhiều hồ sơ không? Ai duyệt cách chia tiền?
6. Miễn, giảm, học bổng và gia hạn cần quyết định nào để được công nhận? Khi nào quyết định hết hiệu lực hoặc bị thu hồi?
7. Tiền thừa được bù sang khoản nào? Khi hoàn tiền, ai được nhận và ai được duyệt?
8. Nộp đủ tiền có giữ suất hay chỉ là một trong các điều kiện? Điều gì xảy ra nếu suất hoặc đề nghị nhập học đã hết hiệu lực?
9. Sau khi chốt, những thay đổi nào bắt buộc rà soát lại hồ sơ và thông báo cho phòng đào tạo?
10. Tạm thu học phí được chuyển sang tài khoản học phí chính thức như thế nào để không thu hai lần?

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Cộng mỗi thông báo thành công như một khoản thu | Nhầm thông báo với giao dịch nguồn; HS-01 tăng khống 1.500.000 đồng | Nhận diện giao dịch bằng khóa kênh, tài khoản nhận và mã nguồn; phát lại cùng thông báo phải giữ nguyên tổng tiền và phân bổ |
| Dùng một cờ “đã đóng tiền” để đưa tên sang đào tạo | Gộp điều kiện tài chính với giấy tờ và đề nghị nhập học; HS-03 bị kích hoạt sai | Tính hai kết luận riêng; chỉ xuất người thỏa cả tài chính và các điều kiện ngoài tài chính tại cùng thời điểm |
| Coi gia hạn là đã thu hoặc miễn nợ | Nhầm điều chỉnh hạn với thay đổi nghĩa vụ; HS-05 mất công nợ 2.000.000 đồng | Lưu quyết định, khoản được gia hạn và hạn mới; ghi lý do đáp ứng theo gia hạn, giữ nợ trên sổ theo dõi |
| Ghép tiền HS-04 bằng tên người chuyển giống HS-06 | Định danh người nộp thay không duy nhất; một khoản tiền có thể bị dùng cho hai hồ sơ | Giữ chờ nhận diện đến khi đủ bằng chứng và phê duyệt; nếu ghép sai phải đảo phân bổ rồi phân bổ lại, không sửa nguồn |
| Dùng tổng tiền đủ để bỏ qua mã khoản | Bỏ qua tiền tùy chọn hoặc khoản không được bù trừ; người học vẫn thiếu nghĩa vụ bắt buộc | Kiểm tra từng dòng NH-PHI và HP-TU; chỉ chuyển giữa khoản khi có căn cứ điều chỉnh hợp lệ |
| So thời điểm nhận thông báo với hạn thanh toán | Nhầm bản ghi đến chậm với tiền đến muộn; người nộp đúng hạn bị loại hoặc HS-06 được qua sai | Giữ cả giờ ghi có và giờ tiếp nhận; dùng giờ ghi có theo AH-NH-2027-v2, ngoại lệ muộn phải có quyết định |
| Trừ 200.000 đồng hoàn tiền thừa khỏi phân bổ 3.500.000 đồng của HS-03 | Không phân biệt tiền thừa với tiền đã phục vụ nghĩa vụ; tạo thiếu hụt giả | Hoàn từ số dư chưa phân bổ, giữ phân bổ hợp lệ; đối chiếu 18.700.000 = 15.000.000 + 3.500.000 + 200.000 đồng sau hoàn |

## Bài thực hành

Bài 1 dùng hồ sơ riêng, không cộng vào sáu hồ sơ mẫu. Bài 2–5 lần lượt kế thừa **bản chốt R1 gốc** của sáu hồ sơ; xét **từng nhánh độc lập**, không cộng dồn các nhánh.

### Bài 1. Phân bổ theo từng khoản

HS-07 thuộc An Hòa, CNTT-K2027-v3, NH-2027-D1, áp dụng AH-NH-2027-v2; không miễn, giảm hoặc gia hạn. Hồ sơ đủ giấy tờ, còn đề nghị hợp lệ và đã xác nhận theo học. Ba giao dịch nguồn khác nhau 500.000, 2.900.000 và 100.000 đồng đều đã xác minh, đúng mã hồ sơ, ghi có trước hạn; phân bổ NH-PHI trước rồi HP-TU. Yêu cầu lập hai dòng nghĩa vụ với số đã phân bổ, số còn thiếu, tổng tiền nhận và kết luận hoàn tất.

### Bài 2. Nhánh A: Nhận diện tiền sau chốt

Sau bản chốt, HS-04 cung cấp chứng cứ đủ theo quy trình. Bộ phận có thẩm quyền xác nhận giao dịch chờ nhận diện 3.500.000 đồng đúng là của HS-04, thời điểm ghi có trước hạn; cho phép bổ sung vào bản chốt. Yêu cầu chỉ rõ bản ghi ghép/phân bổ cần thêm, tiền nhận gốc, tổng phân bổ và chưa phân bổ, số hồ sơ đáp ứng tài chính và hoàn tất, cách giữ lịch sử R1.

### Bài 3. Nhánh B: Duyệt nộp muộn

HS-06 được duyệt ngoại lệ tiếp nhận nộp muộn, không thay đổi nghĩa vụ hoặc số tiền. Yêu cầu nêu trường kết luận cần cập nhật, tiền nhận gốc và tổng phân bổ có đổi không, số hồ sơ của hai tập kết quả, và bằng chứng phải gắn với bản chốt bổ sung.

### Bài 4. Nhánh C: Hoàn phần thừa

HS-03 được hoàn 200.000 đồng từ tiền thừa, đã có xác nhận hoàn thành công; vẫn chưa nộp giấy tờ còn thiếu. Yêu cầu lập phương trình bảo toàn tiền sau hoàn, chỉ rõ phân bổ nào được giữ, kết luận từng tập hồ sơ và dấu vết cần lưu. Phân biệt với trường hợp hoàn 200.000 đồng từ nghĩa vụ đã phân bổ.

### Bài 5. Nhánh D: Kiểm soát yêu cầu đổi chủ tiền

Một người xử lý đề nghị sửa giao dịch 3.500.000 đồng của HS-06 thành của HS-04 vì hai hồ sơ có tên người chuyển tiền giống nhau, nhưng không có chứng cứ bổ sung. Yêu cầu kết luận có chấp nhận không, nêu số tiền và trạng thái phải giữ, viết hai tiêu chí Given–When–Then: từ chối khi thiếu căn cứ và ngăn hai người xử lý phân bổ cùng khoản tiền. Nêu bộ dấu vết tối thiểu nếu sau này có quyết định điều chỉnh hợp lệ.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. **HS-07:** NH-PHI nhận 500.000 đồng, thiếu 0; HP-TU nhận 2.900.000 + 100.000 = 3.000.000 đồng, thiếu 0. Tổng nhận và phân bổ đều 3.500.000 đồng, không có số dư. Hồ sơ đáp ứng tài chính và hoàn tất toàn bộ vì đúng hạn, đúng khoản và đủ điều kiện khác; ba giao dịch không đồng nghĩa ba người nhập học.
2. **A:** Ghép và phân bổ 3.500.000 đồng cho HS-04 theo phê duyệt. Tổng tiền nhận gốc vẫn 18.700.000 đồng; tiền đã phân bổ thành 18.500.000 đồng, số dư chưa phân bổ còn 200.000 đồng. Có 5 hồ sơ đáp ứng tài chính và 4 hồ sơ hoàn tất toàn bộ. Phát hành bản bổ sung hoặc phiên bản chốt mới kèm căn cứ, vì chỉ bổ sung nhận diện và phân bổ chứ không có tiền mới; giữ R1 để tái hiện kết luận cũ.
3. **B:** Gắn quyết định ngoại lệ cho HS-06 và đánh giá lại. Không tạo giao dịch mới, không đổi tiền nhận 18.700.000 đồng hoặc tổng phân bổ 15.000.000 đồng. Có 5 hồ sơ đáp ứng tài chính và 4 hồ sơ hoàn tất toàn bộ; lưu phiên bản kết luận mới với người duyệt, phạm vi và thời điểm quyết định. Giờ ghi có 17:20 vẫn giữ vì ngoại lệ thay đổi quyền tiếp nhận, không thay đổi sự kiện ngân hàng.
4. **C:** Ghi nhận tiền hoàn 200.000 đồng; số dư thừa đó về 0, không đảo 3.500.000 đồng phân bổ hợp lệ. Tiền nhận gốc vẫn 18.700.000 đồng; tiền hoàn thành công là 200.000 đồng, chưa phân bổ còn 3.500.000 đồng, phân bổ vẫn 15.000.000 đồng. Đẳng thức là 18.700.000 = 15.000.000 + 3.500.000 + 200.000. Vẫn 4 hồ sơ đáp ứng tài chính và 3 hồ sơ hoàn tất toàn bộ. Lưu dấu vết giao dịch hoàn; không cần đổi tập người hoàn tất chỉ vì hoàn phần thừa. Nếu hoàn từ nghĩa vụ đã phân bổ, phải đảo phần phân bổ tương ứng và đánh giá lại thiếu hụt, vì nguồn bù nghĩa vụ đã giảm.
5. **D:** Không chấp nhận chuyển chủ chỉ dựa vào tên. Giữ tiền nhận 18.700.000 đồng, phân bổ 15.000.000 đồng và chưa phân bổ 3.700.000 đồng; vẫn 4 hồ sơ đáp ứng tài chính và 3 hoàn tất. Đưa yêu cầu vào xác minh, không sửa bản chốt như thể đã có căn cứ mới. Tiêu chí 1: Given chỉ có tên trùng và không có chứng cứ được duyệt, When yêu cầu đổi chủ, Then từ chối điều chỉnh, ghi lý do và giữ nguồn/phân bổ cũ. Tiêu chí 2: Given hai người cùng xử lý một khoản tiền đã được dùng hết, When cùng đề nghị phân bổ tiếp, Then không cho phát sinh tổng phân bổ hiệu lực vượt tiền khả dụng; người xử lý sau nhận kết quả hiện hành để rà soát lại. Khi có quyết định hợp lệ cần mã giao dịch gốc, bằng chứng ghép, lý do, người đề nghị/người duyệt, thời điểm, bản đảo và phân bổ mới, đánh giá lại hai hồ sơ và phiên bản bản chốt; không xóa lịch sử vì còn phải giải thích cho cả hai người học.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một thông báo thành công không đủ để kết luận đã hoàn tất nhập học?
2. Phân biệt “không còn khoản bắt buộc sau khi đã đánh giá miễn” và “chưa sinh bộ nghĩa vụ”.
3. Tiền người học nộp 3.500.000 đồng nhưng cổng chuyển về 3.465.000 đồng có luôn làm người học thiếu 35.000 đồng không?
4. Vì sao tiền chờ nhận diện và tiền thừa đã biết chủ phải báo cáo riêng dù đều chưa phân bổ?
5. Khi chương trình của khóa vẫn là CNTT-K2027-v3 nhưng chính sách tài chính đổi phiên bản, có được tính lại mọi hồ sơ theo cấu hình mới không?
6. Nếu ngân hàng đảo một khoản đã phân bổ sau chốt, hệ thống có được tự xóa sinh viên và mọi lần đăng ký học phần không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Thông báo có thể trùng, chưa xác minh nguồn hoặc không nhận diện đúng hồ sơ; ngay cả tiền hợp lệ vẫn cần đúng khoản, đúng hạn và đủ điều kiện ngoài tài chính. Do đó phải đi hết chuỗi xác minh, phân bổ và đánh giá trước khi chốt.
2. Trường hợp đầu có bộ nghĩa vụ và quyết định miễn hợp lệ làm số đến hạn bằng 0; trường hợp sau chưa biết hồ sơ phải thực hiện khoản nào. Chỉ trường hợp đầu có căn cứ xét đáp ứng, tránh lỗi coi dữ liệu chưa có là không có nợ.
3. Không luôn như vậy: nếu cơ sở chịu phí 35.000 đồng theo chính sách, người học được ghi nhận đủ 3.500.000 đồng. Phải đối soát phí cổng và nghĩa vụ người học riêng, vì tiền quyết toán ròng không tự quyết định số người học còn thiếu.
4. Tiền thừa đã có chủ nên có thể xử lý bù hoặc hoàn theo quyền và chính sách của chủ đó; tiền chờ nhận diện chưa được cấp quyền sử dụng cho bất kỳ hồ sơ nào. Trộn hai loại dễ hoàn sai người hoặc phân bổ tiền chưa xác minh chủ.
5. Không. Phải xác định phạm vi, ngày hiệu lực và quy tắc chuyển tiếp hoặc hồi tố được phê duyệt. Hai phiên bản phục vụ hai căn cứ khác nhau; giữ phiên bản đã dùng mới tái hiện được kết luận trước đó.
6. Không. Ghi biến động liên kết nguồn, cập nhật phân bổ, tính lại nghĩa vụ và đưa hồ sơ vào rà soát có thẩm quyền. Quyết định tài chính không tự thay thế quyết định học vụ; xóa lịch sử sẽ làm mất căn cứ của các lần đăng ký và lần thi đã có.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Mỗi hồ sơ có đúng cơ sở đào tạo, chương trình của khóa, đợt nhập học và phiên bản chính sách dùng để đánh giá.
- [ ] Bộ nghĩa vụ đã được sinh hoặc có kết luận không phải nộp sau đánh giá; không suy ra đủ điều kiện từ dữ liệu trống.
- [ ] Từng khoản bắt buộc được kiểm tra riêng, không tự dùng khoản tùy chọn để bù thiếu.
- [ ] Khóa nhận diện giao dịch nguồn đã loại trùng thông báo và thử nhận lại không làm tăng tiền hoặc phân bổ.
- [ ] Mỗi phân bổ truy được giao dịch và nghĩa vụ; tổng phân bổ không vượt tiền khả dụng sau hoàn, khóa và đảo thu.
- [ ] Quyết định miễn/giảm không cộng vào thu; gia hạn còn công nợ và hạn mới, không hiển thị đã trả hết.
- [ ] Tiền chờ nhận diện chưa thuộc hồ sơ nào và được tách khỏi tiền thừa đã biết chủ trong báo cáo.
- [ ] Điều kiện hạn dùng đúng giờ nguồn, múi giờ và chính sách; tiền muộn chỉ qua khi có ngoại lệ hợp lệ.
- [ ] Danh sách hoàn tất thỏa đồng thời tài chính, đề nghị còn hiệu lực, xác nhận theo học và giấy tờ bắt buộc.
- [ ] Tiền nhận, phân bổ, số dư và tiền hoàn được đối chiếu trong cùng phạm vi và thời điểm; đảo thu có dấu vết riêng.
- [ ] Hoàn hoặc đảo thu sau chốt kích hoạt đánh giá lại cần thiết nhưng không xóa lịch sử sinh viên, lớp học phần hoặc lần thi.
- [ ] Bản chốt có phiên bản và căn cứ; bản gửi phòng đào tạo chỉ lộ dữ liệu cần thiết, không kèm sao kê chi tiết ngoài quyền xem.

## 14. Những điểm cần nhớ

- Tiền đã nhận, tiền đã phân bổ, đủ điều kiện tài chính và hoàn tất nhập học là bốn kết luận khác nhau.
- Quy tắc thu tiền phải gắn với cơ sở đào tạo, chương trình/khóa, đợt nhập học và phiên bản chính sách cụ thể.
- Nhận lại thông báo không tạo thêm tiền; miễn và gia hạn cũng không tạo dòng tiền.
- Khoản chưa nhận diện, tiền thừa và khoản hoàn chờ xử lý cần sổ theo dõi riêng, không được che bằng một cờ “đã đóng”.
- Danh sách đã hoàn tất phải có thời điểm, căn cứ và lịch sử điều chỉnh; thay đổi tài chính sau chốt không được tự động xóa lịch sử học vụ.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để tra cứu khung yêu cầu; không thay thế quy định nhập học, mức thu, miễn/giảm, gia hạn hoặc hoàn tiền đã công bố của từng cơ sở. Khi triển khai cần chọn đúng văn bản và phiên bản có hiệu lực cho đợt tương ứng; AH-NH-2027-v2 trong bài hoàn toàn là giả lập.

1. **Bộ Giáo dục và Đào tạo — Quy chế tuyển sinh đại học, tuyển sinh cao đẳng ngành Giáo dục Mầm non ban hành kèm Thông tư 08/2022/TT-BGDĐT và các văn bản sửa đổi/thay thế liên quan.** Tra cứu nội dung xác nhận nhập học, tổ chức nhập học và trách nhiệm cơ sở để phân biệt thanh toán với việc hoàn tất tuyển sinh; tìm theo số hiệu/tên tại [cổng Bộ GDĐT](https://moet.gov.vn/).
2. **Bộ Giáo dục và Đào tạo — Quy chế đào tạo trình độ đại học ban hành kèm Thông tư 08/2021/TT-BGDĐT và các văn bản sửa đổi/thay thế liên quan.** Tra cứu quy định đào tạo và quy chế của cơ sở làm căn cứ xác định ranh giới từ nhập học sang quản lý sinh viên, học phần, đăng ký và công nhận kết quả; tìm theo số hiệu/tên tại [cổng Bộ GDĐT](https://moet.gov.vn/).
3. **PCI Security Standards Council — Payment Card Industry Data Security Standard (PCI DSS).** Tra cứu yêu cầu bảo vệ dữ liệu thanh toán khi cơ sở triển khai kênh thu có thẻ, đặc biệt giới hạn dữ liệu được lưu và quyền truy cập; không dùng tiêu chuẩn này để suy ra mức thu hoặc quyền hoàn tiền. Nguồn: [PCI Security Standards Council](https://www.pcisecuritystandards.org/).
