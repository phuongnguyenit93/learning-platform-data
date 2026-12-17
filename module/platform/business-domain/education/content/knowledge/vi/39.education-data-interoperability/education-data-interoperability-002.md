# Định danh dùng chung giữa quản lý đào tạo và hệ thống học tập

> **Trọng tâm bài học:** Giữ đúng người, hồ sơ chương trình, lớp, lượt đăng ký và lần thi khi nối SIS với LMS, kể cả khi hai bên có khóa nội bộ khác nhau. **Nguyên tắc cốt lõi:** Chỉ cấp quyền hoặc nhận kết quả qua ánh xạ đã xác minh và quyết định có thẩm quyền, không dùng tên gần giống, số lượng khớp hay một lần đăng nhập để thay bằng chứng nghiệp vụ.

## Mục tiêu học tập

- Phân biệt khóa cá nhân, hồ sơ theo học, lớp học phần, đăng ký có hiệu lực và lần thi trong một hợp đồng liên thông.
- Thiết kế bản ghi đối chiếu có phạm vi phát hành, loại quan hệ, ngữ cảnh và hiệu lực đủ để tránh ghép sai lượt học.
- Kiểm chứng tác động của gửi lặp, bản cũ đến muộn và lần đăng ký mới mà không nhân đôi thành viên hoặc ghi đè lịch sử.
- Lập bộ bằng chứng đầu-cuối từ quyết định SIS đến quyền đúng lớp/nhóm ở LMS và kết quả đối soát.
- Xử lý thiếu, xung đột hoặc ghép nhầm định danh theo quy trình có kiểm soát, với dữ liệu tối thiểu và phân quyền phù hợp.

## 1. Vấn đề cần giải quyết

Hệ thống quản lý đào tạo và hệ thống học tập có thể cùng hiển thị “Lập trình 1”, nhưng chưa chắc đang nói về cùng một đối tượng. Một bên có thể đang nói đến học phần trong danh mục, bên kia nói đến không gian học tập của một lớp ở kỳ cụ thể. Nếu nối chúng chỉ bằng tên hoặc mã hiển thị, sinh viên có thể vào nhầm lớp, điểm quay về nhầm lần học, hoặc lịch sử học lại bị ghi đè.

Trong bài này:

- **Hệ thống quản lý đào tạo (SIS)** quản lý hồ sơ đào tạo, chương trình áp dụng, lớp học phần và quyết định đăng ký theo thẩm quyền được cơ sở đào tạo giao.
- **Hệ thống học tập (LMS)** tổ chức nội dung, hoạt động học và quyền truy cập vào không gian học tập.
- **Định danh dùng chung** là khóa nghiệp vụ được hai bên thống nhất để tham chiếu cùng một đối tượng. Không nhất thiết hai hệ thống phải đổi khóa nội bộ thành một giá trị giống nhau.
- **Bảng đối chiếu định danh** ghi rõ một khóa nguồn tương ứng với khóa nào ở hệ thống đích, trong phạm vi cơ sở, loại đối tượng và quan hệ cụ thể.

Đích của phân tích không phải chỉ là “đồng bộ thành công”. Cần trả lời được: đúng người nào, theo học chương trình nào, đăng ký lớp nào, ở kỳ nào, trong lần đăng ký nào, và điểm thuộc lần thi nào.

## 2. Bối cảnh minh họa và phạm vi chính sách

Các tên và quy tắc dưới đây là **giả định phục vụ học tập**, không phải quy định chung cho các trường.

Cơ sở đào tạo An Minh có:

| Thành phần | Định danh minh họa | Ý nghĩa |
|---|---|---|
| Cơ sở đào tạo | `AM` | Phạm vi phát hành và đối chiếu dữ liệu |
| Hệ thống quản lý đào tạo | `SIS-AM` | Nguồn quyết định đăng ký và hồ sơ đào tạo |
| Hệ thống học tập | `LMS-AM` | Nơi cấp quyền vào không gian học tập |
| Khóa tuyển sinh | `COHORT-2026` | Nhóm tuyển sinh năm 2026, không phải kỳ học |
| Chương trình áp dụng | `CUR-CNTT-K2026-V2` | Phiên bản chương trình CNTT áp dụng cho hồ sơ theo học được chỉ định |
| Kỳ học | `TERM-2026-1` | Một đợt tổ chức đào tạo cụ thể |
| Chính sách học vụ | `AM-HV-2026.2` | Bộ quy tắc giả định áp dụng trong các tình huống được nêu |

Trong phạm vi minh họa, `AM-HV-2026.2` quy định:

1. Đăng ký lớp học phần phải được SIS chấp nhận sau khi kiểm tra chương trình áp dụng, điều kiện tiên quyết, lịch học và sức chứa.
2. Có tên trong danh sách chờ chưa tạo quyền học như một đăng ký đã xác nhận.
3. Học lại tạo một lượt học mới; dữ liệu của lượt trước được giữ nguyên.
4. Kết quả công nhận tín chỉ chỉ có hiệu lực sau quyết định được duyệt và chỉ phục vụ các điều kiện mà chính sách cho phép.
5. Phúc khảo tạo phiên bản quyết định điểm mới, không làm biến mất lần thi ban đầu.

Khi triển khai thật, phải thay các giả định này bằng quyết định của đúng cơ sở đào tạo, phiên bản chính sách, thời gian hiệu lực và phạm vi áp dụng. Không được suy ra rằng khóa tuyển sinh tự động quyết định mọi chính sách hay mọi sinh viên cùng khóa đều dùng cùng một phiên bản chương trình.

## 3. Phân biệt các đối tượng trước khi đặt khóa

### 3.1. Bốn cặp dễ nhầm

**Học phần và lớp học phần**

Học phần là đối tượng trong danh mục, chẳng hạn “Lập trình 1”. Lớp học phần là một lần tổ chức giảng dạy học phần đó cho một kỳ, có sức chứa, lịch, người dạy và danh sách đăng ký cụ thể. Một học phần có thể có nhiều lớp học phần.

**Khóa tuyển sinh và kỳ học**

Khóa tuyển sinh mô tả một nhóm đầu vào. Kỳ học mô tả một giai đoạn tổ chức đào tạo. Sinh viên thuộc khóa 2025 và khóa 2026 có thể cùng học một lớp ở kỳ `TERM-2026-1`, nhưng điều kiện trong chương trình áp dụng cho họ có thể khác nhau.

**Lần đăng ký và đăng ký đã xác nhận**

Một lần đăng ký là một đề nghị được tiếp nhận và xử lý, có thể thành công, bị từ chối hoặc vào danh sách chờ. Đăng ký đã xác nhận là quan hệ học tập có hiệu lực theo quyết định của SIS. Không phải mọi lần gửi đề nghị đều tạo một chỗ học.

**Lượt học và lần thi**

Một lượt học gắn sinh viên với lớp học phần cụ thể. Trong lượt học đó có thể có các lần thi theo quy định của cơ sở. Thi lại không mặc nhiên là học lại. Học lại ở kỳ sau cũng không phải là cập nhật tên lớp của lượt học cũ.

### 3.2. Bộ định danh tối thiểu cần thống nhất

Tên trường dữ liệu dưới đây chỉ là hợp đồng minh họa, không bắt buộc mọi hệ thống phải dùng cùng cách đặt tên.

| Đối tượng | Khóa dùng để liên thông | Không được thay bằng |
|---|---|---|
| Cơ sở đào tạo | `institutionId` | Tên trường hoặc tên miền đang dùng |
| Cá nhân trong phạm vi cơ sở | `personId` | Họ tên, ngày sinh, email |
| Hồ sơ sinh viên | `studentId` | Tài khoản đăng nhập LMS |
| Hồ sơ theo học một chương trình | `programEnrollmentId` | Chỉ mã sinh viên hoặc mã ngành |
| Khóa tuyển sinh | `cohortId` | Kỳ nhập học đang hiển thị |
| Phiên bản chương trình áp dụng | `curriculumVersionId` | Tên chương trình hoặc “bản mới nhất” |
| Kỳ học | `academicTermId` | Chuỗi “Học kỳ 1” không có năm và phạm vi |
| Học phần | `courseId` | Tên học phần |
| Phiên bản học phần, khi có quản lý phiên bản | `courseVersionId` | Chỉ mã học phần khi nội dung hoặc số tín chỉ đã thay đổi |
| Lớp học phần | `courseSectionId` | Mã học phần hoặc tên lớp tự đặt trên LMS |
| Lần đăng ký | `registrationAttemptId` | Số thứ tự “đăng ký lần 2” không có phạm vi |
| Đăng ký đã xác nhận | `enrollmentId` | Chỉ cặp email và mã học phần |
| Mục trong danh sách chờ | `waitlistEntryId` | Một `enrollmentId` giả |
| Đợt/bố trí thi | `examSessionId` | Chỉ ngày thi hoặc tên bài kiểm tra |
| Lần thi của sinh viên | `examAttemptId` | Số lần học hoặc mã lớp đơn lẻ |
| Quyết định/phiên bản điểm | `gradeDecisionId` | Ô điểm hiện tại không có lịch sử |
| Quyết định công nhận tín chỉ | `creditRecognitionId` | Một lần thi tự tạo để “đủ dữ liệu” |

`personId`, `studentId` và `programEnrollmentId` trả lời các câu hỏi khác nhau. Một cá nhân có thể có nhiều vai trò, còn một hồ sơ sinh viên có thể có nhiều hồ sơ theo học chương trình. Việc công nhận một học phần cho chương trình thứ hai không được tự động biến thành đăng ký lại lớp học phần.

Không phải mọi thông điệp đều phải chứa toàn bộ các khóa trên. Thông điệp cấp quyền lớp cần các khóa liên quan đến đúng đăng ký; thông điệp kết quả thi cần thêm định danh lần thi và phiên bản điểm.

## 4. Nguyên tắc thiết kế định danh

### 4.1. Khóa ổn định, mã hiển thị được phép thay đổi

Khóa dùng chung cần đáp ứng các tiêu chí:

- Có nơi chịu trách nhiệm phát hành và giải quyết tranh chấp.
- Duy nhất trong phạm vi đã công bố.
- Không đổi chỉ vì người học sửa email, đổi tên, chuyển lớp hoặc cơ sở đổi cách đánh số.
- Không được cấp lại cho đối tượng khác sau khi đối tượng cũ ngừng hoạt động.
- Không chứa thông tin cá nhân không cần thiết.
- Đủ phân biệt loại đối tượng và hệ thống phát hành khi tổng hợp nhiều nguồn.

Một cách tham chiếu an toàn về ngữ nghĩa là bộ:

```text
(institutionId, issuingSystemId, entityType, localId)
```

Nếu cơ sở có khóa chung toàn trường, hợp đồng có thể sử dụng trực tiếp khóa đó. Không tự bỏ các thành phần phạm vi chỉ vì dữ liệu mẫu chưa có trùng lặp.

Mã hiển thị như `SV260015`, `CS101` hoặc `CS101-N01` vẫn hữu ích để người dùng tra cứu. Chúng là thuộc tính nghiệp vụ có lịch sử và phạm vi duy nhất riêng, không mặc nhiên là khóa liên thông bất biến. Cần kiểm chứng chính sách cấp mã của cơ sở thay vì mặc định mã sẽ không bao giờ thay đổi.

### 4.2. Khóa đối tượng khác với khóa chống gửi lặp

- `registrationAttemptId` nhận diện một lần đăng ký nghiệp vụ được SIS tiếp nhận.
- `requestId` có thể dùng để nhận diện một yêu cầu gửi lên và nhận lại kết quả khi yêu cầu đó được gửi lại.
- `eventId` nhận diện một sự kiện đã phát sinh.
- `enrollmentId` nhận diện đăng ký đã xác nhận.

Gửi lại cùng yêu cầu do mất kết nối không được tự sinh lần đăng ký mới. Ngược lại, sinh viên chủ động đăng ký lại sau một kết quả từ chối có thể tạo một lần đăng ký nghiệp vụ mới theo quy tắc tiếp nhận của cơ sở.

Không dùng một khóa cho cả bốn mục đích rồi suy ra rằng “khác mã sự kiện” nghĩa là “sinh viên học thêm một lượt”.

### 4.3. Không lấy thông tin cá nhân làm khóa nối tự động

Email có thể đổi, được dùng chung hoặc được cấp lại. Họ tên có thể trùng. Một người có thể có tài khoản cũ và tài khoản mới. Ghép bằng các thông tin này chỉ nên tạo **ứng viên cần xác minh**, không phải bằng chứng đủ để cấp quyền xem lớp hoặc chuyển điểm.

Nếu chưa có ánh xạ đã xác nhận, trạng thái đúng là “chưa đối chiếu được”. Không tạo một sinh viên mới hoặc ghép sang người gần giống nhất chỉ để làm hết lỗi đồng bộ.

## 5. Chỉ định nguồn có thẩm quyền cho từng đối tượng

“Dùng chung” không có nghĩa cả hai hệ thống cùng được tự sửa mọi dữ liệu.

| Dữ liệu/quan hệ | Nguồn có thẩm quyền trong ví dụ An Minh | LMS được làm gì? |
|---|---|---|
| Cá nhân, hồ sơ sinh viên, hồ sơ theo học | SIS hoặc nguồn hồ sơ được cơ sở chỉ định | Lưu khóa tham chiếu, đề nghị xử lý sai lệch |
| Chương trình, học phần, kỳ học, lớp học phần | SIS | Tạo/ghép không gian học tập theo ánh xạ được duyệt |
| Kết quả xử lý đăng ký, danh sách chờ | SIS | Phản ánh quyền học tương ứng, không tự quyết định đủ điều kiện |
| Không gian học tập và hoạt động nội bộ LMS | LMS | Phát hành khóa nội bộ, trả thông tin để lập ánh xạ |
| Điểm hoạt động học tập | LMS trong phạm vi được giao | Gửi kết quả với đúng hoạt động và lượt học |
| Quyết định điểm chính thức, phúc khảo | Quy trình học vụ được cơ sở giao thẩm quyền | Nhận phiên bản được duyệt; không tự ghi đè quyết định chính thức |
| Công nhận tín chỉ | Quy trình công nhận của cơ sở | Phản ánh kết quả nếu cần, không tự tạo quá trình học giả |

Cần ghi riêng quyền **đề xuất**, **xác nhận** và **sửa sai**. LMS gửi một điểm không đồng nghĩa điểm đó đã trở thành điểm chính thức trong hồ sơ đào tạo.

## 6. Ánh xạ giữa đối tượng đào tạo và không gian học tập

### 6.1. Không mặc định quan hệ một lớp học phần bằng một khóa học LMS

Có ít nhất ba cấu hình cần phân biệt:

1. Một lớp học phần có một không gian học tập riêng.
2. Nhiều lớp học phần dùng chung một không gian nội dung, nhưng danh sách sinh viên, nhóm và kết quả vẫn tách theo lớp nguồn.
3. Một lớp học phần có nhiều không gian hỗ trợ, chẳng hạn lý thuyết và thực hành.

Nếu cơ sở chọn cấu hình 2 hoặc 3, một cặp cột `courseSectionId → lmsCourseId` không diễn đạt đủ quan hệ. Phải bổ sung loại quan hệ, nhóm đích, phạm vi sử dụng và cách gắn kết quả trở lại đúng đăng ký nguồn.

Ví dụ:

| Khóa nguồn | Khóa đích | Quan hệ | Phạm vi |
|---|---|---|---|
| `SEC-CS101-26A` | `LMS-840` | Lớp học phần dùng không gian học tập | Nhóm `G-A`, kỳ `TERM-2026-1` |
| `SEC-CS101-26B` | `LMS-840` | Lớp học phần dùng không gian học tập | Nhóm `G-B`, cùng kỳ |
| `ENR-7001` | `LMEM-5101` | Thành viên từ đăng ký đã xác nhận | `LMS-840/G-A` |

Tên khóa minh họa có phần dễ đọc để thuận tiện học tập. Trong hệ thống thật, không cần mã hóa học phần, năm hay lớp vào khóa bất biến.

### 6.2. Bảng đối chiếu cần lưu gì?

Một bản ghi đối chiếu tối thiểu nên thể hiện:

- Phạm vi cơ sở, hệ thống nguồn và hệ thống đích.
- Loại đối tượng hoặc loại quan hệ đang ánh xạ.
- Khóa nguồn và khóa đích.
- Ngữ cảnh cần thiết: kỳ học, lớp, nhóm hoặc đăng ký nguồn.
- Trạng thái: chờ xác minh, đang có hiệu lực, kết thúc, xung đột.
- Thời gian hiệu lực và lịch sử thay đổi.
- Căn cứ xác minh, người/quy trình duyệt và lý do sửa.

Phạm vi duy nhất phải đi kèm loại quan hệ. Ví dụ, trong cấu hình minh họa, một đăng ký nguồn chỉ có một liên kết thành viên có hiệu lực cho mỗi nhóm đích được chỉ định. Quy tắc này không cấm một người có nhiều vai trò hoặc nhiều thành viên ở những ngữ cảnh khác nhau.

### 6.3. Chuyển lớp, gộp lớp và đổi tài khoản

- **Chuyển lớp:** giữ lịch sử đăng ký lớp cũ, kết thúc quyền theo lớp cũ và tạo liên kết cho đăng ký lớp mới sau khi quyết định chuyển lớp có hiệu lực. Không sửa khóa lớp cũ thành khóa lớp mới.
- **Gộp không gian LMS:** không xóa các `courseSectionId` nguồn. Kết quả vẫn phải truy được về đúng `enrollmentId`.
- **Đổi email hoặc tên đăng nhập:** cập nhật thuộc tính đăng nhập; không tự thay `personId` hay `studentId`.
- **Hai tài khoản được xác minh là cùng một người:** xử lý hợp nhất theo quy trình có kiểm soát, giữ khóa cũ và dấu vết chuyển hướng. Cần kiểm tra quyền lớp và kết quả trước khi hợp nhất.
- **Ghép nhầm hai người:** tạm dừng trao đổi dữ liệu bị ảnh hưởng, xác minh và tách liên kết. Không xóa lịch sử để che việc sửa.

## 7. Sản phẩm mẫu: nối một đăng ký đã xác nhận tới đúng thành viên LMS

Sơ đồ mô tả điểm kiểm soát của luồng An Minh; trạng thái tài khoản đăng nhập và điều kiện học vụ vẫn được kiểm tra riêng. Lưu thông điệp để đối soát không có nghĩa đã áp dụng quyền học.

```mermaid
flowchart TD
    A["Nhận quyết định và định danh nguồn"] --> B["Kiểm tra cơ sở, loại đối tượng và tham chiếu"]
    B --> C{"Có đăng ký được xác nhận làm căn cứ?"}
    C -->|Chưa có| D["Giữ trạng thái chờ, không cấp quyền học chính thức"]
    C -->|Đã có| E{"Ánh xạ người, lớp và nhóm đã xác minh duy nhất?"}
    E -->|Chưa| F["Giữ bản ghi chờ đối chiếu, giao chủ xử lý"]
    F -->|Đủ căn cứ mới| B
    E -->|Đã đủ| G{"Quyết định còn mới và sự kiện chưa áp dụng?"}
    G -->|Lặp hoặc cũ| H["Giữ kết quả hiện hành, ghi lý do không áp dụng lại"]
    G -->|Cần áp dụng| I["Tạo hoặc cập nhật thành viên theo đăng ký nguồn"]
    I --> J["Lưu khóa đích, loại quan hệ và phiên bản áp dụng"]
    J --> K["Đối soát đúng người, lớp, nhóm và quyền thực tế"]
    K --> L{"Kết quả khớp căn cứ được duyệt?"}
    L -->|Không| M["Dừng tác động bị ảnh hưởng và xử lý sai lệch"]
    M --> B
    L -->|Có| N["Xác nhận kết quả liên thông và giữ lịch sử"]
```

### 7.1. Diễn tiến nghiệp vụ

1. SIS nhận lần đăng ký `REG-9001` của sinh viên `STU-150`, theo hồ sơ `PE-150-CNTT`.
2. SIS xác định chương trình `CUR-CNTT-K2026-V2` và chính sách `AM-HV-2026.2` thực sự áp dụng tại thời điểm xét.
3. SIS kiểm tra học phần, điều kiện tiên quyết, lịch và sức chứa của `SEC-CS101-26A`.
4. Khi được xác nhận, SIS phát hành `ENR-7001`. Việc đã nhận đề nghị ở bước 1 chưa đủ để tạo đăng ký này.
5. Bên liên thông đối chiếu sinh viên, lớp học phần và không gian LMS. Nếu thiếu hoặc mâu thuẫn ánh xạ, bản ghi chờ xử lý, không ghép đoán.
6. LMS tạo quyền thành viên phù hợp rồi trả khóa nội bộ. Hệ thống ghi liên kết với `ENR-7001`.
7. Nếu sinh viên rút học hợp lệ, quyền học được điều chỉnh theo quyết định có hiệu lực. Việc giữ lịch sử điểm và quyền xem lại tài liệu tuân theo chính sách riêng, không mặc định phải xóa mọi dấu vết.

### 7.2. Ví dụ thông điệp xác nhận đăng ký

```json
{
  "eventId": "EV-88001",
  "eventType": "EnrollmentConfirmed",
  "institutionId": "AM",
  "sourceSystemId": "SIS-AM",
  "enrollmentId": "ENR-7001",
  "enrollmentRevision": 1,
  "registrationAttemptId": "REG-9001",
  "studentId": "STU-150",
  "programEnrollmentId": "PE-150-CNTT",
  "curriculumVersionId": "CUR-CNTT-K2026-V2",
  "policyVersionId": "AM-HV-2026.2",
  "academicTermId": "TERM-2026-1",
  "courseId": "CRS-CS101",
  "courseVersionId": "CRSV-CS101-2",
  "courseSectionId": "SEC-CS101-26A",
  "status": "CONFIRMED",
  "effectiveAt": "2026-08-10T09:00:00+07:00",
  "recordedAt": "2026-08-10T09:00:02+07:00"
}
```

Các giá trị thời gian chỉ phục vụ ví dụ. Thông điệp không mang mật khẩu, giấy tờ tùy thân hay toàn bộ hồ sơ sinh viên. Nếu LMS không cần chi tiết chương trình hoặc chính sách, hợp đồng có thể chỉ gửi tham chiếu quyết định và giữ bằng chứng xét tại SIS.

`effectiveAt` cho biết quyết định có hiệu lực khi nào. `recordedAt` cho biết hệ thống ghi nhận khi nào. Hai thời điểm không thay thế cho phiên bản của cùng đăng ký; một bản ghi đến sau chưa chắc là quyết định mới hơn.

### 7.3. Gửi lặp và đến không đúng thứ tự

Giả sử thông điệp `EV-88001` được gửi ba lần do bên gửi chưa nhận phản hồi. Kết quả nghiệp vụ vẫn chỉ có một `ENR-7001` và một liên kết quyền tương ứng theo cấu hình đã chọn.

Nếu quyết định rút học phiên bản 2 đã được áp dụng, thông điệp xác nhận phiên bản 1 đến muộn không được mở lại quyền học. Cần đối chiếu phiên bản trong phạm vi cùng đăng ký và lưu lý do không áp dụng bản cũ.

Nếu sinh viên đăng ký lại sau khi rút, theo quy tắc minh họa sẽ có `registrationAttemptId` và `enrollmentId` mới. Không “hồi sinh” đăng ký cũ chỉ vì người và lớp giống nhau.

### 7.4. Bộ đầu ra hoàn chỉnh và lý do chọn thiết kế

Giữ nguyên dữ kiện và thời điểm của thông điệp ở mục 7.2. Bổ sung giả định để khép kín ví dụ: tại bộ ánh xạ đã duyệt `MAPSET-AM-01`, SIS xác nhận `STU-150` thuộc `PE-150-CNTT`; khóa người dùng LMS `LUSR-150` đã được đối chiếu đúng với sinh viên này; `SEC-CS101-26A` dùng `LMS-840/G-A` như mục 6.1. Không có phiên bản rút học mới hơn đang có hiệu lực tại thời điểm áp dụng phiên bản 1. Các mã bộ ánh xạ và người dùng bổ sung chỉ là dữ kiện giả định cho bài học, không phải bản ghi đã tạo ngoài thực tế.

Từ `EV-88001`, bên liên thông kiểm tra phạm vi `AM/SIS-AM`, trạng thái xác nhận và các tham chiếu đã duyệt, áp dụng một lần cho `ENR-7001`, nhận `LMEM-5101` từ LMS rồi đối soát quyền thực tế. Phiếu `AM-ID-7001-01` dưới đây là bộ đầu ra của luồng, không phải quyết định điểm hoặc bằng chứng rằng mọi lớp ở LMS đã được đồng bộ.

| Thành phần phiếu | Giá trị cần đối chiếu |
|---|---|
| Căn cứ nguồn | `AM / SIS-AM / Enrollment / ENR-7001`, phiên bản 1, sự kiện `EV-88001`, lần đăng ký `REG-9001` |
| Người và hồ sơ | `STU-150` → `LUSR-150` theo `MAPSET-AM-01`; hồ sơ `PE-150-CNTT`, không ghép chỉ từ email |
| Ngữ cảnh học | `CUR-CNTT-K2026-V2`; `AM-HV-2026.2`; `TERM-2026-1`; `CRS-CS101/CRSV-CS101-2`; `SEC-CS101-26A` |
| Quan hệ nguồn–đích | `ENR-7001` → `LMEM-5101`, loại quan hệ “thành viên từ đăng ký đã xác nhận”, đích `LMS-840/G-A` |
| Hiệu lực | Quyết định có hiệu lực `2026-08-10T09:00:00+07:00`; mốc ghi nhận nguồn `09:00:02+07:00`; ghi riêng thời điểm thực tế LMS áp dụng và xác minh, không chép mốc nguồn thành mốc LMS |
| Kết quả | Một đăng ký nguồn có hiệu lực và một thành viên tương ứng cho nhóm được chỉ định; `LUSR-150` có đúng quyền học chính thức của lớp A, không tự nhận quyền nhóm B |
| Bằng chứng | Bản quyết định/tham chiếu nguồn, phiên bản ánh xạ, khóa thành viên phản hồi, kết quả đối soát người/nhóm/quyền, chủ xử lý và thời điểm kiểm tra |
| Ranh giới kết luận | Chưa có điểm hoạt động hoặc lần thi trong dữ kiện này; không tạo điểm, lần thi hay công nhận tín chỉ chỉ vì đã cấp quyền học |

Ba lựa chọn thiết kế cần giải thích khi nghiệm thu:

1. **Gắn thành viên với đăng ký, không chỉ người và học phần.** Cùng `STU-150/CRS-CS101` có thể có lượt cũ và lượt học lại; `ENR-7001` cùng lớp/kỳ/nhóm mới giữ kết quả ở đúng lượt và không lấy lịch sử thành viên cũ để dùng lại.
2. **Giữ cả ngữ cảnh lớp nguồn và nhóm đích.** Hai lớp cùng dùng `LMS-840` không có cùng danh sách hoặc mọi quyền. Cặp lớp A/nhóm `G-A` cho phép kiểm chứng quyền cụ thể thay vì chỉ thấy người đã vào “khóa học”.
3. **Tách quyết định, sự kiện và ánh xạ có phiên bản.** `eventId` phục vụ theo dõi lần thông báo; `enrollmentId` nhận diện quan hệ học; bộ ánh xạ giữ bằng chứng nối hai hệ thống. Ba thứ không thay thế nhau, nhờ vậy thông báo lặp không tạo thêm lượt học và bản cũ không mở lại quyền đã kết thúc.

**Hai nhánh ngoại lệ độc lập.** Nếu chưa xác minh được `STU-150` tương ứng tài khoản LMS nào, phiếu ghi chờ đối chiếu và người xử lý, chưa tạo thành viên bằng cách chọn email gần đúng. Nếu đã áp dụng quyết định rút `ENR-7001` phiên bản 2 rồi nhận lại `EV-88001` phiên bản 1, giữ quan hệ lịch sử và kết quả của phiên bản 2, không mở lại quyền học chính thức; việc giữ quyền xem tài liệu cũ phải có căn cứ riêng. Sau mỗi sửa ánh xạ hợp lệ, kiểm tra lại đúng phạm vi người, lớp, nhóm và kết quả bị ảnh hưởng trước khi đóng sai lệch.

## 8. Kiểm chứng bằng các tình huống học vụ

Định danh không thay thế quy tắc học vụ. Nó giúp quy tắc được áp dụng vào đúng người, đúng hồ sơ và đúng lượt xử lý.

| Tình huống | Định danh/bối cảnh phải giữ | Sai lệch cần ngăn |
|---|---|---|
| Kiểm tra tiên quyết | Hồ sơ theo học, phiên bản chương trình, học phần được yêu cầu, kết quả học hoặc quyết định công nhận hợp lệ, phiên bản chính sách | Dùng điều kiện của khóa khác hoặc dùng điểm của người trùng tên |
| Kiểm tra trùng lịch | Sinh viên, kỳ học, lớp học phần và các thành phần lịch có hiệu lực | Chỉ so mã học phần, bỏ sót hai lớp khác mã nhưng trùng thời gian |
| Hai người tranh suất cuối | Hai lần đăng ký riêng, cùng lớp, quyết định giữ/xác nhận chỗ tại SIS | LMS tự cho cả hai vào học vì đếm thành viên chưa kịp cập nhật |
| Danh sách chờ | `waitlistEntryId`, sinh viên, lớp, trạng thái và thứ tự theo chính sách | Coi mục chờ là đăng ký chính thức hoặc giữ quyền khi đã hết điều kiện |
| Học lại | Đăng ký/lượt học mới, lớp và kỳ mới, liên kết lịch sử học phần | Ghi đè lượt trước vì cùng `studentId + courseId` |
| Thi lại | Lần thi riêng, đợt thi và lượt học/điều kiện dự thi nguồn | Tạo lượt học mới chỉ vì có lần thi thứ hai |
| Phúc khảo | Lần thi gốc, quyết định điểm trước, quyết định sửa và căn cứ duyệt | Tạo lần thi mới hoặc đổi điểm mà không biết đang thay quyết định nào |
| Công nhận tín chỉ | Quyết định công nhận, học phần/nhóm yêu cầu được đáp ứng, chương trình áp dụng và hiệu lực | Tạo lớp, lượt học hoặc lần thi không có thật |

### 8.1. Khóa học dùng chung không có nghĩa điều kiện chung

Giả sử hai sinh viên cùng vào `SEC-CS201-26A`:

- Sinh viên thứ nhất dùng `CUR-CNTT-K2026-V2`, trong đó CS201 yêu cầu đạt CS101.
- Sinh viên thứ hai dùng `CUR-CNTT-K2025-V1`, trong đó CS201 yêu cầu đạt CS100.

Đây là hai bộ dữ kiện giả định tại An Minh. Việc hai người học cùng một lớp không cho phép bên liên thông thay phiên bản chương trình của người thứ hai bằng phiên bản của người thứ nhất. Cần giữ căn cứ xét của từng lần đăng ký tại nguồn có thẩm quyền.

Nếu người thứ nhất có quyết định công nhận tín chỉ cho CS101, phải kiểm tra quyết định đó có đáp ứng điều kiện tiên quyết theo `AM-HV-2026.2` hay không. Có một dòng “đã công nhận” trên LMS chưa phải căn cứ đủ.

### 8.2. Tranh suất cuối là quyết định chỗ, không phải bài toán ghép tài khoản

Giả sử lớp chỉ còn một chỗ. SIS nhận hai lần đăng ký `REG-A` và `REG-B`. Theo kết quả xử lý hợp lệ, A có `ENR-A`, B có mục chờ `WAIT-B`.

LMS chỉ cấp quyền học chính thức cho A theo quyết định nguồn. B có thể được nhận thông báo chờ nếu cơ sở cho phép, nhưng không được tự tạo `ENR-B` để làm cho danh sách LMS “đẹp” hơn.

Nếu cơ sở sử dụng trạng thái giữ chỗ tạm thời, hợp đồng phải ghi rõ thời hạn, người có quyền xác nhận và quyền LMS được cấp trong thời gian đó. Không tự coi giữ chỗ là xác nhận.

## 9. Các kiểm tra tính nhất quán cần đặc tả

### 9.1. Kiểm tra khóa và tham chiếu

- Khóa không rỗng và có đúng phạm vi cơ sở, hệ thống phát hành, loại đối tượng.
- Sinh viên và hồ sơ theo học được liên kết đúng; hồ sơ theo học không thuộc người khác.
- Lớp học phần thuộc kỳ và học phần được tham chiếu.
- Phiên bản học phần và chương trình áp dụng phù hợp với quyết định nguồn; không suy ra bằng cách lấy bản mới nhất.
- Đăng ký, quyền thành viên và kết quả thi đều truy được về đúng đối tượng nguồn.
- Nếu thiếu khóa bắt buộc hoặc có hai ánh xạ đang hiệu lực trái với quy tắc duy nhất đã duyệt, ngừng áp dụng bản ghi đó và đưa vào xử lý xung đột.

### 9.2. Kiểm tra trạng thái và vòng đời

- Mục chờ chưa được nâng thành đăng ký có hiệu lực thì không cấp quyền học chính thức.
- Đăng ký bị hủy/rút không bị mở lại bởi thông điệp cũ.
- Tài khoản bị khóa đăng nhập không tự động có nghĩa đã rút học; quyết định học vụ và tình trạng tài khoản là hai chiều khác nhau.
- Sinh viên có kết quả công nhận tín chỉ không tự động trở thành thành viên của lớp đã từng dạy học phần đó.
- Điểm phúc khảo được áp dụng đúng lần thi, sau phê duyệt và theo thứ tự phiên bản có căn cứ.

### 9.3. Kiểm tra khi không đồng bộ được

Không thể chỉ so tổng số “100 sinh viên ở SIS, 100 thành viên ở LMS”. Hai danh sách có thể cùng số lượng nhưng khác người.

Đối soát phải chỉ ra được:

- Đăng ký có hiệu lực nào chưa có quyền tương ứng.
- Quyền nào không có đăng ký hoặc căn cứ cấp quyền hợp lệ.
- Thành viên nào đang nằm sai lớp/nhóm/kỳ.
- Bản ghi nào chưa ánh xạ được hoặc có ánh xạ mâu thuẫn.
- Kết quả nào chưa gắn được với lượt học hoặc lần thi đúng.
- Sai lệch đã được phát hiện, xử lý, xác minh lại vào thời điểm nào.

Cần tách sinh viên học chính thức với giảng viên, trợ giảng, tài khoản hỗ trợ và người được cấp quyền đặc biệt. Không xóa họ chỉ vì không có `enrollmentId` của sinh viên; mỗi loại quyền phải có căn cứ riêng.

## 10. Định danh đăng nhập và bảo vệ dữ liệu

Đăng nhập một lần có thể giúp biết tài khoản đang truy cập là ai, nhưng không tự trả lời tài khoản đó được học lớp nào. Liên kết danh tính đăng nhập với `personId` cần được kiểm soát; quyền học phải dựa trên đăng ký hoặc căn cứ được duyệt.

Các nguyên tắc cần đưa vào yêu cầu liên thông:

1. Chỉ gửi dữ liệu cần cho mục đích đã xác định. Cấp quyền lớp thường không cần số giấy tờ tùy thân hoặc địa chỉ gia đình.
2. Khóa khó đoán không thay thế kiểm tra quyền. Biết một `enrollmentId` không cho phép đọc điểm của đăng ký đó.
3. Giới hạn người được xem bảng đối chiếu danh tính và lịch sử sửa ghép.
4. Không đưa dữ liệu cá nhân không cần thiết vào nội dung lỗi hoặc nhật ký hỗ trợ.
5. Có quy trình xử lý ghép nhầm để ngăn tiếp tục lộ dữ liệu, khôi phục liên kết đúng và đánh giá phạm vi ảnh hưởng.
6. Thời gian lưu, ẩn, kết thúc ánh xạ và lưu dấu vết phải theo chính sách của cơ sở và nghĩa vụ áp dụng đã được xác minh.

Bài học không xác lập một thời hạn lưu trữ chung cho mọi cơ sở đào tạo.

## 11. Tiêu chí nghiệm thu mẫu

Các tiêu chí dưới đây dùng đúng bối cảnh An Minh và cần được cơ sở xác nhận trước khi áp dụng thật.

| Mã | Dữ kiện kiểm thử | Kết quả mong đợi |
|---|---|---|
| ID-01 | `STU-150` đổi email, khóa hồ sơ không đổi | Giữ đúng tài khoản đã xác minh và quyền học; không tạo sinh viên mới |
| ID-02 | Hai người trùng họ tên, chưa có ánh xạ đáng tin cậy | Không tự ghép; tạo mục xử lý đối chiếu |
| ID-03 | Gửi lại cùng sự kiện xác nhận `ENR-7001` | Không tăng số đăng ký hoặc thành viên tương ứng |
| ID-04 | Lớp A và B cùng dùng `LMS-840`, khác nhóm | Sinh viên và kết quả vẫn truy về đúng lớp nguồn |
| ID-05 | Mục `WAIT-B` chưa được xác nhận | Không có quyền học chính thức phát sinh từ mục chờ |
| ID-06 | Sinh viên học lại CS101 ở kỳ sau | Lượt mới có khóa riêng; lượt cũ và điểm cũ còn truy vết |
| ID-07 | Phúc khảo đổi điểm lần thi `EXA-301` | Có quyết định điểm mới tham chiếu `EXA-301`, không tạo lần thi giả |
| ID-08 | Công nhận CS101 cho hồ sơ theo học được duyệt | Gắn đúng chương trình và quyết định, không tạo thành viên lớp CS101 |
| ID-09 | Nhận phiên bản xác nhận cũ sau quyết định rút học mới | Không khôi phục quyền trái với quyết định mới |
| ID-10 | Cùng mã hiển thị lớp ở hai cơ sở khác nhau | Không ghép nếu phạm vi cơ sở và khóa nguồn khác nhau |

Ngoài kết quả trên giao diện, bằng chứng nghiệm thu phải cho thấy khóa nguồn, khóa đích, trạng thái, phiên bản đã áp dụng và lý do xử lý khi có ngoại lệ.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Ghép người bằng email hoặc họ tên giống nhau | Thuộc tính có thể đổi hoặc trùng; có nguy cơ cấp nhầm quyền học và gửi kết quả cho người khác | Giữ trạng thái chưa đối chiếu cho đến khi có căn cứ xác minh; dùng khóa đã duyệt, lưu bằng chứng và chủ xử lý |
| Coi mã lớp `N01` là duy nhất ở mọi cơ sở, kỳ và hệ thống | Một tên hiển thị có thể trỏ nhiều đối tượng; dữ liệu bị hợp nhất sai | Đối chiếu phạm vi cơ sở, nơi phát hành, loại đối tượng và khóa nguồn; kiểm tra quan hệ với kỳ/học phần |
| Ghép lượt học bằng `studentId + courseId` | Học lại ở kỳ mới bị lẫn với lượt cũ; điểm mới có thể ghi đè lịch sử | Gắn thành viên/kết quả với đúng `enrollmentId`, lớp/kỳ; kết quả thi phải xác định thêm lần thi và phiên bản quyết định |
| Dùng `lmsCourseId` để phân phối một điểm cho mọi lớp nguồn | Không gian nội dung dùng chung không chứng minh cùng đăng ký hoặc cùng hoạt động đánh giá | Giữ lớp, nhóm và đăng ký nguồn trên ánh xạ; kết quả chưa xác định duy nhất được đối tượng thì chờ đối soát, không ghi chính thức |
| Tạo thành viên học chính thức cho mục chờ hoặc tạo lớp giả để biểu diễn công nhận tín chỉ | Nhầm trạng thái tiếp nhận/công nhận với quyền học; LMS vượt nguồn có thẩm quyền | Đợi quyết định xác nhận đăng ký trước khi cấp quyền; giữ quyết định công nhận riêng và chỉ áp dụng vào yêu cầu chương trình được cho phép |
| Dùng sự kiện mới đến thay cho so phiên bản của đăng ký | Bản xác nhận cũ đến muộn có thể mở lại quyền sau rút học; gửi lặp làm tăng thành viên | So trong phạm vi cùng đăng ký và hợp đồng phiên bản; ghi lý do bỏ qua bản cũ/lặp, tạo lượt mới chỉ từ quyết định đăng ký mới hợp lệ |
| Coi đăng nhập thành công hoặc biết một khóa khó đoán là đủ quyền đọc điểm | Định danh danh tính hoặc bản ghi không chứng minh thẩm quyền thao tác trong lớp | Kiểm tra quyền theo chủ thể, mục đích và ngữ cảnh tại nơi cung cấp dữ liệu; cấp dữ liệu tối thiểu, không đưa hồ sơ nhạy cảm vào lỗi hỗ trợ |

## Bài thực hành

Vẫn tại An Minh, xét các tình huống **độc lập** sau. Không cộng dồn trạng thái giữa các tình huống.

### Bài 1. Học lại bị ghép nhầm

Sinh viên `STU-150` có:

- Lượt cũ `ENR-OLD`, lớp `SEC-CS101-25A`, kỳ `TERM-2025-2`, đã kết thúc.
- Lượt học lại `ENR-NEW`, lớp `SEC-CS101-26A`, kỳ `TERM-2026-1`, đã xác nhận.
- Cả hai lớp cùng học phần `CRS-CS101`.
- Bảng đối chiếu hiện chỉ lưu `studentId + courseId → lmsMembershipId`.

Hãy chỉ ra vì sao bảng đối chiếu chưa đủ và những tham chiếu cần giữ để không ghi điểm lượt mới vào lượt cũ.

### Bài 2. Công nhận tín chỉ không phải quá trình học

Hồ sơ `PE-150-CNTT` dùng `CUR-CNTT-K2026-V2`. Có quyết định công nhận `REC-80` đã duyệt, đáp ứng yêu cầu CS101 và được dùng để xét tiên quyết CS201 theo `AM-HV-2026.2`. Không có đăng ký lớp CS101 tại An Minh cho quyết định này.

Một đề xuất muốn tạo lớp CS101 giả trên LMS và nhập điểm vào một lần thi giả để đồng bộ “đủ dữ liệu”. Có nên thực hiện không? Hãy nêu tham chiếu đúng cần dùng khi xét CS201.

### Bài 3. Hai lớp dùng chung không gian

`SEC-CS101-26A` và `SEC-CS101-26B` cùng dùng `LMS-840`. Sinh viên `STU-150` có `ENR-7001` thuộc lớp A, nhóm `G-A`. LMS gửi một kết quả chỉ kèm `STU-150`, `LMS-840` và điểm.

Kết quả này đã đủ để ghi chính thức vào SIS chưa? Cần bổ sung hoặc đối chiếu thông tin nào?

### Bài 4. Thiết kế chuỗi quyền không bị hồi sinh bởi bản cũ

Đây là hồ sơ độc lập tại An Minh theo `AM-HV-2026.2`. `STU-204` có hồ sơ `PE-204-CNTT` dùng `CUR-CNTT-K2026-V2`; tài khoản LMS đã xác minh là `LUSR-204`. Lớp `SEC-CS101-26C` thuộc `TERM-2026-1`, dùng `LMS-920/G-C`. Hợp đồng của ca này quy định mỗi đăng ký nguồn có một liên kết thành viên tương ứng ở nhóm C; không có quyền xem lớp đặc biệt sau rút học. Mọi quyết định sau đây đã được SIS xác minh và phê duyệt; các mốc hiệu lực theo đúng thứ tự đã nêu.

| Thứ tự nhận | Dữ liệu quyết định nguồn |
|---|---|
| T1 | `E-D1`: `REG-2041` tạo `ENR-2041` phiên bản 1, xác nhận học; thông điệp được gửi lại nguyên vẹn lần hai |
| T2 | `E-D2`: `ENR-2041` phiên bản 2, rút học hợp lệ và chấm dứt quyền học chính thức |
| T3 | `E-D3`: một thông báo khác nhưng vẫn mang quyết định xác nhận `ENR-2041` phiên bản 1 |
| T4 | `E-D4`: sau rút học, SIS tiếp nhận lần đăng ký mới `REG-2042`, kiểm tra lại điều kiện/chỗ và xác nhận `ENR-2042` phiên bản 1 cho cùng lớp |

Yêu cầu: lập bảng sau từng mốc gồm đăng ký, trạng thái quyền, liên kết thành viên cần giữ/tạo và lý do. Đề xuất ít nhất bốn tiêu chí Given–When–Then cho thông điệp lặp, bản cũ khác mã sự kiện, lượt mới và phạm vi dữ liệu trao đổi. Chỉ ra bằng chứng đủ để đóng đối soát; không xóa lượt cũ hoặc dùng một email làm căn cứ.

<details>
<summary>Đáp án gợi ý Bài 1–4</summary>

1. **Bài 1.** Cặp sinh viên và học phần không phân biệt được hai lượt học. Cần giữ `enrollmentId`, lớp và kỳ của từng lượt; ánh xạ thành viên LMS phải gắn với đăng ký nguồn và ngữ cảnh nhóm nếu có. Với điểm thi còn cần định danh lần thi và quyết định điểm. Không sửa liên kết lượt cũ thành lượt mới để tái sử dụng lịch sử.

2. **Bài 2.** Không tạo lớp hoặc lần thi giả. Dùng `REC-80`, hồ sơ `PE-150-CNTT`, yêu cầu CS101 trong `CUR-CNTT-K2026-V2` và căn cứ cho phép dùng kết quả công nhận theo `AM-HV-2026.2`. Việc cấp quyền học CS201 vẫn cần một quyết định đăng ký hợp lệ riêng.

3. **Bài 3.** Chưa đủ nếu chưa có ánh xạ đáng tin cậy xác định duy nhất đăng ký và đối tượng kết quả. Cần đối chiếu lớp A, nhóm `G-A`, `ENR-7001`, hoạt động đánh giá hoặc lần thi tương ứng, cùng phiên bản/trạng thái phê duyệt kết quả theo hợp đồng. Không tự phân phối một điểm đến mọi lớp cùng dùng `LMS-840`.

4. **Bài 4.** Sau T1, chỉ một thành viên học chính thức ứng với `ENR-2041` tại `LMS-920/G-C`; lần gửi lại `E-D1` không thêm đăng ký hoặc liên kết thứ hai. Sau T2, quyền từ `ENR-2041` kết thúc và lịch sử ánh xạ còn truy được, không khóa hay xóa toàn bộ `LUSR-204` chỉ vì rút một lớp. T3 giữ kết quả phiên bản 2 vì mã sự kiện khác không làm quyết định phiên bản 1 mới hơn. T4 tạo liên kết riêng cho `ENR-2042`, không thay khóa nguồn của lịch sử `ENR-2041`; có một quyền học chính thức hiện hành từ đăng ký mới theo dữ kiện được cho.

   Bốn tiêu chí mẫu:
   - **Given** T1 đã áp dụng, **When** nhận lại `E-D1` nguyên vẹn, **Then** phản ánh cùng kết quả, không tăng số đăng ký hoặc thành viên và lưu dấu vết tiếp nhận lặp.
   - **Given** `ENR-2041` đã rút ở phiên bản 2, **When** nhận `E-D3` phiên bản 1, **Then** không mở lại quyền; lý do đối soát chỉ rõ cùng khóa đăng ký nhưng phiên bản cũ.
   - **Given** lịch sử `ENR-2041` đã kết thúc và có quyết định T4 hợp lệ, **When** liên thông `ENR-2042`, **Then** tạo liên kết riêng đúng nhóm C, giữ nguyên lịch sử lượt trước và không coi phiên bản 1 của khóa mới là bản cũ của khóa trước.
   - **Given** kiểm tra quyền học của `LUSR-204`, **When** trao đổi dữ liệu cho LMS, **Then** chỉ dùng khóa/căn cứ cần cho đúng lớp, nhóm và đăng ký, không gửi mật khẩu hoặc hồ sơ nhân thân không cần thiết; biết khóa thành viên không tự cho quyền đọc điểm.

   Bằng chứng đóng gồm các quyết định và thứ tự phiên bản trên từng đăng ký, ánh xạ người/lớp/nhóm đã duyệt, khóa thành viên cũ/mới và hiệu lực riêng, kết quả đối soát quyền thực tế sau T4, lý do không áp dụng T3 và người/thời điểm xác minh. Chỉ so “cuối cùng có một người trong lớp” không chứng minh không ghép sai lượt.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao không cần ép khóa nội bộ SIS và LMS giống nhau để đạt định danh dùng chung?
2. Phạm vi cơ sở và nơi phát hành giải quyết vấn đề gì khi hai lớp có cùng mã hiển thị?
3. Vì sao một người có thể cần nhiều `programEnrollmentId` dù chỉ có một hồ sơ sinh viên?
4. Một `eventId` mới có luôn yêu cầu tạo `enrollmentId` hoặc thành viên mới không? Vì sao?
5. Cùng một khóa học LMS có đủ để xác định lớp nguồn và lần thi nhận điểm không?
6. Đăng nhập một lần thành công chứng minh được điều gì, và không chứng minh được điều gì về quyền học?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Hai hệ thống có thể giữ mô hình và khóa riêng nếu bảng đối chiếu đã xác minh cùng tham chiếu đúng đối tượng, loại quan hệ và hiệu lực. Ép một khóa giống nhau không tự sửa được ánh xạ sai.
2. Chúng tách hai đối tượng do hai nguồn phát hành hoặc thuộc hai cơ sở, kỳ, loại quan hệ khác nhau. Mã hiển thị trùng không được dùng để hợp nhất; phải kiểm tra đầy đủ phạm vi của khóa và tham chiếu.
3. Một sinh viên có thể theo học nhiều chương trình với yêu cầu và phiên bản khác nhau. Tách hồ sơ theo học giúp công nhận tín chỉ hoặc điều kiện của chương trình A không tự lan sang B.
4. Không. Sự kiện thông báo và quan hệ đăng ký có vòng đời khác nhau; thông báo khác có thể vẫn mang cùng quyết định hoặc bản cũ. Chỉ quyết định đăng ký mới được tiếp nhận hợp lệ mới là căn cứ tạo lượt mới theo chính sách.
5. Không khi nhiều lớp dùng chung không gian hoặc lớp có nhiều không gian hỗ trợ. Kết quả phải nối tới đăng ký nguồn, nhóm, hoạt động/lần thi và phiên bản quyết định đủ căn cứ; thiếu thì chờ đối soát, không rải điểm.
6. Nó cung cấp bằng chứng về danh tính tài khoản trong phạm vi cơ chế đăng nhập được xác minh. Nó không tự chứng minh có đăng ký được xác nhận, đúng lớp/nhóm hoặc có quyền đọc điểm; các quyền đó cần căn cứ và kiểm tra riêng.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Mỗi khóa liên thông có cơ sở, nơi phát hành, loại đối tượng và phạm vi duy nhất được mô tả.
- [ ] Khóa ổn định không bị đổi theo email/tên hiển thị hoặc cấp lại cho đối tượng khác.
- [ ] Phân biệt cá nhân, hồ sơ sinh viên và hồ sơ theo học từng chương trình, giữ căn cứ phiên bản áp dụng.
- [ ] Lớp học phần truy được về học phần, kỳ, lịch và quyết định nguồn đúng phạm vi.
- [ ] Ánh xạ người, lớp và nhóm có căn cứ xác minh; thiếu hoặc xung đột không bị ghép đoán.
- [ ] Mục chờ, giữ chỗ và đăng ký xác nhận có tác động quyền khác nhau theo chính sách được duyệt.
- [ ] Lượt học lại có khóa riêng và lịch sử; lần thi hoặc phúc khảo không tự tạo lượt học giả.
- [ ] Quyết định công nhận tín chỉ gắn đúng yêu cầu chương trình, không tạo lớp hoặc lần thi giả.
- [ ] Gửi lặp không tăng đăng ký/thành viên; bản cũ không mở lại quyền đã kết thúc theo phiên bản mới.
- [ ] Đối soát theo từng định danh, lớp, nhóm và quyền thực tế, không chỉ khớp tổng số thành viên.
- [ ] Kiểm tra danh tính đăng nhập tách khỏi quyền học/đọc điểm; dữ liệu và lỗi hỗ trợ giới hạn theo nhiệm vụ.
- [ ] Sửa ghép giữ lịch sử, người/căn cứ xử lý và xác minh lại quyền/kết quả bị ảnh hưởng trước khi đóng.

## 13. Kết luận

Định danh liên thông tốt giữ được ba điều: **đúng đối tượng, đúng ngữ cảnh và đúng lịch sử**.

Để làm được điều đó, cần phân biệt học phần với lớp học phần, kỳ với khóa tuyển sinh, lần đăng ký với đăng ký có hiệu lực, lượt học với lần thi. Sau đó mới xác định nguồn có thẩm quyền, khóa ổn định, bảng đối chiếu và cách xử lý ngoại lệ. Khi một liên kết chưa đủ chắc chắn, giữ bản ghi chờ xác minh tốt hơn là tạo một liên kết sai rồi để nó tiếp tục lan sang quyền học và điểm.

## Tài liệu tham khảo

Các chuẩn dưới đây giúp tra cách biểu diễn và giới hạn của dữ liệu liên thông; không xác lập các giả định `AM-HV-2026.2` thành chính sách chung. Hợp đồng trường dữ liệu trong bài là minh họa nghiệp vụ, không phải tuyên bố tuân thủ đầy đủ OneRoster hoặc LTI; khi áp dụng chuẩn phải đối chiếu đúng phiên bản, hồ sơ triển khai và thỏa thuận của các bên.

1. **1EdTech, OneRoster Rostering Service 1.2 — Information Model.** Tra các lớp dữ liệu User, Course, Class, Enrollment, AcademicSession và định danh/tham chiếu `sourcedId` để phân biệt người, học phần, lớp, kỳ và quan hệ thành viên; không đồng nhất một Enrollment của chuẩn với toàn bộ quy trình duyệt đăng ký giả định của SIS. [Mô hình thông tin chính thức](https://standards.1edtech.org/oneroster/specifications/standards/v1p2/services/rostering/im).
2. **1EdTech, Learning Tools Interoperability Core Specification 1.3.** Tra phạm vi định danh người dùng `sub` theo bên phát hành `iss`, ngữ cảnh và vai trò để phân biệt danh tính mở công cụ với khóa hồ sơ theo học tại SIS; thông tin mở công cụ không thay quyết định đăng ký có thẩm quyền. [Đặc tả LTI Core chính thức](https://www.imsglobal.org/spec/lti/v1p3).
3. **W3C, PROV-Overview.** Tra bản đồ tài liệu về nguồn gốc dữ liệu, thực thể, hoạt động, chủ thể chịu trách nhiệm và quan hệ phiên bản để tổ chức dấu vết xác minh/sửa ánh xạ; đây là tài liệu định hướng mô hình, không cấp thẩm quyền học vụ hoặc quy định thời hạn lưu trữ. [Tổng quan chính thức của W3C](https://www.w3.org/TR/prov-overview/).


