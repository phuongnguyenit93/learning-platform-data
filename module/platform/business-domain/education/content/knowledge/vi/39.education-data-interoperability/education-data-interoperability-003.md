# Ánh xạ kỳ học, học phần, lớp và lần đăng ký khi trao đổi

> **Trọng tâm bài học:** Bảo toàn danh tính và quan hệ giữa kỳ, học phần, lớp học phần và từng lần đăng ký khi hai hệ thống biểu diễn chúng khác nhau. **Nguyên tắc cốt lõi:** Chỉ áp dụng dữ liệu trên ánh xạ có phạm vi, hiệu lực và căn cứ; tên giống, số dòng bằng nhau hoặc nhận thông điệp thành công không chứng minh đã nhận đúng nghiệp vụ.

## Mục tiêu học tập

- Phân biệt học phần, phiên bản học phần, lớp học phần, lần đăng ký, lần học theo quy chế và lần thi trong một gói trao đổi.
- Thiết kế khóa đối chiếu có phạm vi cơ sở, hệ thống, thực thể và ngữ cảnh chương trình của người học.
- Kiểm chứng quan hệ một–nhiều, lịch hoạt động và trạng thái nguồn mà không cộng trùng đăng ký hoặc tín chỉ.
- Xử lý tham chiếu chưa đủ, thông điệp lặp, cập nhật ngược thứ tự và sửa ánh xạ bằng bằng chứng có thể đối soát.
- Lập đầu ra nghiệm thu theo từng quan hệ và phiên bản, giữ riêng kết quả kỹ thuật với quyết định học vụ.

## 1. Mục tiêu và phạm vi

Liên thông dữ liệu giáo dục không chỉ là đổi tên cột giữa hai hệ thống. Một mã “lớp” ở hệ thống nguồn có thể chỉ lớp hành chính, trong khi hệ thống nhận dùng cùng từ đó để chỉ lớp học phần. Nếu ánh xạ nhầm, người học có thể được đưa vào sai danh sách, bị tính học lại sai hoặc nhận điểm của lần học khác.

Bài này tập trung vào bốn đối tượng cần giữ đúng danh tính khi trao đổi:

- **Kỳ học**: đơn vị thời gian học vụ do một cơ sở đào tạo xác định.
- **Học phần**: đơn vị kiến thức trong danh mục và chương trình đào tạo.
- **Lớp học phần**: một lần tổ chức giảng dạy học phần trong kỳ, có thể gồm nhiều nhóm hoạt động.
- **Lần đăng ký**: một hồ sơ đăng ký cụ thể của một người học vào lớp học phần.

Đặt chúng trong chuỗi quản lý đào tạo: hồ sơ tuyển sinh tạo quan hệ nhập học; khóa tuyển sinh xác định chương trình áp dụng; chương trình quy định học phần và điều kiện học; mở lớp và đăng ký tạo quan hệ học tập; lịch, thi, điểm và học phí tham chiếu quan hệ đó; xét tốt nghiệp sử dụng kết quả đã được công nhận. Sai ánh xạ ở đầu chuỗi có thể làm sai nhiều nghiệp vụ phía sau.

Đích đến là một **hợp đồng ánh xạ nghiệp vụ**: hai bên hiểu cùng một đối tượng là gì, khóa nào định danh nó, quan hệ nào phải giữ lại, và khi nào phải dừng để xác minh. Không trình bày lại các kỹ thuật BA cơ bản đã có trong module BUSINESS_ANALYSIS.

> Mọi cơ sở, mã, ngày và quy tắc trong ví dụ dưới đây đều giả định để học tập. Không dùng chúng như quy chế chung. Khi triển khai, phải xác nhận cơ sở ban hành, phạm vi chương trình, phiên bản chính sách và thời điểm có hiệu lực.

## 2. Đừng đồng nhất các đối tượng chỉ vì chúng có cùng tên

| Đối tượng | Ý nghĩa cần bảo toàn | Không được nhầm với |
|---|---|---|
| Năm học | Khung năm học theo lịch của cơ sở | Kỳ học, năm dương lịch |
| Kỳ học | Một kỳ có mã, phạm vi và các mốc học vụ | Một khoảng ngày tương tự ở cơ sở khác |
| Học phần | Danh tính đơn vị kiến thức trong danh mục | Lớp học phần đang mở |
| Phiên bản học phần | Một phiên bản nội dung/thuộc tính có hiệu lực | Một mã mới chỉ để hiển thị |
| Chương trình áp dụng | Tập yêu cầu áp dụng cho khóa, ngành hoặc nhóm người học | Danh mục học phần của toàn trường |
| Lớp hành chính | Nhóm quản lý sinh viên, thường gắn khóa/ngành | Lớp học phần sinh viên đăng ký |
| Lớp học phần | Một đợt mở của học phần trong kỳ | Phòng học, lớp hành chính |
| Nhóm thực hành/hoạt động | Thành phần tổ chức của lớp học phần | Một học phần độc lập trong mọi trường hợp |
| Lần đăng ký | Hồ sơ người học đăng ký vào một lớp học phần | Cặp người học–học phần duy nhất suốt đời |
| Lần học theo quy chế | Đơn vị tính học lại/cải thiện theo chính sách | Số bản ghi đăng ký đã tạo |
| Lần thi | Một lượt dự thi/đánh giá trong lần học phù hợp | Lần đăng ký mới |
| Phiên bản kết quả | Kết quả trước/sau điều chỉnh, phúc khảo | Một lần thi mới |

Ví dụ: một lớp học phần có nhóm lý thuyết LT01 và các nhóm thực hành TH01, TH02. Hệ thống nguồn có thể lưu một lớp cùng các nhóm con; LMS lại tạo ba không gian học tập. Không thể kết luận có ba lần đăng ký học phần. Hợp đồng phải nói rõ quan hệ cha–con và cách biểu diễn một đăng ký gắn với cả nhóm lý thuyết lẫn một nhóm thực hành.

Một học phần thuộc nhiều chương trình cũng không tạo ra nhiều danh tính học phần. Các chương trình có thể quy định khác nhau về bắt buộc/tự chọn, vị trí trong lộ trình hoặc điều kiện hoàn thành. Những khác biệt đó thuộc quan hệ với chương trình, không nên “sửa” bằng cách gộp các yêu cầu vào bản ghi học phần chung.

## 3. Chuỗi danh tính và quan hệ cần giữ

Có thể mô hình hóa tối thiểu như sau:

```mermaid
flowchart TD
    A["Cơ sở đào tạo"] --> B["Kỳ học có phạm vi"]
    A --> C["Học phần"]
    C --> D["Phiên bản học phần"]
    A --> E["Chương trình áp dụng cho khóa"]
    E --> M["Yêu cầu và chính sách áp dụng"]
    A --> F["Người học trong chương trình"]
    F --> G["Lần đăng ký có ID riêng"]
    G --> H["Lớp học phần được chọn"]
    H --> B
    H --> D
    G --> I["Nhóm hoạt động và lịch đã chọn"]
    G --> J["Lần thi thuộc đúng lần học"]
    J --> K["Phiên bản kết quả"]
    G --> L["Tham chiếu nghĩa vụ học phí"]
    M -. Kiểm tra trong đúng ngữ cảnh .-> G
```

Các ràng buộc quan trọng:

1. Một kỳ học thuộc một cơ sở/phạm vi tổ chức được xác định; mã kỳ không mặc nhiên duy nhất giữa các trường.
2. Một lớp học phần phải xác định kỳ và phiên bản học phần được tổ chức. Nếu có lớp liên kết, đồng giảng dạy hoặc dùng chung giữa nhiều mã học phần, phải mô tả quan hệ riêng.
3. Một lần đăng ký tham chiếu đúng người học, lớp học phần và ngữ cảnh chương trình. Nếu người học học hai chương trình, mã sinh viên đơn lẻ chưa chắc đủ để xác định chương trình nhận kết quả.
4. Nhiều lần đăng ký có thể cùng liên quan một học phần qua nhiều kỳ hoặc do hủy rồi đăng ký lại. Không gộp chúng chỉ bằng khóa người học–học phần.
5. Nhiều lần thi có thể thuộc cùng một lần học; một lần thi có thể có nhiều phiên bản kết quả. Không tăng số lần học vì nhận thêm bản sửa điểm.
6. Chuyển lớp có thể được nguồn biểu diễn bằng cập nhật quan hệ, hoặc bằng đóng đăng ký cũ và tạo đăng ký mới. Hai bên phải thống nhất cách giữ lịch sử và liên kết chuyển lớp.

Không áp đặt một cấu trúc lưu trữ duy nhất cho mọi trường. Điều cần thống nhất là ý nghĩa và khả năng truy vết, dù hai hệ thống có mô hình vật lý khác nhau.

## 4. Thiết kế bảng đối chiếu mã có phạm vi và bằng chứng

### 4.1. Khóa tên miền trước, nhãn hiển thị sau

Một khóa tham chiếu nguồn nên chứa ít nhất phạm vi cơ sở, hệ thống nguồn, loại thực thể và mã ổn định:

```text
(A, SIS, TERM, 2028A)
(A, SIS, COURSE, CS201)
(A, SIS, SECTION, SEC-2028A-CS201-02)
(A, SIS, ENROLLMENT, R201)
```

Đây là ví dụ ký hiệu, không phải chuẩn bắt buộc. Không dùng tên “Cơ sở dữ liệu”, số thứ tự dòng, email hay mã hiển thị có thể đổi làm khóa duy nhất. Nếu hệ thống nguồn không có mã ổn định, cần thống nhất cách tạo định danh thay thế, phạm vi duy nhất và xử lý thay đổi trước khi trao đổi.

Bảng đối chiếu nên giữ:

| Nhóm thông tin | Nội dung |
|---|---|
| Phạm vi nguồn và đích | Cơ sở, hệ thống, loại đối tượng |
| Danh tính | ID nguồn, ID đích, mã hiển thị nếu cần |
| Bản chất quan hệ | Đồng nhất, tương ứng cấu trúc, tương đương đã phê duyệt, chưa xác định |
| Hiệu lực | Từ ngày nào, đến ngày nào hoặc phiên bản áp dụng |
| Bằng chứng | Quyết định, hồ sơ phê duyệt hoặc kết quả đối soát |
| Trạng thái | Đề xuất, được duyệt, hết hiệu lực, cần xem lại |
| Quản trị | Bên chịu trách nhiệm, phiên bản ánh xạ, lý do sửa |

**Đồng nhất** nghĩa là hai ID đại diện cùng một đối tượng nghiệp vụ. **Tương đương** nghĩa là hai đối tượng khác nhau được cho phép thay thế/công nhận trong một phạm vi cụ thể. Hai quan hệ này không được dùng thay nhau.

### 4.2. Một–nhiều không phải luôn là lỗi

Các tình huống hợp lệ có thể gồm:

- Một lớp nguồn được biểu diễn bằng nhiều không gian LMS cho lý thuyết và thực hành.
- Một kỳ chính được hệ thống học trực tuyến chia thành các đợt ngắn.
- Nhiều lớp đồng giảng dạy dùng chung một không gian học liệu.
- Một học phần mới thay thế một nhóm học phần cũ theo quyết định công nhận.

Trong những trường hợp đó, mỗi dòng đối chiếu phải nói rõ **vai trò** và **phạm vi**. Một không gian học liệu chung không biến nhiều lớp học phần thành cùng một lớp về sĩ số, học phí hay bảng điểm. Quan hệ thay thế học phần không biến các học phần thành cùng danh tính.

Nếu mô hình nhận chỉ hỗ trợ một–một, không được âm thầm gộp. Cần bổ sung quan hệ trung gian, tách mục đích trao đổi hoặc ghi nhận giới hạn làm tích hợp chưa đáp ứng yêu cầu.

## 5. Ánh xạ từng lớp dữ liệu

### 5.1. Kỳ học: mã giống chưa đủ, ngày giống cũng chưa đủ

Cần đối chiếu:

- Cơ sở/phạm vi tổ chức sở hữu kỳ.
- Năm học, loại kỳ chính/phụ/hè hoặc cách phân loại của cơ sở.
- Ngày bắt đầu/kết thúc và múi giờ dùng cho các mốc có thời gian.
- Quan hệ với kỳ cha nếu kỳ được chia thành các đợt.
- Mốc đăng ký, rút học phần, khóa điểm; không suy ra chúng chỉ từ ngày giảng dạy.
- Trạng thái mở/đóng và chính sách nào điều khiển thao tác được phép.

Ví dụ SIS của Trường A dùng `2028A`, LMS dùng `2027-2028-HK2`. Có thể duyệt ánh xạ đồng nhất khi hai bên cùng nói về kỳ chính từ 07/02/2028 đến 25/06/2028 của Trường A.

Nếu Trường B có kỳ từ tháng 01 đến tháng 05, chỉ nên mô tả quan hệ thời gian phục vụ chuyển đổi hoặc trao đổi sinh viên theo thỏa thuận. Không đánh dấu hai kỳ là cùng một kỳ vì cùng được gọi “HK2”.

### 5.2. Học phần: tách danh mục khỏi điều kiện trong chương trình

Các thuộc tính cần kiểm tra gồm mã ổn định, tên, phiên bản, số tín chỉ và đơn vị đo, hình thức/thành phần học, hiệu lực. Quan hệ với chương trình cần giữ riêng: khóa áp dụng, nhóm yêu cầu, điều kiện tiên quyết, học phần thay thế và quy tắc tích lũy.

Một học phần 3 tín chỉ tại Trường A không tự động tương đương học phần có tên giống và 3 tín chỉ tại Trường B. Công nhận còn phụ thuộc thẩm quyền, nội dung, chuẩn đầu ra và chính sách cụ thể. Không chuyển đổi đơn vị tín chỉ bằng hệ số tự đặt.

Nếu nhận kết quả học từ bên ngoài, trước hết lưu danh tính học phần nguồn và kết quả nguồn. Việc quy đổi sang yêu cầu tốt nghiệp ở đích phải dựa vào hồ sơ công nhận riêng. Không đổi mã học phần nguồn thành mã học phần đích rồi bỏ mất nguồn gốc.

### 5.3. Lớp học phần: đợt mở có danh tính riêng

Một bản trao đổi lớp cần xác định được:

- ID lớp, học phần/phiên bản học phần, kỳ.
- Cơ sở học, hình thức học và các nhóm hoạt động.
- Liên kết lịch; trạng thái mở, hủy hoặc hoàn tất.
- Sĩ số tối đa và phạm vi quản lý suất nếu mục đích trao đổi cần dữ liệu này.
- Các lớp dùng chung hoặc quan hệ đồng giảng dạy, nếu có.

Không lấy giảng viên hoặc phòng học làm thành phần danh tính bắt buộc nếu chúng chỉ là thuộc tính có thể đổi. Đổi phòng không tạo lớp mới. Ngược lại, hai lớp cùng giảng viên, cùng học phần và cùng kỳ vẫn có thể là hai lớp độc lập.

### 5.4. Lần đăng ký: bảo toàn lịch sử, không suy từ danh sách hiện tại

Cần giữ ID lần đăng ký nguồn, người học trong chương trình nào, lớp học phần, trạng thái, các mốc hiệu lực và quan hệ với đăng ký trước nếu chuyển/hủy rồi đăng ký lại.

Bảng trạng thái phải mô tả **hệ quả nghiệp vụ**, không chỉ dịch nhãn:

| Trạng thái nguồn giả định | Ý nghĩa | Cách xử lý ở đích |
|---|---|---|
| REQUESTED | Đã gửi yêu cầu, chưa chốt suất | Không đưa vào danh sách đã nhập lớp |
| WAITLISTED | Đang chờ, chưa được giữ suất theo chính sách ví dụ | Lưu hàng chờ riêng, không coi là đã đăng ký chính thức |
| CONFIRMED | Đã chốt đăng ký tại nguồn có thẩm quyền | Tạo/cập nhật tư cách tham gia lớp |
| WITHDRAWN | Đã rút, còn hồ sơ lịch sử | Ngừng tư cách học hiện tại nhưng không xóa nguồn gốc |
| CANCELLED | Hồ sơ bị hủy theo lý do xác định | Giữ phân biệt với rút học hoặc trượt |
| COMPLETED | Đã kết thúc lần học theo định nghĩa nguồn | Không tự suy ra đạt, đã nộp đủ phí hoặc được tích lũy |

Nếu đích chỉ có ACTIVE/INACTIVE, có thể ánh xạ trạng thái tham gia để vận hành, nhưng phải giữ trạng thái nguồn và lý do chi tiết ở lớp tích hợp. Không dùng INACTIVE để tính học lại, học phí hoặc tốt nghiệp.

## 6. Sản phẩm mẫu: cùng học phần nhưng không cùng lần đăng ký

### 6.1. Dữ kiện giả định

Trường A dùng SIS quản lý học vụ và LMS phục vụ học tập. Trong ví dụ:

| Thành phần | Dữ kiện |
|---|---|
| Người học | SV042, quan hệ nhập học ADM042, khóa K2027 |
| Chương trình | CT-CNTT-K2027-v1 áp dụng cho ADM042 |
| Chính sách | QCHV-A-v3, hiệu lực từ 01/08/2027, phạm vi chương trình này |
| Học phần | CS201, phiên bản v2, Cơ sở dữ liệu, 3 tín chỉ theo đơn vị của A |
| Điều kiện tiên quyết | CSLT phải được xác nhận đạt hoặc có công nhận hợp lệ trước khi chốt đăng ký |
| Công nhận trước đó | RCN007 công nhận kết quả ngoài trường đáp ứng CSLT cho ADM042, được duyệt trước đăng ký hiện tại |
| Kỳ trước | 2027B, kỳ chính từ 06/09/2027 đến 16/01/2028 |
| Kỳ hiện tại | 2028A, kỳ chính từ 07/02/2028 đến 25/06/2028 |

Riêng trong quy tắc minh họa QCHV-A-v3, đăng ký đã chốt rồi rút trước hạn được lưu lịch sử nhưng không tính thêm một lần học; lần học đã hoàn tất không đạt được tính khi xác định học lại. Quy tắc này chỉ phục vụ ví dụ, không phải quy định chung.

### 6.2. Lịch sử cần bảo toàn

| ID lần đăng ký | Kỳ | Lớp | Trạng thái và kết quả |
|---|---|---|---|
| R100 | 2027B | SEC-2027B-CS201-01 | COMPLETED, không đạt |
| R200 | 2028A | SEC-2028A-CS201-01 | WITHDRAWN trước hạn |
| R201 | 2028A | SEC-2028A-CS201-02 | CONFIRMED, đang học lại |

R100, R200 và R201 là ba hồ sơ đăng ký khác nhau. Theo chính sách ví dụ, R200 không cộng thêm lần học, còn R201 là lần học thứ hai sau lần không đạt R100. Không được lấy số lượng bản ghi đăng ký bằng 3 rồi gắn “lần học thứ ba”.

LMS phải có khả năng tìm đúng tư cách tham gia gắn với R201. Nếu mô hình LMS chỉ lưu một dòng người học–lớp, bảng liên kết vẫn phải giữ ID đăng ký nguồn để không mất dấu khi tái đồng bộ.

### 6.3. Minh họa bảng đối chiếu đã duyệt

| Loại | ID SIS Trường A | ID LMS Trường A | Lưu ý |
|---|---|---|---|
| Kỳ | 2028A | term-82 | Cùng kỳ của A, không chỉ cùng nhãn HK2 |
| Học phần/phiên bản | CS201 / v2 | course-template-91 | Ánh xạ phạm vi nội dung, không phải lớp đang mở |
| Lớp học phần | SEC-2028A-CS201-02 | shell-552 | Không dùng thay ID học phần |
| Người học trong chương trình | ADM042 | learner-042 + context-cntt-k2027 | Giữ ngữ cảnh nhập học |
| Lần đăng ký | R201 | membership-7701 | Khóa liên kết với lịch sử học |

Nếu LMS không có “course-template”, có thể không trao đổi thực thể này thành một đối tượng LMS riêng. Tuy vậy, liên kết học phần/phiên bản phải còn trong hợp đồng và có thể truy vết từ lớp nhận.

### 6.4. Gói dữ liệu minh họa

```json
{
  "schemaVersion": "edu-exchange-demo-1",
  "source": { "institutionId": "A", "systemId": "SIS" },
  "messageId": "MSG-R201-7",
  "entityType": "enrollment",
  "entityId": "R201",
  "entityVersion": 7,
  "effectiveAt": "2028-02-01T09:00:00+07:00",
  "recordedAt": "2028-02-01T09:00:03+07:00",
  "mappingVersion": "MAP-A-SIS-LMS-4",
  "payload": {
    "learnerId": "SV042",
    "admissionContextId": "ADM042",
    "curriculumVersionId": "CT-CNTT-K2027-v1",
    "termId": "2028A",
    "courseId": "CS201",
    "courseVersionId": "v2",
    "sectionId": "SEC-2028A-CS201-02",
    "status": "CONFIRMED",
    "studyPurpose": "RETAKE",
    "previousEnrollmentId": "R100",
    "policyId": "QCHV-A-v3",
    "prerequisiteDecisionRef": "ELIG-R201-01"
  }
}
```

Đây là cấu trúc tự đặt để giải thích nghiệp vụ, không phải định dạng chuẩn của một nền tảng. Mã quyết định ELIG-R201-01 có thể dẫn tới bằng chứng RCN007; không cần gửi toàn bộ hồ sơ công nhận sang LMS nếu LMS chỉ cần tư cách tham gia.

`effectiveAt` là lúc thay đổi có hiệu lực nghiệp vụ; `recordedAt` là lúc hệ thống ghi nhận. Thay đổi ghi muộn không được tùy tiện thay bằng “thời điểm nhận”. `entityVersion` giúp nhận biết cập nhật cũ/mới cho R201 nếu nguồn bảo đảm thứ tự này; không so sánh nó với phiên bản của R100 hoặc của lớp học phần.

### 6.5. Phiếu nhận và đối soát đầu-cuối

Phiếu NT-R201-01 là sản phẩm nghiệm thu cho chính gói MSG-R201-7, không phải xác nhận tốt nghiệp. Giả định tại thời điểm áp dụng, nguồn SIS đã xác nhận R201 phiên bản 7 là hiện hành, các dòng MAP-A-SIS-LMS-4 ở mục 6.3 đã được duyệt và có hiệu lực, còn tư cách hiện tại gắn R200 đã được ngừng bằng bản rút hợp lệ. Đây là các điều kiện đầu vào bổ sung để kiểm chứng nhánh thành công, không phải suy ra từ riêng gói R201.

Luồng hoàn chỉnh: tiếp nhận gói và giữ định danh nguồn → kiểm tra phiên bản/quan hệ → dùng bảng ánh xạ đã duyệt → tạo hoặc cập nhật tư cách của R201 → đọc lại quan hệ đích → đối soát và ghi kết quả sau áp dụng. Nếu một bước chưa đạt, phiếu phản ánh đúng bước còn chờ, không trả nhãn đã áp dụng chỉ vì đã nhận gói.

| Thành phần NT-R201-01 | Đầu ra có thể kiểm chứng |
|---|---|
| Gói và đối tượng | MSG-R201-7; nguồn A/SIS; loại ENROLLMENT; R201; entityVersion 7 |
| Ngữ cảnh học vụ | SV042; ADM042; K2027; CT-CNTT-K2027-v1; QCHV-A-v3 |
| Mốc nguồn | effectiveAt 01/02/2028 09:00:00 +07:00; recordedAt 09:00:03 cùng ngày; thời điểm nhận và áp dụng đích lưu riêng theo lần xử lý thực tế |
| Kỳ / học phần | 2028A → term-82; CS201/v2 → course-template-91 theo MAP-A-SIS-LMS-4 |
| Lớp và tư cách | SEC-2028A-CS201-02 → shell-552; R201 → membership-7701; learner-042 trong context-cntt-k2027 |
| Trạng thái sau áp dụng | membership-7701 có tư cách tham gia hiện tại; giữ CONFIRMED và ngữ nghĩa nguồn, không suy thành đã đạt CS201 |
| Lịch sử được bảo toàn | R100, R200 và R201 vẫn là ba hồ sơ nguồn; R200 không được kích hoạt lại, R100 không bị ghi đè bởi dữ liệu R201 |
| Lần học và điều kiện | R201 là lần học thứ hai theo quy tắc ví dụ; giữ ELIG-R201-01 dẫn đến căn cứ RCN007, không chép toàn bộ hồ sơ công nhận sang LMS |
| Kết quả của lần nhận lặp | Cùng MSG-R201-7 và nội dung đã áp dụng không tạo membership thứ hai, không tăng sĩ số hoặc lần học |
| Giới hạn kết luận | Gói đăng ký không cung cấp kết quả thi hoặc toàn bộ chương trình; chưa thể xác nhận số tín chỉ đạt hay tốt nghiệp |
| Bằng chứng kết thúc | ID nguồn/đích, bản ánh xạ và căn cứ duyệt, phiên bản nguồn, tư cách trước/sau, kết quả đọc lại, người hoặc dịch vụ xử lý có phân quyền |

**Ba lựa chọn thiết kế và lý do:**

1. **Giữ khóa của từng lần đăng ký và ngữ cảnh nhập học.** R100/R200/R201 không ghi đè nhau, còn ADM042 ngăn kết quả bị gắn nhầm sang chương trình khác của SV042. Cặp người học–học phần không cung cấp đủ danh tính này.
2. **Lưu bản ánh xạ cùng bằng chứng áp dụng.** Có thể giải thích tại sao R201 vào shell-552 ở lần nhận này, dù bảng ánh xạ được sửa sau đó. Một nhãn lớp hoặc bản đối chiếu mới nhất không tái hiện được quyết định cũ.
3. **Đối soát quan hệ sau áp dụng thay vì chỉ đếm thành công.** Một membership trong sai shell vẫn có thể giữ nguyên tổng số dòng; đọc lại kỳ, lớp, người học và phiên bản mới chứng minh đúng tư cách cần trao đổi.

**Nhánh ngoại lệ.** Nếu shell-552 chưa có hoặc chưa được ánh xạ có hiệu lực, ghi chờ tham chiếu và không cấp tư cách qua lớp có tên gần giống; sau khi chủ dữ liệu xác nhận và tham chiếu hợp lệ, xử lý lại cùng đối tượng mà không sinh R202 giả. Nếu phát hiện MAP-A-SIS-LMS-4 từng gắn nhầm lớp sau khi đã áp dụng, khoanh vùng các quan hệ chịu tác động, giữ phiếu cũ và trình sửa ánh xạ cùng phương án đối soát theo thẩm quyền. Không chuyển điểm của lần thi hoặc xóa lịch sử học chỉ để làm danh sách đích khớp.

## 7. Kiểm chứng các tình huống dễ làm sai ánh xạ

Các ca dưới đây kiểm tra hợp đồng bằng dữ kiện xuyên suốt hoặc biến thể độc lập được nêu rõ; không cộng dồn các ca thành một lịch sử.

### 7.1. Điều kiện tiên quyết và công nhận tín chỉ

Ở R201, kiểm tra điều kiện theo CT-CNTT-K2027-v1 và QCHV-A-v3. RCN007 phải đúng người học/ngữ cảnh, đúng yêu cầu CSLT, được duyệt và còn giá trị tại thời điểm chốt đăng ký.

Không thấy điểm CSLT trong LMS không đồng nghĩa SV042 thiếu điều kiện. Bằng chứng có thể nằm trong hồ sơ công nhận của SIS. Ngược lại, có một khóa học tên giống CSLT trong LMS không chứng minh đã được công nhận.

**Kỳ vọng:** đích giữ quyết định từ nguồn có thẩm quyền và tham chiếu truy vết; không tự thay bằng bộ điều kiện mới nhất của khóa K2028. Nếu công nhận bị thu hồi sau đó, xử lý bằng quyết định học vụ theo chính sách và sự kiện cập nhật, không tự xóa lịch sử R201.

### 7.2. Trùng lịch

Biến thể độc lập: R201 chọn lớp CS201 có lý thuyết thứ Hai tiết 1–3 và nhóm thực hành thứ Tư tiết 4–6. Người học còn đăng ký lớp khác trùng nhóm thực hành trong các tuần giao nhau.

Chỉ trao đổi lịch lý thuyết sẽ làm đích kết luận sai là không trùng. Cần đủ ngày/tuần hiệu lực, nhóm đã chọn, mốc thời gian hoặc quy ước tiết có ánh xạ, múi giờ khi cần và ngoại lệ nghỉ/bù có ảnh hưởng.

**Kỳ vọng:** kết quả kiểm tra phản ánh đúng nhóm hoạt động và phiên bản lịch. Nếu các cơ sở có cách chia tiết khác nhau, không so sánh trực tiếp “tiết 4” với “tiết 4”. Quyết định cho phép trùng có ngoại lệ phải đi kèm thẩm quyền/chính sách, không bị diễn giải thành lỗi dữ liệu tự sửa.

### 7.3. Tranh suất cuối và danh sách chờ

Biến thể độc lập: SEC-X còn 1 suất trong tổng 30, chưa có người chờ. Hai yêu cầu R301 và R302 đến gần đồng thời. QCHV-A-v3 trong ca này quy định nguồn quản lý đăng ký là nơi chốt suất; người không được chốt chuyển sang hàng chờ.

**Kỳ vọng:** nguồn chỉ xác nhận một đăng ký; đích không tự chốt suất còn lại dựa trên ảnh chụp sĩ số cũ. WAITLISTED không được đổi thành CONFIRMED chỉ vì được thêm vào không gian LMS.

Khi có người rút, nguồn thực hiện chính sách ưu tiên và phát kết quả nâng hạng hàng chờ. Nếu nguồn có cơ chế mời giữ chỗ có thời hạn, cần phân biệt “được mời”, “đang giữ suất” và “đã xác nhận”; không mặc định mọi danh sách chờ đều cùng cơ chế.

Gửi lại cùng thông điệp xác nhận không được cộng sĩ số hai lần. Một hàng chờ có thứ tự hoặc ưu tiên chỉ có ý nghĩa trong phạm vi lớp/nhóm suất và chính sách của nguồn.

### 7.4. Học lại, thi lại và phúc khảo

R201 là học lại do R100 không đạt. Giả sử trong phạm vi R201 có lượt thi EX201-1 và sau đó EX201-2 được phép theo quy chế minh họa. Đây là hai lần thi, không phải hai lần đăng ký mới.

Nếu phúc khảo EX201-1 làm điểm thay đổi, cần tạo phiên bản kết quả liên kết EX201-1 và quyết định phúc khảo, không tạo EX201-3 chỉ vì có một bản điểm mới.

**Kỳ vọng:** bảng điểm, học phí và xét tốt nghiệp tìm được đúng R201, đúng lượt thi và kết quả có hiệu lực. Quy tắc chọn điểm, giới hạn số lượt thi, phí phúc khảo và cách thay thế điểm phải lấy từ chính sách được cơ sở áp dụng, không suy ra từ thứ tự thông điệp đến.

## 8. Quy trình trao đổi có kiểm soát

### Bước 1: Chốt ý nghĩa trước khi biến đổi

Chủ quản học vụ và bên nhận thống nhất danh mục thực thể, mức chi tiết, nguồn có thẩm quyền theo từng trường dữ liệu và mục đích sử dụng. SIS có thể là nguồn tư cách đăng ký, còn LMS là nguồn điểm hoạt động; không vì vậy mà LMS mặc nhiên là nguồn điểm tổng kết đã công bố.

Chốt cả những gì không được suy ra: thành viên LMS không chứng minh đã đóng học phí; trạng thái hoàn tất không chứng minh đủ tín chỉ tốt nghiệp; không có bản ghi trong một gói tăng dần không chứng minh đã rút học.

### Bước 2: Kiểm tra tham chiếu và hiệu lực

Trước khi áp dụng R201, đích phải xác định được kỳ, học phần/phiên bản, lớp và người học đúng ngữ cảnh. Dữ liệu đến sai thứ tự được đưa vào vùng chờ tham chiếu hoặc báo lỗi rõ ràng.

Không tự tạo một “lớp tạm” bằng tên gần giống rồi gán kết quả vào đó. Nếu cho phép tạo thực thể chờ duyệt, phải tách khỏi dữ liệu học vụ đã có hiệu lực.

### Bước 3: Áp dụng đúng loại thông điệp

Phân biệt rõ:

- **Ảnh chụp toàn bộ**: phạm vi, thời điểm chốt và quy tắc xử lý bản ghi vắng mặt phải được tuyên bố.
- **Thay đổi tăng dần**: chỉ chứa những thay đổi; vắng mặt không có nghĩa là bị xóa.
- **Hủy/đính chính nghiệp vụ**: có ID bản ghi và lý do/hiệu lực rõ ràng.
- **Sửa ánh xạ**: sửa liên kết giữa hai hệ thống, không mặc nhiên sửa dữ kiện nghiệp vụ gốc.

Với R201, nhận lại `MSG-R201-7` phải là thao tác không làm thay đổi thêm kết quả đã áp dụng. Nếu phiên bản 6 đến sau phiên bản 7, không ghi đè trạng thái mới bằng trạng thái cũ. Khi nguồn không cung cấp số phiên bản tin cậy, phải có cơ chế thứ tự/đối soát khác được thống nhất; timestamp đơn lẻ không luôn đủ.

### Bước 4: Ghi nhận kết quả nhận và áp dụng

Phản hồi nên phân biệt đã nhận gói, đã kiểm tra cấu trúc, đã giải quyết tham chiếu và đã áp dụng nghiệp vụ. “HTTP thành công” không đủ chứng minh R201 đã được gắn đúng lớp.

Những lỗi như thiếu ánh xạ kỳ, không biết phiên bản học phần, xung đột danh tính người học hay trạng thái chưa hiểu phải được trả theo mã lỗi có thể xử lý. Đừng đổi lỗi thành giá trị mặc định để hàng đợi trông như đã hết.

### Bước 5: Đối soát theo thực thể và quan hệ

Không chỉ so tổng số dòng. Cần so:

- ID đăng ký nguồn có đúng một liên kết đích trong phạm vi được phép hay không.
- Mỗi đăng ký đang có hiệu lực gắn đúng lớp, kỳ, chương trình.
- Đăng ký đã rút có còn tư cách hoạt động ngoài ý muốn không.
- Danh sách chờ có bị trộn vào danh sách đã chốt không.
- Kết quả thi/đính chính có về đúng lần học không.
- Chênh lệch có nằm trong độ trễ đồng bộ đã thỏa thuận hay là lỗi thật.

Dùng thời điểm chốt hoặc dấu tiến độ tương đương khi so dữ liệu đang thay đổi. Hai hệ thống đọc ở hai thời điểm khác nhau có thể chênh tạm thời; vẫn phải xác định khi nào chênh lệch hết được xem là bình thường.

## 9. Bảng nghiệm thu tối thiểu

| Ca kiểm thử | Đầu vào/biến thể | Kết quả phải có |
|---|---|---|
| Mã kỳ trùng giữa trường | A và B đều có 2028A | Không gộp nếu khác phạm vi cơ sở |
| Tên học phần giống | Hai học phần tên Cơ sở dữ liệu | Không tự công nhận tương đương |
| Học phần đổi phiên bản | CS201 v1 và v2 | Truy ra đúng phiên bản lớp được mở và chương trình áp dụng |
| Hai lớp cùng học phần | SEC-01 và SEC-02 cùng kỳ | Hai lớp độc lập, không gộp danh sách |
| Lớp chia nhóm | Một lý thuyết, một nhóm thực hành đã chọn | Không nhân đôi đăng ký, vẫn kiểm tra đủ lịch |
| Rút rồi đăng ký lại | R200 rút, R201 xác nhận | Giữ hai ID, chỉ R201 có tư cách hiện tại |
| Nhận lại thông điệp | MSG-R201-7 được gửi hai lần | Một hiệu ứng nghiệp vụ, không tăng sĩ số |
| Cập nhật đến ngược | Phiên bản 7 rồi 6 | Không lùi trạng thái |
| Thiếu lớp tham chiếu | R201 đến trước lớp | Chờ/báo lỗi có truy vết, không gán vào lớp gần tên |
| Suất cuối | R301 và R302 tranh một suất | Chỉ một được chốt ở nguồn có thẩm quyền |
| Danh sách chờ | WAITLISTED được truyền sang LMS | Không tính là đăng ký chính thức |
| Công nhận tiên quyết | RCN007 hợp lệ cho ADM042 | Kiểm tra đúng chương trình/chính sách, không đòi điểm LMS thay thế |
| Thi lại | EX201-2 thuộc R201 | Không tạo lần đăng ký mới |
| Phúc khảo | Sửa kết quả EX201-1 | Phiên bản kết quả mới, không tăng số lần thi |
| Thiếu trong gói tăng dần | Gói mới không chứa R201 | Không tự xóa hay rút R201 |
| Đổi ánh xạ | Sửa nhầm shell nhận | Có kế hoạch sửa quan hệ và đối soát tác động, không xóa lịch sử tùy tiện |

Bằng chứng nghiệm thu nên có ID nguồn/đích, phiên bản ánh xạ, trạng thái trước/sau và kết quả đối soát. Dùng dữ liệu giả lập hoặc dữ liệu đã được phép sử dụng; chỉ trao đổi thông tin cá nhân cần thiết cho mục đích tích hợp.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Dùng người học + mã học phần làm khóa duy nhất | Rút rồi đăng ký lại hoặc học lại ghi đè hồ sơ cũ; kết quả có thể gắn sai lần học | Dùng ID lần đăng ký trong phạm vi cơ sở/hệ thống, giữ kỳ, lớp và ngữ cảnh chương trình cùng quan hệ với bản trước |
| Ghép kỳ hoặc lớp bằng nhãn hiển thị giống nhau | Hai trường cùng “HK2” hoặc hai lớp cùng tên bị gộp dù không cùng đối tượng | Đối chiếu phạm vi, danh tính và hiệu lực, yêu cầu bằng chứng ánh xạ trước áp dụng; tên chỉ là thông tin hỗ trợ |
| Đếm thành viên LMS hoặc INACTIVE để tính lần học | Một đăng ký có nhiều không gian học tập; rút, hủy và hoàn tất bị mất khác biệt | Giữ số đăng ký nguồn, vai trò nhóm và trạng thái chi tiết; tính lần học bằng chính sách của đúng chương trình |
| Lấy dòng đến cuối hoặc tin lặp làm thay đổi mới | Phiên bản cũ ghi đè phiên bản mới, sĩ số tăng hai lần hoặc phúc khảo thành lần thi mới | So phiên bản trong cùng đối tượng, nhận diện tin đã áp dụng và liên kết phiên bản điểm với đúng lần thi |
| Gói tăng dần không có R201 thì tự xóa R201 | Vắng mặt ngoài phạm vi gói bị hiểu nhầm thành quyết định rút học | Tuyên bố loại gói, phạm vi và mốc; chỉ hủy/rút khi có căn cứ nghiệp vụ phù hợp hoặc quy tắc ảnh chụp đã thống nhất |
| Biến WAITLISTED hoặc COMPLETED thành đã đạt/đủ phí | Nhãn vận hành không chứa quyết định chốt suất, tín chỉ và tài chính cần thiết | Ánh xạ riêng từng ý nghĩa, để nguồn có thẩm quyền chốt suất và giữ ranh giới giữa tư cách, điểm, học phí, tốt nghiệp |
| Sửa nhầm ánh xạ bằng cách đổi dữ kiện học vụ nguồn | Một quan hệ tích hợp sai làm mất điểm hoặc lịch sử đúng; không truy được tác động | Giữ bản cũ, sửa quan hệ theo phê duyệt, khoanh vùng bản đã áp dụng và đối soát từng ID nguồn/đích trước đóng sự cố |

## Bài thực hành

Bốn bài là bốn ca độc lập. Các ID và hợp đồng đều giả định; không cộng dồn sự kiện giữa các bài.

### Bài 1. Khôi phục danh tính bị gộp

Ca Trường A dùng SV042/ADM042, CT-CNTT-K2027-v1 và QCHV-A-v3 như đã định nghĩa: rút trước hạn không tính thêm lần học, hoàn tất không đạt được tính để xác định học lại. Một gói từ SIS chứa:

1. R100 đã hoàn tất không đạt trong kỳ 2027B.
2. R200 đã rút trước hạn trong kỳ 2028A.
3. R201 xác nhận ở SEC-2028A-CS201-02.
4. EX201-1 có kết quả phiên bản 1 rồi được phúc khảo thành phiên bản 2.
5. Thông điệp xác nhận R201 phiên bản 7 bị gửi lại.
6. Một lớp LMS khác cũng mang tên “Cơ sở dữ liệu”, nhưng chưa có ánh xạ tới SEC-2028A-CS201-02.

Một thiết kế nhập dữ liệu dùng khóa `SV042 + CS201`, lấy dòng đến cuối ghi đè dòng cũ, tìm lớp theo tên, và tăng “lần học” mỗi khi nhận kết quả thi.

Hãy xác định:

- Những danh tính và quan hệ nào bị mất?
- Cần khóa và bằng chứng ánh xạ nào để nhận R201?
- Sau khi xử lý đúng, có bao nhiêu hồ sơ đăng ký lịch sử, bao nhiêu đăng ký đang có hiệu lực, bao nhiêu lần thi được mô tả?
- Có thể kết luận SV042 đã hoàn thành điều kiện tốt nghiệp chỉ từ gói này không?

### Bài 2. Mã kỳ giống nhau, tham chiếu chưa được duyệt

Ca độc lập tại cơ sở A: gói đăng ký R510 cần kỳ (A, SIS, TERM, 2028A), lớp SEC-A-51 của A, học phần MA210/v1 và ngữ cảnh ADM510 đã xác minh. Đích chỉ tìm được ánh xạ 2028A → term-B82 của cơ sở B; ngày bắt đầu hai kỳ giống nhau nhưng nguồn và cơ sở khác. Lớp SEC-A-51 chưa có bản đối chiếu có hiệu lực, dù LMS có một lớp cùng tên “Toán ứng dụng”. Người nhập muốn chọn hai bản gần giống đó cho hết hàng chờ.

Yêu cầu: xác định những tham chiếu phải dừng, đầu ra tạm thời và người/bằng chứng cần bổ sung để xử lý lại. Nêu ít nhất ba trường cần đối soát sau khi có ánh xạ đúng; không tự đặt ID đích mới.

### Bài 3. Suất cuối và bản cập nhật đến ngược

Ca độc lập tại A: lớp SEC-P còn một suất, quy tắc P-v1 giao SIS chốt suất; LMS không có quyền xác nhận thay. SIS chốt R601/ADM601 cho suất cuối ở entityVersion 4, còn R602/ADM602 WAITLISTED ở phiên bản 1. Tham chiếu lớp/kỳ đều đã duyệt. Đích nhận tin R601/v4, một bản gửi lại y hệt R601/v4, rồi R601/v3 có trạng thái REQUESTED; nhận tiếp R602/v1. Nguồn bảo đảm số phiên bản tăng trong từng ID đăng ký.

Yêu cầu: lập kết quả cuối của mỗi đăng ký, số đăng ký được tính là đã xác nhận trong hai người và cách xử lý từng tin. Nêu có được so 4 của R601 với 1 của R602 hoặc tự cấp suất cho R602 không. Không giả định đã có người rút.

### Bài 4. Thiết kế ánh xạ nhóm hoạt động và kết quả

Ca độc lập tại A: ADM700 đăng ký R700 vào SEC-700, kỳ T700, học phần DB700/v3. Theo chính sách P700, một đăng ký bao gồm lý thuyết LT700 và đúng một nhóm thực hành đã chọn là TH702; TH701 là nhóm khác, không được chọn. LMS có hai không gian shell-LT và shell-TH702 cho các hoạt động đã chọn; các ánh xạ có thẩm quyền và hiệu lực đã được xác nhận. Hợp đồng cho phép nhiều tư cách đích theo vai trò hoạt động, nhưng chỉ một đăng ký nguồn. Có EX700-1 thuộc R700, kết quả được phúc khảo từ phiên bản 1 sang 2; một tin phiên bản 2 được gửi lại. Chưa có thi lại.

Yêu cầu: lập bảng nguồn → quan hệ đích gồm khóa, vai trò và tham chiếu; nêu số đăng ký nguồn, tư cách hoạt động đích, lần thi và phiên bản kết quả. Thiết kế ba tiêu chí Given–When–Then phủ gửi lặp, ghép nhầm TH701 và kiểm tra trùng lịch thực hành; không tự gán quyền đạt hoặc kết quả điểm không có trong dữ kiện.

<details>
<summary>Đáp án gợi ý Bài 1–4</summary>

**Bài 1.**

- Khóa người học–học phần làm mất phân biệt kỳ, lớp và từng hồ sơ R100/R200/R201. Nó còn thiếu ngữ cảnh nhập học/chương trình khi người học có nhiều chương trình.
- Cần ID đăng ký nguồn trong phạm vi A/SIS, quan hệ ADM042, kỳ, phiên bản học phần và lớp đã được đối chiếu. Chưa ánh xạ đúng lớp thì phải chờ xử lý, không ghép bằng tên.
- Có **3 hồ sơ đăng ký lịch sử**, **1 đăng ký đang có hiệu lực là R201**. Gói bài tập chỉ mô tả **1 lần thi EX201-1 với 2 phiên bản kết quả**. Nhận lại thông điệp không tạo thêm đăng ký, lần học hay lần thi.
- Theo quy tắc giả định đã nêu, R201 là lần học thứ hai; không lấy 3 hồ sơ đăng ký làm số lần học. Bài tập này không bao gồm biến thể EX201-2 ở mục 7.4.
- Không thể kết luận đủ điều kiện tốt nghiệp. Phải kiểm tra toàn bộ yêu cầu của CT-CNTT-K2027-v1, kết quả/công nhận có hiệu lực và các điều kiện khác theo chính sách của Trường A.

**Bài 2.** Dừng áp dụng R510 vì chưa giải quyết đúng kỳ của A và lớp SEC-A-51; term-B82 không thể trở thành kỳ của A chỉ do trùng mã/ngày. Giữ gói, ID nguồn và trạng thái chờ tham chiếu, ghi rõ phạm vi sai và lớp thiếu; không cấp tư cách vào lớp gần tên. Chủ dữ liệu của A và bên nhận xác nhận định danh kỳ/lớp, phiên bản học phần, căn cứ duyệt và thời hạn hiệu lực của bản đối chiếu. Sau khi có kết luận, xử lý lại R510, đọc lại cơ sở/kỳ, lớp, ADM510 và MA210/v1 cùng ID đích thực tế. Chưa có bằng chứng thì chưa thể nêu ID đích hoặc báo đã áp dụng.

**Bài 3.** Kết quả R601 là CONFIRMED/v4, R602 là WAITLISTED/v1; trong hai người chỉ R601 có đăng ký đã xác nhận. Nếu tư cách đích chưa có thì tạo đúng một cho R601, nếu đã có thì cập nhật cùng liên kết; không tạo tư cách đã xác nhận cho R602. Tin v4 đầu áp dụng, bản lặp không tạo tác động lần hai, v3 đến muộn không lùi R601 thành REQUESTED; giữ dấu vết lý do bỏ qua theo hợp đồng. R602/v1 xử lý trong dòng phiên bản riêng, không so số 1 với số 4 của người khác. Chưa có căn cứ chốt suất mới nên LMS không nâng R602 từ hàng chờ, kể cả nếu nó nhìn thấy ảnh sĩ số khác.

**Bài 4.** Bảng đáp án tối thiểu:

| Nguồn có phạm vi A/SIS | Quan hệ đích và ràng buộc |
|---|---|
| R700 + ADM700 + SEC-700/T700/DB700-v3 | Giữ một đăng ký nguồn; hai tư cách hoạt động đều truy về R700 và cùng bản ánh xạ đã duyệt |
| R700, vai trò lý thuyết LT700 | Tư cách người học trong shell-LT, không đại diện một đăng ký thứ hai |
| R700, vai trò thực hành TH702 | Tư cách trong shell-TH702; không thay bằng TH701 |
| EX700-1 thuộc R700, kết quả v1/v2 | Giữ một lần thi với hai phiên bản kết quả và căn cứ phúc khảo; không tạo EX700-2 khi nhận tin v2 lặp |

Có một đăng ký nguồn, hai tư cách hoạt động được hợp đồng cho phép, một lần thi và hai phiên bản kết quả. Ba tiêu chí mẫu:

1. **Given** kết quả EX700-1/v2 đã được áp dụng, **When** nhận lại cùng bản v2, **Then** vẫn một lần thi/hai phiên bản và hai tư cách hoạt động, không nhân bản đăng ký hay kết quả.
2. **Given** người học chọn TH702, **When** gói hoặc bảng ánh xạ trỏ TH701, **Then** chặn quan hệ không khớp và yêu cầu xác minh, không cấp vào nhóm khác để giữ đủ hai dòng.
3. **Given** lịch lớp khác giao với lịch TH702 trong cùng tuần hiệu lực, **When** kiểm tra lịch của R700, **Then** phải dùng cả LT700 và TH702 với mốc/đơn vị thời gian đã thống nhất; không báo hết trùng chỉ vì lịch lý thuyết không giao nhau. Cách xử lý ngoại lệ theo P700 phải có thẩm quyền, không tự bỏ lịch thực hành.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cặp người học–học phần chưa đủ làm khóa của một lần đăng ký?
2. Một lớp nguồn thành hai không gian LMS có nhất thiết là lỗi hoặc hai lần học không?
3. Đồng nhất danh tính khác với tương đương được công nhận ở điểm nào?
4. Tại sao phản hồi đã nhận gói chưa chứng minh đã áp dụng đúng lớp và chương trình?
5. Ngày ghi nhận, ngày hiệu lực và phiên bản đối tượng giải quyết các vấn đề khác nhau nào?
6. Vì sao không suy kết quả tốt nghiệp từ tư cách LMS, trạng thái COMPLETED hay gói thay đổi tăng dần?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Một người có thể học lại, rút rồi đăng ký lại hoặc có nhiều chương trình; cùng học phần không phân biệt kỳ, lớp và hồ sơ nguồn. Cần ID đăng ký có phạm vi và quan hệ ngữ cảnh.
2. Không. Có thể là cách biểu diễn lý thuyết và thực hành; phải mô tả vai trò và khóa liên kết để giữ một đăng ký nguồn mà vẫn kiểm đủ hoạt động, lịch.
3. Đồng nhất là hai mã trỏ cùng đối tượng; tương đương là hai đối tượng khác nhau được cho phép thay thế trong phạm vi và điều kiện có thẩm quyền. Ánh xạ tên không tự tạo quyết định công nhận.
4. Đó chỉ là một mốc kỹ thuật. Còn cần kiểm tra cấu trúc, tham chiếu, bản ánh xạ, phiên bản và đọc lại quan hệ đã áp dụng; tổng số thành công không phát hiện được một dòng gắn sai lớp.
5. Ngày ghi nhận giúp giải thích khi nào biết dữ liệu; hiệu lực xác định thời điểm nghiệp vụ tác động; phiên bản dùng phân biệt cũ/mới theo bảo đảm của nguồn trong cùng đối tượng. Không dùng một timestamp hay so phiên bản khác ID để thay cả ba việc.
6. Tư cách và hoàn tất mô tả một phần quá trình, không chứa toàn bộ yêu cầu chương trình hoặc kết quả công nhận. Gói tăng dần chỉ nêu thay đổi trong phạm vi, nên sự vắng mặt không chứng minh rút học hoặc hoàn thành điều kiện.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Mỗi ID trao đổi được xác định cơ sở, hệ thống nguồn và loại thực thể, không chỉ mã hiển thị.
- [ ] Kỳ, năm học và kỳ con được đối chiếu đúng phạm vi và các mốc học vụ, không ghép bằng nhãn HK2.
- [ ] Học phần và phiên bản được phân biệt với lớp mở, ngữ cảnh chương trình của đúng khóa được giữ lại.
- [ ] Mỗi đăng ký có ID nguồn riêng, truy được người học/ngữ cảnh, kỳ, lớp và quan hệ với đăng ký trước.
- [ ] Ánh xạ một–nhiều có vai trò và phạm vi rõ; các nhóm hoạt động không làm tăng giả số đăng ký/lần học.
- [ ] Trạng thái rút, hủy, chờ và hoàn tất giữ nguyên khác biệt nghiệp vụ, không suy từ ACTIVE/INACTIVE.
- [ ] Điều kiện tiên quyết/công nhận và ngoại lệ lịch được truy về quyết định của đúng cơ sở/chính sách.
- [ ] Suất cuối chỉ được chốt ở nguồn có thẩm quyền; hàng chờ không tự trở thành tư cách đã xác nhận.
- [ ] Tin lặp và phiên bản cũ không tạo thêm tác động hoặc lùi trạng thái; thứ tự được so trong đúng đối tượng.
- [ ] Thi lại, phúc khảo và sửa điểm giữ đúng lần đăng ký/lần thi, không tạo lần học mới từ mỗi tin.
- [ ] Thiếu tham chiếu hoặc đổi ánh xạ có đầu mối, bằng chứng, cách xử lý lại và đối soát từng quan hệ.
- [ ] Ảnh chụp/tăng dần có phạm vi, mốc và quy tắc vắng mặt; bằng chứng chỉ chia sẻ dữ liệu cần thiết theo quyền.

## 11. Ghi nhớ

Một tích hợp đúng phải trả lời được: **đối tượng nào, thuộc cơ sở nào, phiên bản nào, trong kỳ nào, cho chương trình/khóa nào, của lần đăng ký nào và có hiệu lực từ lúc nào**.

Giữ riêng học phần, lớp học phần, lần đăng ký và lần thi. Dùng bảng đối chiếu có phạm vi, hiệu lực và thẩm quyền; không dùng tên giống nhau để chứng minh đồng nhất hoặc công nhận. Bảo toàn lịch sử và quyết định chính sách trước khi tối ưu cách trao đổi dữ liệu.

## Tài liệu tham khảo

Các nguồn giúp đối chiếu mô hình trao đổi và dấu vết dữ liệu; không xác lập QCHV-A-v3 hoặc bảng mã giả định thành quy chế/chuẩn chung. Khi triển khai phải chốt phiên bản chuẩn, hồ sơ áp dụng và phần mở rộng, đồng thời giữ căn cứ học vụ của từng cơ sở.

1. **1EdTech, OneRoster 1.2 Rostering Service Information Model.** Tra các thực thể AcademicSession, Course, Class, Enrollment cùng định danh và liên kết để tránh gộp kỳ, danh mục, lớp và tư cách. Chuẩn hướng đến nhu cầu K–12; dùng làm tham khảo phân tách đối tượng, không mặc định đủ cho mọi quy chế đại học. [Mô hình thông tin chính thức](https://www.imsglobal.org/sites/default/files/spec/oneroster/v1p2/rostering-informationmodel/OneRosterv1p2RosteringService_InfoModelv1p0.html).
2. **1EdTech, Edu-API Specification v1.0.** Tra các mô hình Education Template, Education Offering, AcademicSession, Enrollment và cách lập hồ sơ mở rộng cho dữ liệu giáo dục đại học; đối chiếu ý nghĩa trước khi ánh xạ sang mô hình đích, không coi thuật ngữ trùng là cùng danh tính. [Đặc tả trên cổng 1EdTech](https://standards.1edtech.org/edu-api/specifications/standards/v1p0).
3. **W3C, PROV-Overview.** Tra tổng quan về thực thể dữ liệu, hoạt động, chủ thể chịu trách nhiệm và quan hệ dẫn xuất/phiên bản để tổ chức bằng chứng MAP-A-SIS-LMS-4 và các lần áp dụng; đây là mô hình dấu vết, không thay quyết định công nhận học vụ. [Tài liệu W3C](https://www.w3.org/TR/prov-overview/).
