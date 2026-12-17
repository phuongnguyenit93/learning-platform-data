# Định danh lớp học phần trong từng kỳ học

> **Trọng tâm bài học:** Định danh đúng một lần mở lớp trong phạm vi cơ sở đào tạo và kỳ học, rồi nối riêng từng lần đăng ký, lần thi và quyết định công nhận tín chỉ. **Nguyên tắc cốt lõi:** Giữ danh tính lớp ổn định khi chỉ đổi thuộc tính, nhưng tạo danh tính mới cho đợt mở học mới; quyền đăng ký luôn được kiểm chứng theo chương trình của người học và phiên bản chính sách áp dụng.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt học phần trong danh mục với lớp học phần được mở ở một kỳ học cụ thể.
- Xác định phạm vi duy nhất của mã lớp, mã kỳ học và định danh nội bộ.
- Nối đúng lớp học phần với chương trình áp dụng cho từng khóa, lần đăng ký và lần thi.
- Quyết định khi nào sửa thông tin của lớp hiện có, khi nào phải tạo lớp mới.
- Kiểm chứng mô hình bằng các tình huống trùng lịch, tranh suất cuối, danh sách chờ, học lại, phúc khảo và công nhận tín chỉ.

Bài thuộc nghiệp vụ quản lý đào tạo, tập trung vào danh tính và quan hệ của lớp học phần. Các ví dụ dưới đây là dữ liệu giả định để phân tích, không phải quy chế chung của các cơ sở đào tạo.

## 1. Lớp học phần nằm ở đâu trong hoạt động đào tạo?

Sau tuyển sinh và nhập học, người học thuộc một khóa và được áp dụng một chương trình đào tạo cụ thể. Từ chương trình đó, cơ sở đào tạo lập kế hoạch giảng dạy cho từng kỳ, mở các lớp học phần, cho đăng ký, xếp lịch, tổ chức đánh giá và ghi nhận kết quả. Dữ liệu này tiếp tục được dùng để tính học phí, kiểm tra tiến độ và xét tốt nghiệp.

Một học phần như **Cơ sở dữ liệu** có thể tồn tại trong danh mục nhiều năm. Trong một kỳ, cơ sở đào tạo có thể mở ba lớp của học phần này. Kỳ sau, dù vẫn dùng các mã lớp quen thuộc như 01, 02, 03, đó là các đợt tổ chức mới, có danh sách người học và kết quả riêng.

Nếu định danh lớp chỉ bằng tên học phần hoặc mã nhóm, hệ thống có thể:

- Đưa người đăng ký kỳ sau vào danh sách kỳ trước.
- Gộp nhầm học phí và điểm của hai lần học.
- Chuyển lịch của cả hai lớp khi chỉ muốn sửa một lớp.
- Dùng kết quả phúc khảo của lần thi cũ để cập nhật một lần học mới.
- Coi một quyết định công nhận tín chỉ là kết quả học ở một lớp chưa từng tồn tại.

Vì vậy, định danh lớp học phần là điểm nối nghiệp vụ giữa kế hoạch mở lớp và hồ sơ học tập, không chỉ là một chuỗi mã để hiển thị.

## 2. Phân biệt các đối tượng cốt lõi

| Đối tượng | Ý nghĩa nghiệp vụ | Ví dụ |
|---|---|---|
| Học phần | Đơn vị kiến thức trong danh mục của cơ sở đào tạo | CSD201, Cơ sở dữ liệu |
| Phiên bản học phần | Đặc tả được phê duyệt của học phần: nội dung, khối lượng, cách đánh giá theo phạm vi áp dụng | CSD201 phiên bản 2025.1 |
| Chương trình áp dụng cho khóa | Cấu trúc và yêu cầu học tập được gán cho một khóa hoặc nhóm người học | CT-CNTT-K2025, phiên bản 1.1 |
| Kỳ học | Một khoảng tổ chức đào tạo được định danh trong lịch học vụ của cơ sở | HK1, năm học 2027–2028 |
| Lớp học phần | Một đơn vị được mở để người học đăng ký học một học phần trong một kỳ xác định | CSD201 nhóm 01 ở HK1 năm học 2027–2028 |
| Lần đăng ký | Một hồ sơ tham gia của một người học đối với một lớp học phần | Sinh viên S001 đăng ký lớp SEC-A |
| Lần thi | Một lần người học tham gia đánh giá trong một đợt thi cụ thể | S001 thi kết thúc học phần đợt chính của lần đăng ký REG-A |
| Kết quả học tập | Kết quả được ghi nhận theo quy tắc áp dụng, có thể tổng hợp từ nhiều thành phần đánh giá | Kết quả cuối cùng của REG-A sau phúc khảo |

**Lớp hành chính** gắn với quản lý khóa, ngành hoặc cố vấn học tập không thay thế lớp học phần. Người học cùng lớp hành chính có thể đăng ký các lớp học phần khác nhau.

**Khóa học** cũng không phải kỳ học: K2025 có thể theo học qua nhiều kỳ. Một lớp học phần có thể tiếp nhận người học từ nhiều khóa nếu chính sách cho phép.

### Quan hệ cần giữ rõ

```mermaid
flowchart TD
    I[Cơ sở đào tạo] --> T[Kỳ học]
    I --> C[Học phần và phiên bản]
    T --> S[Lớp học phần]
    C --> S
    P[Chương trình áp dụng cho khóa] --> R[Yêu cầu và quy tắc tương đương]
    R -. kiểm tra điều kiện đăng ký .-> G[Lần đăng ký]
    U[Người học] --> G
    S --> G
    G --> A[Lần thi hoặc thành phần đánh giá]
    A --> K[Kết quả và lịch sử điều chỉnh]
```

Sơ đồ thể hiện các quan hệ phục vụ bài học, không quy định rằng mọi thành phần điểm đều phải có một lần thi.

## 3. Bộ dữ liệu xuyên suốt và phạm vi chính sách

Giả sử cơ sở đào tạo **Học viện An Minh**, mã **AM**, dùng những dữ liệu sau:

| Thành phần | Dữ liệu giả định |
|---|---|
| Kỳ học thứ nhất | `TERM-AM-2728-1`, HK1 năm học 2027–2028 |
| Kỳ học năm sau | `TERM-AM-2829-1`, HK1 năm học 2028–2029 |
| Học phần đang xét | `COURSE-AM-CSD201`, mã CSD201, Cơ sở dữ liệu |
| Phiên bản học phần | `CSD201-2025.1`, 3 tín chỉ |
| Chương trình của khóa K2025 | `CT-CNTT-K2025@1.1` |
| Chương trình của khóa K2026 | `CT-CNTT-K2026@1.0` |
| Chính sách áp dụng trong ví dụ | `AM-HV-2027.1`, được giả định áp dụng cho kỳ `TERM-AM-2728-1` và các nhóm người học được nêu |
| Lớp học phần đang xét | `SEC-AM-1001`, CSD201 nhóm 01, kỳ `TERM-AM-2728-1` |

Trong ví dụ, quyết định áp dụng `AM-HV-2027.1` quy định:

1. CSD201 trong chương trình K2025 cần hoàn thành CSD101 trước khi đăng ký. Một kết quả công nhận tương đương CSD101 có hiệu lực cũng được dùng để kiểm tra điều kiện này.
2. CSD201 trong chương trình K2026 cần hoàn thành CSD101 và MAT102.
3. Mỗi người học chỉ có một lần đăng ký đang hiệu lực cho cùng học phần hoặc nhóm học phần tương đương trong cùng kỳ.
4. Đăng ký không được xung đột các buổi học bắt buộc theo lịch hiện hành. Ngoại lệ chỉ có hiệu lực khi được người có thẩm quyền phê duyệt.
5. Lớp SEC-AM-1001 có 30 suất. Đăng ký đã xác nhận chiếm suất; yêu cầu đang chờ và danh sách chờ không chiếm suất.
6. Hết suất thì đưa yêu cầu đủ điều kiện vào danh sách chờ. Khi cấp suất từ danh sách chờ phải kiểm tra lại các điều kiện còn hiệu lực.
7. Hủy đăng ký rồi đăng ký lại tạo một lần đăng ký mới, có liên kết với lần trước. Điều kiện và nghĩa vụ tài chính được xét theo chính sách áp dụng tại sự kiện tương ứng.
8. Quy tắc chọn kết quả dùng cho tiến độ, điểm trung bình và tốt nghiệp được xác định bởi chính sách của người học; không mặc định luôn lấy điểm cao nhất hoặc điểm mới nhất.

Các quy tắc này chỉ phục vụ tình huống giả định của AM. Khi khảo sát cơ sở khác, phải thay bằng quy định của cơ sở đó cùng phiên bản, thời gian hiệu lực, đối tượng áp dụng và cơ chế chuyển tiếp. Không suy ra điều kiện đăng ký chỉ từ mã CSD201.

## 4. Thiết kế ba lớp định danh

### 4.1. Định danh nội bộ ổn định

Mỗi lớp học phần có một `sectionId` không đổi trong vòng đời của nó, ví dụ `SEC-AM-1001`. Trong hệ thống thực, định danh có thể được sinh theo nhiều cách; điều quan trọng về nghiệp vụ là:

- Chỉ đại diện cho một lớp học phần.
- Không bị tái sử dụng sau khi hủy lớp.
- Được lần đăng ký, lịch học, phân công giảng dạy và hồ sơ liên quan tham chiếu trực tiếp.
- Không phụ thuộc vào tên giảng viên, phòng học hoặc chuỗi mã có thể được điều chỉnh.

Không dùng số dòng trong bảng tính, vị trí trên màn hình hoặc tên hiển thị làm định danh ổn định.

Nếu hệ thống phục vụ nhiều cơ sở đào tạo, phải làm rõ `sectionId` duy nhất toàn hệ thống hay chỉ duy nhất trong một cơ sở. Trường hợp thứ hai, tham chiếu phải mang cả `institutionId` và `sectionId`, đồng thời ngăn việc nối hồ sơ giữa hai cơ sở.

### 4.2. Khóa nghiệp vụ để nhận diện và chống mở trùng

Trong ví dụ AM, khóa nghiệp vụ của lớp học phần được quy định là:

```text
(cơ sở đào tạo, kỳ học, học phần, mã nhóm lớp)
```

Ví dụ:

```text
(AM, TERM-AM-2728-1, COURSE-AM-CSD201, 01)
```

Khóa này cho phép nhóm 01 của CSD201 xuất hiện lại ở một kỳ khác mà không trùng danh tính.

| sectionId | Cơ sở | Kỳ học | Học phần | Nhóm | Kết luận |
|---|---|---|---|---|---|
| SEC-AM-1001 | AM | TERM-AM-2728-1 | CSD201 | 01 | Lớp đang xét |
| SEC-AM-1002 | AM | TERM-AM-2728-1 | CSD201 | 02 | Lớp khác trong cùng kỳ |
| SEC-AM-2001 | AM | TERM-AM-2829-1 | CSD201 | 01 | Lớp mới của năm sau |
| SEC-BM-1001 | BM | TERM-BM-2728-1 | CSD201 | 01 | Lớp của cơ sở khác, dù mã hiển thị giống |

Mã CSD201 của BM chỉ là mã cục bộ trong ví dụ; không có nghĩa học phần đó tương đương CSD201 của AM.

Khóa trên là một lựa chọn nghiệp vụ của AM, không phải công thức bắt buộc cho mọi cơ sở. Nếu AM cho phép hai nhóm 01 của cùng học phần, cùng kỳ ở hai cơ sở học tập khác nhau, phải:

- Đưa cơ sở học tập vào phạm vi khóa; hoặc
- Quy định mã nhóm duy nhất trên toàn cơ sở đào tạo.

Không thêm một trường vào khóa chỉ để vượt lỗi trùng dữ liệu khi chưa xác nhận rằng trường đó thực sự phân biệt hai lớp. Đặc biệt, cần thống nhất liệu thay cơ sở học tập là chuyển địa điểm của lớp cũ hay thành lập lớp mới.

### 4.3. Mã hiển thị cho người sử dụng

Mã hiển thị có thể là:

```text
AM-2728-HK1-CSD201-01
```

Mã này giúp cán bộ và người học nhận ra lớp. Tuy nhiên, không nên buộc mọi nghiệp vụ phải tách chuỗi mã để lấy kỳ học hoặc học phần.

Một hồ sơ lớp nên giữ các tham chiếu riêng:

```text
sectionId: SEC-AM-1001
institutionId: AM
termId: TERM-AM-2728-1
courseId: COURSE-AM-CSD201
courseVersionId: CSD201-2025.1
sectionNumber: "01"
displayCode: AM-2728-HK1-CSD201-01
```

Giữ `"01"` như mã thay vì tự chuyển thành số `1` nếu quy ước cơ sở phân biệt hoặc cần bảo toàn số 0 đầu. Việc chuẩn hóa khoảng trắng, chữ hoa và ký tự phải được quy định trước khi kiểm tra trùng.

Khi đổi quy ước hiển thị, giữ nguyên `sectionId`. Nếu cần tra cứu bằng mã cũ, lưu bí danh kèm thời gian hiệu lực; không tạo một lớp mới chỉ vì đổi mẫu mã.

## 5. Định danh kỳ học trước khi định danh lớp

Nhãn **HK1** không đủ xác định một kỳ. Ngay cả **HK1 năm 2027** cũng dễ gây hiểu khác nhau: năm dương lịch hay năm bắt đầu năm học?

Hồ sơ kỳ học cần làm rõ:

| Thông tin | Mục đích |
|---|---|
| Định danh kỳ học | Điểm tham chiếu ổn định của mọi lớp trong kỳ |
| Cơ sở đào tạo sở hữu | Phạm vi quản lý và quy định |
| Mã kỳ theo quy ước cơ sở | Tra cứu, tích hợp, công bố |
| Năm học và thứ tự hoặc loại kỳ | Phân biệt kỳ chính, hè, kỳ bổ sung |
| Khoảng thời gian giảng dạy | Lập kế hoạch và đối chiếu lịch |
| Các mốc đăng ký, điều chỉnh, đánh giá | Điều khiển nghiệp vụ theo đợt |
| Quan hệ kỳ chính và đợt học nhỏ nếu có | Tránh coi hai đợt học ngắn là cùng một lớp |
| Trạng thái và lịch sử điều chỉnh | Giữ dấu vết khi thay mốc thời gian |

Mốc đăng ký và ngày giảng dạy là thuộc tính có thể đổi, không nên là thành phần duy nhất tạo danh tính kỳ. Cùng ngày bắt đầu cũng không chứng minh hai kỳ là một.

Nếu cơ sở tổ chức một kỳ chung cho nhiều cơ sở học tập nhưng lịch chi tiết khác nhau, cần mô hình hóa lịch hoặc đợt học tương ứng. Không tự tạo thêm kỳ chỉ vì một lớp bắt đầu muộn hơn.

## 6. Liên kết với chương trình áp dụng cho từng khóa

Một lớp CSD201 có thể chứa người học K2025 và K2026. Điều kiện đăng ký của hai người không nhất thiết giống nhau.

| Người học | Chương trình đang áp dụng | Dữ liệu đã có | Kết quả kiểm tra điều kiện tiên quyết trong ví dụ |
|---|---|---|---|
| S001, K2025 | CT-CNTT-K2025@1.1 | Đã hoàn thành CSD101 | Đạt điều kiện tiên quyết |
| S002, K2026 | CT-CNTT-K2026@1.0 | Đã hoàn thành CSD101, chưa hoàn thành MAT102 | Chưa đạt điều kiện tiên quyết |
| S003, K2025 | CT-CNTT-K2025@1.1 | Có quyết định công nhận tín chỉ tương đương CSD101 còn hiệu lực | Đạt điều kiện tiên quyết nếu quyết định đúng phạm vi |

Đạt điều kiện tiên quyết chưa có nghĩa đăng ký chắc chắn được chấp nhận: vẫn phải kiểm tra cửa sổ đăng ký, trùng lịch, suất, đăng ký trùng và các điều kiện khác trong chính sách.

Khi nhận đăng ký, cần biết tối thiểu:

1. Hồ sơ chương trình nào đang áp dụng cho người học tại thời điểm xét.
2. Học phần và phiên bản mà lớp thực sự giảng dạy.
3. Học phần đó đáp ứng yêu cầu nào trong chương trình của người học.
4. Quyết định tương đương hoặc thay thế nào cho phép sử dụng kết quả.
5. Phiên bản chính sách, dữ liệu đầu vào và ngoại lệ đã dùng để quyết định.

Không gán duy nhất một khóa tuyển sinh lên lớp rồi dùng nó để suy mọi điều kiện của người học. Nếu lớp chỉ dành cho K2025, đó là một **hạn chế đối tượng đăng ký** được công bố và kiểm tra, không phải bản thân định danh của lớp.

Cũng không sửa phiên bản học phần của lớp cũ để phù hợp với chương trình mới sau này. Việc công nhận kết quả lớp cũ cho một chương trình khác cần một quan hệ tương đương hoặc quyết định được phê duyệt.

## 7. Các tham chiếu tối thiểu cần phân tích

Bảng dưới là mô hình khái niệm để kiểm tra nghiệp vụ, không phải yêu cầu bắt buộc về tên bảng dữ liệu.

| Hồ sơ | Định danh riêng | Tham chiếu quan trọng |
|---|---|---|
| Kỳ học | termId | Cơ sở đào tạo |
| Lớp học phần | sectionId | Cơ sở, kỳ, học phần, phiên bản học phần |
| Lịch lớp hoặc buổi học | scheduleId hoặc meetingId | Lớp, phiên bản lịch, khoảng thời gian, địa điểm |
| Phân công giảng dạy | assignmentId | Lớp, giảng viên, vai trò, hiệu lực |
| Lần đăng ký | registrationId | Người học, lớp, trạng thái, thời điểm, lần trước nếu có |
| Yêu cầu danh sách chờ | waitlistEntryId | Người học, lớp đích, thứ tự hoặc ưu tiên, hiệu lực |
| Đợt thi | examEventId | Phạm vi tổ chức thi, kế hoạch và các lớp liên quan |
| Lần thi của người học | examAttemptId | Người học, đợt thi, lần đăng ký hoặc quyền dự thi hợp lệ |
| Hồ sơ phúc khảo | appealId | Đúng lần thi hoặc thành phần đánh giá và kết quả bị đề nghị xem xét |
| Quyết định công nhận tín chỉ | recognitionId | Người học, nguồn kết quả, yêu cầu chương trình được công nhận, hiệu lực |

Một đợt thi có thể phục vụ nhiều lớp. Vì vậy, không dùng `examEventId` để thay cho `sectionId`. Tương tự, số thứ tự lần thi như 1 hoặc 2 chỉ có nghĩa trong một phạm vi đã định, không thể làm định danh duy nhất cho mọi lần thi của người học.

Nếu chính sách cho phép thi cải thiện không cần đăng ký học lại, phải mô hình hóa quyền dự thi và nguồn kết quả theo quy định đó. Không tự tạo lần đăng ký học giả để lấp một tham chiếu bắt buộc.

## 8. Thay đổi nào giữ nguyên lớp, thay đổi nào tạo lớp mới?

Nguyên tắc đánh giá: **sau thay đổi, còn là cùng một đơn vị mở học đã được phê duyệt, cùng phạm vi kỳ và học phần hay không?**

| Sự kiện | Xử lý trong mô hình ví dụ | Dấu vết cần giữ |
|---|---|---|
| Sửa lỗi tên hiển thị | Giữ sectionId | Giá trị cũ, mới, người sửa |
| Đổi giảng viên hoặc phòng | Giữ sectionId | Phân công hoặc lịch có phiên bản và hiệu lực |
| Tăng sức chứa từ 30 lên 35 | Giữ sectionId nếu được phê duyệt | Quyết định tăng, thời điểm và căn cứ |
| Đổi mã nhóm do sửa nhầm | Giữ sectionId nếu vẫn cùng lớp | Kiểm tra trùng khóa, bí danh và lịch sử |
| Mở nhóm 02 bên cạnh nhóm 01 | Tạo sectionId mới | Quyết định mở lớp và phạm vi tuyển người học |
| Mở lại CSD201 nhóm 01 vào kỳ năm sau | Tạo sectionId mới | Liên hệ kế hoạch cũ nếu cần, không sao chép đăng ký và điểm |
| Chuyển kế hoạch từ kỳ này sang kỳ khác trước khi có đăng ký | Theo quy trình hủy hoặc thay thế kế hoạch của cơ sở | Không âm thầm sửa kỳ của một lớp đã công bố |
| Hủy lớp rồi mở lớp thay thế | Tạo hoặc khôi phục theo quyết định nghiệp vụ rõ ràng | Lớp bị hủy, lớp thay thế, lý do và xử lý người học |
| Tách một lớp đông thành hai lớp | Tạo lớp đích mới theo quyết định | Quan hệ nguồn–đích, chuyển đăng ký, lịch và học phí |
| Gộp hai lớp | Giữ rõ danh tính các lớp nguồn và lớp đích | Trạng thái ngừng nhận, chuyển người học, hồ sơ lịch sử |

Không thể chỉ nhìn trạng thái **Đã hủy** để quyết định lần mở lại có dùng ID cũ hay không. Nếu hủy do thao tác nhầm và được phê duyệt khôi phục đúng lớp ban đầu, có thể giữ ID. Nếu hình thành một đơn vị mở học mới, cần ID mới. Cơ sở phải xác định thẩm quyền và điều kiện cho hai trường hợp.

### Không chuyển kỳ của lớp đã phát sinh giao dịch một cách âm thầm

Giả sử SEC-AM-1001 đã có đăng ký, khoản học phí và lịch thi. Sửa `termId` sang năm học sau làm các hồ sơ cũ có vẻ như phát sinh trong kỳ mới. Cách xử lý cần một nghiệp vụ thay thế hoặc chuyển có kiểm soát:

- Ghi nhận quyết định hoãn hoặc hủy lớp nguồn.
- Xác định lớp đích và chính sách áp dụng cho kỳ đích.
- Kiểm tra lại quyền học, lịch, suất và nghĩa vụ tài chính.
- Lưu quan hệ các đăng ký nguồn–đích theo quy tắc chuyển lớp của cơ sở.
- Bảo toàn hồ sơ nguồn để tra cứu.

Việc sửa nhầm dữ liệu lịch sử cũng cần quy trình hiệu chỉnh có dấu vết, không dùng thao tác đổi kỳ hàng loạt như cách thay thế nghiệp vụ.

## 9. Lớp có nhiều nhóm thành phần và lớp học chung

### 9.1. Một lớp có lý thuyết và thực hành

Có cơ sở coi lớp học phần là một đơn vị đăng ký bao gồm lịch lý thuyết và một nhóm thực hành được chọn. Nơi khác cho đăng ký riêng các thành phần có ràng buộc đi kèm.

Cần hỏi rõ:

- Người học đăng ký lớp nào và chọn thêm thành phần nào?
- Sức chứa được kiểm soát ở lớp tổng, ở nhóm thực hành hay đồng thời cả hai?
- Đổi nhóm thực hành có phải đổi lần đăng ký lớp tổng không?
- Điểm và học phí gắn với lớp tổng hay từng thành phần?

Theo một phương án giả định, SEC-AM-1001 là lớp đăng ký chính; LAB-A và LAB-B có định danh nhóm thành phần riêng dưới lớp đó. Hai người cùng `sectionId` vẫn có thể khác nhóm thực hành. Kiểm tra trùng lịch phải dùng cả các buổi bắt buộc của nhóm đã chọn, không chỉ lịch lý thuyết.

Không áp đặt phương án này cho cơ sở tổ chức thực hành như một lớp đăng ký độc lập.

### 9.2. Nhiều lớp cùng dùng một hoạt động giảng dạy

Một giảng viên có thể dạy chung người học của hai mã học phần hoặc hai chương trình trong cùng phòng. Trùng giờ, phòng và giảng viên chưa đủ chứng minh đó là một lớp duy nhất.

Có thể cần phân biệt:

- **Lớp đăng ký**: đơn vị mà người học ghi danh, chịu quy tắc học phần và học phí.
- **Nhóm giảng dạy chung**: đơn vị tập hợp người học để tổ chức một hoặc nhiều buổi.
- **Sức chứa dùng chung**: giới hạn tài nguyên phải kiểm tra trên tổng người tham gia.

Nếu hai lớp dùng chung 30 chỗ, không được cho mỗi lớp nhận 30 người chỉ vì có hai `sectionId`. Quy tắc cấp suất phải xét đúng nhóm sức chứa chung. Ngược lại, gộp thành một ID duy nhất có thể làm mất sự khác biệt về học phần và kết quả đầu ra.

## 10. Kiểm chứng định danh bằng các tình huống học vụ

### 10.1. Điều kiện tiên quyết khác nhau giữa hai khóa

S001 và S002 cùng chọn SEC-AM-1001. S001 thuộc K2025, S002 thuộc K2026. Cả hai đã hoàn thành CSD101 nhưng S002 chưa hoàn thành MAT102.

Theo bộ chính sách giả định:

- S001 đạt điều kiện tiên quyết.
- S002 chưa đạt vì chương trình K2026 còn yêu cầu MAT102.
- Không tạo hai ID lớp chỉ để biểu diễn hai quyết định khác nhau.
- Hồ sơ quyết định cần ghi chương trình và phiên bản chính sách đã dùng cho từng người.

Sai lầm cần tránh là lấy danh sách điều kiện tiên quyết từ lần đăng ký đầu tiên rồi dùng cho tất cả người còn lại.

### 10.2. Trùng lịch sau khi sửa thời khóa biểu

S001 đã có REG-A ở SEC-AM-1001 và một đăng ký khác ở SEC-AM-1100. Khi sửa lịch SEC-AM-1001, hai lớp phát sinh buổi bắt buộc giao nhau.

SEC-AM-1001 vẫn là lớp cũ, nhưng lịch có phiên bản mới. Cần:

1. Xác định những đăng ký chịu ảnh hưởng qua `sectionId`.
2. So sánh các buổi thực tế, gồm tuần học, ngày, giờ và thành phần bắt buộc. Cùng “tiết thứ ba” nhưng khác ngày hoặc không trùng tuần chưa chắc xung đột.
3. Áp dụng quy trình xử lý xung đột và ngoại lệ của AM.
4. Giữ kết quả kiểm tra theo lịch và chính sách đã dùng.

Không chỉ đổi mã lớp để làm mất cảnh báo. Cũng không mặc định mọi đăng ký cũ đều còn hợp lệ sau thay đổi lịch.

### 10.3. Hai người tranh suất cuối

SEC-AM-1001 có sức chứa 30, đang có 29 đăng ký xác nhận. S004 và S005 đồng thời gửi hai yêu cầu hợp lệ.

Kết quả đúng phải bảo đảm:

- Chỉ một yêu cầu được xác nhận nếu chưa có thay đổi nào khác về suất.
- Yêu cầu còn lại vào danh sách chờ theo AM-HV-2027.1.
- Số đăng ký chiếm suất không vượt 30.
- Gửi lại cùng một yêu cầu do mất kết nối không tạo thêm đăng ký hoặc thêm vị trí chờ.

Việc kiểm tra “còn 1 suất” và xác nhận chiếm suất phải được thực hiện như một quyết định nhất quán trên đúng lớp hoặc nhóm sức chứa. Hai màn hình cùng hiển thị còn chỗ không phải căn cứ để nhận cả hai.

Mã yêu cầu chống gửi lặp chỉ giúp phân biệt lần gửi của cùng thao tác; vẫn phải có ràng buộc nghiệp vụ về đăng ký đang hiệu lực cho người học, học phần tương đương và kỳ học.

### 10.4. Danh sách chờ thuộc đúng lớp đích

S005 chờ ở SEC-AM-1001 nhóm 01 không có nghĩa tự động chờ ở SEC-AM-1002 nhóm 02. Nếu AM cho phép chờ bất kỳ lớp nào của cùng học phần, phải mô hình hóa một yêu cầu có tập lớp chấp nhận được, không sao chép mù cùng một người vào nhiều hàng chờ.

Khi có suất:

- Kiểm tra yêu cầu chờ còn hiệu lực và người học còn muốn nhận suất.
- Xét thứ tự hoặc ưu tiên theo chính sách đã công bố.
- Kiểm tra lại chương trình áp dụng, điều kiện tiên quyết, trùng lịch, đăng ký trùng và suất.
- Thực hiện cấp suất cùng việc xác nhận đăng ký theo cơ chế nhất quán.
- Đóng hoặc cập nhật yêu cầu chờ đã được đáp ứng để tránh cấp suất lần nữa.

Nếu có lời mời nhận suất với hạn chót, cần định danh lời mời và xác định rõ lời mời có giữ chỗ hay không. Không ngầm coi mọi người trong danh sách chờ là đang chiếm suất.

### 10.5. Học lại và đăng ký lại

Giả sử S001 có REG-A tại SEC-AM-1001 trong kỳ TERM-AM-2728-1 nhưng kết quả chưa đạt. Năm sau, S001 học lại cùng học phần:

```text
REG-A -> SEC-AM-1001 -> TERM-AM-2728-1
REG-B -> SEC-AM-2001 -> TERM-AM-2829-1
```

REG-B là lần đăng ký mới; SEC-AM-2001 là lớp mới. Không ghi đè REG-A hoặc đổi kỳ của SEC-AM-1001 để biểu diễn học lại.

Nếu S001 hủy REG-A rồi đăng ký lại đúng SEC-AM-1001 trong cùng kỳ, theo chính sách ví dụ sẽ tạo REG-C liên kết REG-A. Hai lần đăng ký có thể trỏ cùng một lớp nhưng khác sự kiện, trạng thái và hậu quả tài chính. Kiểm tra một đăng ký đang hiệu lực phải xét đúng trạng thái, không cấm mọi hồ sơ lịch sử trùng cặp người học–lớp.

Khi xét tiến độ hoặc tốt nghiệp, dùng quy tắc chọn kết quả và quan hệ tương đương của chương trình áp dụng. Không cộng tín chỉ nhiều lần chỉ vì có nhiều `registrationId`.

### 10.6. Thi lại và phúc khảo

REG-A có thể liên quan một lần thi chính `ATT-A1` và một lần thi lại `ATT-A2` nếu chính sách cho phép. Đây là hai lần thi, không phải hai lớp học phần mới.

Nếu người học phúc khảo ATT-A1:

- Hồ sơ phúc khảo phải tham chiếu đúng ATT-A1 và kết quả cần xem xét.
- Giữ dấu vết điểm trước và sau quyết định, căn cứ và người phê duyệt.
- Tính lại kết quả tổng hợp khi quyết định có hiệu lực theo chính sách.
- Không sửa điểm của ATT-A2 hoặc của REG-B chỉ vì cùng người học và cùng mã CSD201.

Trường hợp phúc khảo một thành phần đánh giá không phải bài thi cũng cần trỏ đúng thành phần đó, thay vì buộc tạo một lần thi giả.

### 10.7. Công nhận tín chỉ

S003 được AM công nhận một kết quả bên ngoài tương đương CSD101 cho CT-CNTT-K2025@1.1. Hồ sơ công nhận phải cho biết nguồn, yêu cầu được đáp ứng, số tín chỉ hoặc phạm vi được công nhận, hiệu lực và phiên bản quy định.

Để xét đăng ký SEC-AM-1001, kiểm tra quyết định đó có đáp ứng điều kiện tiên quyết CSD101 của chương trình S003 hay không. Không suy ra rằng mọi học phần bên ngoài cùng tên đều được công nhận.

Nếu S003 được công nhận cả CSD201, hệ thống cần xét quy định về việc đăng ký thêm hoặc học cải thiện trước khi tiếp nhận. Không:

- Tạo một lớp học phần giả ở kỳ hiện tại để nhập điểm công nhận.
- Tăng sĩ số SEC-AM-1001 cho người không tham gia lớp.
- Thu học phí của lớp chỉ vì có kết quả công nhận.
- Dùng quyết định công nhận của chương trình K2025 cho K2026 khi chưa có căn cứ áp dụng.

Công nhận tín chỉ là một nguồn đáp ứng yêu cầu chương trình, không nhất thiết là một lần học tại cơ sở hiện tại.

## 11. Những bất biến giúp phát hiện mô hình sai

Các điều sau cần được diễn đạt thành tiêu chí kiểm tra trong phạm vi chính sách đã chọn:

1. Mỗi lớp học phần thuộc đúng một cơ sở đào tạo và một kỳ học theo mô hình AM.
2. Không có hai lớp cùng khóa nghiệp vụ đang được coi là hai đối tượng hợp lệ mà không có lý do phân biệt đã được quy định.
3. `sectionId` đã cấp không được tái dùng cho một đợt mở học khác.
4. Lần đăng ký tham chiếu lớp cụ thể, không chỉ học phần và chữ “HK1”.
5. Tham chiếu giữa lớp, kỳ và học phần không được nối nhầm cơ sở đào tạo.
6. Sĩ số chiếm suất được tính từ đúng các trạng thái và nhóm sức chứa theo chính sách.
7. Một người không có hai đăng ký đang hiệu lực vi phạm giới hạn cùng học phần hoặc nhóm tương đương trong kỳ.
8. Lần thi và hồ sơ phúc khảo giữ được liên hệ đến đúng lần học hoặc quyền dự thi được phê duyệt.
9. Thay đổi lịch, giảng viên hay mã hiển thị không tự làm mất lịch sử lớp.
10. Kết quả học và công nhận tín chỉ được đối chiếu với chương trình áp dụng cho người học, không chỉ theo tên học phần.

Các bất biến về nghiệp vụ không thay thế việc lưu ngoại lệ. Ngoại lệ phải có phạm vi, người phê duyệt, hiệu lực và căn cứ; không được biểu diễn bằng cách phá vỡ tham chiếu hoặc sửa mã ngầm.

## 12. Câu hỏi khảo sát cần chốt với cơ sở đào tạo

Để xác định danh tính lớp đủ chính xác trước khi đặc tả nghiệp vụ, cần có câu trả lời cho các nhóm sau:

### Phạm vi và quy ước

- Mã lớp duy nhất trong học phần, trong kỳ, trong cơ sở học tập hay toàn cơ sở đào tạo?
- Cùng mã học phần ở hai cơ sở có liên quan gì hay hoàn toàn độc lập?
- Kỳ hè, kỳ phụ và đợt học ngắn được định danh thế nào?
- Mã nhóm có được tái sử dụng sau khi hủy lớp trong cùng kỳ không? Khi đó tra cứu mã cũ phân biệt bằng gì?

### Vòng đời và người sở hữu quyết định

- Ai được mở lớp, đổi mã, hủy, khôi phục, tách và gộp lớp?
- Sau thời điểm nào thì thay kỳ hoặc học phần phải xử lý như thay thế lớp?
- Khi chuyển lớp, đăng ký nguồn được giữ lại thế nào và điểm đã phát sinh được xử lý ra sao?
- Phòng đào tạo, đơn vị chuyên môn và bộ phận tài chính dùng cùng định danh hay có mã đối soát riêng?

### Điều kiện áp dụng

- Chương trình và phiên bản chính sách nào áp dụng cho từng khóa, từng nhóm người học?
- Thay chương trình giữa quá trình học được ghi nhận bằng quyết định nào?
- Tương đương, thay thế, học lại và công nhận tín chỉ có phạm vi áp dụng nào?
- Khi điều chỉnh quy định giữa kỳ, đăng ký đã xác nhận và người trong danh sách chờ chịu quy tắc chuyển tiếp nào?

### Tổ chức thực tế

- Đăng ký lý thuyết và thực hành là một giao dịch hay hai giao dịch liên kết?
- Lớp học chung có giới hạn suất dùng chung không?
- Có thể đăng ký cùng học phần ở hai lớp cho hai thành phần khác nhau không?
- Thi lại hoặc thi cải thiện có cần một lần đăng ký học mới không?

Câu trả lời phải gắn với tên cơ sở, mã hoặc phiên bản quy định, hiệu lực và đối tượng áp dụng. Một phát biểu như “trường nào cũng làm vậy” không đủ làm căn cứ.

## Sản phẩm mẫu: bộ hồ sơ định danh đầu-cuối

Dùng các dữ kiện của AM ở mục 3. Đây là một ca độc lập với ca tranh suất ở mục 10.3, không cộng dồn sĩ số của hai ca. Bổ sung đầu vào: S001 thuộc K2025, đã hoàn thành CSD101; cửa sổ đăng ký đang mở; S001 và S003 không trùng lịch, không có đăng ký trùng. SEC-AM-1001 đã được phê duyệt mở, có 29/30 suất xác nhận trước khi S001 đăng ký. S003 thuộc K2025, có quyết định `REC-AM-S003-01` công nhận CSD101 còn hiệu lực, đúng chương trình và phạm vi điều kiện tiên quyết.

Chuỗi xử lý:

1. Mở SEC-AM-1001 cho CSD201 nhóm 01 ở TERM-AM-2728-1.
2. S001 đăng ký thành công, được cấp REG-A.
3. Trong cùng đợt đăng ký còn mở của năm đầu, S003 dùng quyết định công nhận CSD101 và xin vào SEC-AM-1001.
4. Lớp đổi phòng học, sau đó S001 thi lần chính ATT-A1.
5. S001 phúc khảo ATT-A1 và có quyết định điều chỉnh kết quả.
6. Năm sau AM mở CSD201 nhóm 01, S001 tiếp tục xin học lại nếu được phép.

Đầu ra cần chốt là bộ tham chiếu đủ để cán bộ đào tạo truy ngược mỗi quyết định mà không ghép nhầm kỳ, lớp hoặc lần học. Với nhánh học lại năm sau, chỉ xác lập lớp đích và yêu cầu xét quyền học lại; không xác nhận đăng ký khi chưa có chương trình và chính sách hiệu lực tại kỳ đích.

### Đối chiếu từng sự kiện

- Bước 1 cấp định danh lớp mới và tham chiếu kỳ, học phần, phiên bản học phần.
- Bước 2 cấp định danh lần đăng ký riêng; không dùng mã sinh viên làm mã đăng ký.
- Bước 3 kiểm tra CT-CNTT-K2025@1.1, hiệu lực và phạm vi quyết định công nhận của S003; sau đó tiếp tục kiểm tra lịch, suất và những điều kiện còn lại. Không đưa S003 vào lớp chỉ vì đã có một quyết định công nhận.
- Bước 4 đổi phiên bản lịch hoặc địa điểm, giữ SEC-AM-1001. ATT-A1 có định danh lần thi riêng.
- Bước 5 tạo hồ sơ phúc khảo, giữ liên hệ ATT-A1; ghi lịch sử điều chỉnh, không tạo lớp mới.
- Bước 6 cấp lớp mới, chỉ cấp lần đăng ký mới khi học lại được duyệt và giữ hồ sơ năm trước. Việc được học lại, học phí và chọn kết quả phụ thuộc chính sách áp dụng, không do ID quyết định.

### Sản phẩm bàn giao: bảng hồ sơ và tiêu chí nghiệm thu

Các mã bổ sung dưới đây là mã giả định của chính ca này. Bảng ghi trạng thái tại mốc phát sinh tương ứng, không phải mọi hồ sơ cùng đang hiệu lực vào năm sau. `REG-A` chỉ được cấp sau khi S001 được xác nhận; hồ sơ yêu cầu xét học lại chưa phải một lần đăng ký đang hiệu lực.

| Hồ sơ đầu ra | Tham chiếu và trạng thái sau chuỗi xử lý | Căn cứ quyết định cần lưu |
|---|---|---|
| SEC-AM-1001 | AM; TERM-AM-2728-1; COURSE-AM-CSD201; CSD201-2025.1; nhóm 01; 30 suất | Quyết định mở lớp; khóa nghiệp vụ không trùng |
| REG-A | S001 → SEC-AM-1001; đã xác nhận; là suất thứ 30 | CT-CNTT-K2025@1.1; AM-HV-2027.1; kết quả kiểm tra tiên quyết, lịch, trùng đăng ký và suất |
| SCH-AM-1001@2 | Lịch của SEC-AM-1001 sau đổi phòng; giữ lịch phiên bản 1 | Phòng cũ/mới, thời điểm hiệu lực, người phê duyệt; kết quả rà soát lịch bị ảnh hưởng |
| ATT-A1 | S001 → REG-A → đợt thi chính của lớp | Quyền dự thi và phiên bản quy định đánh giá của AM; không dùng riêng số thứ tự lần thi làm ID |
| APL-AM-01 | Hồ sơ phúc khảo → ATT-A1 → kết quả bị xem xét | Điểm trước/sau, căn cứ, thẩm quyền và hiệu lực điều chỉnh; cập nhật kết quả REG-A, không tạo lớp mới |
| SEC-AM-2001 | AM; TERM-AM-2829-1; COURSE-AM-CSD201; nhóm 01; danh tính mới khi mở lớp năm sau | Quyết định mở lớp kỳ đích; không mang REG-A và ATT-A1 sang lớp mới |
| Yêu cầu xét học lại của S001 | Trỏ REG-A là lần học nguồn và SEC-AM-2001 là lớp đích; chờ xét | Chưa có bộ chính sách kỳ đích trong ca nên chưa tạo đăng ký xác nhận, chưa kết luận học phí hoặc cách chọn kết quả |
| REC-AM-S003-01 | S003 → yêu cầu CSD101 của CT-CNTT-K2025@1.1 | Nguồn kết quả ngoài cơ sở, phạm vi và hiệu lực; không liên kết thành người học của một lớp CSD101 giả |
| WAIT-AM-003 | S003 → SEC-AM-1001; đang chờ, không chiếm suất | Đạt tiên quyết và các điều kiện đã nêu nhưng lớp đủ 30; AM-HV-2027.1; lưu thời điểm và thứ tự theo quy tắc hàng chờ |

Tại mốc tiếp nhận S003, lớp năm đầu có đúng 30 suất xác nhận và S003 chỉ vào hàng chờ. Sau các sự kiện lịch sử, REG-A vẫn truy được qua đổi phòng và phúc khảo; yêu cầu học lại năm sau chưa bị coi là đã được duyệt. Ca không cung cấp quy tắc đóng đợt đăng ký nên không suy rằng WAIT-AM-003 còn hiệu lực sang năm sau.

| Tiêu chí | Given | When | Then |
|---|---|---|---|
| Không mở trùng lớp | Đã có SEC-AM-1001 với khóa AM/kỳ 2728-1/CSD201/01 | Cán bộ tạo thêm lớp cùng khóa | Không cấp lớp hợp lệ thứ hai; trả hồ sơ đã tồn tại hoặc yêu cầu giải quyết xung đột |
| Giữ chuỗi hồ sơ | REG-A trỏ SEC-AM-1001 và ATT-A1 trỏ REG-A | Phòng học đổi rồi phúc khảo được duyệt | Giữ các ID; ghi phiên bản lịch, quyết định phúc khảo và lịch sử điểm |
| Công nhận không đồng nghĩa có suất | S003 đạt tiên quyết nhờ REC-AM-S003-01, lớp đủ 30 | S003 gửi yêu cầu đăng ký | Tạo WAIT-AM-003 theo chính sách, không tạo suất thứ 31 và không sửa quyết định công nhận |
| Xét lại khi gọi từ hàng chờ | Một suất được giải phóng, WAIT-AM-003 còn hiệu lực | S003 được xét cấp suất | Kiểm tra lại chương trình, chính sách, lịch, đăng ký trùng và suất; chỉ xác nhận khi tất cả đạt |

**Ba quyết định thiết kế quan trọng:**

1. **Tách ID ổn định khỏi mã nhóm tái dùng:** nhóm 01 lặp lại năm sau nhưng `sectionId` mới, vì đó là một đợt mở học khác. Nhờ vậy điểm và học phí kỳ trước không bị chuyển nhầm.
2. **Lưu căn cứ theo từng người học:** lớp không có một điều kiện tiên quyết dùng chung bất biến cho mọi khóa. Lưu chương trình, chính sách và nguồn minh chứng tại quyết định đăng ký giúp giải thích vì sao S001 được nhận còn người thuộc K2026 có thể bị từ chối.
3. **Tách công nhận, hàng chờ và đăng ký xác nhận:** REC-AM-S003-01 đáp ứng một yêu cầu chương trình; WAIT-AM-003 diễn tả mong muốn vào lớp; chỉ đăng ký xác nhận mới chiếm suất theo quy tắc ca này. Việc tách ba hồ sơ ngăn tăng sĩ số hoặc phát sinh nghĩa vụ học phí lớp chỉ vì có công nhận.

**Nhánh ngoại lệ:** nếu trong lúc chờ S003 phát sinh lịch bắt buộc trùng với SEC-AM-1001, không tự động cấp suất dù có người vừa hủy. Lưu lý do chưa cấp, áp dụng quy tắc xử lý người chờ không còn đủ điều kiện của AM và xét người tiếp theo khi được phép; đề bài không quy định giữ hay loại khỏi hàng chờ nên không tự chọn thay cơ sở. Nếu S003 gửi lại cùng yêu cầu do mất kết nối, trả kết quả WAIT-AM-003, không tạo hàng chờ thứ hai.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Dùng `CSD201-01` làm danh tính duy nhất qua mọi năm | Mã nhóm được tái dùng; đăng ký và điểm kỳ sau nối vào lớp kỳ trước | Sai: tìm lớp chỉ theo học phần–nhóm. Đúng: tra bằng `sectionId`, kiểm tra khóa AM–kỳ–học phần–nhóm trước khi mở lớp |
| Lưu kỳ chỉ bằng `HK1`, hoặc phân tích kỳ từ chuỗi mã hiển thị | Thiếu năm học và cơ sở; đổi mẫu mã làm thay kết quả tra cứu | Lưu `termId` tham chiếu kỳ của đúng cơ sở, giữ nhãn HK1 để hiển thị; xác minh các lớp HK1 của hai năm không dùng cùng lớp |
| Tạo lớp mới khi đổi phòng hoặc giảng viên | Nhầm thuộc tính tổ chức với danh tính; các đăng ký cũ bị tách khỏi lịch đang dùng | Giữ sectionId, ghi lịch/phân công có phiên bản và hiệu lực; rà soát trùng lịch trên các đăng ký chịu ảnh hưởng |
| Dùng điều kiện của K2025 để xét mọi người trong lớp | Gắn quy tắc vào lớp thay vì chương trình áp dụng; người K2026 thiếu MAT102 vẫn được nhận | Lưu chương trình của từng người và AM-HV-2027.1 tại quyết định; S002 cần cả CSD101 lẫn MAT102 theo dữ kiện ca |
| Dùng người học–mã học phần để chọn bản ghi khi phúc khảo | Không phân biệt lớp, lần đăng ký và lần thi; điều chỉnh nhầm lần học lại | Chỉ cập nhật qua hồ sơ phúc khảo trỏ ATT-A1 và kết quả đích; bảo toàn ATT-A2, REG-B và dấu vết điểm |
| Hai yêu cầu cùng đọc “còn 1 suất” rồi đều xác nhận | Kiểm tra và chiếm suất không nhất quán; vượt sức chứa dù mỗi màn hình có vẻ hợp lệ | Nghiệm thu kết quả đúng: tối đa một xác nhận, người còn lại chờ; chống gửi lặp trên cùng thao tác, không dùng mã chống lặp thay ràng buộc suất |
| Tạo lớp giả để lưu tín chỉ công nhận, hoặc cho người chờ chiếm suất | Trộn nguồn kết quả và mong muốn tham gia với đăng ký xác nhận; sai sĩ số, học phí và điều kiện tiên quyết | Lưu recognitionId và waitlistEntryId độc lập; chỉ tính suất từ trạng thái được chính sách quy định, xét lại điều kiện trước khi cấp suất |

## Bài thực hành

Các bài độc lập, không cộng dồn đăng ký hoặc sĩ số. Dùng phạm vi AM và AM-HV-2027.1, trừ khi đề yêu cầu để ngỏ quy định kỳ đích.

### Bài 1. Nhận diện đúng ba lớp

Đầu vào: AM mở CSD201 nhóm 01 ở TERM-AM-2728-1 và TERM-AM-2829-1. BM cũng mở mã CSD201 nhóm 01 ở TERM-BM-2728-1; AM và BM không có quyết định công nhận tương đương. Một tệp nhập lại khai báo thêm lớp cùng khóa với lớp AM kỳ 2728-1 nhưng dùng mã hiển thị mới.

Yêu cầu đầu ra: bảng ba lớp với sectionId đề xuất, khóa nghiệp vụ và cơ sở sở hữu; quyết định đối với dòng nhập lại; nêu vì sao không thể suy tương đương học phần từ mã CSD201.

### Bài 2. Đăng ký theo chương trình và lịch thành phần

Đầu vào: SEC-AM-1001 còn 5 suất, không có đăng ký trùng, cửa sổ đăng ký đang mở. S011 thuộc K2025 có quyết định công nhận CSD101 còn hiệu lực đúng phạm vi; S012 thuộc K2026 đã hoàn thành CSD101 nhưng chưa đạt MAT102. Cả hai chọn LAB-A, học thứ ba 08:00–10:00 tuần 2–8. S011 đang có một buổi bắt buộc ở lớp khác thứ ba 09:00–11:00 tuần 5; S012 không trùng lịch. Không ai có ngoại lệ được duyệt.

Yêu cầu đầu ra: bảng kết quả kiểm tra tiên quyết, lịch và quyết định đăng ký cho từng người; liệt kê căn cứ phải lưu; không coi đủ tiên quyết là đủ quyền nhận suất.

### Bài 3. Suất cuối và gửi lại yêu cầu

Đầu vào: SEC-AM-1001 có 29/30 suất xác nhận. S021 và S022 đều đạt các điều kiện, chưa có đăng ký hiệu lực. Hai yêu cầu Q21 và Q22 đến đồng thời; quyết định cấp suất nhất quán của AM chấp nhận Q21 trước. Sau đó Q21 và Q22 đều được gửi lại với cùng mã yêu cầu do mất kết nối. Trong bài này, hàng chờ được xét theo thời điểm tiếp nhận đã ghi nhận; không có suất nào được giải phóng.

Yêu cầu đầu ra: bảng kết quả của bốn lần gửi, định danh hồ sơ đăng ký/hàng chờ dùng lại, sĩ số cuối và hai điều kiện nghiệm thu chống nhận trùng, vượt suất. Không cần thiết kế giải pháp khóa dữ liệu kỹ thuật.

### Bài 4. Hồ sơ sau thi lại, phúc khảo và học lại

Đầu vào: S031 có REG-X ở SEC-AM-1001, thi chính ATT-X1 và thi lại ATT-X2 theo quyền dự thi đã được duyệt. Quyết định phúc khảo APL-X1 chỉ điều chỉnh kết quả ATT-X1. Năm sau AM mở SEC-AM-2001 ở TERM-AM-2829-1; S031 xin học lại nhưng chưa có dữ liệu về chính sách kỳ đích. Tệp chuyển đổi đề xuất đổi termId của SEC-AM-1001 sang kỳ mới, dùng lại REG-X và tăng tổng tín chỉ tích lũy mỗi lần có kết quả thi.

Yêu cầu đầu ra: bảng giữ ID/tạo ID mới cho lớp, đăng ký, lần thi và phúc khảo; bản sửa tệp ở mức quy tắc nghiệp vụ; danh sách thông tin còn thiếu trước khi duyệt học lại và tổng hợp tín chỉ. Không tự giả định lấy điểm cao nhất.

## Câu hỏi tự kiểm tra

1. Mã hiển thị không đổi có chứng minh hai hồ sơ là cùng lớp không? Vì sao?
2. Một lớp nhận cả K2025 và K2026 có bắt buộc tách thành hai sectionId không? Dữ kiện nào mới quyết định?
3. Vì sao đổi giảng viên vẫn giữ được sectionId nhưng vẫn cần rà soát nghiệp vụ?
4. Vì sao examEventId không thay thế được examAttemptId hoặc sectionId?
5. Nếu một lớp có cả nhóm lý thuyết và thực hành, cần kiểm tra phạm vi danh tính và suất ở những cấp nào?
6. Tại sao mã chống gửi lặp không đủ ngăn một người chiếm suất ở hai lớp tương đương trong cùng kỳ?

## Đáp án gợi ý

<details>
<summary>Đáp án 4 bài thực hành</summary>

**Bài 1.** Một phương án là:

| sectionId đề xuất | Khóa nghiệp vụ | Cơ sở |
|---|---|---|
| SEC-AM-1001 | AM / TERM-AM-2728-1 / COURSE-AM-CSD201 / 01 | AM |
| SEC-AM-2001 | AM / TERM-AM-2829-1 / COURSE-AM-CSD201 / 01 | AM |
| SEC-BM-1001 | BM / TERM-BM-2728-1 / học phần CSD201 do BM sở hữu / 01 | BM |

Dòng nhập lại không tạo lớp hợp lệ mới: cùng khóa AM đã có lớp dù mã hiển thị khác. Đối chiếu hồ sơ nguồn để xác định đó là đổi mã hoặc lỗi nhập trùng, chỉ cập nhật khi được phép. Hai cơ sở có thể dùng cùng mã CSD201 cho nội dung khác nhau; chưa có quyết định tương đương nên không thay thế điều kiện hay tín chỉ cho nhau.

**Bài 2.** S011 đạt tiên quyết nhờ công nhận đúng phạm vi nhưng trùng lịch trong tuần 5, từ 09:00 đến 10:00; không xác nhận. S012 không trùng lịch nhưng thiếu MAT102 theo CT-CNTT-K2026@1.0; cũng không xác nhận. Còn 5 suất không khắc phục hai lỗi điều kiện này. Lưu chương trình của từng người, AM-HV-2027.1, quyết định công nhận hoặc kết quả đã học, phiên bản lịch lớp khác và LAB-A, thời điểm xét, kết quả từng điều kiện và lý do từ chối. Không cấp hàng chờ chỉ vì chưa đủ điều kiện: quy tắc AM trong bài chỉ đưa yêu cầu đủ điều kiện nhưng hết suất vào hàng chờ.

**Bài 3.** Đặt tên đầu ra giả định REG-21 và WAIT-22:

| Lần gửi | Kết quả trả về | Tác động suất |
|---|---|---|
| Q21 lần đầu | REG-21 xác nhận cho S021 tại SEC-AM-1001 | Từ 29 lên 30 |
| Q22 lần đầu | WAIT-22 đang chờ cho S022 tại SEC-AM-1001 | Không tăng |
| Gửi lại Q21 | Trả lại REG-21 và kết quả cũ | Không tăng |
| Gửi lại Q22 | Trả lại WAIT-22 và kết quả cũ | Không thêm vị trí chờ |

Sĩ số cuối là 30. Hai điều kiện nghiệm thu: (1) hai yêu cầu khác nhau tranh một suất chỉ có tối đa một xác nhận; (2) cùng mã yêu cầu gửi lại không tạo hồ sơ hoặc hiệu ứng cấp suất/hàng chờ lần hai. Không kết luận cứ đến đồng thời là người nào cũng có suất hoặc tự suy thứ tự ưu tiên ngoài dữ kiện.

**Bài 4.** Giữ SEC-AM-1001 và REG-X cho kỳ cũ, giữ ATT-X1 và ATT-X2; APL-X1 trỏ đúng ATT-X1 và lịch sử kết quả bị điều chỉnh. SEC-AM-2001 là lớp mới của kỳ đích; chỉ cấp một lần đăng ký mới liên hệ REG-X khi học lại được duyệt, không tái dùng REG-X. Nếu sau này thi tại lần học mới thì cấp lần thi riêng, không dùng lại ATT-X1.

Bản sửa quy tắc: bỏ thao tác chuyển kỳ lớp nguồn, bảo toàn toàn bộ tham chiếu kỳ cũ, chỉ áp dụng phúc khảo cho kết quả đích và tính lại tổng hợp khi quyết định hiệu lực. Không cộng tín chỉ theo số lần thi hoặc số đăng ký. Cần chương trình đang áp dụng, phiên bản chính sách kỳ đích, điều kiện học lại/cải thiện, học phần tương đương, quy tắc chọn kết quả và chống tính tín chỉ lặp, cùng lịch, suất, cửa sổ đăng ký và nghĩa vụ tài chính. Thiếu các căn cứ đó thì hồ sơ học lại còn chờ xét, không coi là đã duyệt.

</details>

<details>
<summary>Đáp án 6 câu hỏi tự kiểm tra</summary>

1. **Không.** Cùng mã nhóm hoặc mã hiển thị có thể được tái dùng qua các kỳ hay cơ sở; cần đối chiếu sectionId trong đúng phạm vi và khóa nghiệp vụ đã quy định.
2. **Không bắt buộc.** Nếu vẫn là một đơn vị mở học được phê duyệt thì có thể cùng sectionId; khác điều kiện chương trình được xét theo từng người. Chỉ tách lớp khi cách tổ chức và phạm vi mở lớp thực sự tạo hai đơn vị khác nhau theo cơ sở.
3. **Vì danh tính lớp không phụ thuộc người dạy.** Tuy vậy phân công mới có hiệu lực, tài nguyên giảng viên và lịch các lớp liên quan phải được kiểm tra, lưu dấu vết và xử lý ảnh hưởng thay vì tạo lớp mới để tránh kiểm tra.
4. **Vì ba đối tượng có phạm vi khác nhau.** Một đợt thi có thể phục vụ nhiều lớp và nhiều người; examAttemptId chỉ lần dự thi của người học, sectionId chỉ đơn vị mở học. Dùng chung một ID sẽ làm mơ hồ hồ sơ điểm và phúc khảo.
5. **Cấp lớp đăng ký, nhóm thành phần và tài nguyên dùng chung nếu có.** Cần chốt nhóm thực hành là thành phần hay lớp độc lập, kiểm tra mọi buổi bắt buộc và giới hạn suất ở cấp chính sách quy định; không mặc định mỗi ID đều có một kho suất riêng.
6. **Vì hai thao tác khác nhau có thể mang hai mã yêu cầu khác nhau.** Chống gửi lặp chỉ xử lý việc gửi lại cùng thao tác; giới hạn đăng ký đang hiệu lực theo người–học phần/nhóm tương đương–kỳ vẫn phải được kiểm chứng riêng.

</details>

## Checklist nghiệm thu

- [ ] Mỗi lớp có sectionId ổn định, cơ sở sở hữu và termId rõ ràng; thử truy vấn hai lớp nhóm 01 ở hai năm cho ra hai hồ sơ.
- [ ] Khóa nghiệp vụ ghi rõ phạm vi cơ sở, kỳ, học phần và nhóm; ca mở trùng không tạo thêm lớp hợp lệ.
- [ ] Mã hiển thị và bí danh đổi được có lịch sử, không làm mất tham chiếu đăng ký hoặc lịch.
- [ ] Lần đăng ký, lần thi, đợt thi, phúc khảo và công nhận tín chỉ có tham chiếu đúng đối tượng, không dùng thay ID lớp.
- [ ] Cùng lớp nhưng K2025/K2026 cho kết quả tiên quyết đúng với chương trình và phiên bản chính sách riêng.
- [ ] Kiểm tra lịch bao gồm tuần, ngày, giờ và nhóm thành phần bắt buộc; lịch đổi có danh sách đăng ký chịu ảnh hưởng.
- [ ] Ca 29/30 suất và hai yêu cầu đồng thời kết thúc tối đa 30 xác nhận; gửi lại yêu cầu không thêm hồ sơ chiếm suất.
- [ ] Hàng chờ có lớp đích, trạng thái, căn cứ thứ tự; khi cấp suất kiểm tra lại điều kiện và đóng/cập nhật hồ sơ đã đáp ứng.
- [ ] Học lại kỳ sau giữ lớp, đăng ký và kết quả nguồn; chưa đủ chính sách kỳ đích thì chưa duyệt đăng ký hoặc chọn kết quả.
- [ ] Phúc khảo ATT-A1 không sửa ATT-A2 hay đăng ký học lại; có căn cứ, thẩm quyền và lịch sử điểm.
- [ ] Công nhận tín chỉ đối chiếu đúng yêu cầu chương trình, không tạo lớp giả, tăng sĩ số hoặc cộng tín chỉ lặp.
- [ ] Quyết định thay kỳ, tách/gộp/khôi phục lớp và ngoại lệ có phạm vi, hiệu lực, thẩm quyền và liên kết hồ sơ nguồn–đích.

## Kết luận

Một lớp học phần cần định danh ổn định và được đặt trong đúng cơ sở đào tạo, kỳ học và học phần. Mã hiển thị hỗ trợ con người nhận diện; tham chiếu ổn định giữ các lần đăng ký, lịch, lần thi và kết quả không bị lẫn.

Mô hình đạt yêu cầu khi vẫn truy được **ai học lớp nào, trong kỳ nào, theo chương trình và chính sách nào**, kể cả sau đổi lịch, tranh suất, chuyển lớp, học lại, phúc khảo hoặc công nhận tín chỉ.

## Tài liệu tham khảo

Các nguồn dưới dùng để đối chiếu thuật ngữ và mô hình trao đổi dữ liệu. Không nguồn nào thay cho chương trình, quy chế và quyết định áp dụng của một cơ sở đào tạo cụ thể; bộ AM trong bài vẫn là dữ liệu giả định.

1. **1EdTech, OneRoster 1.2 Specification**, các phần mô hình dữ liệu `Course`, `Class`, `AcademicSession` và `Enrollment`. Tra cứu cách phân biệt danh mục môn/học phần, lớp được tổ chức, kỳ và quan hệ ghi danh khi ánh xạ hệ thống; lưu ý phạm vi OneRoster chủ yếu phục vụ phổ thông, không sao chép thành quy chế đại học. Trang chính thức: https://www.1edtech.org/standards/oneroster
2. **U.S. Department of Education, Common Education Data Standards (CEDS), Data Dictionary**, nhóm phần tử về Course Section và Academic Session. Dùng tra cứu tên, định nghĩa và phạm vi của định danh lớp/kỳ trước khi lập từ điển dữ liệu và quy tắc đối chiếu mã. Cổng chính thức: https://ceds.ed.gov/
3. **PESC, College Transcript Standard**. Dùng đối chiếu cách biểu diễn hồ sơ học tập theo kỳ, học phần và kết quả khi trao đổi bảng điểm; không dùng bản ghi bảng điểm làm nguồn suy đoán sectionId hoặc tạo lại lớp đã học. Trang tiêu chuẩn chính thức: https://pesc.org/
