# Thống nhất nơi lưu quy tắc gốc và cách dẫn chiếu từ BRD, FRD và backlog

Một ngưỡng phê duyệt được viết trong BRD, chép sang FRD rồi nhập lại vào ba hạng mục backlog rất dễ trở thành năm cách diễn đạt khác nhau. Khi một bản ghi “từ 20 triệu”, bản khác ghi “trên 20 triệu”, người thiết kế và kiểm thử không còn biết đâu là nội dung được xác nhận. Vấn đề không chỉ là có quá nhiều tài liệu; nhóm chưa thống nhất nơi quản lý quy tắc và quan hệ giữa các bản sử dụng.

Mục tiêu của bài là thiết lập cách làm để các bên tìm được **quy tắc được quản lý, phiên bản và phạm vi áp dụng**, đồng thời biết BRD, FRD và backlog sử dụng quy tắc đó như thế nào. Không cần ép mọi nội dung vào một tệp. Cần có nguồn quản lý rõ, trách nhiệm rõ và cách giữ các biểu diễn nhất quán.

Các mẫu, mã và đường dẫn dạng ký hiệu trong bài là giả lập, không phải cấu trúc bắt buộc của một công cụ. Tên BRD và FRD cũng cần được định nghĩa theo cách dùng của tổ chức; bài sử dụng chúng với nghĩa được nêu ở dưới.

## 1. Kết quả học tập

Sau bài học, người học có thể:

- Phân biệt nguồn có thẩm quyền xác nhận quy tắc với nơi lưu nội dung quy tắc.
- Chọn cách tổ chức nguồn quản lý phù hợp và phân định trách nhiệm duy trì.
- Thiết kế hồ sơ có mã, phiên bản, nguồn, phạm vi, tình trạng và liên kết.
- Dẫn chiếu đúng từ BRD, FRD, backlog, mô hình và kiểm thử.
- Phân biệt liên kết bản hiện hành với căn cứ phiên bản phục vụ lịch sử.
- Xử lý bản sao, bản xuất, liên kết hỏng và nội dung mâu thuẫn.
- Phối hợp thay đổi mà không tự nhân bản hoặc tự sửa một quy tắc ngoài thẩm quyền.

IIBA mô tả quản lý thông tin BA bao gồm cách lưu và truy cập thông tin để các bên phù hợp có thể sử dụng. Với quy tắc dùng ở nhiều tài sản thiết kế, điều này đòi hỏi biết nội dung được quản lý ở đâu và người dùng tìm lại nó bằng cách nào. [IIBA — Plan Business Analysis Information Management](https://www.iiba.org/globalassets/business-analysis-resources/the-business-analysis-standard/files/the-business-analysis-standard.pdf#page=30)

## 2. Làm rõ “quy tắc gốc”

### 2.1. Nguồn có thẩm quyền khác nơi lưu

Có ít nhất ba lớp:

| Lớp | Câu hỏi | Ví dụ giả lập |
|---|---|---|
| Nguồn xác nhận nghiệp vụ | Quy tắc được xác nhận dựa trên đâu và ai có trách nhiệm quyết định? | Quyết định nghiệp vụ hoặc xác nhận từ vai trò có thẩm quyền |
| Bản ghi quản lý quy tắc | Nội dung được nhận diện, duy trì và theo dõi phiên bản ở đâu? | Một mục trong danh mục quy tắc có mã và nguồn |
| Biểu diễn sử dụng | Quy trình, đặc tả, backlog, mã và kiểm thử dùng nội dung thế nào? | Bước kiểm tra, bảng quyết định, tiêu chí nghiệm thu |

Nơi lưu không tự tạo thẩm quyền. Một trang có nhãn “nguồn chính thức” nhưng thiếu căn cứ chưa chứng minh quy tắc đã được xác nhận. Ngược lại, một nguồn quyết định có giá trị nhưng không được liên kết tới các tài sản sử dụng vẫn có thể bị áp sai.

Trong bài, **bản gốc quản lý** là bản ghi được nhóm thống nhất làm nơi duy trì nội dung và tình trạng của quy tắc trong phạm vi xác định. Nó phải dẫn về nguồn xác nhận, không thay thế nguồn đó.

### 2.2. Nguồn dùng chung không nhất thiết là một tệp duy nhất

Có thể tổ chức theo những cách khác nhau:

- Danh mục quy tắc riêng, các tài liệu khác dẫn chiếu.
- Một vùng được quản lý trong bộ đặc tả, có mã và liên kết ổn định.
- Kho mô hình quyết định kèm phát biểu nghiệp vụ và nguồn.
- Các miền quản lý quy tắc của mình, với danh mục chung để tra cứu.

Không nên chọn chỉ vì một công cụ có sẵn. Cần xem người duy trì, người đọc, khả năng phiên bản, quyền truy cập và cách xử lý thay đổi.

Nếu dùng nhiều miền, mỗi quy tắc vẫn cần một phạm vi quản lý rõ. Hai miền có thể có quy tắc khác nhau với điều kiện áp dụng khác nhau; không ép hợp nhất chỉ vì câu chữ gần giống. Ngược lại, hai bản sao của cùng quy tắc không nên trở thành hai nguồn sửa độc lập mà không có quan hệ quản lý.

### 2.3. Mã thực thi không tự là nguồn nghiệp vụ

Bảng cấu hình hoặc mã có thể cho biết hệ thống đang làm gì. Chúng chưa tự chứng minh đó là điều cần làm theo nguồn đã xác nhận.

Nếu công cụ mô hình quyết định được dùng làm nguồn quản lý, cần biết nội dung nào là nghiệp vụ, nội dung nào là cấu hình triển khai, phiên bản nào đã được xác nhận và đã triển khai ở đâu. Không chỉ trỏ tới một bảng chạy trong môi trường rồi bỏ mất căn cứ và lịch sử.

### 2.4. Có một nguồn quản lý vẫn cần nhiều bằng chứng

Một quy tắc có thể dẫn tới văn bản nguồn, BPMN, bảng quyết định, thiết kế dữ liệu và kiểm thử. Những liên hệ đó giúp kiểm tra hành vi chứ không phải các đối thủ tranh làm “bản gốc”.

IREB mô tả truy vết yêu cầu gồm quan hệ về nguồn, tới triển khai và kiểm thử, cũng như với yêu cầu phụ thuộc. Dẫn chiếu có giá trị khi giúp lần theo được những quan hệ cụ thể đó. [IREB — CPRE Glossary, Traceability](https://cpre.ireb.org/en/downloads-and-resources/glossary)

## 3. Phân vai BRD, FRD và backlog

Trong bài:

- **BRD — Business Requirements Document:** trình bày nhu cầu, mục tiêu, phạm vi và các yêu cầu nghiệp vụ ở mức phù hợp.
- **FRD — Functional Requirements Document:** mô tả hành vi chức năng cần đáp ứng, đầu vào/đầu ra và tương tác liên quan.
- **Backlog:** tập công việc được quản lý, làm rõ và sắp xếp theo cách làm của nhóm.

Đây là cách dùng để trao đổi, không phải khuôn tài liệu bắt buộc hoặc ranh giới cố định cho mọi tổ chức. Một nhóm có thể dùng ít tài liệu hơn hoặc những tên khác, miễn nội dung và trách nhiệm vẫn rõ.

| Tài sản | Nên tập trung | Cách liên hệ quy tắc |
|---|---|---|
| BRD | Vì sao cần khả năng; phạm vi và kết quả mong muốn | Chỉ ra quy tắc liên quan và căn cứ nghiệp vụ |
| FRD | Hệ thống cần kiểm tra, nhận, trả và thực hiện gì | Dẫn quy tắc tại hành vi áp dụng; mô tả cách dùng kết quả |
| Backlog | Phần công việc và kết quả cần thực hiện/kiểm chứng | Dẫn mã/phiên bản/phạm vi; tiêu chí gắn với tình huống |
| BPMN/quy trình | Thứ tự và trách nhiệm | Dẫn quy tắc tại bước hoặc điều kiện cần thiết |
| Mô hình quyết định | Logic kết luận theo dữ kiện | Dẫn quy tắc nguồn, miền đầu vào và phiên bản |
| Kiểm thử | Bằng chứng hành vi đúng | Dẫn căn cứ và trường hợp kiểm chứng |
| Hồ sơ phát hành | Phần đã được triển khai | Chốt liên hệ tới phiên bản yêu cầu/quy tắc được dùng |

### 3.1. Dẫn chiếu không thay phần việc của tài liệu

FRD không thể chỉ ghi “xem quy tắc” nếu người thực hiện vẫn chưa biết khi nào gọi, dữ liệu nào dùng hoặc kết quả được xử lý thế nào. Backlog không thể chỉ có một liên kết mà không biết cần xây và kiểm chứng phần gì.

Nguồn quản lý giữ nội dung quy tắc; mỗi tài sản vẫn cần nội dung phù hợp mục đích của nó. Mục tiêu là tránh nhân bản những phát biểu có thể lệch nhau, không phải xóa ngữ cảnh.

### 3.2. Tiêu chí nghiệm thu có thể chứa ví dụ cụ thể

Một tiêu chí “20.000.000 đồng đủ chứng từ tới giám đốc” có thể được viết trong backlog để rõ kết quả. Nó là ví dụ kiểm chứng dẫn về quy tắc, không phải một nguồn riêng có quyền tự đổi ngưỡng.

Nên gắn loại quan hệ rõ như “áp dụng”, “thực hiện”, “kiểm chứng” hoặc “tham chiếu”. Một nhãn “liên quan” chưa cho biết thay đổi quy tắc có ảnh hưởng hạng mục theo cách nào.

## 4. Thỏa thuận quản lý trước khi nhân rộng tài liệu

Nhóm nên thống nhất những câu hỏi sau:

1. Loại quy tắc nào được quản lý chung trong phạm vi này?
2. Bản ghi nằm ở đâu và nhận diện bằng mã nào?
3. Ai chịu trách nhiệm nội dung, ai duy trì bản ghi?
4. Nguồn xác nhận và quyết định thay đổi được gắn thế nào?
5. Mỗi loại tài liệu dẫn tới phiên bản hay bản hiện hành trong trường hợp nào?
6. Bản sao, bản xuất và trích đoạn được nhận diện thế nào?
7. Ai xử lý khi liên kết hỏng hoặc nội dung mâu thuẫn?
8. Cách tìm tài sản phụ thuộc và thông báo thay đổi là gì?
9. Làm sao giữ căn cứ của bản phát hành hoặc quyết định quá khứ?
10. Khi bàn giao, ai tiếp nhận duy trì?

Câu trả lời có thể ngắn và nằm trong cách làm chung. Không cần tự thêm một hội đồng hay một chuỗi phê duyệt nếu cơ chế đã có đủ trách nhiệm và quyền.

## 5. Hồ sơ tối thiểu cho một quy tắc

### 5.1. Nhóm thông tin nên có

| Nhóm | Nội dung | Câu hỏi người đọc trả lời được |
|---|---|---|
| Nhận diện | Mã ổn định, tên, miền/chủ đề | Tôi đang xem quy tắc nào? |
| Nội dung | Phát biểu, điều kiện, kết quả, ngoại lệ đã xác nhận | Nó yêu cầu điều gì? |
| Nguồn | Căn cứ, người/vai trò xác nhận theo thực tế, bằng chứng | Vì sao đây là nội dung được dùng? |
| Phạm vi | Loại giao dịch, quy trình, đơn vị/hệ thống hoặc điều kiện liên quan | Có áp cho trường hợp của tôi không? |
| Phiên bản | Phiên bản nội dung và mô tả chênh lệch | Tôi đang dùng lần sửa nào? |
| Tình trạng | Nháp, đã xác nhận, còn chờ, được thay thế hoặc trạng thái được định nghĩa | Có thể dùng cho mục đích gì? |
| Hiệu lực | Thời điểm hoặc điều kiện áp dụng nếu đã được xác nhận | Khi nào/cho nhóm nào nội dung có hiệu lực? |
| Trách nhiệm | Chủ trì nghiệp vụ, người duy trì, đầu mối hỏi | Ai giải quyết câu hỏi hoặc thay đổi? |
| Quan hệ | Nguồn, quy tắc phụ thuộc, mô hình và nơi sử dụng | Thay đổi sẽ lan tới đâu? |
| Lịch sử | Bản trước, bản thay thế và quyết định liên quan | Có giải thích được quá khứ không? |

Một số giá trị có thể chưa có. Khi đó ghi rõ “chưa xác nhận” và tác động, không tự đặt người duyệt, ngày hiệu lực hay chính sách.

### 5.2. Mã ổn định, địa chỉ có thể thay đổi

Một mã như EXP-R03 nhận diện quy tắc trong ví dụ. URL hoặc đường dẫn là cách truy cập bản ghi. Nếu chuyển công cụ, mã nên được giữ hoặc có ánh xạ rõ; không để người đọc tưởng đó là một quy tắc mới.

Một đường dẫn mở được chưa đủ nếu nó trỏ tới cả trang dài không có điểm nhận diện. Người đọc cần tìm đúng phần và biết phiên bản.

Không tái sử dụng mã của một quy tắc đã ngừng áp dụng cho một nội dung không liên quan. Điều đó làm các liên kết lịch sử mang nghĩa mới ngoài ý muốn.

### 5.3. Tình trạng và hiệu lực không phải cùng một trường

Một bản nháp mới hơn không tự thay bản được dùng hiện tại. Một bản cũ còn lưu để giải thích lịch sử không nhất thiết còn là căn cứ cho công việc mới.

Cũng cần tách:

- Ngày sửa bản ghi.
- Ngày có quyết định.
- Ngày triển khai phần mềm.
- Điều kiện hoặc thời điểm áp dụng nghiệp vụ.

Bài không cung cấp các mốc đó cho tình huống. Không lấy ngày viết tài liệu để tự xác định hiệu lực.

### 5.4. Quy tắc nguyên tử và nhóm điều kiện liên quan

Có thể tách mã để quản lý dễ hơn, nhưng phải giữ quan hệ. Tách một quy tắc chọn cấp ra khỏi quy tắc kiểm tra chứng từ không cho phép người dùng áp nó độc lập.

Một nhóm quy tắc có thể có mã nhóm hoặc một điểm vào tổng quan, rồi dẫn tới từng phát biểu. Cách này giúp người đọc không tìm đúng một dòng nhưng bỏ các điều kiện tiên quyết.

## 6. Dẫn chiếu phiên bản và bản hiện hành

### 6.1. Hai mục đích tra cứu khác nhau

| Mục đích | Cách tham chiếu phù hợp về nguyên tắc | Giới hạn cần lưu ý |
|---|---|---|
| Vận hành/tra cứu nội dung đang áp dụng | Điểm vào hiện hành có thông tin phạm vi, tình trạng và hiệu lực | “Mới nhất” không tự là “đang áp dụng” |
| Thiết kế/kiểm thử một phần đã chốt | Nhận diện phiên bản hoặc cấu hình tài liệu làm căn cứ | Cần xử lý khi căn cứ được thay đổi |
| Tái dựng bản phát hành/quyết định quá khứ | Phiên bản/gói hồ sơ chốt, đọc lại được | Không để liên kết tự nhảy sang nội dung mới |
| Tìm ứng viên tái sử dụng | Mã và bản nguồn có bối cảnh | Chấp thuận cũ không tự chuyển sang phạm vi mới |

Có thể cung cấp cả liên kết tới phiên bản đã dùng và điểm vào hiện hành, với nhãn khác nhau. Không dùng một liên kết “latest” để vừa phục vụ hiện tại vừa làm bằng chứng lịch sử mà không có cơ chế giữ phiên bản.

### 6.2. Một dẫn chiếu tốt chứa gì?

Không nhất thiết cần cú pháp cố định, nhưng người đọc nên biết:

- Mã quy tắc.
- Phiên bản hoặc cơ chế xác định đúng nội dung.
- Vai trò của tham chiếu trong tài liệu.
- Phạm vi và điều kiện quan trọng.
- Nơi truy cập.
- Nếu có trích đoạn, nó có phải bản quản lý hay chỉ là bản trình bày.

Ví dụ ký hiệu giảng dạy:

```text
Áp dụng: EXP-R03, phiên bản 1
Vai trò: quy tắc chọn cấp cho phiếu đã đủ điều kiện
Điều kiện liên quan: EXP-R01 và EXP-R02, cùng bộ phiên bản
Nguồn quản lý: [liên kết thực tế cần điền]
```

Không đưa ký hiệu chưa điền vào hồ sơ thật rồi coi liên kết đã hoàn tất.

### 6.3. Tham chiếu theo nhóm hay từng quy tắc?

Dẫn tới nhóm hữu ích khi hành vi phụ thuộc cả bộ. Dẫn từng mã hữu ích khi cần biết một tiêu chí kiểm chứng dòng nào.

Có thể kết hợp:

- Backlog dẫn tới bộ quy tắc trong phạm vi.
- Mỗi tiêu chí dẫn tới mã cụ thể.
- Quan hệ nhóm giữ điều kiện tiên quyết.
- Hồ sơ phát hành ghi cấu hình phiên bản đã dùng.

Không tạo hàng trăm liên kết nếu chúng không giúp tìm tác động hoặc giải thích hành vi. Chọn mức đủ dùng và có người duy trì.

## 7. Ví dụ chính: bộ quy tắc phê duyệt chi phí

### 7.1. Dữ kiện đã cho

Tình huống giả lập:

1. Kiểm tra tiền phải là **số nguyên dương trước tiên**.
2. Nếu tiền hợp lệ nhưng phiếu thiếu chứng từ, **trả lại bổ sung trước khi chọn cấp duyệt**.
3. Phiếu hợp lệ, đủ chứng từ:
   - **Dưới 20.000.000 đồng:** trưởng bộ phận duyệt.
   - **Từ 20.000.000 đồng**, gồm đúng ngưỡng: giám đốc duyệt.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Chưa có danh mục chứng từ, SLA, mục tiêu, thẩm quyền sửa quy tắc, ngày hiệu lực hoặc nguồn xác nhận đầy đủ. Bài không tự bổ sung.

### 7.2. Danh mục quy tắc minh họa

| Mã giả lập | Nội dung quản lý | Quan hệ |
|---|---|---|
| EXP-R01 | Kiểm tra số tiền nguyên dương trước điều kiện tiếp theo | Tiên quyết của luồng |
| EXP-R02 | Tiền hợp lệ, thiếu chứng từ thì trả bổ sung trước chọn cấp | Tiên quyết của EXP-R03/04 |
| EXP-R03 | Phiếu hợp lệ, đủ chứng từ, dưới 20 triệu tới trưởng bộ phận | Dùng cùng EXP-R01/02 |
| EXP-R04 | Phiếu hợp lệ, đủ chứng từ, từ 20 triệu tới giám đốc | Dùng cùng EXP-R01/02 |
| EXP-M01 | Định nghĩa tỷ lệ sai cấp lần đầu | Cần cấp đúng, cấp giao thực tế và điều kiện đo |
| EXP-M02 | Định nghĩa chờ của người nhận lần đầu | Cần sự kiện giao và bắt đầu thực tế |

Phiên bản 1 trong các ví dụ sau chỉ là nhãn học tập cho nội dung trên, không phải khẳng định một quyết định ban hành thực tế đã tồn tại.

### 7.3. BRD dẫn chiếu nhu cầu và bộ quy tắc

**Trích đoạn BRD giả lập:**

> Giải pháp hỗ trợ kiểm tra đầu vào và chuyển phiếu theo cấp phù hợp trong phạm vi đã xác nhận. Bộ quy tắc EXP-R01 đến EXP-R04, phiên bản 1, là căn cứ cho thứ tự và điều kiện phân cấp trong tình huống. Việc đánh giá vận hành cần các định nghĩa EXP-M01/02. Nguồn quản lý và bằng chứng xác nhận phải được điền từ bối cảnh thực tế.

BRD không cần chép toàn bộ bảng ngưỡng vào nhiều chương. Nó cần cho biết nhu cầu, phạm vi và nguồn nào giải thích quy tắc.

### 7.4. FRD dẫn quy tắc tại hành vi áp dụng

**Trích đoạn FRD giả lập:**

> Khi tiếp nhận phiếu, thực hiện kiểm tra tiền theo EXP-R01 phiên bản 1. Sau khi tiền đạt, kiểm tra tình trạng chứng từ theo nguồn cần xác nhận; xử lý phiếu thiếu theo EXP-R02 phiên bản 1. Chỉ khi đủ điều kiện mới chọn cấp theo EXP-R03/04 phiên bản 1. Kết quả chọn cấp được phân biệt với phân công thực tế, bắt đầu xử lý và phê duyệt cuối.

FRD còn cần làm rõ dữ kiện, trách nhiệm giữa các thành phần và cách dùng kết quả trong phạm vi triển khai. Dẫn chiếu không tự giải quyết nguồn chứng từ hoặc ánh xạ vai trò sang người nhận.

Nếu FRD chứa bảng quyết định, bảng phải liên kết tới bộ quy tắc và miền dùng, không trở thành nơi tự đổi ngưỡng.

### 7.5. Backlog nối phần việc và tiêu chí với nguồn

**Hạng mục giả lập BK-EXP-07: Kiểm tra và chọn cấp cho phiếu chi phí.**

Phạm vi: từ kiểm tra tiền đến kết quả chọn cấp hoặc trả bổ sung theo dữ kiện, chưa bao phủ quyết định phê duyệt cuối.

Căn cứ: EXP-R01 đến EXP-R04 phiên bản 1.

Tiêu chí ví dụ:

| Ca | Kết quả mong đợi | Dẫn chiếu |
|---|---|---|
| 19.999.999 đồng, đủ chứng từ | Trưởng bộ phận | EXP-R01/02/03 |
| 20.000.000 đồng, đủ chứng từ | Giám đốc | EXP-R01/02/04 |
| 20.000.001 đồng, đủ chứng từ | Giám đốc | EXP-R01/02/04 |
| 20 triệu, thiếu chứng từ | Trả bổ sung trước chọn cấp | EXP-R01/02 |
| 0 hoặc tiền không nguyên | Không đạt kiểm tra tiền đầu tiên, chưa chọn cấp | EXP-R01 |

Phần còn mở: nguồn xác nhận chứng từ, chi tiết phản hồi đầu vào và ranh giới phân công thực tế nếu đưa vào phạm vi.

Các tiêu chí là ví dụ kiểm chứng, không thay thế toàn bộ nguồn. Không tự sửa một ca sang trưởng bộ phận tại 20 triệu để “khớp cách nhóm đã làm” mà không xử lý sai lệch với quy tắc.

### 7.6. BPMN và mô hình quyết định dẫn chiếu thế nào?

Quy trình có thể dẫn EXP-R01 tại bước kiểm tra tiền, EXP-R02 tại nhánh trả bổ sung và bộ EXP-R03/04 tại bước chọn cấp. Bảng chọn cấp có thể chỉ dùng tiền nếu miền dùng được xác định là phiếu đã đủ điều kiện và điểm gọi bảo toàn điều kiện đó.

Không cần lặp mọi phát biểu ở mọi nhãn luồng. Cần rõ nơi thực thi điều kiện, dữ liệu dùng và mã nguồn. Khi một mô hình không chứa điều kiện, phải tìm được nơi kiểm soát thay vì chỉ nói “đã làm ở chỗ khác”.

## 8. Bản sao, bản xuất và trích đoạn

### 8.1. Có thể có bản trình bày phụ, nhưng phải biết nó là gì

Trong công việc, người đọc có thể cần bản PDF, gói hồ sơ bàn giao, trích đoạn trong buổi trao đổi hoặc tài liệu dùng khi không truy cập được hệ thống nguồn. Không nên biến yêu cầu dẫn chiếu thành quy định cấm mọi sao chép.

Điều cần kiểm soát:

- Nguồn và phiên bản của nội dung.
- Mục đích của bản sao.
- Thời điểm tạo bản xuất nếu cần để giải thích.
- Phạm vi và tình trạng áp dụng.
- Nơi tìm nguồn quản lý.
- Trách nhiệm cập nhật hoặc thay thế khi cần.

Một bản chụp phục vụ lịch sử có thể giữ nguyên đúng nội dung của thời điểm đó. Nó không cần tự đồng bộ thành bản hiện hành, vì làm vậy sẽ mất căn cứ cũ. Cần gắn nhãn để người dùng không lấy nó làm nguồn vận hành mới.

### 8.2. Tóm tắt không được làm đổi nghĩa

Nếu tóm tắt bộ phê duyệt thành “trên 20 triệu tới giám đốc”, bản tóm tắt đã sai tại đúng ngưỡng. Nếu chỉ ghi ngưỡng mà bỏ tiền hợp lệ và chứng từ, người đọc có thể chọn cấp quá sớm.

Có thể trình bày ngắn:

> Chỉ chọn cấp sau khi tiền nguyên dương và chứng từ đầy đủ: trưởng bộ phận dưới 20 triệu, giám đốc từ 20 triệu. Phiếu tiền hợp lệ nhưng thiếu chứng từ được trả bổ sung trước chọn cấp. Xem bộ EXP-R01 đến EXP-R04 và phiên bản được chỉ định.

Nếu không thể tóm tắt an toàn trong không gian cho phép, dùng chỉ dẫn tới nguồn kèm ngữ cảnh cần thiết thay vì cắt điều kiện cốt lõi.

### 8.3. Sinh tự động vẫn cần kiểm tra nghĩa và tình trạng

Một bảng được sinh từ nguồn có thể giảm việc gõ lặp. Nhưng vẫn cần biết:

- Nó lấy nguồn và phiên bản nào.
- Bộ lọc có bỏ mất điều kiện hoặc quy tắc phụ thuộc không.
- Nó cập nhật lúc nào theo cơ chế thực tế.
- Người đọc có nhận ra bản xuất lịch sử không.
- Quyền truy cập và liên kết có phù hợp không.

“Tự động” không bảo đảm nội dung đúng nếu nguồn hoặc ánh xạ sai. Bài không khuyến nghị một công cụ cụ thể; lựa chọn cần theo khả năng và cách quản lý của bối cảnh.

### 8.4. Người sửa bản sao cần biết cách đề nghị thay đổi

Nếu phát hiện quy tắc cần làm rõ trong FRD, người viết không nên sửa riêng FRD rồi để danh mục quy tắc giữ nội dung khác. Họ cần ghi sai lệch hoặc đề nghị, liên hệ tới nguồn và xử lý theo trách nhiệm đã thống nhất.

Nếu là lỗi trình bày của bản sao, sửa theo nguồn và xác minh phần liên quan. Nếu là đề nghị đổi nghiệp vụ, cần phân tích và quyết định phù hợp trước khi cập nhật nguồn quản lý.

## 9. Thay đổi từ nguồn tới các nơi sử dụng

### 9.1. Một luồng cập nhật minh họa

```mermaid
flowchart TD
    A["Ghi đề nghị hoặc sai lệch"] --> B["Xác định mã, phiên bản và phạm vi quy tắc"]
    B --> C["Làm rõ nguồn và phân tích tác động"]
    C --> D["Xác nhận/ra quyết định theo trách nhiệm thực tế"]
    D --> E["Cập nhật bản quản lý và lịch sử phù hợp"]
    E --> F["Tìm BRD, FRD, backlog, mô hình và kiểm thử liên quan"]
    F --> G["Cập nhật cách dùng hoặc ghi phiên bản tiếp tục áp dụng"]
    G --> H["Đối chiếu bằng tình huống"]
    H --> I["Thông báo đúng nhóm và giữ căn cứ lịch sử"]
```

Sơ đồ không đặt một quy trình phê duyệt cố định. Nếu sửa lỗi sao chép rõ ràng theo nguồn đã có, cách xử lý có thể gọn hơn đổi chính quy tắc. Cần phân biệt bản chất thay đổi.

### 9.2. Đổi nguồn không tự đổi mọi nơi dùng ngay lập tức

Có tài sản dùng cho bản phát hành hiện tại; có tài sản là lịch sử; có phần việc tương lai. Sau khi có phiên bản mới, cần xác định từng nơi:

- Chuyển sang bản mới theo phạm vi được quyết định.
- Tiếp tục bản cũ cho phạm vi còn áp dụng.
- Giữ như bằng chứng lịch sử.
- Cần xem xét thêm vì chưa rõ điều kiện chuyển tiếp.

Không tự cập nhật tất cả liên kết sang mới nhất. Cũng không bỏ mặc mọi nơi dùng bản cũ mà không biết phạm vi.

Điều kiện hiệu lực và xử lý hồ sơ đang mở phải được xác nhận nếu có thay đổi nghiệp vụ. Bài chưa cung cấp căn cứ chọn theo ngày gửi hoặc ngày tiếp nhận; không tự chọn.

### 9.3. Quan hệ ngược để tìm tác động

Từ EXP-R04 nên tìm được:

- BRD nào dẫn tới bộ quy tắc.
- FRD và mô hình nào thực hiện nhánh.
- Backlog nào xây hoặc thay đổi hành vi.
- Kiểm thử nào kiểm chứng đúng ngưỡng.
- Báo cáo nào dùng nó để xác định cấp đúng.
- Bản phát hành nào gắn với phiên bản tương ứng.

Có thể quản lý bằng liên kết trong công cụ, chỉ mục hoặc cách khác. Không cần sao chép mọi danh sách quan hệ thủ công nếu có cơ chế truy xuất tin cậy.

Một quan hệ chỉ có nhãn “liên quan” có thể chưa đủ để quyết định việc cần sửa. Loại quan hệ giúp phân biệt nơi thực hiện với tài liệu chỉ tham khảo.

### 9.4. Bàn giao sau dự án

Quy tắc có thể còn áp dụng sau khi dự án đóng. Cần xác định vai trò tiếp nhận nội dung, quản lý truy cập, câu hỏi và đề nghị thay đổi.

Đóng hạng mục backlog không tự ngừng hiệu lực quy tắc. Lưu hồ sơ BRD/FRD lịch sử cũng không tự xóa nguồn đang dùng trong vận hành.

Thời hạn lưu giữ và điều kiện xóa phải theo căn cứ thực tế của tổ chức. Bài không đặt số năm lưu, nghĩa vụ hay chính sách chung. Giữ đặc tả cũng không tự có nghĩa phải giữ mọi dữ liệu đính kèm vô thời hạn.

## 10. Xử lý mâu thuẫn và liên kết hỏng

### 10.1. Tình huống bản nháp sai ngưỡng

**Ví dụ giả lập:** nguồn EXP-R04 ghi “từ 20 triệu”, còn một FRD bản nháp ghi “trên 20 triệu”.

Cần:

1. Xác nhận mã, phiên bản và phạm vi hai nội dung.
2. Ghi rõ trường hợp đúng 20 triệu đủ chứng từ cho kết quả khác nhau.
3. Đối chiếu nguồn được xác nhận.
4. Sửa lỗi dẫn xuất hoặc xử lý đề nghị đổi quy tắc nếu thực sự có đề nghị.
5. Kiểm tra bảng quyết định, backlog, kiểm thử và báo cáo liên quan.
6. Giữ dấu vết phần sửa và thông báo nhóm đã nhận bản nháp nếu cần.

Không tự bịa rằng trước đây chính sách là “trên 20 triệu”. Trong ví dụ này, FRD là bản nháp có sai lệch, không phải một quy tắc cũ từng có hiệu lực.

### 10.2. Không dùng thứ tự tài liệu để thay thẩm quyền

Các cách suy luận sau không đủ:

- “FRD chi tiết hơn nên luôn thắng BRD.”
- “Backlog mới sửa nên chắc đúng hơn.”
- “Mã chạy như vậy nên đó là quy tắc thật.”
- “Tài liệu có chữ ký nên mọi đoạn sao chép đều không thể sai.”

Cần xác định nguồn, phiên bản, phạm vi quyết định và nội dung thực sự được xác nhận. Thỏa thuận nguồn quản lý giúp giảm tranh luận, nhưng nếu chính bản quản lý thiếu căn cứ thì vẫn phải làm rõ.

### 10.3. Khi liên kết không mở được

Phân biệt:

- Địa chỉ thay đổi.
- Quyền truy cập chưa phù hợp.
- Bản ghi bị chuyển hoặc ngừng dùng.
- Nội dung chưa từng được tạo.
- Công cụ không còn giữ phiên bản cần tìm.

Hãy tìm theo mã và ánh xạ được quản lý trong phạm vi có quyền truy cập, xác minh đúng nội dung rồi sửa liên kết. Không tự thay bằng một kết quả tìm kiếm cùng tiêu đề nhưng khác phiên bản.

Nếu chưa tìm được, ghi thiếu căn cứ và tác động. Không giữ trạng thái “đã có nguồn” chỉ vì trong tài liệu còn một hyperlink.

### 10.4. Kiểm tra liên kết và kiểm tra nghĩa là hai việc

Một công cụ kiểm tra URL có thể cho biết địa chỉ trả nội dung. Nó chưa chứng minh:

- Đúng mã và phiên bản.
- Đúng phạm vi.
- Đúng tình trạng hiệu lực.
- Bản trích không làm sai nghĩa.
- Người đọc có quyền phù hợp.
- Cách dùng ở FRD/backlog giữ điều kiện.

Cần kiểm tra cả khả năng tìm và ý nghĩa sử dụng. Có thể chọn tình huống biên để đối chiếu những nơi quan trọng thay vì đọc lặp mọi trang không liên quan.

## 11. Giữ định nghĩa phép đo như một nội dung có quản lý

Trong ví dụ phê duyệt, hai nhóm có thể cùng viết “tỷ lệ sai cấp” nhưng một bên dùng cấp đầu, bên kia dùng cấp cuối. Nếu định nghĩa nằm rải rác trong báo cáo, FRD và backlog, kết quả rất dễ khác nghĩa.

Có thể quản lý EXP-M01/02 hoặc mã tương đương, dẫn tới nguồn dữ liệu và ca đối soát. Tên mã trong bài là minh họa.

### 11.1. Tỷ lệ sai cấp lần đầu

Định nghĩa dùng trong bài:

- **Mẫu số:** phiếu tiền nguyên dương, chứng từ đã xác nhận đầy đủ và cấp giao đầu tiên thực tế đã xác minh.
- **Tử số:** các phiếu trong mẫu số có cấp giao đầu khác cấp đúng theo quy tắc.
- Giữ lỗi đầu dù sau đó chuyển đúng.
- Tiền không hợp lệ hoặc thiếu chứng từ nhưng đã chọn cấp là vi phạm điều kiện định tuyến, báo riêng.
- Mẫu số 0 không phải 0% sai.

Dẫn chiếu cần giữ cả công thức và điều kiện chọn dữ liệu. Một backlog chỉ chép “tử số/mẫu số” mà bỏ nghĩa hai tập không đủ để thực hiện.

### 11.2. Thời gian chờ

Trong bài:

**Chờ hoàn tất = lúc người nhận lần đầu bắt đầu xử lý − lúc phân công lần đầu.**

- Có hai mốc đã xác minh: tính chờ hoàn tất.
- Xác nhận chưa bắt đầu tại thời điểm chốt, có mốc giao: tuổi chờ đang mở.
- Chưa xác minh có bắt đầu hay chưa: chưa xác định, không gán 0 và không tự xếp đang mở.
- Người nhận sai cấp bắt đầu vẫn là mốc người nhận đầu; không thay bằng mốc đúng cấp sau khi chuyển lại.

Ví dụ giả lập: giao đầu 09:00, sai cấp bắt đầu 09:04, giao lại 09:10, đúng cấp bắt đầu 09:18. Chờ người nhận đầu là **4 phút**. Từ giao đầu tới đúng cấp bắt đầu là **18 phút**; từ giao lại tới đúng cấp bắt đầu là **8 phút**. Các phép đo phải có tên và nghĩa riêng.

Không có SLA, mục tiêu hoặc kết quả phê duyệt cuối được cho. Không suy đạt SLA hay đã duyệt xong từ các mốc này.

### 11.3. Liên hệ với truy vấn và dữ liệu thực tế

Nơi quản lý định nghĩa cần dẫn tới nghĩa sự kiện, nguồn và cách xử lý chưa biết; truy vấn hoặc cấu hình báo cáo là cách hiện thực. Truy vấn chạy được không tự tạo thẩm quyền sửa định nghĩa.

Nếu đổi mốc hoặc mẫu số, đó là thay đổi ý nghĩa cần được phân tích. Giữ phiên bản để người đọc biết số liệu trước/sau có cùng cơ sở hay không.

## 12. Các ví dụ độc lập về quy tắc dùng chung

Các ca sau là giả lập, độc lập với phê duyệt chi phí và độc lập với nhau. Không chuyển khóa, ngưỡng hoặc kết quả giữa các ca.

### 12.1. Hoàn tiền

Dữ kiện: đơn hàng **900.000 đồng**, hai khoản hoàn **300.000** và **200.000 đồng**; yêu cầu thứ hai gửi trùng.

Nguồn quy tắc cần giữ phân biệt khoản nghiệp vụ và lần truyền. Tổng hoàn duy nhất là **500.000 đồng**, còn **400.000 đồng**. Truyền lại không tạo khoản thứ ba.

BRD có thể dẫn nhu cầu ghi nhận đúng hoàn tiền; FRD mô tả cách nhận và xử lý trong phạm vi thiết kế; backlog có ca truyền lặp; đối soát kiểm tra tổng duy nhất. Không để một tiêu chí ghi 500.000 trong khi truy vấn cộng mọi dòng nhận thành 700.000.

Dữ kiện chưa cho cơ chế nhận diện trùng. Cần làm rõ, không tự đặt tên khóa hoặc lấy cặp mã của giao hàng bên dưới làm căn cứ.

### 12.2. API giao hàng

Dữ kiện: sự kiện có thể đến sai thứ tự, gửi trùng hoặc thất lạc; đối soát bằng **mã vận đơn + mã sự kiện**.

Bản ghi quy tắc hoặc hợp đồng dữ liệu liên quan cần giữ:

- Nghĩa của cặp mã đối soát.
- Giả thiết có thể trùng, muộn hoặc thiếu.
- Nguồn và câu hỏi về quy tắc xác định trạng thái.
- Giới hạn rằng thứ tự nhận không tự là thứ tự nghiệp vụ.

Nếu backlog chỉ ghi “lấy sự kiện cuối” còn FRD nói “đối soát sự kiện”, cần làm rõ “cuối” theo nghĩa nào. Cặp mã không tự chứng minh dữ liệu đầy đủ hay dựng lại sự kiện mất. Bài chưa có thứ tự trạng thái hoặc thời hạn chờ; không tự thêm vào danh mục quy tắc.

### 12.3. Fit-Gap và lựa chọn nhà cung cấp

Hai bộ dữ kiện riêng:

- Fit-Gap so sánh **hai phương án CRM**.
- Lựa chọn nhà cung cấp dùng **ba hồ sơ độc lập**, loại bên **chưa chứng minh đủ điều kiện trước khi chấm điểm**.

Có thể quản lý nhu cầu CRM và tiêu chí đánh giá riêng, với mã và bằng chứng của từng bài. Không trộn chúng chỉ vì cả hai có bảng so sánh.

Quy trình lựa chọn nhà cung cấp phải giữ bước điều kiện trước điểm. Một bảng chấm có liên kết tới quy tắc sàng lọc nhưng vẫn đưa hồ sơ chưa đủ vào chấm là dùng sai nguồn, không phải đã tuân thủ chỉ nhờ có hyperlink.

Bài không cung cấp tính năng thật của CRM hoặc nội dung điều kiện cụ thể. Ghi chưa xác minh và nguồn cần bổ sung thay vì tự điền.

## 13. Triển khai cách dẫn chiếu trong nhóm

### 13.1. Bắt đầu từ một phạm vi nhỏ

Có thể chọn một bộ quy tắc được dùng ở nhiều nơi và thống nhất:

1. Phạm vi và thuật ngữ.
2. Nguồn xác nhận và nơi quản lý nội dung.
3. Mã, phiên bản và thông tin tối thiểu.
4. Cách dẫn từ một BRD, một FRD và hạng mục liên quan.
5. Loại quan hệ và cách tìm ngược.
6. Cách tạo bản xuất/lịch sử nếu cần.
7. Đầu mối xử lý sai lệch và bàn giao.

Đối chiếu bằng vài tình huống có ý nghĩa rồi điều chỉnh cách làm trước khi mở rộng. Không cần chuyển mọi tài liệu cùng lúc nếu chưa biết phụ thuộc và khả năng truy cập.

### 13.2. Phân định nội dung và duy trì kỹ thuật

| Trách nhiệm | Cần làm rõ |
|---|---|
| Chủ trì nghiệp vụ | Xác nhận nội dung, phạm vi và câu hỏi nghiệp vụ theo quyền thực tế |
| Người duy trì bản ghi | Cập nhật đúng quyết định, phiên bản, nguồn và tình trạng |
| Người dùng quy tắc | Dẫn đúng phiên bản, giữ điều kiện, báo sai lệch |
| Người thực hiện thiết kế | Biến quy tắc thành hành vi, dữ liệu và mô hình phù hợp |
| Người kiểm chứng | Đối chiếu tình huống với căn cứ và ghi bằng chứng |
| Người quản lý nền tảng/kho | Hỗ trợ truy cập, liên kết và lịch sử theo cơ chế thực tế |
| Người tiếp nhận sau bàn giao | Tiếp tục duy trì nguồn và xử lý câu hỏi |

Một người có thể làm nhiều phần. Bảng không tạo chức danh bắt buộc hoặc gán thẩm quyền cho BA.

### 13.3. Cách biết thỏa thuận đang giúp công việc

Có thể dùng những câu hỏi:

- Người mới có tìm được đúng quy tắc và phiên bản cần dùng không?
- Một thay đổi có tìm được những nơi chịu ảnh hưởng không?
- Bản phát hành cũ có lấy lại đúng căn cứ không?
- Các câu hỏi về nguồn hoặc mâu thuẫn có người tiếp nhận không?
- Hạng mục backlog có biết cần làm và kiểm chứng gì ngoài liên kết không?
- Bản sao có được nhận diện đúng mục đích không?

Số lượng liên kết không đo chất lượng. Một liên kết đúng nhưng không rõ cách dùng vẫn có thể khiến hành vi sai.

Không tự đặt mục tiêu tỷ lệ hoặc chu kỳ kiểm tra bắt buộc. Nếu nhóm cần đo, hãy xác định tiêu chí và phạm vi theo vấn đề thực tế.

## 14. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Coi nơi lưu là nguồn thẩm quyền | Quy tắc không có căn cứ được áp dụng | Dẫn về nguồn xác nhận và phạm vi |
| Chép nội dung vào mọi tài liệu rồi sửa độc lập | Nhiều phiên bản cạnh tranh | Quản lý một nội dung có mã và dẫn chiếu theo vai trò |
| Cấm mọi bản sao | Cản bàn giao hoặc tra cứu lịch sử cần thiết | Cho bản xuất có nguồn, phiên bản và mục đích |
| Dùng “latest” cho mọi tham chiếu | Mất căn cứ của bản phát hành cũ | Phân biệt hiện hành và phiên bản lịch sử |
| FRD chỉ có hyperlink | Người thực hiện không biết hành vi cụ thể | Mô tả điểm dùng, dữ liệu và kết quả |
| Backlog chỉ có mã quy tắc | Không rõ phần việc và tiêu chí | Thêm phạm vi, kết quả và ví dụ kiểm chứng |
| Tóm tắt làm mất điều kiện | Chọn cấp quá sớm hoặc sai ngưỡng | Giữ điều kiện cốt lõi và nguồn |
| Đổi mã khi chuyển thư mục | Gãy truy vết hoặc tưởng là nội dung mới | Giữ mã hoặc ánh xạ rõ |
| Liên kết mở được là coi hợp lệ | Có thể trỏ sai phiên bản/ngữ cảnh | Kiểm tra nghĩa và tình trạng |
| Dùng ngày sửa làm hiệu lực | Áp sai thời điểm | Ghi riêng quyết định và điều kiện áp dụng |
| Quy tắc đổi mà không tìm nơi dùng | Mô hình và kiểm thử vẫn cũ | Truy vết quan hệ và xử lý tác động |
| Đóng dự án rồi bỏ người duy trì | Nguồn còn lưu nhưng không ai giải đáp | Bàn giao trách nhiệm thực tế |

## 15. Bài tập tự thực hành

Các bài tự chứa dữ kiện giả lập. Phần gợi ý tự đối chiếu nằm ở mục sau.

### Bài 1. Chọn nguồn và phân vai

Một nhóm có BRD, FRD và backlog, mỗi nơi chép bộ quy tắc phê duyệt. Họ quyết định “FRD chi tiết nhất nên luôn đúng”, nhưng chưa biết nguồn xác nhận nghiệp vụ ở đâu.

Yêu cầu:

1. Nêu vấn đề của quyết định này.
2. Đề xuất cách xác định bản quản lý và nguồn xác nhận.
3. Nêu nội dung BRD, FRD và backlog vẫn cần giữ sau khi dẫn chiếu.
4. Nêu hai thông tin không được tự điền khi chưa có căn cứ.

### Bài 2. Viết dẫn chiếu cho phê duyệt chi phí

Dữ kiện:

- Tiền nguyên dương phải được kiểm tra trước.
- Tiền hợp lệ nhưng thiếu chứng từ thì trả bổ sung trước chọn cấp.
- Phiếu hợp lệ, đủ chứng từ dưới 20 triệu tới trưởng bộ phận; từ 20 triệu tới giám đốc.
- Chưa có nguồn xác nhận đủ chứng từ trong dữ kiện.

Hãy tạo:

1. Bốn mã quy tắc minh họa kèm nội dung.
2. Một đoạn FRD dẫn chiếu mà vẫn nói rõ thứ tự.
3. Một hạng mục backlog với phạm vi, căn cứ và hai tiêu chí.
4. Một câu hỏi còn mở, có tác động rõ.
5. Một lưu ý để bản mẫu này không bị coi là quyết định triển khai thực tế.

### Bài 3. Hiện hành và lịch sử

Một bản phát hành đã nghiệm thu theo bộ quy tắc phiên bản 1. Sau đó có phiên bản 2 được tạo, nhưng chưa đủ dữ kiện về hiệu lực và phạm vi. Mọi liên kết trong hồ sơ cũ đang trỏ tới “mới nhất”.

Hãy nêu rủi ro, cách giữ căn cứ lịch sử và câu hỏi cần làm rõ trước khi chuyển tài sản sang phiên bản 2. Không tự đặt ngày hiệu lực hoặc cách xử lý giao dịch đang mở.

### Bài 4. Bản nháp mâu thuẫn

Nguồn ghi giám đốc từ 20 triệu cho phiếu đủ điều kiện. FRD nháp ghi trên 20 triệu. Tiêu chí backlog ghi đúng 20 triệu tới trưởng bộ phận.

Hãy ghi một phát hiện có căn cứ, hệ quả và các nơi cần đối chiếu. Phân biệt sửa lỗi dẫn xuất theo nguồn với đề nghị thay đổi quy tắc. Không coi bản nháp là chính sách cũ đã từng áp dụng.

### Bài 5. Định nghĩa chỉ số cũng cần nguồn

Dữ liệu giả lập:

- Có 4 phiếu tiền nguyên dương, đủ chứng từ đã xác nhận và cấp giao đầu thực tế đã xác minh.
- Một trong 4 phiếu sai lần đầu rồi chuyển đúng.
- Một phiếu khác thiếu chứng từ nhưng đã chọn cấp.
- Trong nhóm 4 phiếu: hai phiếu có chờ hoàn tất 5 và 7 phút; một phiếu xác nhận chưa bắt đầu với tuổi chờ 20 phút tại mốc chốt; một phiếu chưa xác minh tình trạng bắt đầu.

Dùng định nghĩa trong bài để tính kết quả và nêu nhóm báo riêng. Giải thích vì sao backlog ghi “dùng cấp cuối, thiếu mốc tính 0” không thể được coi là một cách hiện thực tương đương.

### Bài 6. Ba bộ dữ kiện độc lập

**Hoàn tiền:** đơn 900.000 đồng; hai khoản 300.000 và 200.000 đồng; yêu cầu thứ hai gửi trùng.

**Giao hàng:** sự kiện sai thứ tự, trùng hoặc thiếu; đối soát bằng mã vận đơn + mã sự kiện.

**Lựa chọn:** Fit-Gap có hai CRM; nhà cung cấp có ba hồ sơ độc lập, bên chưa chứng minh đủ điều kiện phải loại trước chấm.

Với từng ca, viết một nội dung nguồn cần giữ và một ví dụ dẫn chiếu/kiểm chứng. Nêu một phần còn thiếu không được tự bịa.

## 16. Gợi ý tự đối chiếu

### Bài 1

Độ chi tiết của FRD không tạo thẩm quyền. Cần tìm nguồn nghiệp vụ đã xác nhận, phạm vi và phiên bản, rồi thống nhất nơi duy trì có trách nhiệm. Nếu nguồn chưa rõ, ghi câu hỏi và tác động; không chọn bản thuận tiện làm chuẩn.

BRD giữ nhu cầu, mục tiêu và phạm vi; FRD giữ hành vi và cách dùng dữ liệu/quyết định; backlog giữ phần việc, kết quả và tiêu chí kiểm chứng. Chúng dẫn tới cùng nguồn quản lý thay vì sao chép để sửa độc lập.

Không tự điền người có quyền, ngày hiệu lực, danh mục chứng từ, SLA hoặc chính sách lưu giữ.

### Bài 2

Có thể dùng EXP-R01/02/03/04 như bảng trong bài. Nội dung cần giữ cả điều kiện và ranh giới, không chỉ hai mức tiền.

FRD cần nói tiền được kiểm tra trước, thiếu chứng từ được trả bổ sung trước chọn cấp và chỉ đủ điều kiện mới dùng R03/04. Backlog cần phạm vi rõ, dẫn bộ phiên bản và ca như đúng 20 triệu đủ chứng từ tới giám đốc; đúng 20 triệu thiếu chứng từ trả bổ sung.

Câu hỏi còn mở: nguồn nào xác nhận chứng từ đầy đủ? Nó ảnh hưởng việc đạt điều kiện chọn cấp. Không tự điền danh sách tệp.

Các mã/phiên bản là mẫu học tập, chưa có bằng chứng một tổ chức đã cho triển khai. Hồ sơ thật phải gắn nguồn và tình trạng thực tế.

### Bài 3

Liên kết tự chuyển mới nhất có thể làm hồ sơ nghiệm thu cũ hiển thị căn cứ khác với lúc nghiệm thu. Cần giữ tham chiếu đọc lại được tới phiên bản 1 hoặc gói chốt tương ứng, có thể kèm điểm vào hiện hành với nhãn riêng.

Phiên bản 2 mới tạo chưa tự có hiệu lực. Cần xác nhận nội dung, phạm vi, quyết định, điều kiện áp dụng, tác động tới tài sản và cách chuyển tiếp nếu có. Không tự chuyển mọi giao dịch hoặc liên kết lịch sử sang bản 2.

### Bài 4

Phát hiện phù hợp:

> Tại trường hợp 20.000.000 đồng đủ chứng từ, nguồn cho giám đốc, FRD nháp không bao phủ bằng ngưỡng và tiêu chí backlog cho trưởng bộ phận. Cần sửa cách dùng nguồn và đối chiếu bảng quyết định, kiểm thử ranh giới, quy trình và báo cáo liên quan.

Nếu nguồn đã có căn cứ và đây là lỗi sao chép, sửa dẫn xuất theo nguồn. Nếu có đề nghị đổi thật, cần phân tích và quyết định phù hợp rồi quản lý phiên bản mới. Không tạo lịch sử chính sách không tồn tại.

### Bài 5

- Tỷ lệ sai cấp lần đầu: **1/4 × 100% = 25%**.
- Sửa đúng sau đó không xóa lỗi đầu.
- Phiếu thiếu chứng từ đã chọn cấp báo riêng là vi phạm điều kiện định tuyến.
- Trung bình chờ hoàn tất: **(5 + 7)/2 = 6 phút**.
- Báo riêng một phiếu đang mở tuổi chờ 20 phút và một phiếu chưa xác định.
- Không gán 0 cho chưa xác minh hoặc gộp tuổi chờ mở vào trung bình hoàn tất.

Cấp cuối làm mất lỗi ban đầu; thiếu mốc gán 0 làm thay ý nghĩa phép đo và giảm trung bình giả. Đây không phải cách hiện thực tương đương của cùng định nghĩa. Nếu muốn đổi định nghĩa, cần ghi rõ thay đổi và hệ quả.

Không có SLA, mục tiêu hoặc bằng chứng phê duyệt cuối để kết luận các nội dung đó.

### Bài 6

**Hoàn tiền:** nguồn giữ không tính truyền lặp thành khoản mới; tổng duy nhất 500.000, còn 400.000 đồng. Tiêu chí dẫn tới nguồn và kiểm tra gửi lại khoản thứ hai không tạo khoản thứ ba. Chưa có cơ chế khóa nhận diện trùng.

**Giao hàng:** nguồn giữ cặp mã đối soát và giả thiết sai thứ tự/trùng/thiếu. Ca kiểm chứng có sự kiện truyền lặp hoặc đến muộn. Chưa có quy tắc trạng thái hoặc thời hạn; không tự đặt.

**Lựa chọn:** giữ hai CRM và ba hồ sơ riêng. Quy trình/chấm điểm nhà cung cấp dẫn tới quy tắc điều kiện trước điểm; hồ sơ chưa chứng minh đủ bị loại khỏi vòng chấm hiện tại. Chưa có chức năng CRM thật hoặc nội dung điều kiện cụ thể; không tự điền.

## 17. Bảng kiểm thống nhất nguồn quy tắc

- Nguồn xác nhận khác với nơi lưu đã được phân biệt.
- Bản quản lý có mã, phạm vi, phiên bản và tình trạng.
- Quy tắc nhóm giữ quan hệ điều kiện tiên quyết.
- BRD, FRD và backlog vẫn đủ ngữ cảnh cho mục đích của mình.
- Dẫn chiếu nhận diện được nội dung, phiên bản và loại quan hệ.
- Điểm vào hiện hành khác với căn cứ lịch sử.
- Bản xuất/trích đoạn có nguồn và mục đích rõ.
- Tóm tắt không làm mất điều kiện hoặc đổi ranh giới.
- Liên kết mở được và trỏ đúng nghĩa, đúng phạm vi.
- Thay đổi có thể tìm nơi dùng và cập nhật phần ảnh hưởng.
- Sai lệch có căn cứ, người tiếp nhận và bằng chứng xử lý.
- Trách nhiệm duy trì sau bàn giao đã rõ.
- Không dùng ngày sửa làm hiệu lực hoặc tự đặt chính sách lưu giữ.
- Mã, mô hình và dữ liệu thực thi được đối chiếu với nguồn nghiệp vụ.

Thống nhất nguồn quy tắc giúp nhóm thiết kế cùng một hành vi dù sử dụng nhiều tài sản khác nhau. Giá trị nằm ở việc tìm đúng nội dung, hiểu đúng phạm vi và xử lý thay đổi có căn cứ, không chỉ ở việc gom tài liệu vào một thư mục.

## Tài liệu tham khảo

- [IIBA — The Business Analysis Standard, Plan Business Analysis Information Management](https://www.iiba.org/globalassets/business-analysis-resources/the-business-analysis-standard/files/the-business-analysis-standard.pdf#page=30): cơ sở về tổ chức, lưu và truy cập thông tin BA.
- [IREB — CPRE Online Glossary, Traceability](https://cpre.ireb.org/en/downloads-and-resources/glossary): tham chiếu quan hệ truy vết về nguồn, triển khai, kiểm thử và phụ thuộc.

Các biểu mẫu, mã và cách dẫn chiếu trong bài là minh họa giảng dạy. Khi áp dụng, cần thay bằng nguồn, công cụ và trách nhiệm đã được xác nhận trong bối cảnh thực tế.
