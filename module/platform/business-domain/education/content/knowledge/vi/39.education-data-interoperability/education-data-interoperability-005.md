# Phạm vi tham khảo OneRoster cho danh sách lớp và kết quả

> **Trọng tâm bài học:** Xác định dữ liệu danh sách lớp và kết quả có thể trao đổi theo OneRoster mà không làm mất ngữ nghĩa của lần đăng ký, lần thi và quyết định học vụ. **Nguyên tắc cốt lõi:** Chuẩn hóa cấu trúc trao đổi không trao quyền quyết định tiên quyết, suất học, điểm chính thức hay công nhận tín chỉ cho một bản sao dữ liệu.

## Mục tiêu học tập

- Phân biệt học phần, lớp học phần, kỳ học, lần đăng ký và lần thi trước khi chọn đối tượng trao đổi.
- Lập ánh xạ giữa User, Class, Enrollment, LineItem và Result với nguồn nghiệp vụ có thẩm quyền.
- Kiểm chứng thành viên lớp khi có chờ, rút, gửi lặp hoặc dữ liệu đến sai thứ tự.
- Đối chiếu phiên bản kết quả phúc khảo với đúng người, mục đánh giá và lần thi mà không xóa lịch sử học lại.
- Thiết kế hồ sơ phạm vi, bằng chứng nghiệm thu và trách nhiệm xử lý những dữ kiện ngoài binding đã chọn.

## 1. Mục tiêu và ranh giới của bài học

Trong chương **Liên thông dữ liệu** của module **BUSINESS_DOMAIN_EDUCATION**, OneRoster được xem như một tham chiếu để xác định dữ liệu nào cần trao đổi giữa hệ thống quản lý đào tạo và hệ thống phục vụ dạy học. Bài học tập trung vào hai câu hỏi: **ai thuộc lớp nào** và **kết quả nào được chuyển giữa các hệ thống**.

Người học cần phân biệt được cấu trúc trao đổi với quyết định học vụ, lập được ánh xạ theo một cơ sở đào tạo cụ thể, và nhận diện được những nghiệp vụ không thể giải quyết chỉ bằng đồng bộ danh sách lớp hoặc điểm.

OneRoster hướng đến trao đổi dữ liệu giáo dục, với trọng tâm ban đầu là K–12; ví dụ điển hình là giữa Student Information System (SIS) và Learning Management System (LMS). Phiên bản 1.2 phân tách Rostering, Gradebook và Resources, đồng thời hỗ trợ trao đổi qua CSV hoặc REST. Bài này chọn **OneRoster 1.2, REST/JSON, phạm vi Rostering và Gradebook** làm mốc tham khảo, không khẳng định đây là phiên bản mới nhất hoặc mọi sản phẩm đều hỗ trợ đủ. [Nguồn: Tổng quan OneRoster 1.2, 1EdTech](https://www.imsglobal.org/spec/oneroster/v1p2/).

Áp dụng ví dụ cho đào tạo theo tín chỉ là một **đề xuất ánh xạ nghiệp vụ**, không phải khẳng định rằng OneRoster tự bao phủ toàn bộ mô hình đại học. Tuyển sinh, nhập học, chương trình áp dụng cho khóa, đăng ký học phần, lịch học, thi, học phí và tốt nghiệp vẫn cần mô hình và chính sách riêng của cơ sở đào tạo.

> Danh sách lớp được nhận thành công không chứng minh người học đủ điều kiện đăng ký. Điểm được nhận thành công cũng chưa phải quyết định công nhận tín chỉ.

## 2. Đọc đúng các khái niệm trao đổi

Ở mức khái quát, Rostering trao đổi người dùng, tổ chức, học phần/khóa học, lớp và quan hệ tham gia; AcademicSession biểu diễn khoảng thời gian học vụ. Các đối tượng có định danh trao đổi `sourcedId`. Trong mô hình REST 1.2, `status` của đối tượng có giá trị `active` hoặc `tobedeleted`; đây không phải bộ trạng thái đăng ký học vụ. [Nguồn: Rostering Information Model 1.2, mục 6](https://www.imsglobal.org/spec/oneroster/v1p2/rostering/info).

Bảng sau là cách hiểu ngắn để đọc tài liệu, chưa phải đặc tả ánh xạ của một trường:

| Tên trong chuẩn | Ý nghĩa cần nắm |
|---|---|
| User | Người được trao đổi thông tin |
| Org | Tổ chức trong bối cảnh trao đổi |
| Course | Đối tượng khóa học/môn học để liên kết lớp |
| Class | Lớp cụ thể |
| AcademicSession | Phiên thời gian học vụ |
| Enrollment | Quan hệ người dùng với lớp, có vai trò |

Với Gradebook, Category nhóm các LineItem; LineItem biểu diễn mục đánh giá và liên kết bối cảnh lớp; Result liên kết người học với LineItem để trao đổi kết quả. ScoreScale giúp mô tả thang điểm. Không được đánh đồng một Result với toàn bộ hồ sơ thi hay toàn bộ bảng điểm tốt nghiệp. [Nguồn: Gradebook Information Model 1.2](https://www.imsglobal.org/spec/oneroster/v1p2/gradebook/info).

Trong phần còn lại, các quy tắc chọn bản ghi, thời điểm xuất và xử lý kết quả đều là **thiết kế cho tình huống giả định**, không phải yêu cầu mặc định của chuẩn.

## 3. Phải tách năm đối tượng nghiệp vụ trước khi ánh xạ

Một lỗi phổ biến là dùng một mã học phần cho mọi hoạt động liên quan đến học phần đó. Khi có học lại hoặc thi lại, kết quả sẽ bị gắn nhầm.

| Đối tượng nghiệp vụ | Ví dụ giả định | Điều không được suy diễn |
|---|---|---|
| Học phần | `CSDL201`, Cơ sở dữ liệu | Không phải một lớp đang mở |
| Lớp học phần | `CSDL201-2026HK2-01` | Không đồng nhất với lớp hành chính của khóa |
| Kỳ học | `2026-HK2` | Không phải khóa tuyển sinh K24 |
| Lần đăng ký | `REG-701` của một người học vào một lớp | Không phải tất cả lần học CSDL201 của người đó |
| Lần thi | `EXAM-R-01` trong lần đăng ký cụ thể | Không phải mọi kết quả đánh giá của học phần |

**Khóa tuyển sinh** xác định nhóm người học và chương trình áp dụng; **kỳ học** xác định thời gian tổ chức học. Người học K24 vẫn có thể học cùng lớp học phần với người học khóa khác. Do đó không tạo một AcademicSession chỉ vì có một mã khóa tuyển sinh.

Enrollment trong luồng rostering phản ánh quan hệ tham gia lớp mà hai hệ thống đã thống nhất. Hồ sơ lần đăng ký còn có thể chứa yêu cầu ban đầu, kết quả xét tiên quyết, trạng thái chờ, quyết định rút và lý do từ chối. Không nên ép tất cả các dữ kiện đó vào một trường trạng thái trao đổi.

Một lần đăng ký có thể phát sinh nhiều lần thi hoặc nhiều hoạt động đánh giá. Ngược lại, một lần phúc khảo thường sửa kết quả của một lần thi đã có, không tự động tạo lần thi mới. Phải giữ liên kết này ở hệ thống nguồn ngay cả khi bên nhận chỉ lưu điểm hiện hành.

## 4. Chốt một hồ sơ tích hợp cụ thể

Trước khi viết yêu cầu “hỗ trợ OneRoster”, cần chốt tối thiểu:

- Phiên bản chuẩn, binding và tài liệu hiệu chỉnh được áp dụng.
- Hai sản phẩm, phiên bản sản phẩm và khả năng thực tế của từng bên.
- Đối tượng và thao tác nào được trao đổi, theo chiều nào.
- Tập cơ sở, kỳ học, lớp và người dùng nằm trong phạm vi.
- Ý nghĩa nghiệp vụ của mỗi loại kết quả.
- Quy tắc định danh, ngừng tham gia, sửa điểm và đối soát.
- Phần nào là cấu trúc chuẩn, phần nào là quy ước cục bộ.

Chứng nhận cũng phải được kiểm tra theo đúng phạm vi, vai trò và phiên bản, không chỉ nhìn tên chuẩn trên tài liệu bán hàng. [Nguồn: OneRoster 1.2 Conformance and Certification](https://www.imsglobal.org/spec/oneroster/v1p2/cert/).

### Hồ sơ giả định MS-OR-01

Toàn bộ dữ kiện dưới đây phục vụ học tập, không mô tả quy chế của một trường có thật.

| Thành phần | Quyết định của tình huống |
|---|---|
| Cơ sở đào tạo | Minh Sơn, mã `MS` |
| Khóa và chương trình | K24, chương trình `CNTT-K24-v1.2` |
| Quy định học vụ | `MS-HV-2026.1`, hiệu lực từ 01/08/2026, áp dụng K24 |
| Hồ sơ tích hợp | `MS-OR-01-v1.0` |
| Phạm vi trao đổi | Các lớp học phần của `2026-HK2` đã được duyệt mở |
| Mốc chuẩn | OneRoster 1.2 REST/JSON, chọn Rostering và Gradebook |
| Nguồn danh sách | SIS cung cấp, LMS nhận |
| Nguồn điểm hoạt động | LMS cung cấp, SIS nhận vào vùng chờ kiểm tra |
| Điểm học vụ chính thức | SIS lưu sau quy trình phê duyệt của Minh Sơn |

“LMS cung cấp điểm” là chiều nghiệp vụ. Khi đặc tả kỹ thuật vẫn phải xác định chính xác bên nào cung cấp API, bên nào gọi và tập thao tác nào được hai sản phẩm hỗ trợ. Không suy ra quyền ghi điểm từ việc một sản phẩm đọc được danh sách lớp.

### Luồng kiểm soát từ quyết định nguồn đến đối soát bên nhận

Sơ đồ dưới đây mô tả quy trình nghiệp vụ cục bộ MS-OR-01, không phải một chuỗi API hoặc tập trường bổ sung của chuẩn. Quyền của nguồn và bên nhận phải được xác nhận trước khi truyền dữ liệu.

```mermaid
flowchart TD
    A["Chốt phiên bản, binding và phạm vi"] --> B["Xác nhận nguồn có thẩm quyền theo từng dữ liệu"]
    B --> C["Chọn quyết định và bản nguồn được phép phát hành"]
    C --> D["Ánh xạ định danh nghiệp vụ với đối tượng trao đổi"]
    D --> E{"Tham chiếu và ngữ nghĩa đã đủ?"}
    E -->|Chưa| F["Giữ lỗi và yêu cầu chủ nguồn bổ sung"]
    F -->|Có căn cứ hợp lệ| D
    E -->|Đủ| G["Phát hành dữ liệu trong phạm vi"]
    G --> H["Bên nhận kiểm tra quyền, định danh và bản cập nhật"]
    H --> I{"Lặp, cũ hoặc xung đột?"}
    I -->|Có| J["Đối soát, không tự ghi đè quyết định chính thức"]
    J -->|Đã giải quyết| H
    I -->|Không| K["Cập nhật bản sao và giữ dấu vết"]
    K --> L["So tập người, quan hệ và kết quả với nguồn"]
    L --> M{"Còn sai lệch hoặc tham chiếu thiếu?"}
    M -->|Có| F
    M -->|Không| N["Xác nhận phạm vi đã khớp, giữ lịch sử và đầu việc còn lại"]
```

## 5. Ánh xạ đề xuất cho Minh Sơn

### 5.1. Danh sách lớp

| Dữ liệu tại Minh Sơn | Đích tham khảo | Quyết định ánh xạ cục bộ |
|---|---|---|
| Hồ sơ người học đã nhập học | User | Cấp định danh ổn định; hồ sơ ứng tuyển chưa nhập học không nằm trong luồng này |
| Cơ sở Minh Sơn | Org | Chỉ xuất đơn vị cần thiết cho phạm vi đã thống nhất |
| Học phần CSDL201 | Course | Dùng định danh danh mục riêng, không dùng mã lớp học phần |
| Lớp CSDL201-2026HK2-01 | Class | Liên kết đúng học phần và kỳ học |
| Kỳ 2026-HK2 | AcademicSession | Xác định đúng khoảng thời gian, không lấy khóa K24 thay kỳ |
| Lần đăng ký đã xác nhận REG-701 | Enrollment | Trong ví dụ, một lần đăng ký xác nhận tạo một quan hệ tham gia lớp |
| Phân công giảng dạy | Enrollment với vai trò tương ứng | Không biến giảng viên thành người học để dùng chung xử lý |

Các ánh xạ trên cần được kiểm chứng với mô hình cụ thể và sản phẩm nhận. Không mặc định một khoa, một ngành hoặc một lớp hành chính đều tương đương “school” trong mọi cấu hình.

Minh Sơn giữ bảng liên kết nội bộ giữa định danh nghiệp vụ và định danh trao đổi. Email và họ tên chỉ là thông tin có thể thay đổi, không được dùng làm khóa ghép chính. Hướng dẫn triển khai OneRoster nhấn mạnh việc giữ định danh trao đổi ổn định và không cấp lại định danh của đối tượng đã xóa cho đối tượng khác. [Nguồn: Implementation and Best Practices Guide 1.2, mục 6.1](https://www.imsglobal.org/spec/oneroster/v1p2/impl/).

### 5.2. Kết quả đánh giá

Minh Sơn chọn mô hình lớp học phần với các mục đánh giá trong lớp. Bảng sau là **bảng phân tích nghiệp vụ, không phải payload OneRoster hợp lệ**:

| Định danh nội bộ | Loại dữ liệu trao đổi được xem xét | Ý nghĩa tại Minh Sơn |
|---|---|---|
| `ASSESS-CSDL201-01-TH` | LineItem | Điểm thực hành của lớp 01, thang 0–10 |
| `ASSESS-CSDL201-01-CK1` | LineItem | Điểm thi cuối kỳ đợt chính của lớp 01, thang 0–10 |
| `RESULT-R-TH` | Result | Điểm thực hành của người học R ở mục TH |
| `RESULT-R-CK1` | Result | Điểm cuối kỳ của R ở mục CK1 |
| `EXAM-R-01` | Liên kết nội bộ | Lần thi làm căn cứ cho RESULT-R-CK1 |
| `REG-R-2026HK2` | Liên kết nội bộ | Lần đăng ký học lại mà hai kết quả thuộc về |

Không có quy tắc chung “mỗi lần thi luôn là một LineItem”. Một LineItem có thể là mục đánh giá chung cho nhiều người trong lớp. Nếu có thi bổ sung, thi lại hoặc nhiều lần làm bài, phải quyết định rõ bên nhận cần kết quả từng lần hay chỉ một kết quả được chọn. Thiết kế mất chi tiết phải được thừa nhận, không được gọi đó là bảo toàn lịch sử.

Nếu muốn trao đổi điểm tổng kết, hồ sơ phải xác định riêng mục đánh giá đại diện cho điểm tổng kết, chủ sở hữu và điều kiện phát hành. Việc có thể truyền một con số không tự làm con số đó trở thành điểm chính thức.

## 6. Những nghiệp vụ không giao cho bộ đồng bộ quyết định

Trong mô hình Minh Sơn, các quyết định sau thuộc hệ thống học vụ và các bộ phận có thẩm quyền:

| Nghiệp vụ | Căn cứ bắt buộc | Vai trò của đồng bộ OneRoster trong thiết kế này |
|---|---|---|
| Xét tiên quyết | Chương trình áp dụng cho khóa, kết quả đã công nhận, chính sách đang áp dụng | Nhận kết quả quyết định thông qua danh sách đã xác nhận |
| Kiểm tra trùng lịch | Các buổi học có thời gian và khoảng hiệu lực giao nhau | Không tự xét chỉ từ việc có hai Class |
| Tranh suất cuối | Sĩ số tối đa và giao dịch xác nhận tại nguồn có thẩm quyền | Phản ánh người thắng, không phân phối suất |
| Danh sách chờ | Thứ tự chờ, điều kiện còn hiệu lực, quy tắc mời vào lớp | Chỉ tạo quan hệ tham gia khi được xác nhận theo hồ sơ này |
| Học lại | Học phần, lớp mới, lần đăng ký mới và cách chọn điểm | Không ghi đè lịch sử học bằng bản ghi lớp hiện tại |
| Phúc khảo | Hồ sơ phúc khảo và quyết định được duyệt | Chuyển phiên bản kết quả được phép phát hành |
| Công nhận tín chỉ | Quyết định công nhận và ánh xạ tương đương theo chương trình | Không dựng một lớp học giả để biểu diễn việc công nhận |
| Học phí, tốt nghiệp | Công nợ, điều kiện chương trình và quyết định học vụ | Ngoài phạm vi MS-OR-01 |

Bảng này là ranh giới thiết kế của tình huống, không phải danh sách mọi khả năng mở rộng của mọi sản phẩm OneRoster. Một hệ thống có thể nhận thông tin bổ sung qua giao diện khác, nhưng phải chỉ rõ giao diện nào và ai chịu trách nhiệm.

## 7. Sản phẩm mẫu: kiểm chứng danh sách và kết quả Minh Sơn đầu-cuối

### 7.1. Dữ kiện và chính sách giả định

Minh Sơn mở lớp `CSDL201-2026HK2-01`, giới hạn **30 người học**. Tại thời điểm bắt đầu tình huống, SIS có **29 đăng ký đã xác nhận**, trong đó có người học R.

Theo `CNTT-K24-v1.2` và `MS-HV-2026.1`:

1. Đăng ký CSDL201 cần đạt `LT101` từ 5,0/10 trở lên, hoặc có quyết định công nhận tương đương LT101 còn hiệu lực cho chương trình này.
2. Không được xác nhận nếu lịch học giao nhau. Các buổi của lớp CSDL201 đang xét có một buổi 08:00–10:00; lịch khác của C là 09:00–11:00 **cùng ngày và cùng múi giờ UTC+07:00**.
3. Khi còn một suất, SIS xác nhận một yêu cầu bằng thao tác bảo đảm không vượt 30; yêu cầu hợp lệ còn lại chuyển chờ.
4. Người đứng đầu danh sách chờ chỉ được vào lớp sau khi được kiểm tra lại điều kiện và hoàn tất bước xác nhận theo quy trình Minh Sơn.
5. Chỉ người có đăng ký đã xác nhận mới được xuất vào danh sách người học của lớp trong hồ sơ MS-OR-01.

A và B cùng gửi yêu cầu ở thời điểm còn một suất. SIS xác nhận A trước; B xếp chờ số 1. C và D là hai yêu cầu bị kiểm tra trước khi xét chỗ. Các dữ kiện:

| Người học | Căn cứ tại SIS | Kết quả xử lý đã cho |
|---|---|---|
| A | Có quyết định công nhận `CN-017` tương đương LT101 cho CNTT-K24-v1.2, không trùng lịch | Xác nhận REG-701 |
| B | LT101 = 7,0; không trùng lịch | Chờ số 1 vì A đã được xác nhận |
| C | LT101 = 8,0; có lịch giao nhau nêu trên | Từ chối vì trùng lịch |
| D | LT101 = 4,0; không có quyết định công nhận tương đương | Từ chối vì chưa đạt tiên quyết |
| R | Là một trong 29 người đã xác nhận; đang học lại CSDL201 | Tiếp tục thuộc lớp |

Kết quả xuất ban đầu phải có **30 người học**. Trong bốn yêu cầu mới A, B, C, D, chỉ A tạo thêm quan hệ tham gia lớp. B không phải thành viên lớp chỉ vì đã có tên trong hàng chờ.

LMS không được tự nhận thêm B vì đếm bản sao cũ còn 29 người. Bản sao có độ trễ không phải nguồn phân bổ chỗ.

### 7.2. A rút học phần, B được chuyển từ chờ

Sau đó A được duyệt rút. SIS kết thúc hiệu lực tham gia của A theo quy tắc ánh xạ đã thống nhất. B được kiểm tra lại: tiên quyết và lịch vẫn hợp lệ, sau đó được xác nhận.

Phép đối soát theo trình tự là:

```text
Ban đầu:                     29 người
Xác nhận A:                  30 người
A rút, trước khi nhận B:      29 người
Xác nhận B từ danh sách chờ:  30 người
```

Đây là các mốc của **cùng một lớp**, không cộng số bản ghi thay đổi thành tổng sĩ số. Lịch sử có thể còn quan hệ đã hết hiệu lực của A; số bản ghi lưu trữ vì vậy không nhất thiết bằng số người đang tham gia.

Nếu bản tin rút của A đến LMS sau bản tin xác nhận B, LMS có thể tạm nhìn thấy 31 quan hệ chưa được xử lý đầy đủ. Đó là sai lệch đồng bộ cần phát hiện, không phải SIS đã được phép vượt sĩ số. Hồ sơ phải chỉ rõ cách nhận biết phiên dữ liệu và khôi phục trạng thái đúng.

### 7.3. R học lại và phúc khảo

R từng học CSDL201 ở `2026-HK1`, có kết quả tổng kết 4,0. Trong HK2, R học lại ở lớp hiện tại bằng **lần đăng ký mới**. Không sửa lớp HK1 thành lớp HK2 và không đổi định danh của kết quả cũ.

Quy tắc riêng của Minh Sơn trong tình huống:

- Tổng kết lần học HK2 = 40% thực hành + 60% thi cuối kỳ.
- Đạt khi tổng kết từ 5,0 và điểm cuối kỳ từ 4,0.
- Khi có nhiều lần học, dùng lần học đạt gần nhất để xét hoàn thành học phần, nhưng giữ lịch sử các lần học.
- Chỉ quyết định phúc khảo đã duyệt mới làm thay đổi điểm học vụ chính thức.

R có thực hành 8,0 và cuối kỳ ban đầu 5,0, nên tổng kết là:

```text
8,0 × 40% + 5,0 × 60% = 6,2
```

Phúc khảo được duyệt điều chỉnh điểm cuối kỳ của **cùng lần thi EXAM-R-01** từ 5,0 lên 7,0. Tổng kết mới:

```text
8,0 × 40% + 7,0 × 60% = 7,4
```

Trong MS-OR-01, bên nhận cập nhật kết quả hiện hành của đúng R và đúng mục CK1, đồng thời SIS giữ lịch sử trước/sau cùng căn cứ phê duyệt. Không tạo “lần thi thứ hai” chỉ vì có giá trị điểm thứ hai.

Nếu LMS phát lại giá trị cũ 5,0 sau quyết định phúc khảo, SIS không tự hạ điểm chính thức xuống 5,0. Phải kiểm tra nguồn, thời điểm, phiên bản kết quả và quyền cập nhật. Nếu binding không mang đủ dữ kiện phê duyệt, dùng liên kết kiểm soát nội bộ hoặc giao diện bổ sung đã thỏa thuận; không bịa thêm trường chuẩn.

### 7.4. Công nhận tín chỉ không đồng nghĩa tham gia lớp

Quyết định CN-017 cho phép A đáp ứng tiên quyết LT101. Nó không chứng minh A đã học một lớp LT101 tại Minh Sơn. Vì vậy:

- Không tạo Enrollment vào lớp LT101 không có thật.
- Không chế tạo một lần thi nội bộ để hợp thức hóa điểm chuyển đổi.
- Hồ sơ công nhận lưu nguồn minh chứng, học phần tương đương, chương trình áp dụng và quyết định có thẩm quyền.
- Nếu LMS cần biết A được miễn một hoạt động, đó là yêu cầu trao đổi riêng, không mặc nhiên là một điểm bài thi bằng 10.

### 7.5. Phiếu đầu ra hoàn chỉnh của MS-OR-01

Để bàn giao đầu-cuối, người phân tích lập phiếu **MS-OR-KS-01** cho các mốc đã nêu. Ký hiệu P29 dưới đây là tập đúng 29 người đã xác nhận ban đầu, gồm R; không phải một trường OneRoster hoặc một danh sách mới. Các mã SNAP-1, SNAP-2 và KQ-R-v1/v2 chỉ là định danh kiểm soát nội bộ minh họa, không được gắn thành trường chuẩn khi chưa có mapping được hai bên chấp thuận.

| Thành phần phiếu | Đầu ra đã đối chiếu và căn cứ |
|---|---|
| Phạm vi | MS; 2026-HK2; CSDL201-2026HK2-01; K24/CNTT-K24-v1.2; MS-HV-2026.1; MS-OR-01-v1.0 |
| Sau khi A vào, SNAP-1 | Tập lớp bằng P29 hợp {A}, có 30 người; REG-701 của A được SIS xác nhận; B chờ, C và D không được thêm |
| Sau khi A rút và B vào, SNAP-2 | Tập lớp bằng P29 hợp {B}, vẫn 30; quan hệ của A hết hiệu lực theo mapping, quan hệ của B đã được SIS xác nhận |
| Đối soát hai tập | Thêm B, bỏ A khỏi tập đang tham gia, P29 giữ nguyên; không chỉ so số 30 với 30 |
| Danh tính và học lại của R | User R, Class HK2, REG-R-2026HK2 và EXAM-R-01 liên kết đúng; kết quả HK1 = 4,0 vẫn là lịch sử riêng |
| KQ-R-v1 | TH = 8,0; CK1 = 5,0; tổng kết được duyệt 6,2; đạt theo hai điều kiện của Minh Sơn |
| KQ-R-v2 sau phúc khảo | Cùng EXAM-R-01; CK1 = 7,0; tổng kết được duyệt 7,4; giữ quan hệ thay thế v1, không tạo lần thi mới |
| Bản trao đổi kết quả | Đúng Result của R/CK1 cập nhật giá trị hiện hành; tổng kết chỉ truyền nếu hồ sơ bổ sung đã định nghĩa mục đánh giá và quyền phát hành |
| CN-017 | Căn cứ tiên quyết của A tại SIS; không phát sinh lớp, Enrollment hoặc lần thi LT101 giả |
| Đóng đối soát | Bên nhận xác nhận đúng tập SNAP-2 và bản kết quả được phép nhận; ghi rõ bản nào chưa khớp, ai xử lý và bằng chứng xử lý lại |
| Dữ liệu không bàn giao | Không xuất hồ sơ công nợ, giấy tờ cá nhân hoặc toàn văn phúc khảo chỉ để chứng minh trạng thái tích hợp |

Phiếu không khẳng định mọi thao tác đã được sản phẩm thực thi. Đây là **sản phẩm phân tích cần nghiệm thu**: có bản nguồn được duyệt, ánh xạ được xác nhận, bằng chứng bên nhận và danh sách sai lệch. Không đóng bằng một dòng “tác vụ thành công” khi kết quả nghiệp vụ chưa được đối chiếu.

**Ba quyết định thiết kế và lý do:**

1. **Giữ tập định danh cùng phạm vi thay vì một tổng số.** SNAP-1 và SNAP-2 đều 30 nhưng khác thành viên. Tách tập cho phép phát hiện A còn ở lớp, B bị bỏ sót hoặc một người khác bị gắn nhầm mà không suy ra SIS vượt sĩ số.
2. **Tách định danh kết quả với giá trị điểm và căn cứ phê duyệt.** Sửa CK1 từ 5,0 lên 7,0 không làm đổi lần thi. Giữ v1/v2 và nguồn phê duyệt giúp bác bản sao cũ mà vẫn giải thích được tổng kết trước đó.
3. **Tách dữ liệu trao đổi khỏi hồ sơ quyết định ngoài chuẩn.** Quan hệ tham gia lớp không chứng minh tiên quyết; một Result cũng không thay hồ sơ công nhận tín chỉ. Liên kết nội bộ bảo toàn căn cứ mà không bịa trường chuẩn hay lộ toàn bộ minh chứng.

**Nhánh ngoại lệ cần đưa vào nghiệm thu.** Nếu nhận B trước bản rút A và bản sao đang có 31 quan hệ, giữ sai lệch đồng bộ, đối soát với ảnh nguồn có phạm vi đủ rồi xử lý đúng quan hệ; không cho LMS tự rút ngẫu nhiên một người. Nếu bản điểm 5,0 bị phát lại sau KQ-R-v2, giữ điểm chính thức 7,0 và mở đối soát nguồn/phiên bản theo thỏa thuận, không coi lần nhận sau luôn mới hơn. Nếu thiếu LineItem của RESULT-R-CK1, giữ bản ghi trong vùng lỗi có chủ xử lý; không tự tạo mục đánh giá gần giống hoặc đổi sang kết quả HK1.

## 8. Quy tắc vòng đời và đồng bộ cần viết rõ

### 8.1. Không dùng một trường trạng thái cho ba loại quyết định

Cần tách:

1. **Trạng thái bản ghi trao đổi:** đối tượng còn được sử dụng hay được đánh dấu để loại khỏi phạm vi trao đổi.
2. **Trạng thái đăng ký:** yêu cầu, chờ, xác nhận, rút, từ chối theo chính sách Minh Sơn.
3. **Trạng thái kết quả học vụ:** tạm, chờ duyệt, chính thức, đã điều chỉnh theo quy trình địa phương.

Không đưa trực tiếp các từ “waitlisted”, “approved” hoặc “appealed” vào trường chuẩn nếu bộ giá trị của trường không cho phép. Cũng không dùng `status=active` để suy ra đã đạt tiên quyết.

Khi A rút học phần, không vô hiệu hóa toàn bộ User của A: A có thể vẫn học các lớp khác. Việc kết thúc quan hệ tham gia lớp phải tách khỏi việc khóa tài khoản và tách khỏi việc xóa dữ liệu học tập.

### 8.2. Gửi lặp, đến muộn và khuyết dữ liệu

MS-OR-01 cần yêu cầu:

- Gửi lại cùng một đối tượng không làm phát sinh thêm người học hay thêm kết quả trùng.
- Kết quả phải tham chiếu đúng người, lớp và mục đánh giá có trong phạm vi.
- Không ghép bản ghi chỉ bằng tên lớp hoặc tên người.
- Bản ghi có tham chiếu chưa giải được phải vào vùng lỗi có thể xử lý lại, không được tự gắn sang lớp gần giống.
- Lỗi ở một bản ghi phải có ảnh hưởng được mô tả rõ: giữ toàn đợt, nhận phần hợp lệ hay tạm dừng đối tượng phụ thuộc.
- Thiếu một bản ghi trong một trang API không được hiểu là người học đã rút.
- Điểm chưa có, vắng thi, hoãn thi và điểm 0 là những trạng thái khác nhau; không tự chuyển mọi giá trị thiếu thành 0.

Với đăng ký lại vào **chính cùng lớp** sau khi rút, hai bên phải chốt cách tái kích hoạt hoặc tạo quan hệ mới và cách giữ liên kết với các lần đăng ký nội bộ. Không tự giả định bên nhận hỗ trợ hai Enrollment đồng thời cho cùng người và lớp.

### 8.3. Nếu dùng CSV thay cho REST

Không tái sử dụng tùy tiện quy tắc xóa của REST cho tệp CSV. CSV có cơ chế bulk/delta và manifest, với quy tắc xử lý bản ghi tương ứng. Phải đọc đúng binding được chọn; tài liệu CSV hiện mang số phiên bản riêng, không chỉ dựa vào nhãn “1.2” của sản phẩm. [Nguồn: OneRoster CSV Binding 1.2.1, mục 2.4 và 2.5](https://www.imsglobal.org/spec/oneroster/v1p2/bind/csv/).

Một gói CSV thiếu lớp do xuất lỗi không được tùy tiện xử lý như quyết định hủy toàn bộ lớp. Khi chuyển phương thức vận chuyển, Minh Sơn phải xác nhận lại phạm vi ảnh chụp, tính đầy đủ của gói, điều kiện áp dụng thay đổi và phương án phục hồi. Các câu hỏi nghiệp vụ về A, B và R vẫn phải cho cùng kết luận dù hình thức vận chuyển khác nhau.

## 9. Quyền dữ liệu và đối soát nghiệp vụ

### 9.1. Bảng trách nhiệm đề xuất

| Nhóm dữ liệu | Nguồn có thẩm quyền ở Minh Sơn | Hành vi bên nhận |
|---|---|---|
| Danh mục và kỳ học | SIS | Dùng bản sao trong phạm vi tích hợp |
| Đăng ký, chờ, rút | SIS | Không tự xét chỗ hoặc tiên quyết |
| Điểm hoạt động chưa duyệt | LMS theo phân công | SIS nhận vào vùng kiểm tra |
| Điểm sau phúc khảo được duyệt | SIS theo quyết định của Minh Sơn | Không để bản sao cũ ghi đè quyết định |
| Chương trình áp dụng cho khóa | Hệ thống học vụ | Không suy ra từ mã Course |
| Công nhận tín chỉ | Bộ phận học vụ có thẩm quyền | Không suy ra từ sự có mặt của Result |

Nếu hai bên cùng cho phép sửa một loại điểm, phải chốt thứ tự ưu tiên và đường xử lý xung đột. “Đồng bộ hai chiều” không phải một quy tắc giải quyết xung đột.

### 9.2. Đối soát không chỉ so tổng

Một báo cáo hợp lệ cần chỉ ra phạm vi cơ sở, kỳ, lớp, mốc dữ liệu và điều kiện đếm. Với lớp trong tình huống:

- Sau khi A vào: tập người học phải bằng 29 người cũ cộng A.
- Sau khi A rút và B vào: tập người học phải bằng 29 người cũ cộng B.
- Sĩ số cùng là 30 ở hai mốc nhưng thành viên khác nhau.
- R phải gắn với lần đăng ký HK2; điểm 4,0 của HK1 vẫn còn trong lịch sử.
- Kết quả cuối kỳ hiện hành của R là 7,0; tổng kết được duyệt là 7,4 theo chính sách đã nêu.

Đối soát thêm các khóa tham chiếu, kết quả chưa có mục đánh giá, người học trùng định danh và bản cập nhật bị từ chối. Thông báo “đã đồng bộ 100%” phải cho biết 100% của tập nào, thay vì chỉ nói tác vụ đã chạy xong.

### 9.3. Tối thiểu hóa dữ liệu

MS-OR-01 chỉ truyền thông tin cần để phục vụ lớp và kết quả đã thỏa thuận. Không tự đưa hồ sơ tuyển sinh, công nợ, ghi chú kỷ luật, minh chứng phúc khảo hoặc thông tin cá nhân không cần thiết vào metadata.

Định danh kỹ thuật không chứa họ tên hoặc giấy tờ định danh. Nhật ký đối soát không ghi mật khẩu, khóa truy cập hay toàn bộ hồ sơ người học. Phân quyền xem, sửa và phát hành điểm phải được áp dụng ở cả nguồn lẫn đích; biết mã một đối tượng không đồng nghĩa được quyền đọc đối tượng đó.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân / hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Coi “hỗ trợ OneRoster” là bao phủ toàn bộ học vụ | Một logo không xác nhận binding, thao tác hoặc ngữ nghĩa; bên nhận có thể thiếu Gradebook | Lập ma trận phiên bản, vai trò, tập đối tượng/thao tác và bằng chứng kiểm thử cho đúng hai sản phẩm |
| Dùng mã CSDL201 cho cả học phần, lớp, kỳ và mọi lần học | Kết quả HK1 bị ghép sang HK2, mất lịch sử học lại | Giữ định danh riêng và bảng liên kết; kiểm đúng Course/Class/kỳ/lần đăng ký/lần thi trước trao đổi |
| Xuất B đang chờ như người học đã vào lớp | Biến vị trí chờ thành quyền sử dụng suất và làm sai danh sách | Chỉ xuất sau xác nhận SIS theo MS-OR-01; LMS không quyết định từ số đếm bản sao |
| Khi A rút một lớp thì khóa User của A | Tác động nhầm mọi lớp và quyền dạy/học còn hiệu lực | Thay đúng quan hệ A–lớp theo mapping; kiểm tra lớp khác vẫn còn, không xóa hồ sơ người học |
| Nhận lại điểm cũ là ghi đè điểm sau phúc khảo | Thứ tự đến không bảo đảm thứ tự hiệu lực, mất quyết định chính thức | Kiểm nguồn, định danh, bản kết quả và quyền cập nhật; giữ xung đột để xử lý thay vì “last received wins” |
| Số lớp không thấy trên một trang được coi là đã hủy | Phân trang hoặc gói lỗi bị hiểu thành quyết định xóa | Xác minh tính đầy đủ, phạm vi và quy tắc binding trước khi kết thúc hiệu lực; thiếu trang không tự làm thay đổi đăng ký |
| Dựng Enrollment hoặc điểm 10 để biểu diễn công nhận tín chỉ | Tạo lịch sử học/thi không tồn tại và ảnh hưởng tính điểm | Giữ quyết định công nhận ở nguồn học vụ; chọn giao diện bổ sung có ngữ nghĩa được thỏa thuận, không giả mạo dữ liệu chuẩn |

## Bài thực hành

Bốn bài là các hồ sơ hoặc bộ dữ liệu độc lập; không cộng dồn thay đổi giữa các bài. Mã bộ dữ liệu và điều kiện nghiệp vụ là giả định cục bộ, không phải yêu cầu mặc định của OneRoster.

### Bài 1. Đọc đúng đầu ra của Minh Sơn

Dùng đúng dữ kiện Minh Sơn ở mục 7. Không bổ sung giả định về quy chế của các cơ sở khác. Trả lời đủ bảy câu sau thành phiếu đối chiếu nguồn–đích:

1. Tại mốc A vừa được xác nhận, những ai trong A, B, C, D cần xuất vào danh sách người học của lớp? Sĩ số bao nhiêu?
2. Nếu LMS còn bản sao 29 người, có được tự thêm B không? Hệ thống nào quyết định suất cuối?
3. Khi A rút nhưng vẫn học một lớp khác, dữ liệu nào cần thay đổi và dữ liệu nào không nên khóa theo?
4. Sau khi B được xác nhận, so tổng sĩ số có đủ phát hiện A chưa bị kết thúc hiệu lực ở LMS không?
5. R có điểm CK1 từ 5,0 lên 7,0 sau phúc khảo. Đây là một lần thi mới hay một phiên bản kết quả mới? Tổng kết mới là bao nhiêu?
6. CN-017 có bắt buộc tạo cho A một Enrollment của LT101 không?
7. Hai nhà cung cấp đều nói hỗ trợ OneRoster. Cần thêm những bằng chứng gì trước khi chấp nhận yêu cầu tích hợp?

### Bài 2. Sĩ số không đổi nhưng người đã đổi

Ca độc lập T2 dùng hồ sơ tích hợp T2-v1 chỉ xuất đăng ký đã xác nhận. Lớp C2 có sức chứa 28, ban đầu có tập P27 gồm 27 người khác nhau. SIS xác nhận U vào suất cuối, V chờ số 1. Sau đó U rút, V được kiểm tra lại và xác nhận; người trong P27 không đổi, U và V không thuộc P27. LMS vẫn báo 28 nhưng tập hiện tại là P27 hợp {U}, đồng thời có một tin xác nhận V bị gửi lặp.

Yêu cầu: lập hai tập kỳ vọng ở mốc sau U và sau V, chỉ ra tập thêm/thiếu của LMS tại mốc cuối; nêu cách xử lý tin lặp và có được khóa toàn bộ User U không. Không coi tin xác nhận được gửi hai lần là hai đăng ký.

### Bài 3. Tổng kết đủ số nhưng chưa đạt ngưỡng thành phần

Ca độc lập T3 dùng chương trình CT-T3-v1 và chính sách HV-T3-v2: tổng kết = 40% thực hành + 60% cuối kỳ; đạt nếu tổng kết từ 5,0 **và** cuối kỳ từ 4,0. Nguồn SIS duyệt thực hành 9,0, cuối kỳ 3,0 cho người học N trong REG-N-03, lần thi EX-N-03. Kết quả phúc khảo đã được duyệt nâng cuối kỳ lên 4,0 trong cùng lần thi; sau cập nhật đó, LMS gửi lại điểm cũ 3,0. Hồ sơ kết quả hiện hành đã được đối soát và có phiên bản nội bộ để nhận biết bản cũ.

Yêu cầu: tính hai tổng kết và kết luận tương ứng; ghi đúng đối tượng được cập nhật, lịch sử phải giữ, và cách phản ứng với bản phát lại. Nếu trao đổi tổng kết, nêu một điều kiện hồ sơ phải xác định thêm trước phát hành.

### Bài 4. Thiết kế nghiệm thu khi thay binding và thiếu trang

Ca độc lập T4: SIS và LMS dự kiến Rostering/Gradebook 1.2 nhưng mới chứng minh được luồng danh sách lớp REST. Lớp C4 có 12 người đã xác nhận, trong đó ba người trùng tên hiển thị nhưng có định danh riêng. Lần lấy danh sách mới chỉ nhận trang đầu chứa 8 người, trang sau lỗi. Nhà cung cấp đề nghị chuyển sang CSV nhưng chưa thống nhất bulk/delta, manifest, tính đầy đủ hoặc quy tắc xử lý vắng bản ghi. Phúc khảo đang được duyệt tại SIS; chưa xác minh khả năng trao đổi Gradebook của bên nhận.

Yêu cầu: lập ma trận ít nhất bốn quyết định “đã chứng minh / còn chờ”, không tự kết thúc quan hệ bốn người thiếu. Viết bốn tiêu chí Given–When–Then phủ: thiếu trang, người trùng tên, kết quả phúc khảo và gói CSV. Nêu nguồn có thẩm quyền cùng dữ liệu tối thiểu để người xử lý truy vết.

<details>
<summary>Đáp án gợi ý cho Bài 1–4</summary>

**Bài 1.** Đối chiếu bảy câu của Minh Sơn:

1. Chỉ A trong bốn yêu cầu mới; 29 + 1 = 30. B đang chờ, C trùng lịch, D thiếu tiên quyết.
2. Không. SIS quyết định theo chính sách và cập nhật có kiểm soát, không dựa vào số đếm tại LMS.
3. Kết thúc hiệu lực quan hệ của A với lớp CSDL201 theo hồ sơ; không khóa toàn bộ User hay làm mất dữ liệu lớp khác.
4. Không. Phải so tập định danh và hiệu lực quan hệ. Tổng bằng nhau vẫn có thể sai người.
5. Cùng lần thi, kết quả được điều chỉnh theo quyết định đã duyệt. Tổng kết mới 7,4; giữ lịch sử 6,2 và căn cứ thay đổi.
6. Không. Công nhận tương đương là quyết định học vụ riêng; không giả lập hoạt động học hoặc thi.
7. Phiên bản, binding, phạm vi chứng nhận nếu có, vai trò, tập đối tượng/thao tác thực hỗ trợ, ánh xạ ngữ nghĩa và kết quả kiểm chứng các tình huống của cơ sở.

**Bài 2.** Mốc sau U: P27 hợp {U}, 28 người. Mốc cuối: P27 hợp {V}, vẫn 28. Tại LMS, phần thừa so với nguồn là U và phần thiếu là V; so tổng 28 với 28 không phát hiện được. Đối chiếu cùng định danh nguồn/quan hệ và phiên bản xử lý để nhận tin V lặp như cùng một thay đổi, không tạo người hoặc Enrollment thứ hai. Áp dụng đúng mapping kết thúc quan hệ U–C2, không khóa toàn bộ User U vì đề không có căn cứ ảnh hưởng các lớp khác. Chỉ chốt sau khi có bằng chứng tập bên nhận đã khớp; không dùng quy tắc “bỏ một người bất kỳ để giữ 28”.

**Bài 3.** Trước phúc khảo: 9,0 × 40% + 3,0 × 60% = 5,4 nhưng **không đạt** vì cuối kỳ 3,0 < 4,0. Sau phúc khảo: 9,0 × 40% + 4,0 × 60% = 6,0, đạt cả hai ngưỡng. Cập nhật Result của N cho mục cuối kỳ gắn REG-N-03/EX-N-03 qua liên kết nội bộ, không tạo lần thi mới. Giữ giá trị 3,0/5,4, bản thay thế 4,0/6,0 và căn cứ phê duyệt tại nguồn; bản phát lại 3,0 không hạ điểm chính thức, phải nhận diện cũ hoặc giữ xung đột để đối soát theo hồ sơ. Trước phát hành tổng kết cần xác định mục đánh giá đại diện cho nó, nguồn/phạm vi quyền phát hành và cách liên kết với phiên bản đã duyệt; không suy từ việc nhận được điểm thành phần.

**Bài 4.** Ma trận quyết định mẫu:

| Nội dung | Đã chứng minh / còn chờ | Việc được làm lúc này |
|---|---|---|
| Danh sách lớp REST | Mới chứng minh một phần luồng; dữ liệu lần lấy hiện tại chưa đầy đủ | Giữ kết quả lần lấy là chưa hoàn tất, theo dõi trang lỗi; không kết thúc quan hệ người vắng trên trang đầu |
| Ghép người | Có định danh riêng; tên không duy nhất | Đối soát bằng định danh và mapping, không gộp ba người trùng tên |
| Gradebook và phúc khảo | Chưa chứng minh khả năng bên nhận | Giữ quyết định chính thức tại SIS; xác nhận LineItem/Result, chiều và thao tác hỗ trợ trước khi nghiệm thu trao đổi |
| CSV | Chưa chốt binding/cơ chế và phạm vi gói | Chưa áp quy tắc xóa theo sự vắng mặt; lập thỏa thuận và kiểm tính đầy đủ trước chuyển phương thức |

Bốn tiêu chí mẫu:

1. **Given** C4 có 12 người nguồn và trang sau đang lỗi, **When** mới nhận 8 người, **Then** gắn lần lấy chưa hoàn tất, giữ phần chưa đối soát và không suy bốn người còn lại đã rút.
2. **Given** ba người trùng tên có ba định danh nguồn riêng, **When** ghép danh sách, **Then** giữ ba người và đúng quan hệ của mỗi người; không gộp theo tên/email.
3. **Given** SIS đã duyệt một bản phúc khảo, **When** kiểm tích hợp Gradebook chưa có bằng chứng khả năng, **Then** không tuyên bố hoàn tất trao đổi điểm; kết quả chính thức vẫn thuộc SIS và bản sao cũ không được ghi đè.
4. **Given** hai bên dự định CSV nhưng chưa có quy tắc được xác nhận, **When** một gói thiếu lớp/người, **Then** giữ lỗi tính đầy đủ, không áp dụng vắng mặt như lệnh xóa; chỉ thử nghiệm thu lại sau khi chốt binding và gói đầy đủ.

Giữ mã đợt trao đổi nội bộ, binding/phiên bản đã thỏa thuận, lớp/kỳ trong phạm vi, định danh đối tượng, nguồn và mã lỗi/tham chiếu chưa giải, đơn vị chịu trách nhiệm. Không cần đưa mật khẩu, giấy tờ cá nhân hoặc toàn văn phúc khảo vào báo cáo đối soát.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao OneRoster đúng cấu trúc chưa chứng minh một đăng ký học phần hợp lệ?
2. Course, Class và AcademicSession giúp phân biệt những ranh giới nghiệp vụ nào?
3. Khi một người rút một lớp, vì sao không được suy ra phải vô hiệu hóa User?
4. Một điểm phúc khảo được duyệt có nhất thiết là một Result hoặc lần thi mới không?
5. Khi nào một bản vắng mặt mới đủ căn cứ để xử lý ngừng trao đổi, và vì sao một trang riêng không đủ?
6. Chứng nhận hoặc tuyên bố hỗ trợ OneRoster cần được kiểm thêm những gì cho một dự án cụ thể?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Cấu trúc chỉ mô tả dữ liệu trao đổi; tiên quyết, trùng lịch, suất và quyền xác nhận thuộc chương trình/chính sách cùng nguồn học vụ. Bản sao phải phản ánh quyết định đã có căn cứ, không tự cấp quyền đăng ký.
2. Course gắn danh mục học phần/khóa học, Class gắn lớp cụ thể và AcademicSession gắn khoảng thời gian học vụ theo mapping. Mỗi lần đăng ký, lần thi và khóa tuyển sinh vẫn cần phân biệt riêng, không gom vào một mã Course.
3. Quan hệ tham gia là theo lớp, còn User có thể dùng cho các quan hệ khác. Vô hiệu hóa toàn cục gây mất khả năng tham gia ngoài phạm vi quyết định rút; cần thay đúng quan hệ theo hồ sơ.
4. Không. Trong bài, cùng người, mục CK1 và EXAM-R-01 được cập nhật theo bản kết quả đã duyệt; lịch sử giữ ở nguồn. Một thiết kế khác phải xác định rõ căn cứ định danh, không tự nhân bản chỉ vì điểm đổi.
5. Cần quy tắc binding, phạm vi ảnh/gói và tính đầy đủ đã được xác minh, cùng căn cứ thay đổi phù hợp. Trang đầu hoặc gói xuất lỗi chỉ là dữ liệu chưa đủ, không chứng minh quyết định rút hay hủy.
6. Kiểm đúng phiên bản, vai trò, binding, đối tượng, thao tác, chiều dữ liệu, giới hạn sản phẩm và tình huống nghiệp vụ cần dùng. Một chứng nhận ngoài phạm vi hoặc demo một luồng không chứng minh mọi luồng của dự án.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Hồ sơ nêu rõ phiên bản, binding, hiệu chỉnh và khả năng thật của từng sản phẩm, không dùng nhãn hỗ trợ chung.
- [ ] Phạm vi cơ sở, kỳ, lớp và nhóm dữ liệu được chọn có nguồn cùng người chịu trách nhiệm xác nhận.
- [ ] Phân biệt học phần, lớp học phần, kỳ học, khóa tuyển sinh, lần đăng ký và lần thi trong mapping.
- [ ] Định danh trao đổi ổn định, ánh xạ được về nguồn; không ghép chính bằng tên hoặc email.
- [ ] Danh sách chờ, từ chối và xác nhận có quy tắc riêng; bản sao không tự phân phối suất hoặc xét tiên quyết.
- [ ] Rút một lớp chỉ tác động đúng quan hệ theo hồ sơ, không vô hiệu hóa người dùng của các lớp khác.
- [ ] LineItem/Result liên kết đúng người, lớp, mục đánh giá và nguồn; không giả lập lần thi hoặc lớp để công nhận tín chỉ.
- [ ] Bản kết quả chính thức sau phúc khảo không bị ghi đè bởi tin cũ; lịch sử và căn cứ vẫn truy vết được.
- [ ] Gửi lặp, sai thứ tự, thiếu tham chiếu và thiếu trang có kết quả xử lý và người chịu trách nhiệm rõ.
- [ ] Chuyển REST/CSV phải kiểm lại quy tắc và tính đầy đủ; sự vắng mặt không bị suy tùy tiện thành xóa.
- [ ] Báo cáo so tập định danh và kết quả trong cùng phạm vi/phiên nguồn, không chỉ so tổng sĩ số hay số tác vụ thành công.
- [ ] Dữ liệu chia sẻ và nhật ký tối thiểu theo nhiệm vụ; biết mã bản ghi không được coi là có quyền xem mọi dữ liệu.

## 11. Kết luận

Giá trị của OneRoster trong phân tích nghiệp vụ giáo dục là tạo điểm tham chiếu chung cho trao đổi **danh sách lớp và kết quả**, không phải thay thế quy chế học vụ.

Một thiết kế tốt phải trả lời được ba câu hỏi: bản ghi thuộc **đúng đối tượng nào**, quyết định do **hệ thống và người có thẩm quyền nào** đưa ra, và quyết định được giải thích theo **chương trình áp dụng cho khóa cùng phiên bản chính sách nào**. Khi ba câu trả lời còn mơ hồ, tệp hoặc API đúng cấu trúc vẫn có thể tạo ra một danh sách sai và một kết quả học tập sai.

## Tài liệu tham khảo

Các mô hình Minh Sơn là ánh xạ giả định phục vụ phân tích nghiệp vụ. Tài liệu chuẩn giúp xác định cấu trúc, phạm vi và giới hạn; không thay chương trình, quy chế hoặc quyết định của cơ sở. Bài chốt mốc 1.2, không khẳng định phiên bản mới nhất.

1. **1EdTech, OneRoster Version 1.2.** Tra phạm vi chuẩn, các dịch vụ và tài liệu binding trước khi viết hồ sơ tích hợp; phân biệt mốc đặc tả với khả năng sản phẩm. [Tổng quan chính thức](https://www.imsglobal.org/spec/oneroster/v1p2/).
2. **1EdTech, OneRoster Rostering Service 1.2 Information Model.** Tra User, Class, Enrollment, AcademicSession và liên kết để lập mapping danh sách lớp theo phạm vi đã chọn. [Mô hình Rostering](https://www.imsglobal.org/spec/oneroster/v1p2/rostering/info).
3. **1EdTech, OneRoster Gradebook Service 1.2 Information Model.** Tra LineItem, Result, Category và thang điểm, kiểm dữ liệu kết quả nào được trao đổi thay vì suy đó là toàn bộ hồ sơ học vụ. [Mô hình Gradebook](https://www.imsglobal.org/spec/oneroster/v1p2/gradebook/info).
4. **1EdTech, OneRoster 1.2 Implementation and Best Practices Guide.** Tra định danh ổn định, trạng thái bản ghi và nhất quán ngữ nghĩa để kiểm gửi lặp, mapping và chuyển binding. [Hướng dẫn triển khai](https://www.imsglobal.org/spec/oneroster/v1p2/impl/).

