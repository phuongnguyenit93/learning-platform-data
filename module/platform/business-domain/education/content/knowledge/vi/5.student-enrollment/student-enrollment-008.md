# Xếp lớp sinh hoạt và phân công cố vấn ban đầu

> **Trọng tâm bài học:** thiết kế kết quả xếp lớp sinh hoạt và phân công cố vấn ban đầu đúng hồ sơ theo học, đúng phạm vi chương trình và đúng thời điểm hiệu lực. **Nguyên tắc cốt lõi:** chỉ ghi nhận kết quả khi đủ điều kiện, đủ chỉ tiêu lớp và tải cố vấn theo chính sách của cơ sở đào tạo; không dùng quan hệ quản lý này để thay thế đăng ký lớp học phần hay quyết định học vụ.

## Mục tiêu học tập

- Phân biệt lớp sinh hoạt, lớp học phần, hồ sơ theo học và phân công cố vấn bằng các quan hệ nghiệp vụ cụ thể.
- Xác định tập hồ sơ đủ điều kiện và đối chiếu phạm vi lớp, chương trình theo khóa, tải cố vấn với phiên bản chính sách áp dụng.
- Lập phương án phân bổ có đầu ra cho cả hồ sơ thành công, chưa đủ điều kiện và chờ nguồn tiếp nhận.
- Kiểm chứng chỉ tiêu, tải, khoảng hiệu lực và tính không lặp khi chốt hoặc gửi lại một yêu cầu phân công.
- Thiết kế xử lý điều chỉnh, bàn giao và quyền xem mà không làm mất lịch sử hoặc tác động nhầm tới các lần đăng ký học phần.

## 1. Mục đích và phạm vi

Sau khi một người trúng tuyển hoàn tất các bước nhập học theo quy định, cơ sở đào tạo cần xác định đơn vị quản lý trực tiếp và đầu mối hỗ trợ học vụ cho người học. Hai kết quả thường gặp là **lớp sinh hoạt** và **cố vấn học tập ban đầu**.

Xếp lớp sinh hoạt giúp tổ chức thông báo, sinh hoạt đầu khóa, theo dõi tình trạng học tập và phối hợp với đơn vị đào tạo. Phân công cố vấn giúp sinh viên có người hướng dẫn hiểu chương trình, lập kế hoạch học tập và tìm đúng đầu mối khi gặp vấn đề. Hai việc này liên quan nhưng không đồng nhất: chuyển lớp sinh hoạt chưa chắc phải đổi cố vấn; đổi cố vấn cũng không nhất thiết làm thay đổi lớp.

Trong module BUSINESS_DOMAIN_EDUCATION, bài này tập trung vào nghiệp vụ nhập học và bàn giao sang quản lý quá trình đào tạo. Không trình bày lại phương pháp BA cơ bản. Các đầu ra cần phân tích được gồm:

- Ai đủ điều kiện để được xếp lớp và nhận cố vấn?
- Lớp thuộc khóa, chương trình, cơ sở hoặc đơn vị quản lý nào?
- Ai được phân công, theo giới hạn tải và phạm vi chuyên môn nào?
- Khi nào quyết định bắt đầu có hiệu lực và ai được biết?
- Làm thế nào xử lý hồ sơ chậm, lớp đầy, cố vấn hết khả năng tiếp nhận và quyết định bị điều chỉnh?

> Các mã trường, số lượng, thời hạn và chính sách trong bài là dữ liệu giả định để học phân tích. Chúng không phải quy định chung của các trường Việt Nam. Khi triển khai thực tế, phải đối chiếu cơ sở đào tạo, đối tượng áp dụng, phiên bản chính sách và thời gian hiệu lực cụ thể.

## 2. Phân biệt những đối tượng dễ bị nhầm

| Đối tượng | Ý nghĩa nghiệp vụ | Không được suy diễn |
|---|---|---|
| Khóa tuyển sinh | Nhóm người học vào một đợt hoặc năm tuyển sinh theo cách định nghĩa của trường | Cùng khóa không có nghĩa cùng chương trình hoặc cùng lớp sinh hoạt |
| Chương trình áp dụng cho sinh viên | Phiên bản chương trình mà hồ sơ đào tạo của sinh viên đang theo học | Chuyển lớp sinh hoạt không tự động đổi phiên bản chương trình |
| Lớp sinh hoạt | Nhóm quản lý hành chính và hỗ trợ người học, thường tương đối ổn định | Không phải danh sách sinh viên học cùng một học phần |
| Học phần | Đơn vị kiến thức của chương trình, có mã, số tín chỉ và yêu cầu liên quan | Không phải một lần tổ chức giảng dạy cụ thể |
| Lớp học phần | Một lần mở dạy học phần trong kỳ học, với lịch, giảng viên và chỉ tiêu riêng | Không được tự ghi danh chỉ vì sinh viên thuộc một lớp sinh hoạt |
| Kỳ học | Khoảng tổ chức đào tạo được trường xác định | Không phải khóa tuyển sinh |
| Lần đăng ký học phần | Một giao dịch đăng ký của sinh viên vào lớp học phần, có trạng thái và lịch sử | Học lại có thể tạo lần đăng ký mới; không ghi đè lần cũ |
| Lần thi | Một lần sinh viên tham gia đánh giá theo quy định liên quan | Không đồng nhất với lần đăng ký hoặc lớp sinh hoạt |
| Cố vấn học tập | Người được giao phạm vi hỗ trợ, hướng dẫn học tập trong thời gian xác định | Không mặc nhiên có quyền sửa điểm, miễn học phần hay duyệt mọi ngoại lệ |
| Người phụ trách lớp | Vai trò quản lý hoặc điều phối một lớp sinh hoạt theo mô hình của trường | Có thể không phải cố vấn của tất cả thành viên |

Ví dụ, sinh viên An thuộc lớp sinh hoạt CNTT-K27-A, theo chương trình CNTT-2027-v1. Trong kỳ 1, An có thể học Giải tích tại lớp học phần GT101-01 và Tiếng Anh tại TA101-05. Bạn cùng lớp sinh hoạt với An có thể học ở các lớp học phần khác. Việc chuyển An sang CNTT-K27-B không phải thao tác hủy các lần đăng ký đang có.

Nếu trường đào tạo nhiều chương trình đồng thời, cần xác định **phạm vi phân công**. Một người có hai hồ sơ theo học có thể có một cố vấn theo từng chương trình hoặc một cố vấn chính toàn trường. Không được áp dụng ràng buộc “mỗi người chỉ có một cố vấn” khi chưa rõ mô hình trường lựa chọn.

## 3. Chính sách phải được gắn với cơ sở và phiên bản

Một cấu hình chỉ ghi “tối đa 40 sinh viên/lớp” là chưa đủ. Cần biết giới hạn đó áp dụng ở trường nào, khóa nào, loại lớp nào và có được điều chỉnh bằng quyết định ngoại lệ hay không.

### 3.1. Ví dụ một bộ chính sách có thể kiểm chứng

Cơ sở đào tạo giả định **EDU-A** ban hành chính sách **NH-2027-v1**, áp dụng cho việc xếp lớp ban đầu của bậc đại học chính quy, khóa K27, cơ sở CS1, từ ngày 01/08/2027.

| Nội dung | Quy tắc ví dụ của EDU-A / NH-2027-v1 |
|---|---|
| Điều kiện đầu vào | Hồ sơ có trạng thái Đã xác nhận nhập học, có mã sinh viên và hồ sơ theo học hợp lệ |
| Hồ sơ thiếu chứng từ | Chỉ được xử lý theo nhánh Nhập học có điều kiện nếu có quyết định còn hiệu lực; chưa có quyết định thì chưa xếp lớp chính thức |
| Nhóm được xếp chung | Cùng chương trình áp dụng, khóa, cơ sở và hình thức đào tạo |
| Quy mô lớp | Chỉ tiêu được phê duyệt riêng cho từng lớp; không dùng một số mặc định thay cho quyết định mở lớp |
| Cố vấn | Đang có hiệu lực công tác, được phép phụ trách chương trình và còn khả năng tiếp nhận |
| Số phân công chính | Một lớp sinh hoạt chính và một cố vấn chính cho mỗi hồ sơ theo học trong cùng một thời điểm |
| Lớp hoặc cố vấn chưa sẵn sàng | Giữ trạng thái Chờ phân công kèm lý do; không coi đó là lỗi nhập học |
| Ngoại lệ | Cần người có thẩm quyền phê duyệt và ghi rõ phạm vi, thời gian, lý do; không sửa âm thầm chính sách gốc |

Một trường khác có thể cho phép ghép chương trình gần nhau trong một lớp sinh hoạt, có nhiều cố vấn theo chuyên đề hoặc chỉ phân lớp sau giai đoạn định hướng. Đó là lựa chọn nghiệp vụ cần được ghi nhận, không phải dữ liệu “sai” chỉ vì khác ví dụ này.

### 3.2. Chương trình theo khóa dùng để xác định đúng phạm vi

Không lấy “chương trình mới nhất của ngành” làm chương trình của mọi sinh viên. Với sinh viên K27, cần đọc liên kết chương trình đã được chốt cho hồ sơ theo học K27. Nếu K28 có thay đổi học phần tiên quyết, thay đổi đó không tự động áp dụng cho K27.

Khi gán cố vấn, hệ thống dùng chương trình áp dụng để kiểm tra phạm vi phụ trách và cung cấp ngữ cảnh tư vấn. Sau này, kiểm tra tiên quyết, công nhận tín chỉ hay điều kiện học lại cũng phải dùng chương trình và chính sách tương ứng của sinh viên. Không lấy mã lớp sinh hoạt để thay thế toàn bộ những liên kết này.

## 4. Đầu vào, chủ thể và thẩm quyền

### 4.1. Dữ liệu đầu vào tối thiểu

1. **Hồ sơ theo học:** mã sinh viên, mã hồ sơ theo học, khóa, cơ sở, hình thức đào tạo, chương trình áp dụng và trạng thái nhập học.
2. **Lớp sinh hoạt:** mã lớp, đơn vị quản lý, nhóm được tiếp nhận, chỉ tiêu, trạng thái hoạt động, ngày hiệu lực.
3. **Cố vấn:** mã nhân sự, phạm vi được phân công, thời gian công tác phù hợp, tải hiện có, giới hạn tiếp nhận đã duyệt.
4. **Quyết định hoặc căn cứ phân công:** phiên bản chính sách, người phê duyệt, thời điểm hiệu lực, mã đợt xử lý.
5. **Thông tin hỗ trợ nếu có:** đề nghị của sinh viên, nhu cầu hỗ trợ hoặc hạn chế công tác của cố vấn đã được phép sử dụng.

Thông tin hỗ trợ không mặc nhiên là tiêu chí phân lớp. Ví dụ, nhu cầu tiếp cận phòng học phải được xử lý theo chính sách hỗ trợ của trường, không tự chuyển thành nhãn nhạy cảm hiển thị trên danh sách lớp.

### 4.2. Vai trò cần tách

| Chủ thể | Trách nhiệm điển hình | Giới hạn cần nêu rõ |
|---|---|---|
| Bộ phận nhập học | Xác nhận trạng thái đầu vào, đối chiếu hồ sơ | Không tự xác lập chương trình mới chỉ để xếp được lớp |
| Đơn vị quản lý đào tạo | Duyệt cấu hình lớp, quy tắc và ngoại lệ học vụ | Thẩm quyền phải theo phân cấp của trường |
| Khoa hoặc đơn vị quản lý sinh viên | Chuẩn bị phương án xếp lớp, đề xuất cố vấn | Không được vượt tải hoặc ghép sai đối tượng nếu chưa được duyệt |
| Người có thẩm quyền phê duyệt | Chấp thuận phương án, ngày hiệu lực và các ngoại lệ | Không nên dùng tài khoản chung khiến mất dấu người ra quyết định |
| Cố vấn học tập | Nhận bàn giao, hướng dẫn sinh viên theo phạm vi được giao | Quyền xem và quyền cập nhật phải tách biệt |
| Sinh viên | Xem kết quả của mình, gửi yêu cầu điều chỉnh | Yêu cầu không đồng nghĩa điều chỉnh đã được duyệt |

Một người có thể đảm nhiệm nhiều vai trò nếu trường cho phép. Tuy vậy, hồ sơ xử lý vẫn cần cho biết họ đang thực hiện thao tác với vai trò nào.

## 5. Luồng xếp lớp và phân công ban đầu

### Bước 1: Chốt tập hồ sơ đủ điều kiện tại một thời điểm

Đợt xử lý phải có thời điểm chốt, ví dụ “hồ sơ đủ điều kiện đến 16:00 ngày 20/08/2027”. Hồ sơ nhập học sau thời điểm đó được xử lý bổ sung, không tùy tiện chen vào một phương án đã duyệt.

Cần phát hiện:

- Bản ghi lặp của cùng hồ sơ theo học.
- Sinh viên đã được phân công chính có hiệu lực.
- Thông tin chương trình, khóa hoặc cơ sở chưa nhất quán.
- Hồ sơ bị rút, hoãn hoặc thay đổi trạng thái trước lúc thực thi.
- Quyết định nhập học có điều kiện đã hết hiệu lực.

Thời điểm chốt phục vụ tạo phương án; khi ghi kết quả chính thức vẫn phải kiểm tra lại các điều kiện có thể đã thay đổi.

### Bước 2: Tạo các nhóm tương thích

Nhóm trước theo các thuộc tính mà chính sách yêu cầu không được trộn: cơ sở, khóa, chương trình áp dụng, hình thức đào tạo hoặc đơn vị quản lý.

Sau đó mới phân bổ trong từng nhóm theo tiêu chí đã được duyệt. Nếu trường chọn cân bằng sĩ số, phải mô tả “cân bằng” là giảm chênh lệch số người, phân đều theo chỉ tiêu hay một mục tiêu khác. Không dùng thứ tự bản ghi ngẫu nhiên làm một quy tắc ngầm.

Với hai lớp có chỉ tiêu khác nhau, “mỗi lớp có cùng số sinh viên” chưa chắc hợp lý. Với nhóm có nhu cầu hỗ trợ đặc biệt, không tự áp dụng phân tầng theo điểm đầu vào nếu không có căn cứ.

### Bước 3: Đề xuất lớp và cố vấn

Cần kiểm tra đồng thời:

- Lớp tiếp nhận đúng nhóm đối tượng và còn chỉ tiêu.
- Cố vấn được phép phụ trách chương trình của sinh viên.
- Khoảng hiệu lực phân công nằm trong khoảng công tác phù hợp.
- Tổng tải sau phân công không vượt giới hạn được duyệt.
- Không phát sinh hai phân công chính chồng thời gian trong cùng phạm vi.

Trong mô hình minh họa, lớp có thể có một **cố vấn đề xuất mặc định**, nhưng mỗi sinh viên vẫn có bản ghi phân công cố vấn chính riêng. Đổi người mặc định của lớp không tự sửa các phân công đã chốt. Nếu trường muốn thay cố vấn hàng loạt, đó phải là một quyết định điều chỉnh có danh sách ảnh hưởng rõ ràng.

### Bước 4: Xem trước, phê duyệt và thực thi

Bản xem trước nên hiển thị số lượng trước và sau phân bổ, danh sách chưa phân được, tải cố vấn và các ngoại lệ. Người duyệt cần thấy cả hồ sơ bị loại khỏi phương án, không chỉ danh sách thành công.

Cần chọn rõ ranh giới thực thi. Ví dụ, EDU-A quy định:

- Mỗi hồ sơ được ghi nhận lớp chính và cố vấn chính **cùng một đơn vị xử lý**.
- Nếu một trong hai không hợp lệ, hồ sơ đó vẫn Chờ phân công; không lưu nửa kết quả dưới nhãn Hoàn tất.
- Toàn đợt có thể hoàn tất một phần; báo cáo phải tách số đã phân công và số chưa phân công.
- Hồ sơ sai không được làm mất các kết quả hợp lệ đã chốt của hồ sơ khác.

Nếu trường cho phép phân lớp trước, phân cố vấn sau, phải thể hiện hai trạng thái riêng. Không dùng một chữ “Đã xếp lớp” để ngụ ý đã có cố vấn.

### Bước 5: Công bố và bàn giao

Kết quả có thể đã được phê duyệt nhưng chưa đến ngày có hiệu lực. Màn hình cần phân biệt “đã có quyết định, hiệu lực từ 01/09/2027” với “đang thuộc lớp CNTT-K27-A”, theo đúng thời điểm đang tra cứu.

Khi phân công có hiệu lực:

- Sinh viên thấy lớp, cố vấn và kênh liên hệ được trường công bố.
- Cố vấn thấy đúng danh sách người học trong phạm vi được giao.
- Đơn vị quản lý nhận danh sách bàn giao và các trường hợp còn chờ.
- Hệ thống ghi trạng thái gửi thông báo riêng với trạng thái quyết định.

Gửi email lỗi không làm mất hiệu lực phân công đã lưu đúng. Cần gửi lại có kiểm soát thay vì thực hiện lại toàn bộ nghiệp vụ và tạo bản ghi lặp.

### Sơ đồ kiểm soát từ đề xuất đến bàn giao

```mermaid
flowchart TD
    A["Chốt hồ sơ và phiên bản chính sách"] --> B["Loại dòng lặp, kiểm tra điều kiện nhập học"]
    B --> C{"Đủ dữ liệu và đúng phạm vi?"}
    C -->|Không| D["Ghi lý do chưa đủ điều kiện hoặc cần bổ sung"]
    C -->|Có| E["Đề xuất lớp và cố vấn trong giới hạn"]
    E --> F["Xem trước và phê duyệt phương án"]
    F --> G{"Kiểm tra lại: còn nguồn và không xung đột?"}
    G -->|Không| H["Chờ phân công hoặc xử lý lại có lý do"]
    G -->|Có| I["Ghi đồng thời thành viên lớp và cố vấn"]
    I --> J["Theo dõi ngày hiệu lực và kiểm tra thay đổi"]
    J --> K["Bàn giao đúng phạm vi, gửi thông báo riêng"]
```

Nhánh chưa đủ điều kiện không được gộp với nhánh thiếu nguồn. Bước kiểm tra lại và ghi nhận phải cùng bảo vệ các bất biến của từng hồ sơ; sơ đồ không cho phép một đợt khác chen vào làm vượt chỉ tiêu giữa hai bước đó.

## 6. Mô hình dữ liệu và các bất biến

### 6.1. Những bản ghi cần bảo toàn

| Bản ghi | Trường nghiệp vụ quan trọng |
|---|---|
| Hồ sơ theo học | studentEnrollmentId, studentId, institutionId, cohortId, campusId, curriculumVersionId, trạng thái |
| Lớp sinh hoạt | homeClassId, phạm vi tiếp nhận, chỉ tiêu, đơn vị quản lý, thời gian hoạt động |
| Thành viên lớp | membershipId, studentEnrollmentId, homeClassId, vai trò chính/phụ nếu có, validFrom, validTo |
| Phân công cố vấn | assignmentId, studentEnrollmentId, advisorId, phạm vi, vai trò chính/phụ, validFrom, validTo |
| Đợt phân bổ | batchId, thời điểm chốt, ruleVersion, danh sách đầu vào, kết quả từng hồ sơ |
| Quyết định điều chỉnh | mã quyết định, căn cứ, người duyệt, hiệu lực, bản ghi trước/sau |
| Nhật ký thông báo | loại thông báo, người nhận, phiên bản nội dung, trạng thái gửi và số lần thử |

Lưu tên chương trình trên một bảng xuất danh sách là hữu ích cho người đọc, nhưng không thay thế khóa liên kết tới đúng phiên bản chương trình.

### 6.2. Bất biến cần kiểm chứng

1. Trong phạm vi mà EDU-A xác định, một hồ sơ theo học không có hai thành viên lớp chính chồng thời gian.
2. Tương tự, không có hai cố vấn chính chồng thời gian; cố vấn phụ chỉ được thêm nếu chính sách có vai trò này.
3. Một phân công chính thức phải trỏ tới hồ sơ, lớp và nhân sự tồn tại, tương thích và có hiệu lực.
4. Chỉ tiêu và tải được tính từ các phân công có hiệu lực tương ứng, không chỉ từ một cột đếm được cập nhật thủ công.
5. Phân công có hiệu lực trong tương lai cũng phải được xét khi kiểm tra khả năng tiếp nhận ở khoảng thời gian đó.
6. Chạy lại cùng yêu cầu không tạo thêm thành viên hoặc tính tải hai lần.
7. Lịch sử vẫn giải thích được “ai thuộc lớp nào, do ai cố vấn, theo quyết định nào tại thời điểm được hỏi”.

Có thể dùng khoảng thời gian nửa mở **[validFrom, validTo)**: bao gồm thời điểm bắt đầu, không bao gồm thời điểm kết thúc. Nếu chuyển lớp từ ngày 01/09, bản ghi cũ kết thúc tại 01/09 và bản ghi mới bắt đầu tại 01/09, tránh một ngày bị tính vào hai lớp. Không có ngày kết thúc nghĩa là còn hiệu lực cho tới khi có quyết định thay đổi, không phải hiệu lực vĩnh viễn.

Đối với việc tạm nghỉ, EDU-A cần quy định thêm có giữ thành viên lớp và có tính vào tải cố vấn hay không. Không thể suy ra từ trạng thái tạm nghỉ một cách chung cho mọi trường.

## 7. Những tình huống không được xử lý bằng ghi đè

### 7.1. Lớp đã đủ chỉ tiêu

Nếu một lớp còn một chỗ và hai cán bộ cùng phân công hai sinh viên, thao tác ghi nhận phải kiểm tra lại chỉ tiêu trong cùng ranh giới cập nhật. Không chỉ dựa vào con số đã xem trước.

Kết quả mong muốn: đúng một hồ sơ nhận chỗ cuối, hồ sơ còn lại có lý do chưa phân công hoặc được đề xuất lớp tương thích khác. Không để lớp vượt chỉ tiêu rồi âm thầm xóa một thành viên.

Đây là tranh chỗ **lớp sinh hoạt**. Nó không phải tranh suất lớp học phần; mỗi loại có nguồn chỉ tiêu và quy tắc riêng.

### 7.2. Cố vấn hết khả năng tiếp nhận hoặc thôi công tác

Không phân thêm người chỉ vì mã nhân sự vẫn còn trong danh mục. Cần kiểm tra phạm vi được phép phụ trách, tải và khoảng hiệu lực công tác.

Nếu cố vấn thôi công tác sau ngày đã phê duyệt nhưng trước ngày phân công có hiệu lực, phải phát hiện trước khi kích hoạt và đưa hồ sơ vào quy trình điều chỉnh. Không tự chọn ngẫu nhiên người thay thế hoặc để sinh viên thấy một đầu mối đã không còn nhận nhiệm vụ.

### 7.3. Nhập học muộn và danh sách chờ phân công

Sinh viên nhập học muộn cần một đợt bổ sung, cùng quy tắc kiểm tra và dấu vết phê duyệt. Danh sách Chờ phân công phải có nguyên nhân, đơn vị chịu trách nhiệm và thời hạn xử lý theo chính sách trường.

Danh sách này không phải **danh sách chờ đăng ký học phần**. Một sinh viên có thể đã có lớp sinh hoạt và cố vấn nhưng vẫn chờ chỗ ở một lớp học phần, hoặc ngược lại nếu trường cho phép đăng ký trước khi hoàn tất phân công.

Không biến việc thiếu chỗ quản lý hành chính thành mất tư cách sinh viên nếu không có quy định riêng làm căn cứ.

### 7.4. Đổi ngành, đổi chương trình hoặc chuyển cơ sở

Trước hết phải có quyết định thay đổi hồ sơ đào tạo tương ứng. Xếp sang lớp mới không tự chứng minh rằng việc đổi ngành đã được phê duyệt.

Cần đánh giá lại lớp phù hợp, phạm vi cố vấn, chương trình áp dụng và thời điểm chuyển. Các lần đăng ký, điểm, học phí hay công nhận tín chỉ được xử lý ở nghiệp vụ tương ứng, không bị xóa vì đổi lớp sinh hoạt.

### 7.5. Hoãn nhập học, rút hồ sơ hoặc nhập học lại

- Nếu hoãn trước ngày phân công có hiệu lực: hủy hoặc chấm dứt phân công tương lai theo căn cứ hợp lệ, giải phóng khả năng tiếp nhận.
- Nếu rút sau khi đã có hiệu lực: kết thúc đúng ngày được duyệt và giữ lịch sử, không xóa như chưa từng tồn tại.
- Nếu nhập học lại: kiểm tra hồ sơ theo học và chương trình sẽ áp dụng theo quyết định của trường. Không mặc nhiên khôi phục lớp và cố vấn cũ.

### 7.6. Điều chỉnh hồi tố

Có thể phát hiện một sinh viên bị xếp nhầm từ đầu kỳ. Cần tách **ngày nghiệp vụ có hiệu lực** và **ngày hệ thống ghi nhận điều chỉnh**. Khi cho phép hồi tố, báo cáo đã chốt và danh sách bàn giao có thể bị ảnh hưởng.

Phải ghi ai phê duyệt, vì sao hồi tố, dữ liệu nào được thay thế và báo cáo nào cần phát hành lại. Không sửa thời gian cho “đẹp dữ liệu” mà làm mất bằng chứng ban đầu.

## 8. Ranh giới với học vụ và đăng ký học phần

Cố vấn cần dữ liệu học vụ để hướng dẫn, nhưng phân công cố vấn không phải một quyền vượt mọi kiểm tra học vụ.

| Tình huống | Cần căn cứ vào đâu? | Điều không được làm chỉ từ lớp sinh hoạt hoặc lời cố vấn |
|---|---|---|
| Kiểm tra tiên quyết | Chương trình áp dụng cho khóa/hồ sơ theo học, kết quả học tập và chính sách học vụ có hiệu lực | Dùng chương trình khóa mới nhất thay cho chương trình của sinh viên |
| Đăng ký trùng lịch | Lịch thực tế các lớp học phần và chính sách xung đột lịch của trường | Cho rằng cùng lớp sinh hoạt thì chắc chắn không trùng lịch |
| Tranh suất cuối, danh sách chờ | Chỉ tiêu, thứ tự ưu tiên và trạng thái đăng ký của lớp học phần | Ưu tiên ngầm người cùng lớp sinh hoạt hoặc tự chuyển thứ tự chờ |
| Học lại | Lần đăng ký cũ, kết quả trước đó và quy tắc học lại/cải thiện tương ứng | Tạo “lớp sinh hoạt học lại” để thay thế lần đăng ký mới |
| Phúc khảo | Kết quả của lần thi hoặc thành phần đánh giá, thời hạn và thẩm quyền xử lý | Cho cố vấn trực tiếp sửa điểm vì là người phụ trách sinh viên |
| Công nhận tín chỉ | Quyết định công nhận và đối sánh với chương trình áp dụng | Đánh dấu đạt tiên quyết chỉ vì sinh viên đã được xếp lớp |

Ví dụ, An K27 đã có quyết định công nhận một học phần tương đương. Cố vấn có thể thấy quyết định đó để hướng dẫn kế hoạch, nhưng việc đủ điều kiện tiên quyết chỉ được xác nhận sau khi dữ liệu công nhận đã hợp lệ theo chính sách của EDU-A và gắn đúng chương trình CNTT-2027-v1. Tên lớp CNTT-K27-A không phải bằng chứng công nhận.

## 9. Thực thi hàng loạt, kiểm soát lỗi và khả năng truy vết

### 9.1. Một đợt phân bổ cần tái hiện được

Bản ghi đợt nên giữ:

- Phiên bản chính sách và cấu hình chỉ tiêu/tải dùng để đề xuất.
- Tập hồ sơ và thời điểm chốt dữ liệu.
- Kết quả đề xuất, kết quả phê duyệt và kết quả thực thi, vì ba tập có thể khác nhau.
- Các hồ sơ bị bỏ qua, xung đột hoặc cần ngoại lệ.
- Mã yêu cầu để nhận diện lần gửi lại cùng một thao tác.

Nếu người dùng gửi lại cùng mã yêu cầu và cùng nội dung, trả lại kết quả đã có. Nếu cùng mã nhưng nội dung thay đổi, cần báo xung đột yêu cầu hoặc tạo đợt mới theo quy trình, không âm thầm coi là lần chạy cũ.

### 9.2. Đồng thời không chỉ là chuyện sĩ số

Giữa lúc xem trước và thực thi có thể xảy ra:

- Bộ phận khác đổi trạng thái nhập học.
- Một đợt khác đã chiếm chỗ hoặc tải cố vấn.
- Người duyệt thay phiên bản cấu hình.
- Hồ sơ được chuyển chương trình.
- Người khác đã phân công chính cho chính hồ sơ đó.

Vì vậy, khi chốt từng hồ sơ, cần kiểm tra trạng thái và phiên bản dữ liệu đang dùng. Nếu xung đột, ghi rõ lý do và đưa về xử lý lại. Không thực thi máy móc phương án cũ trên dữ liệu mới.

### 9.3. Báo cáo phải trả lời đúng câu hỏi

Một báo cáo tại thời điểm T nên phân biệt:

- Tổng hồ sơ đủ điều kiện tại thời điểm chốt.
- Hồ sơ đã có phân công chính đang hiệu lực.
- Hồ sơ đã duyệt nhưng chờ ngày hiệu lực.
- Hồ sơ chờ phân công theo từng nguyên nhân.
- Hồ sơ bị rút hoặc hoãn trước thực thi.
- Tải cố vấn hiện tại và tải đã cam kết trong tương lai.

Không đếm bản ghi đầu vào trùng thành hai sinh viên. Không cộng các phân công đã kết thúc vào tải hiện tại. Nếu báo cáo dùng định nghĩa tải khác với màn hình phân công, phải giải thích rõ khác biệt, không để hai bộ phận cùng dùng từ “sĩ số” nhưng tính hai cách.

## 10. Quyền truy cập và thông tin công bố

Sinh viên cần biết kết quả của mình, không mặc nhiên được tải toàn bộ danh sách bạn học cùng thông tin cá nhân. Cố vấn cần dữ liệu đủ để làm nhiệm vụ, không mặc nhiên được xem mọi hồ sơ tuyển sinh hoặc mọi ghi chú nhạy cảm.

Các nguyên tắc áp dụng cho mô hình này:

- Phạm vi xem gắn với phân công có hiệu lực và quyền công vụ; quyền mở rộng cần có căn cứ.
- Khi kết thúc phân công, quyền truy cập của cố vấn được thu hồi hoặc thu hẹp theo chính sách lưu trữ của trường.
- Danh sách công bố chỉ chứa trường dữ liệu được duyệt; không kèm chẩn đoán y tế, hoàn cảnh gia đình hoặc ghi chú nội bộ.
- Phụ huynh không tự có quyền xem chỉ vì có quan hệ gia đình; phải theo cơ chế được trường cho phép và điều kiện áp dụng.
- Mã sinh viên, lớp, cố vấn, ngày hiệu lực và đầu mối hỗ trợ thường đủ cho thông báo cá nhân. Không gửi lý do nhạy cảm vào thông báo nhóm.
- Nhật ký ghi rõ người xem/sửa theo mức cần thiết của hệ thống; không ghi tràn dữ liệu nhạy cảm vào thông báo lỗi.

## 11. Sản phẩm mẫu: phân bổ đầu khóa K27

### 11.1. Dữ kiện

Sử dụng cơ sở giả định EDU-A, chính sách NH-2027-v1 ở trên. Tất cả thời điểm trong tình huống theo giờ địa phương của CS1. Đợt B01 chốt hồ sơ lúc 16:00 ngày 20/08/2027; phân công dự kiến có hiệu lực từ 00:00 ngày 01/09/2027.

Các hồ sơ đều cùng chương trình CNTT-2027-v1, khóa K27, cơ sở CS1 và hình thức chính quy:

| Hồ sơ | Trạng thái tại lúc chốt | Thứ tự xử lý được duyệt |
|---|---|---:|
| E01 – An | Đã xác nhận nhập học, đủ dữ liệu | 1 |
| E02 – Bình | Đã xác nhận nhập học, đủ dữ liệu | 2 |
| E03 – Chi | Đã xác nhận nhập học, đủ dữ liệu | 3 |
| E04 – Dũng | Đã xác nhận nhập học, đủ dữ liệu | 4 |
| E05 – Hà | Đã xác nhận nhập học, đủ dữ liệu | 5 |
| E06 – Lan | Đã xác nhận nhập học, đủ dữ liệu | 6 |
| E07 – Minh | Đã xác nhận nhập học, đủ dữ liệu | 7 |
| E08 – Nga | Chưa xác nhận nhập học; chưa có quyết định nhập học có điều kiện | Không có |

Tệp đầu vào có thêm một dòng lặp nguyên hồ sơ E03. Mã hồ sơ theo học là căn cứ nhận diện trùng.

Nguồn tiếp nhận tại ngày hiệu lực:

| Nguồn | Chỉ tiêu hoặc tải tối đa | Đã có trước B01 |
|---|---:|---:|
| Lớp CNTT-K27-A | 3 sinh viên | 0 |
| Lớp CNTT-K27-B | 3 sinh viên | 0 |
| Cố vấn CV01 | 3 hồ sơ theo học | 0 |
| Cố vấn CV02 | 3 hồ sơ theo học | 0 |

Hai lớp tiếp nhận đúng nhóm trên, hai cố vấn đều hợp lệ trong thời gian dự kiến. Chưa có nguồn khác được duyệt. Mỗi hồ sơ phải nhận đồng thời lớp chính và cố vấn chính.

Quy tắc phân bổ riêng cho B01:

1. Xử lý theo thứ tự được duyệt trong bảng.
2. Chọn lớp còn chỗ có ít thành viên hơn; nếu bằng nhau chọn A trước B.
3. Chọn cố vấn còn tải có ít hồ sơ hơn; nếu bằng nhau chọn CV01 trước CV02.
4. Hồ sơ không đủ cả hai nguồn được giữ Chờ phân công, không vượt giới hạn.
5. Không có ưu tiên bổ sung hoặc ngoại lệ trong bài tập.

Sau khi B01 hoàn tất, ở một nhánh độc lập, E02 được duyệt hoãn nhập học trước ngày hiệu lực. Phân công tương lai của E02 được hủy theo quyết định; EDU-A cho phép phân bổ bổ sung E07 vào khả năng tiếp nhận được giải phóng.

Ở một nhánh độc lập khác, lớp A còn đúng một chỗ khi hai yêu cầu hợp lệ đồng thời xin chỗ đó. Giả sử cả hai đều có cố vấn còn tải; không có quy định cho vượt chỉ tiêu.

### 11.2. Yêu cầu đầu ra

1. Tính số hồ sơ đầu vào, số hồ sơ duy nhất, số đủ điều kiện và số phân công thành công của B01.
2. Lập bảng lớp và cố vấn cho từng hồ sơ thành công.
3. Nêu trạng thái E07, E08 và cách xử lý dòng E03 bị lặp.
4. Với nhánh E02 hoãn, xác định nguồn được giải phóng và kết quả phân bổ bổ sung E07.
5. Với nhánh tranh chỗ cuối, nêu kết quả hợp lệ và bằng chứng cần có.
6. Nếu An được gán lớp A, hệ thống có thể tự đăng ký An vào mọi lớp học phần “dành cho A” không? Cần thêm những kiểm tra gì?

### 11.3. Kết quả phân bổ đầu-cuối

**Số lượng B01:**

- 9 dòng đầu vào, gồm 8 hồ sơ theo học duy nhất.
- 7 hồ sơ đủ điều kiện; E08 chưa đủ điều kiện.
- 6 hồ sơ được phân công; 1 hồ sơ đủ điều kiện còn chờ vì nguồn tiếp nhận đã hết.
- Dòng E03 lặp không tạo thêm phân công và không chiếm thêm tải.

**Kết quả theo đúng quy tắc đã cho:**

| Hồ sơ | Lớp chính | Cố vấn chính |
|---|---|---|
| E01 | A | CV01 |
| E02 | B | CV02 |
| E03 | A | CV01 |
| E04 | B | CV02 |
| E05 | A | CV01 |
| E06 | B | CV02 |
| E07 | Chờ phân công | Chờ phân công |
| E08 | Chưa đủ điều kiện | Chưa đủ điều kiện |

A và B có 3 người mỗi lớp; CV01 và CV02 có 3 hồ sơ mỗi người. Tổng 6 người ở lớp phải đối chiếu được với đúng 6 hồ sơ có cố vấn, không chỉ khớp bằng tổng đếm.

**Nhánh E02 hoãn:** hủy phân công tương lai B/CV02 của E02, bảo toàn lịch sử quyết định. Khi đó B và CV02 còn hai hồ sơ. Theo quy tắc phân bổ bổ sung, E07 có thể được nhận B và CV02 sau khi được duyệt. Tổng phân công tương lai trở lại 6. Không cộng nhánh này vào số thành công ban đầu của B01 như thể B01 đã nhận 7 người cùng lúc.

**Nhánh tranh chỗ cuối:** đúng một yêu cầu được ghi nhận; yêu cầu còn lại nhận kết quả hết chỗ hoặc xung đột có thể xử lý lại. Cần xác định yêu cầu nào đã chốt thành công, chỉ tiêu sau cập nhật và không có phân công nửa vời. Không thể xác định người thắng chỉ từ dữ kiện “gửi đồng thời”; cơ chế phân xử phải phù hợp chính sách trường.

**Đăng ký học phần:** không tự suy ra từ lớp sinh hoạt. Nếu trường có quy trình đăng ký theo nhóm, vẫn cần căn cứ chương trình của An, tiên quyết, kỳ học, lịch, chỉ tiêu và quy tắc đăng ký. Phải tạo lần đăng ký riêng và ghi rõ nguồn thao tác. Phân công cố vấn không tự miễn các kiểm tra này.

### 11.4. Hồ sơ bàn giao và tiêu chí nghiệm thu

Để hoàn tất sản phẩm mẫu, giả định người duyệt ND01 có đúng thẩm quyền tại EDU-A đã duyệt quyết định QD-B01 ngày 21/08/2027, và các điều kiện không thay đổi khi chốt. Các mã này cũng là dữ liệu giả định. Kết quả lưu trữ và bàn giao của nhánh B01 gốc gồm:

| Thành phần đầu ra | Giá trị/kết quả của B01 |
|---|---|
| Căn cứ | EDU-A; NH-2027-v1; QD-B01; người duyệt ND01; đợt B01 |
| Phạm vi | K27, CS1, chính quy, CNTT-2027-v1 |
| Mốc thời gian | Chốt 16:00 ngày 20/08/2027; hiệu lực 00:00 ngày 01/09/2027 theo giờ CS1 |
| Kết quả chính | Sáu cặp thành viên lớp/cố vấn cho E01–E06 như bảng trên, cùng ngày hiệu lực; liên kết quyết định riêng cho từng hồ sơ |
| Chờ xử lý | E07: hết cả chỗ lớp và tải cố vấn, đơn vị quản lý đào tạo nhận xử lý bổ sung; không tạo nửa cặp phân công |
| Chưa đủ điều kiện | E08: chưa xác nhận nhập học và chưa có quyết định nhập học có điều kiện; chuyển đúng đầu mối xác minh, không tiêu thụ nguồn |
| Dòng lặp | Dòng E03 thứ hai được nhận diện trùng, không phát sinh thêm thành viên hoặc tải |
| Bàn giao theo thời điểm | Ngày 21/08 là phân công đã duyệt chờ hiệu lực, chưa phải danh sách đang thuộc lớp; tại 01/09 kích hoạt nếu điều kiện vẫn hợp lệ |
| Công bố | Mỗi sinh viên nhận kết quả cá nhân; mỗi cố vấn nhận đúng phạm vi được giao; đơn vị quản lý nhận cả danh sách chờ và lý do |

Bộ tiêu chí nghiệm thu cho cùng sản phẩm:

| Mã | Given — tiền điều kiện | When — hành động | Then — kết quả quan sát được |
|---|---|---|---|
| AC01 | E01 đủ điều kiện, A và CV01 còn nguồn tại ngày hiệu lực | Chốt phân công E01 trong B01 | Ghi đủ cả hai quan hệ, cùng căn cứ QD-B01 và cùng ngày hiệu lực; mỗi nguồn tăng đúng một |
| AC02 | B01 gốc đã nhận đủ sáu hồ sơ | Xử lý E07 | E07 chờ có lý do, tổng mỗi lớp vẫn 3 và tải mỗi cố vấn vẫn 3 |
| AC03 | Kết quả E03 đã chốt | Xử lý lại dòng trùng cùng hồ sơ trong đầu vào B01 | Không có thêm một quan hệ chính hoặc một đơn vị tải nào |
| AC04 | Nhánh độc lập E02 hoãn đã có quyết định hủy phân công tương lai | Duyệt bổ sung E07 | Giải phóng B/CV02 rồi nhận E07 vào đúng hai nguồn đó; lịch sử E02 còn truy được |
| AC05 | Hai yêu cầu tranh chỗ cuối của nhánh độc lập | Cả hai cùng chốt | Một yêu cầu thành công, một yêu cầu có lý do chưa phân; không vượt chỉ tiêu, không có nửa kết quả |
| AC06 | Cặp phân công đã lưu nhưng gửi thông báo thất bại | Thử gửi lại thông báo | Giữ nguyên kết quả nghiệp vụ, chỉ cập nhật nhật ký gửi; không tạo phân công mới |

### 11.5. Vì sao chọn thiết kế này?

1. **Lưu quan hệ theo hồ sơ theo học, không chỉ theo người:** cùng một người có thể học nhiều chương trình; dùng studentEnrollmentId tránh gán nhầm cố vấn hoặc chương trình giữa hai hồ sơ.
2. **Chốt lớp và cố vấn cùng một đơn vị xử lý:** trong chính sách EDU-A, đủ một nguồn nhưng thiếu nguồn kia chưa phải hoàn tất. Cách này làm báo cáo sáu thành công phản ánh đúng sáu cặp, không che khuất phân công dở dang.
3. **Giữ hiệu lực tương lai và kiểm tra lại khi chốt/kích hoạt:** ngày duyệt khác ngày bắt đầu quản lý. Cách này không hiển thị sai đầu mối hiện tại và phát hiện được cố vấn thôi công tác trước ngày nhận nhiệm vụ.
4. **Tách lịch sử quyết định và gửi thông báo:** điều chỉnh E02 vẫn truy được căn cứ, còn lỗi email không làm tái thực thi phân bổ. Hai nhánh ngoại lệ độc lập không được cộng vào số thành công của B01 gốc.

## 12. Các ca kiểm thử nghiệp vụ tiêu biểu

| Ca | Điều kiện | Kết quả cần quan sát |
|---|---|---|
| Phân công hợp lệ | Đủ điều kiện, đúng nhóm, còn lớp và tải | Có đúng một lớp chính, một cố vấn chính, đúng hiệu lực và quyết định |
| Chương trình chưa xác định | Hồ sơ chưa có curriculumVersionId hợp lệ | Không suy từ tên lớp; trả lý do để đơn vị có trách nhiệm xử lý |
| Hồ sơ lặp | Cùng studentEnrollmentId xuất hiện hai lần | Chỉ một kết quả, không tăng tải hai lần |
| Cố vấn không đúng phạm vi | Còn tải nhưng không được phụ trách chương trình | Không phân công; không coi còn tải là đủ điều kiện |
| Lớp hoặc cố vấn hết nguồn | Chỉ một trong hai còn khả năng nhận | Theo mô hình EDU-A, không lưu nửa kết quả dưới trạng thái hoàn tất |
| Trạng thái đổi sau xem trước | Hồ sơ đã rút trước lúc thực thi | Không thực thi phương án cũ cho hồ sơ đó |
| Tranh chỗ cuối | Hai yêu cầu cùng thấy một chỗ | Không vượt chỉ tiêu, mỗi yêu cầu có kết quả rõ ràng |
| Gửi lại cùng yêu cầu | Cùng mã yêu cầu và nội dung | Trả kết quả cũ, không tạo thêm lịch sử phân công như một nghiệp vụ mới |
| Chuyển lớp có hiệu lực tương lai | Đã có lớp cũ đến thời điểm chuyển | Không chồng khoảng hiệu lực; không hủy lần đăng ký học phần |
| Đổi cố vấn mặc định của lớp | Sinh viên đã có phân công chính chốt trước đó | Không âm thầm thay cố vấn từng sinh viên |
| Lỗi thông báo | Phân công đã ghi thành công | Giữ kết quả, cho gửi lại thông báo có kiểm soát |
| Người không có quyền xem | Cố vấn ngoài phạm vi hoặc tài khoản sinh viên khác | Không lộ danh sách và ghi chú không được phép |
| Hồi tố hợp lệ | Có quyết định, ngày hiệu lực trước ngày ghi nhận | Giữ cả thời điểm nghiệp vụ và thời điểm cập nhật, truy được căn cứ |

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Dùng lớp sinh hoạt A làm bằng chứng đã đăng ký mọi lớp học phần dành cho A | Nhầm nhóm quản lý với lần ghi danh; có thể bỏ qua tiên quyết, kỳ học, lịch và chỉ tiêu lớp học phần | Sai: gán A là tạo đăng ký. Đúng: chỉ lưu thành viên lớp sinh hoạt; nếu có đăng ký nhóm thì chạy nghiệp vụ riêng theo chương trình áp dụng và lưu từng lần đăng ký |
| Suy chương trình từ tên lớp hoặc dùng bản mới nhất của ngành | Tên lớp không chứng minh phiên bản; sinh viên khóa cũ có thể bị kiểm tra sai tiên quyết hoặc công nhận tín chỉ | Đối chiếu curriculumVersionId của hồ sơ theo học; thiếu liên kết thì yêu cầu bổ sung, không tự gán theo tên lớp |
| Ghi lớp trước rồi báo Hoàn tất dù cố vấn đã hết tải | Hai quan hệ được cập nhật rời rạc trái mô hình EDU-A; báo cáo và đầu mối hỗ trợ không khớp | Kiểm tra và ghi cả cặp trong cùng ranh giới xử lý; nếu thiếu một nguồn thì không ghi nửa kết quả, trả Chờ phân công kèm nguyên nhân |
| Dùng sĩ số ở màn hình xem trước để chốt chỗ cuối | Dữ liệu đã cũ khi một đợt khác vừa nhận người; lớp hoặc cố vấn bị vượt giới hạn | Kiểm tra lại chỉ tiêu, tải và phiên bản tại lúc ghi; hai yêu cầu cạnh tranh chỉ một được chốt, yêu cầu còn lại nhận lý do rõ ràng |
| Ghi đè mã lớp/cố vấn hiện tại khi có quyết định chuyển | Mất lịch sử, tạo khoảng hiệu lực chồng nhau hoặc làm báo cáo quá khứ đổi theo dữ liệu mới | Kết thúc quan hệ cũ và mở quan hệ mới theo khoảng nửa mở; lưu quyết định và ngày ghi nhận riêng, không xóa các lần đăng ký học phần |
| Chạy lại toàn bộ phân bổ vì email báo lỗi | Đồng nhất giao dịch nghiệp vụ với truyền tin; sinh thêm quan hệ hoặc tính tải hai lần | Tra kết quả theo mã yêu cầu; kết quả đã ghi thì giữ nguyên, chỉ gửi lại thông báo có nhật ký và giới hạn dữ liệu đúng người nhận |

## Bài thực hành

Các bài dưới đây độc lập với nhau và với B01. Nếu không nói khác, dùng mô hình EDU-A / NH-2027-v1, K27, CS1, chính quy, CNTT-2027-v1; mỗi hồ sơ cần đồng thời một lớp chính và một cố vấn chính. Dữ liệu thời gian theo giờ CS1. Không cộng số lượng giữa các bài.

### Bài 1 — Sàng lọc đầu vào

Đợt T01 nhận đúng ba hồ sơ chưa có phân công. P01 đã xác nhận nhập học, có mã sinh viên và đủ thông tin theo phạm vi trên. P02 đã xác nhận nhập học và có mã sinh viên, nhưng curriculumVersionId còn trống. P03 có đủ mã và chương trình nhưng chưa xác nhận nhập học, không có quyết định nhập học có điều kiện. Chưa xét giới hạn nguồn ở bước này.

**Đầu ra:** bảng P01–P03 gồm đủ điều kiện tạo phương án hay chưa, lý do và việc cần làm tiếp. Nêu vì sao không thể lấy chương trình của P02 từ tên lớp mong muốn.

### Bài 2 — Chuyển phân công đúng thời điểm

P10 đang thuộc A và CV01 từ 00:00 ngày 01/09/2027, chưa có ngày kết thúc. Quyết định QD-T02 hợp lệ duyệt chuyển đồng thời sang B và CV02 từ 00:00 ngày 15/10/2027. B và CV02 hợp lệ, còn nguồn trong toàn bộ khoảng nhận mới. Các lần đăng ký học phần của P10 vẫn hợp lệ và không thuộc phạm vi quyết định này.

**Đầu ra:** bốn khoảng hiệu lực trước/sau cho hai quan hệ cũ và hai quan hệ mới; lớp/cố vấn của P10 tại 23:59 ngày 14/10 và 00:00 ngày 15/10; tác động hoặc không tác động tới đăng ký học phần. Dùng khoảng nửa mở.

### Bài 3 — Tranh chỗ cuối và gửi lại yêu cầu

Tại ngày hiệu lực 01/09/2027, lớp A có 2/3 thành viên và CV01 có tải 2/3. P20 và P21 đều đủ điều kiện, chưa có phân công, cùng xin A/CV01 bằng hai mã yêu cầu khác nhau; không có nguồn thay thế hoặc ngoại lệ vượt giới hạn. Không có dữ kiện về yêu cầu nào được chốt trước. Sau đó, yêu cầu thắng được gửi lại với cùng mã và nội dung.

**Đầu ra:** tập kết quả hợp lệ cho hai hồ sơ, sĩ số/tải sau chốt, ba bằng chứng cần kiểm tra, và kết quả của lần gửi lại. Không tự chọn người thắng chỉ từ thứ tự tên hồ sơ.

### Bài 4 — Thiết kế đầu ra đợt khi hai nguồn không cân bằng

Đợt T04 nhận sáu dòng: Q01, Q02, Q02 lặp nguyên dữ liệu, Q03, Q04, Q05. Q01–Q04 đều đủ điều kiện, xử lý theo thứ tự Q01, Q02, Q03, Q04. Q05 chưa xác nhận nhập học, không có quyết định nhập học có điều kiện. Mỗi mã chỉ một hồ sơ theo học; chưa hồ sơ nào có phân công. Các phân công mới cùng có hiệu lực từ 01/09/2027 và tất cả nguồn dưới đây đúng phạm vi, có hiệu lực tại ngày đó:

| Nguồn | Đã cam kết trước T04 | Giới hạn tại ngày hiệu lực |
|---|---:|---:|
| A | 1 | 3 |
| B | 1 | 2 |
| CV01 | 1 | 2 |
| CV02 | 1 | 2 |

Trong từng nhóm nguồn, chọn nơi còn khả năng nhận có số đã cam kết ít hơn; hòa thì A trước B, CV01 trước CV02. Không giữ thêm chỗ lớp cho hồ sơ chưa nhận được cố vấn. Giả định đợt được duyệt, không có thay đổi đồng thời; riêng thông báo cho Q01 bị lỗi sau khi kết quả đã lưu.

**Đầu ra:** bảng kết quả Q01–Q05; sáu số đếm gồm dòng đầu vào, hồ sơ duy nhất, đủ điều kiện, thành công, chờ nguồn, chưa đủ điều kiện; sĩ số/tải sau đợt. Viết ba tiêu chí Given–When–Then cho thiếu tải cố vấn, lỗi thông báo và quyền xem danh sách bàn giao.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.**

| Hồ sơ | Có thể đưa vào phương án? | Lý do và việc tiếp theo |
|---|---|---|
| P01 | Có | Đã xác nhận và đủ thông tin phạm vi; bước sau mới kiểm tra lớp và tải, chưa kết luận đã phân công |
| P02 | Chưa | Thiếu phiên bản chương trình để kiểm tra tương thích; bộ phận quản lý xác minh liên kết hồ sơ theo học, không suy từ tên lớp |
| P03 | Chưa | Không thỏa điều kiện nhập học và không có quyết định cho nhánh có điều kiện; chuyển xác minh nhập học, không giữ chỗ quản lý |

Chương trình là căn cứ của hồ sơ theo học, không phải hệ quả của việc chọn lớp. Gán ngược sẽ che mất lỗi dữ liệu và ảnh hưởng tư vấn học vụ về sau.

**Bài 2.** Quan hệ lớp cũ A và cố vấn cũ CV01 cùng có khoảng `[01/09/2027 00:00, 15/10/2027 00:00)`. Quan hệ lớp mới B và cố vấn mới CV02 cùng có khoảng `[15/10/2027 00:00, không có ngày kết thúc)`, chờ quyết định tiếp theo. Lưu QD-T02, người thực hiện và ngày ghi nhận điều chỉnh.

Tại 14/10 lúc 23:59, kết quả là A/CV01; tại 15/10 lúc 00:00 là B/CV02. Mốc kết thúc không thuộc khoảng cũ nên không có hai lớp/cố vấn chính cùng hiệu lực. Không hủy hoặc tạo lại lần đăng ký học phần vì QD-T02 không có nội dung điều chỉnh chúng.

**Bài 3.** Chỉ một trong P20/P21 nhận A/CV01, hồ sơ kia chờ do nguồn đã hết hoặc nhận xung đột để xử lý lại có lý do. A và CV01 đều đạt 3/3, không phải 4/3. Không đủ dữ kiện kết luận ai thắng; cơ chế chốt phải tuân chính sách và lưu dấu vết.

Ba bằng chứng tối thiểu: (1) kết quả theo từng mã yêu cầu và hồ sơ; (2) quan hệ đã chốt cùng căn cứ, ngày hiệu lực và đối chiếu tổng nguồn sau cập nhật; (3) kiểm chứng chỉ một cặp được thêm, không có nửa cặp hoặc hai phân công chính cho cùng hồ sơ. Gửi lại mã/nội dung của yêu cầu thắng trả kết quả cũ, không tăng tải, vì đó là thử lại cùng thao tác chứ không phải quyết định mới.

**Bài 4.**

| Hồ sơ | Kết quả | Giải thích |
|---|---|---|
| Q01 | A / CV01, đã duyệt chờ hiệu lực | Hai nguồn cùng có số cam kết 1 nên dùng quy tắc hòa |
| Q02 | B / CV02, đã duyệt chờ hiệu lực | B và CV02 còn 1, ít hơn A và CV01 đang có 2; dòng lặp không thêm quan hệ |
| Q03 | Chờ phân công | Hai cố vấn đều hết tải; không giữ riêng chỗ A còn lại |
| Q04 | Chờ phân công | Cũng thiếu tải cố vấn; không vượt giới hạn để hoàn tất đợt |
| Q05 | Chưa đủ điều kiện | Chưa xác nhận và không có quyết định nhập học có điều kiện |

Số đếm lần lượt: **6 dòng, 5 hồ sơ duy nhất, 4 đủ điều kiện, 2 thành công, 2 chờ nguồn, 1 chưa đủ điều kiện**. A đạt 2/3, B đạt 2/2, CV01 và CV02 đều 2/2. Có một chỗ lớp chưa dùng nhưng không thể nhận thêm hồ sơ hoàn tất vì tải cố vấn là nút giới hạn. Trước 01/09, các số này là tải/sĩ số đã cam kết tại ngày hiệu lực, không phải tất cả đều đang hiệu lực ở hiện tại.

- **Given** Q03 đủ điều kiện và A còn chỗ nhưng cả hai cố vấn hết tải; **When** chốt Q03; **Then** không tạo riêng thành viên A, ghi Chờ phân công với lý do thiếu cố vấn, số nguồn không đổi. Điều này bảo vệ quy tắc hoàn tất theo cặp.
- **Given** cặp của Q01 đã lưu và gửi thông báo lỗi; **When** thử gửi lại; **Then** giữ nguyên hai quan hệ và tải, chỉ cập nhật nhật ký thông báo. Lỗi truyền tin không đảo quyết định.
- **Given** CV01 được phân công Q01 trong T04 và không có quyền mở rộng; **When** xem bàn giao tại ngày hiệu lực; **Then** chỉ thấy Q01 trong phạm vi T04 và các trường được duyệt, không thấy Q02 hoặc ghi chú nhạy cảm. Các hồ sơ cũ chỉ được xem nếu cũng thuộc phạm vi công vụ hợp lệ, không suy quyền từ việc tham gia đợt.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao khóa duy nhất của phân công nên gắn với hồ sơ theo học và khoảng hiệu lực, thay vì chỉ gắn với mã người học?
2. Khi đổi cố vấn mặc định của lớp, điều gì phải xảy ra trước khi các phân công cá nhân đã chốt được thay đổi?
3. Vì sao Chờ phân công không đồng nghĩa với Chưa xác nhận nhập học hoặc mất tư cách sinh viên?
4. Cùng thuộc một lớp sinh hoạt có chứng minh hai sinh viên cùng kỳ học, cùng lần đăng ký hoặc cùng lần thi không? Vì sao?
5. Vì sao bản xem trước phải lưu phiên bản chính sách nhưng vẫn cần kiểm tra lại dữ liệu khi thực thi?
6. Lời xác nhận của cố vấn có tự thay thế được quyết định công nhận tín chỉ hay kết quả phúc khảo không? Cần căn cứ nào thay thế lời xác nhận đó?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Một người có thể có nhiều hồ sơ theo chương trình hoặc cơ sở khác nhau; mỗi hồ sơ còn có lịch sử thay đổi. Phạm vi hồ sơ và khoảng hiệu lực cho phép xác định đúng một quan hệ chính tại thời điểm hỏi, không trộn các chương trình của cùng người.
2. Phải có quy trình điều chỉnh được duyệt, xác định danh sách ảnh hưởng, ngày kết thúc/bắt đầu, tải và thông tin bàn giao. Đổi giá trị mặc định chỉ tác động đề xuất mới; tự sửa quan hệ đã chốt sẽ làm mất căn cứ quyết định.
3. Chờ phân công có thể chỉ vì lớp hoặc cố vấn chưa sẵn sàng dù hồ sơ nhập học đã hợp lệ. Trạng thái nhập học và trạng thái phân công trả lời hai câu hỏi khác nhau; thay tư cách người học cần căn cứ riêng của trường.
4. Không. Lớp sinh hoạt phục vụ quản lý; kỳ học là khoảng tổ chức đào tạo, lần đăng ký gắn sinh viên với lớp học phần, lần thi gắn với hoạt động đánh giá. Cần tra đúng các bản ghi đó thay vì suy từ nhóm quản lý.
5. Phiên bản chính sách giúp tái hiện vì sao đề xuất được tạo; kiểm tra lại giúp phát hiện trạng thái nhập học, chỉ tiêu, tải hoặc hiệu lực công tác đã đổi. Một phương án từng đúng không bảo đảm vẫn hợp lệ khi ghi chính thức.
6. Không. Công nhận tín chỉ phải dựa quyết định hợp lệ và đối sánh chương trình áp dụng của hồ sơ; phúc khảo phải theo hồ sơ, kết quả và thẩm quyền của lần thi/thành phần đánh giá liên quan. Vai trò tư vấn không tự mang quyền quyết định các nghiệp vụ đó.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Mỗi hồ sơ được kiểm tra trạng thái nhập học và quyết định có điều kiện còn hiệu lực nếu dùng nhánh đó; hồ sơ chưa đạt có lý do riêng.
- [ ] Phạm vi EDU-A, NH-2027-v1, khóa, cơ sở, hình thức đào tạo và curriculumVersionId được ghi rõ; không suy chương trình từ tên lớp.
- [ ] Dòng trùng được nhận diện bằng studentEnrollmentId; gửi lại cùng mã yêu cầu và nội dung không tạo thêm quan hệ hoặc tải.
- [ ] Chỉ tiêu lớp và tải cố vấn được kiểm tra tại khoảng hiệu lực cần nhận, gồm cả cam kết tương lai, không chỉ dựa màn hình xem trước.
- [ ] Kết quả thành công của EDU-A luôn có đủ cặp lớp/cố vấn; thiếu một nguồn thì không ghi nửa cặp dưới nhãn Hoàn tất.
- [ ] Ca tranh chỗ cuối có đúng một yêu cầu thành công, không vượt nguồn và tra được kết quả của cả hai yêu cầu.
- [ ] Không có hai lớp chính hoặc hai cố vấn chính chồng khoảng hiệu lực trong cùng phạm vi; ca chuyển mốc nửa mở cho kết quả đúng tại ranh giới.
- [ ] Hoãn, rút, thôi công tác và điều chỉnh hồi tố đều có quyết định/căn cứ, lịch sử trước/sau và người duyệt; không xóa dấu vết để sửa số liệu.
- [ ] Báo cáo tách đủ điều kiện, chưa đủ điều kiện, chờ nguồn, đã duyệt chờ hiệu lực và đang hiệu lực; số thành viên đối chiếu được với đúng hồ sơ có cố vấn.
- [ ] Lỗi gửi thông báo chỉ kích hoạt gửi lại, không tái phân bổ; danh sách sinh viên/cố vấn được kiểm thử quyền xem và loại dữ liệu được công bố.
- [ ] Phân lớp hoặc chuyển cố vấn không tự tạo/hủy lần đăng ký, thay đổi điểm, lần thi, phúc khảo hay công nhận tín chỉ; các kiểm tra học vụ dùng chương trình và chính sách tương ứng.

## 13. Kết luận

Xếp lớp sinh hoạt và phân công cố vấn ban đầu là việc xác lập quan hệ quản lý, hỗ trợ cho một hồ sơ theo học. Kết quả tốt không chỉ là điền được hai mã vào hồ sơ, mà phải đúng đối tượng, đúng chương trình theo khóa, đủ nguồn tiếp nhận, rõ hiệu lực và truy được quyết định.

Ba điểm cần giữ xuyên suốt:

1. Không đồng nhất lớp sinh hoạt với lớp học phần hoặc với chương trình áp dụng.
2. Không phân công vượt chỉ tiêu, vượt tải hay chồng hiệu lực chỉ vì phương án xem trước từng hợp lệ.
3. Không để phân công cố vấn trở thành đường tắt bỏ qua tiên quyết, trùng lịch, đăng ký, lần thi, phúc khảo hoặc công nhận tín chỉ.

Mọi điều kiện và ngoại lệ cuối cùng phải quay về đúng cơ sở đào tạo, phiên bản chính sách và thẩm quyền đang áp dụng.

## Tài liệu tham khảo

Các nguồn sau dùng để tra cứu khung quản lý đào tạo và hỗ trợ sinh viên; không biến chính sách giả định NH-2027-v1 thành quy định pháp luật hoặc quy chế của mọi trường. Khi triển khai, cần xác định văn bản còn áp dụng và các quyết định chính thức của đúng cơ sở đào tạo. Dẫn trang gốc chính thức để tra theo tên văn bản, không giả định một đường dẫn tệp cụ thể.

1. **Bộ Giáo dục và Đào tạo — Thông tư 08/2021/TT-BGDĐT, Quy chế đào tạo trình độ đại học.** Tra cứu khung tổ chức đào tạo, chương trình và trách nhiệm quy định cụ thể của cơ sở, làm căn cứ phân biệt quan hệ quản lý với nghiệp vụ học vụ. Nguồn chính thức: [Bộ Giáo dục và Đào tạo](https://moet.gov.vn/).
2. **Bộ Giáo dục và Đào tạo — Thông tư 10/2016/TT-BGDĐT, Quy chế công tác sinh viên đối với chương trình đào tạo đại học hệ chính quy.** Tra cứu tổ chức quản lý sinh viên và hoạt động hỗ trợ để xác định trách nhiệm của đơn vị quản lý, lớp sinh viên và đầu mối hỗ trợ, sau đó đối chiếu quy định cố vấn của trường. Nguồn chính thức: [Cơ sở dữ liệu quốc gia về văn bản pháp luật](https://vbpl.vn/).
3. **European Commission — ECTS Users’ Guide (2015).** Tra cứu nội dung hướng dẫn và tư vấn cho người học, thông tin chương trình và lộ trình học tập để thiết kế bàn giao cho cố vấn; đây là nguồn tham chiếu, không phải quy định bắt buộc về sĩ số hoặc tải cố vấn tại EDU-A. Nguồn chính thức: [European Education Area](https://education.ec.europa.eu/).
