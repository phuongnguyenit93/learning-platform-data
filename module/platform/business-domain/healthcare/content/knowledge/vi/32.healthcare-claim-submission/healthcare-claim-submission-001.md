# Bộ hồ sơ đề nghị thanh toán từ lượt khám và các chứng từ nguồn

> **Trọng tâm bài học:** Tạo gói bằng chứng nội bộ có thể tái lập từ đúng lượt khám, các đối tượng nguồn và phiên bản đã chọn. **Nguyên tắc cốt lõi:** Phép cộng khớp chỉ là một điều kiện; thiếu liên kết, sai phiên bản hoặc vượt quyền truy cập vẫn phải chặn chốt, thay vì sửa dữ liệu tổng hợp cho khớp.

> **Phạm vi bài học:** Phân tích cách tạo một **gói bằng chứng giả lập để rà soát nội bộ** từ lượt khám, trạng thái dịch vụ, chứng từ nguồn và lịch sử thay đổi. Gói dùng trong lớp học, không phải bộ hồ sơ bảo hiểm thật, biểu mẫu yêu cầu thanh toán, hướng dẫn mã hóa, nộp hoặc truyền hồ sơ. Không sử dụng dữ liệu người bệnh thật; không suy diễn quyền lợi bảo hiểm, nghĩa vụ pháp lý, quyết định tài chính hay kết luận chuyên môn y tế.

## Mục tiêu học tập

- Phân biệt hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định, xác nhận thực hiện và tài liệu đầu ra khi chọn nguồn cho một gói giả lập.
- Lập danh mục tham chiếu xác định được ID, phiên bản, vai trò hiện hành/lịch sử và lý do chọn hoặc loại từng nguồn.
- Kiểm chứng tổng dòng, phần phân bổ từng bên và thu/hoàn bằng điểm lớp học, không đếm lặp hoặc tự chuyển phần chênh lệch giữa các bên.
- Thiết kế điều kiện chặn chốt cho lịch hẹn trùng, ánh xạ định danh chưa duyệt, hoàn chưa xác nhận và tài liệu bị thay thế.
- Viết tiêu chí nghiệm thu cho rà soát độc lập, thay đổi nguồn và thu hồi quyền mà vẫn giữ được dấu vết bản gói cũ.

## 1. Bài toán nghiệp vụ cần giải quyết

Một lượt khám có thể liên quan tới nhiều hệ thống và nhiều thời điểm ghi nhận. Bộ phận tiếp nhận biết người bệnh nào đến cơ sở; bộ phận thực hiện biết dịch vụ nào đã hoàn thành; bộ phận thu ngân biết khoản nào đã thu hoặc hoàn; nhóm quản lý kết quả biết tài liệu nào đã được thay thế. Một tệp tổng hợp không thể tự chứng minh rằng tất cả dữ liệu này thuộc cùng lượt khám và cùng một thời điểm chốt.

Trong bài này, tên gọi **bộ hồ sơ đề nghị thanh toán** được giới hạn thành **gói bằng chứng nội bộ**. Gói giúp người rà soát trả lời bốn câu hỏi:

1. Gói đang nói về hồ sơ người bệnh và lượt khám nào?
2. Mỗi dòng tổng hợp xuất phát từ đối tượng nguồn, phiên bản và sự kiện nào?
3. Dữ liệu về dịch vụ, kết quả và các khoản phân bổ mô phỏng có khớp nhau không?
4. Nếu nguồn thay đổi sau khi chốt, có xác định được bản cũ, phạm vi ảnh hưởng và người chịu trách nhiệm xử lý không?

Đầu ra cần đạt là khả năng tái lập: hai người có quyền phù hợp, cùng đọc một phiên bản gói và cùng bộ nguồn đã chốt, phải chỉ ra được cùng các dòng được chọn, dòng bị loại và lý do. “Đủ tệp đính kèm” chưa đồng nghĩa “đủ bằng chứng”.

Bài học tập trung vào nghiệp vụ y tế. Các khái niệm BA nền tảng như stakeholder, use case hay cách viết yêu cầu được giả định đã có ở module BUSINESS_ANALYSIS.

## 2. Phân biệt các đối tượng trước khi gom hồ sơ

### 2.1. Những đối tượng không được dùng thay nhau

| Đối tượng | Ý nghĩa trong bài | Không được suy ra chỉ từ đối tượng này |
|---|---|---|
| Hồ sơ người bệnh | Định danh nghiệp vụ của một người giả lập, kèm lịch sử đối chiếu định danh | Có một dịch vụ đã thực hiện hay một khoản phải trả |
| Lịch hẹn | Ý định bố trí thời gian, địa điểm, nguồn lực | Người bệnh đã đến hoặc đã phát sinh lượt khám |
| Lượt khám | Ngữ cảnh vận hành gắn các hoạt động trong một lần tiếp nhận đã xác định | Mọi chỉ định liên quan đều đã thực hiện |
| Chỉ định dịch vụ | Yêu cầu thực hiện một công việc; có thể đổi hoặc hủy | Đã hoàn thành công việc, đã có kết quả hoặc đã thu tiền |
| Xác nhận thực hiện | Bằng chứng trạng thái hoàn thành/hủy theo nguồn phụ trách | Chất lượng hay nội dung chuyên môn của dịch vụ |
| Kết quả/tài liệu đầu ra | Tài liệu gắn với hoạt động, có trạng thái và lịch sử phiên bản | Tự động phát sinh một dòng thu hoặc thay đổi số tiền |
| Dòng ghi nhận phí mô phỏng | Dòng giá trị được giảng viên cung cấp để tập đối chiếu | Quyền lợi bảo hiểm hoặc nghĩa vụ thanh toán thực tế |
| Chứng từ thu/hoàn mô phỏng | Sự kiện nhận/hoàn giá trị trong dữ liệu bài tập | Toàn bộ các bên đã hoàn thành phần trách nhiệm được phân bổ |
| Gói bằng chứng | Tập tham chiếu có phiên bản, phạm vi và quyết định rà soát | Chấp nhận thanh toán của một bên bên ngoài |

HL7 FHIR R4 phân biệt Appointment cho việc sắp lịch với Encounter cho ngữ cảnh lượt tương tác thực tế. Bài dùng sự phân biệt khái niệm đó để tránh lấy lịch hẹn làm bằng chứng thực hiện dịch vụ, không triển khai giao diện trao đổi dữ liệu. Xem [Encounter, mục Boundaries and Relationships](https://hl7.org/fhir/R4/encounter.html#bnr).

### 2.2. Quan hệ phải truy được theo từng mắt xích

Một dòng được chọn vào bảng đối chiếu phải truy được ít nhất theo chuỗi:

**Lượt khám → chỉ định → trạng thái thực hiện → dòng giá trị mô phỏng → phân bổ mô phỏng → chứng từ thu/hoàn nếu có.**

Nếu loại dịch vụ giả lập có tài liệu đầu ra bắt buộc theo quy tắc lớp học, chuỗi còn phải nối tới **đúng phiên bản tài liệu đầu ra**. Nếu không yêu cầu loại tài liệu đó, ghi rõ “không áp dụng” và lý do; không tạo tài liệu rỗng để làm đủ số lượng.

Quan hệ giữa các đối tượng không nhất thiết một-một:

- Hai lịch hẹn có thể trùng nhau nhưng không chứng minh có hai lượt thực hiện.
- Một lượt khám có nhiều chỉ định; chỉ định bị hủy vẫn cần được giải thích trong lịch sử.
- Một kết quả có nhiều phiên bản nhưng không vì thế có nhiều dịch vụ phải tính giá trị.
- Một chứng từ thu có thể liên quan nhiều dòng. Tổng hợp chứng từ sau khi nối với các dòng không được đếm lại toàn bộ số thu cho mỗi dòng.
- Một hồ sơ người bệnh có thể có mã cũ sau khi được người có thẩm quyền phê duyệt gộp. Việc đổi mã hiển thị không cho phép xóa dấu vết mã nguồn.

## 3. Gói bằng chứng gồm những lớp nào?

Không bắt đầu bằng danh sách tên biểu mẫu. Hãy bắt đầu bằng câu hỏi cần chứng minh và nguồn chịu trách nhiệm trả lời. Các nhóm dưới đây là cấu trúc **do bài học đề xuất**, không phải thành phần hồ sơ bắt buộc của một cơ quan hay doanh nghiệp bảo hiểm.

| Lớp bằng chứng | Câu hỏi rà soát | Thông tin tối thiểu trong gói học tập |
|---|---|---|
| Ngữ cảnh | Gói thuộc ai, lượt nào, bản nào? | Mã người giả lập, mã lượt, mã gói, phiên bản, mốc chốt |
| Liên kết định danh | Vì sao tài liệu mang mã cũ vẫn thuộc lượt này? | Tham chiếu quyết định gộp đã duyệt, phiên bản ánh xạ, mã nguồn được giữ lại |
| Hoạt động dịch vụ | Dòng nào đã hoàn thành, chưa thực hiện hoặc đã hủy? | Mã chỉ định, mã xác nhận trạng thái, phiên bản, lý do chọn/loại |
| Tài liệu đầu ra | Tài liệu nào được phép dùng để đối chiếu tại mốc chốt? | Mã tài liệu và phiên bản; quan hệ thay thế; trạng thái phát hành mô phỏng |
| Giá trị mô phỏng | Tổng hợp nào được tính từ những dòng nào? | Tham chiếu bảng giá trị nguồn và các dòng đã chọn, không tự đặt giá |
| Phân bổ mô phỏng | Phần của từng bên là bao nhiêu theo đề bài? | Tham chiếu bảng phân bổ được cung cấp, phiên bản và tình trạng xác nhận nội bộ |
| Dòng thu/hoàn mô phỏng | Đã nhận, đã hoàn và còn chênh bao nhiêu? | Mã sự kiện nguồn, chiều thu/hoàn, giá trị, liên kết dòng hoặc bảng phân bổ |
| Kiểm soát | Ai tạo, ai rà soát, nguồn nào còn vướng? | Kết quả kiểm tra, lỗi chặn, người xử lý, quyết định và dấu vết thay đổi |

Một **danh mục tham chiếu nguồn** (manifest) liệt kê các nguồn được sử dụng. Manifest không cần chứa toàn bộ nội dung của từng tài liệu. Nó cần đủ để xác định đúng nguồn, phiên bản, quan hệ với lượt khám và lý do được dùng.

FHIR R4 DocumentReference mô tả metadata của một tài liệu, khác với chính tài liệu được tham chiếu. Khái niệm này hữu ích khi tách “bản ghi trong danh mục” khỏi “nội dung bằng chứng”; bài không yêu cầu dùng cấu trúc FHIR. Xem [DocumentReference, Scope and Usage và Boundaries and Relationships](https://hl7.org/fhir/R4/documentreference.html).

## 4. Chọn nguồn, chốt phiên bản và xử lý mâu thuẫn

### 4.1. Mỗi thuộc tính có một nguồn chịu trách nhiệm

Gói tổng hợp không được tự trở thành nơi sửa mọi sự thật nghiệp vụ. Trong mô hình học tập:

- Nhóm tiếp nhận xác nhận liên kết giữa người giả lập và lượt khám.
- Nhóm quản lý định danh cung cấp quyết định gộp đã được duyệt và ánh xạ mã cũ.
- Nhóm dịch vụ sở hữu trạng thái thực hiện hoặc hủy.
- Nhóm quản lý tài liệu sở hữu trạng thái phát hành và quan hệ thay thế kết quả.
- Nhóm đối chiếu giá trị cung cấp bảng giá trị, bảng phân bổ và sự kiện thu/hoàn giả lập.
- Người lập gói chỉ chọn, liên kết và báo mâu thuẫn; không sửa nguồn cho khớp tổng.

Ví dụ, bảng tổng hợp ghi “hoàn thành” nhưng nguồn dịch vụ đã ghi “hủy” là mâu thuẫn phải quay về chủ nguồn. Không giải quyết bằng cách đổi chữ trong bản tổng hợp hoặc xóa dòng hủy khỏi lịch sử.

### 4.2. Định danh phải kèm phiên bản

Tham chiếu `DOC-A` chỉ nói tới một tài liệu theo định danh logic. Tham chiếu `DOC-A@v2` nói rõ bản đã được sử dụng. Khi tài liệu được điều chỉnh, gói cũ vẫn phải giải thích được nó từng dùng bản nào, thay vì tự chuyển sang bản mới mà không để lại dấu vết.

Danh mục nguồn nên ghi:

- Mã và loại đối tượng nguồn; mã hệ thống nguồn giả lập nếu cần phân biệt.
- Phiên bản cụ thể, trạng thái tại thời điểm chốt và mốc ghi nhận.
- Lượt khám liên quan; mã người giả lập tại nguồn và tham chiếu ánh xạ nếu có.
- Mục đích sử dụng: tính tổng, giải thích dòng bị loại, chứng minh trạng thái hay giải thích lịch sử.
- Quan hệ thay thế/điều chỉnh và lý do chọn bản hiện tại.
- Người hoặc vai trò xác nhận; các lỗi còn mở.

Không dùng “tệp mới nhất trong thư mục” làm quy tắc chọn. Bản mới hơn có thể là bản nháp chưa phát hành, một lượt khác hoặc tài liệu không có thẩm quyền thay thế bản đang dùng.

FHIR R4 Provenance trình bày cách ghi nhận hoạt động tạo/sửa một phiên bản và các đối tượng, tác nhân liên quan. Tài liệu cũng lưu ý tham chiếu phải có thông tin phiên bản khi cần phân biệt các phiên bản. Bài vận dụng ý tưởng truy nguyên này cho gói học tập. Xem [Provenance, Scope and Usage và Background and Context](https://hl7.org/fhir/R4/provenance.html).

### 4.3. Chốt là một quyết định có điều kiện

Mốc chốt chỉ có ý nghĩa khi biết những nguồn nào đã được kiểm tra và nguồn nào còn chưa tới. Một gói có thể đủ tệp đang thấy nhưng vẫn thiếu sự kiện hoàn giá trị hoặc quyết định gộp vừa được duyệt ở nguồn khác.

Quy tắc của bài tập:

1. Chọn nguồn theo phạm vi lượt khám và các quan hệ đã được xác nhận.
2. Chốt từng phiên bản, không chỉ ghi ngày lập gói.
3. Ghi rõ lỗi hoặc phụ thuộc chưa hoàn tất; không dùng giá trị không rõ làm số không.
4. Rà soát lại nếu một nguồn trọng yếu thay đổi trước khi gói được chốt.
5. Nếu nguồn đổi sau khi chốt, giữ gói cũ bất biến, đánh dấu cần đánh giá ảnh hưởng và tạo bản gói tiếp theo khi cần.

Đây là quy tắc nội bộ cho lớp học, không phải quy trình nộp bổ sung hay điều chỉnh yêu cầu thanh toán thực tế.

## 5. Luồng lập và rà soát nội bộ

```mermaid
flowchart TD
    A[Chọn lượt khám giả lập] --> B[Đối chiếu định danh và phạm vi nguồn]
    B --> C[Lập danh mục ID và phiên bản nguồn]
    C --> D[Đối chiếu thực hiện, tài liệu, giá trị và thu hoàn]
    D --> E{Còn lỗi chặn?}
    E -->|Có| F[Giao chủ nguồn xử lý, giữ trạng thái chờ]
    F --> C
    E -->|Không| G[Người khác rà soát nội bộ]
    G --> H{Đúng phiên bản và đúng phạm vi truy cập?}
    H -->|Chưa đạt| F
    H -->|Đạt| I[Chốt bản gói học tập bất biến]
    I --> J{Nguồn trọng yếu thay đổi?}
    J -->|Có| K[Gắn cờ ảnh hưởng, giữ bản cũ, lập bản mới]
    K --> C
```

### 5.1. Các trạng thái chỉ áp dụng trong mô phỏng

| Trạng thái gói | Ý nghĩa | Điều kiện ra khỏi trạng thái |
|---|---|---|
| Đang tập hợp | Đang chọn nguồn và kiểm tra liên kết | Có danh mục nguồn và kết quả kiểm tra ban đầu |
| Chờ xử lý nguồn | Có lỗi chặn, mâu thuẫn hoặc dữ kiện chưa xác nhận | Chủ nguồn cung cấp phiên bản hoặc xác nhận giải quyết |
| Sẵn sàng rà soát nội bộ | Chưa thấy lỗi chặn trong phạm vi kiểm tra | Người rà soát độc lập xem cùng bản nguồn được chốt |
| Đã chốt nội bộ | Đã ghi nhận người duyệt và cố định nội dung gói | Không sửa trực tiếp; chỉ chuyển sang cần đánh giá ảnh hưởng khi có sự kiện |
| Cần đánh giá ảnh hưởng | Nguồn hoặc quyền xem có thay đổi liên quan | Có quyết định giữ kết luận cũ hoặc tạo bản gói mới, kèm lý do |
| Được thay thế | Có bản gói tiếp theo được chốt | Bản cũ chỉ phục vụ lịch sử trong phạm vi quyền được cấp |

“Đã chốt nội bộ” không có nghĩa đã gửi cho bên nào, được bảo hiểm chấp nhận, đã được trả tiền hay đã kết thúc đối chiếu thu/hoàn.

### 5.2. Bốn nhóm điều kiện cần kiểm tra

**Đúng phạm vi:** mọi nguồn được chọn phải thuộc lượt khám hoặc có quan hệ giải thích rõ. Không kéo toàn bộ hồ sơ người bệnh vào gói chỉ vì cùng mã người.

**Đúng trạng thái:** dịch vụ có bằng chứng hoàn thành khi được chọn vào tổng thực hiện; dòng hủy có nguồn giải thích; tài liệu đầu ra đúng trạng thái của bài tập. Chỉ định tồn tại hoặc đã thu giá trị không đủ thay cho xác nhận thực hiện.

**Đúng phiên bản:** không còn tham chiếu mơ hồ; bản bị thay thế không được dùng như bản hiện hành. Bản cũ vẫn có thể được giữ dưới vai trò “lịch sử”, tách khỏi tập dùng để ra kết luận.

**Đối chiếu nhất quán:** tổng dòng, phân bổ từng bên và thu/hoàn được tính ở đúng mức chi tiết; chênh lệch được giải thích, không tự động ghi nhận thành phần của người bệnh.

## 6. Sản phẩm mẫu: gói bằng chứng nội bộ PKT-DEMO-71

### 6.1. Dữ kiện và giới hạn

Tất cả mã trong phần này do bài học tạo ra. Đơn vị giá trị là **điểm mô phỏng**, không quy đổi tiền thật, không dùng để định giá hay xác định quyền lợi. “NB-DEMO” là vai người bệnh giả lập; “BH-DEMO” là vai bên bảo hiểm giả lập trong bảng phân bổ do giảng viên cho sẵn. Các tỷ lệ bên dưới không được suy ra thành chính sách thực tế.

- `PID-71` và `PID-71B` đã được người phụ trách định danh xác nhận là hồ sơ trùng trong kịch bản.
- Quyết định `MAP-71@v1` đã được phê duyệt, ánh xạ mã cũ `PID-71B` sang mã đại diện `PID-71`. Các đối tượng nguồn giữ mã gốc và liên kết tới quyết định này.
- `APT-71@v1` và `APT-71-D@v2` là hai lịch hẹn trùng. Bản thứ hai đã hủy với lý do đặt trùng; chỉ có một lượt tiếp nhận hợp lệ `ENC-71@v1`.
- Có ba yêu cầu dịch vụ giả lập A, B, C. Kịch bản không chứa nội dung chẩn đoán hoặc điều trị.
- Dịch vụ C đã thu phần giá trị mô phỏng trước khi bị hủy; sự kiện hoàn đã có trong bộ dữ liệu.
- Tài liệu đầu ra của A có bản điều chỉnh. Bài chỉ kiểm tra quan hệ phiên bản, không đọc hay diễn giải nội dung chuyên môn.

### 6.2. Nguồn của từng dòng

Các mã A, B, C chỉ là nhãn trong lớp học, không phải mã hóa dùng trong hồ sơ bảo hiểm.

| Dòng | Yêu cầu và bằng chứng hoạt động | Tài liệu đầu ra tại mốc chốt | Giá trị trước hủy | Giá trị còn lại | NB-DEMO còn chịu theo đề | BH-DEMO còn chịu theo đề |
|---|---|---|---:|---:|---:|---:|
| A | `ORD-A@v1`, `ACT-A@v1`: hoàn thành | `DOC-A@v2` thay `DOC-A@v1` | 400 | 400 | 100 | 300 |
| B | `ORD-B@v1`, `ACT-B@v1`: hoàn thành | `DOC-B@v1` | 300 | 300 | 150 | 150 |
| C | `ORD-C@v2`, `ACT-C@v2`: đã hủy trước thực hiện | Không áp dụng vì chưa thực hiện, có nguồn hủy | 200 | 0 | 0 | 0 |
| **Tổng** | | | **900** | **700** | **250** | **450** |

`CHG-71@v1` ghi nhận tổng ban đầu 900; `CHG-71@v2` ghi nhận tổng còn lại 700 sau khi loại C khỏi tập tính giá trị còn lại. `ALLOC-71@v2` là nguồn của phân bổ sau hủy. Bản phân bổ trước hủy `ALLOC-71@v1` cho NB-DEMO chịu 450, BH-DEMO chịu 450; phần 200 của C khi đó thuộc NB-DEMO.

Nguồn thu/hoàn gồm:

- `RCV-71@v1`: đã nhận từ NB-DEMO 450 điểm.
- `RFD-71@v1`: đã hoàn cho NB-DEMO 200 điểm, liên kết dòng C và sự kiện hủy.
- Dữ liệu bài tập xác nhận chưa nhận điểm nào từ BH-DEMO tại mốc chốt. Đây là dữ kiện rõ ràng, không phải suy từ một ô trống.

### 6.3. Danh mục nguồn rút gọn

| Tham chiếu | Vai trò trong gói | Cách sử dụng |
|---|---|---|
| `ENC-71@v1` | Neo phạm vi lượt khám | Chọn nguồn liên quan, không tự kéo thêm lượt khác |
| `MAP-71@v1` | Giải thích định danh cũ | Cho phép truy vết nguồn mang `PID-71B` sau phê duyệt gộp |
| `APT-71-D@v2` | Giải thích lịch hẹn bị hủy do trùng | Chỉ làm bằng chứng loại trùng, không tạo thêm dòng thực hiện |
| `ORD-A@v1`, `ACT-A@v1`, `DOC-A@v2` | Chuỗi bằng chứng cho A | Bản đầu ra dùng để rà soát là v2 |
| `DOC-A@v1` | Lịch sử bị thay thế | Không dùng thay v2, không tính thành một dịch vụ thứ hai |
| `ORD-B@v1`, `ACT-B@v1`, `DOC-B@v1` | Chuỗi bằng chứng cho B | Đối chiếu một dòng hoạt động hoàn thành |
| `ORD-C@v2`, `ACT-C@v2` | Giải thích hủy C | Không yêu cầu kết quả cho hoạt động chưa thực hiện |
| `CHG-71@v2`, `ALLOC-71@v2` | Nguồn giá trị và phân bổ hiện hành của bài | Tính tổng còn lại và phần mỗi bên theo đề |
| `CHG-71@v1`, `ALLOC-71@v1` | Giải thích số ban đầu | Chỉ dùng để nối lịch sử trước và sau hủy |
| `RCV-71@v1`, `RFD-71@v1` | Nguồn thu/hoàn | Đếm mỗi sự kiện đúng một lần |

Đây là bảng tham chiếu giảng dạy, không phải checklist chứng từ nộp cho bên bảo hiểm. Một tham chiếu được liệt kê không tự cấp quyền mở nội dung nguồn.

### 6.4. Đối chiếu giá trị, không suy luận chính sách

Từ những số đã cho, người học kiểm tra:

- Giá trị còn lại: `900 − 200 = 700`.
- Tổng phân bổ còn lại: `250 + 450 = 700`.
- Thu ròng từ NB-DEMO: `450 − 200 = 250`.
- Phần NB-DEMO còn chênh trong bài: `250 − 250 = 0`.
- Phần BH-DEMO chưa nhận theo dữ kiện: `450 − 0 = 450`.
- Tổng giá trị còn lại: `thu ròng 250 + phần chưa nhận 450 = 700`.

Không trừ 200 lần nữa từ tổng 700, vì `CHG-71@v2` đã phản ánh việc hủy C. Không cộng số thu 450 ba lần khi nối chứng từ với ba dòng. Không chuyển 450 của BH-DEMO sang NB-DEMO chỉ vì chưa nhận được; mọi thay đổi phân bổ phải có nguồn mới trong bài tập và được rà soát lại.

Các phép tính chỉ kiểm tra sự khớp nhau của dữ kiện giả lập. Chúng không xác nhận một khoản được bảo hiểm chi trả hoặc một người có nghĩa vụ thanh toán thật.

### 6.5. Diễn biến hai bản gói

**Bản `PKT-DEMO-71@v1`:** người lập đã dùng `CHG-71@v2` và `ALLOC-71@v2` nhưng còn tham chiếu `DOC-A@v1` như tài liệu đầu ra hiện hành. Người rà soát phát hiện nguồn tài liệu đã có `DOC-A@v2` thay thế. Bản gói v1 ở trạng thái chờ xử lý nguồn, không được chốt dù các phép cộng đều đúng.

**Xử lý:** nhóm quản lý tài liệu xác nhận v2 là bản được phát hành trong kịch bản, có quan hệ thay thế v1. Người lập không chỉnh sửa nội dung tài liệu; họ cập nhật lựa chọn tham chiếu ở một bản gói mới. Lịch sử ghi lý do đổi nguồn và người xác nhận.

**Bản `PKT-DEMO-71@v2`:** sử dụng `DOC-A@v2` cho đối chiếu; giữ liên kết v1 trong lớp lịch sử; các nguồn giá trị vẫn là `CHG-71@v2` và `ALLOC-71@v2` vì dữ kiện không có thay đổi giá trị. Một người khác rà soát các liên kết, phép tính và phạm vi truy cập trước khi chốt nội bộ.

Nếu có `DOC-A@v3` sau đó, gói v2 không tự đổi nội dung. Nó được gắn cờ cần đánh giá ảnh hưởng. Việc sửa tài liệu đầu ra không tự chứng minh phải đổi phân bổ hay giá trị; bài cần thêm nguồn giả lập có thẩm quyền nếu kịch bản phát sinh thay đổi đó.

### 6.6. Đầu ra hoàn chỉnh để người khác kiểm chứng

Đầu ra của bài là **bảng kết luận lớp học**, đi cùng danh mục nguồn ở mục 6.3 và bảng dòng ở mục 6.2, không phải biểu mẫu giao dịch. Các nguồn chỉ là thẻ dữ kiện giả tạo, không chứa nội dung hồ sơ hay kết quả thật. Quy ước `CUT-71` là nhãn mốc chốt của bộ dữ kiện trên, không phải ngày gửi hồ sơ; `MAKER-71` và `REVIEW-71` là hai vai giả lập khác nhau.

| Thành phần đầu ra | Giá trị chốt trong mô phỏng |
|---|---|
| Định danh gói và phạm vi | `PKT-DEMO-71@v2`; chỉ `ENC-71@v1`; mã đại diện `PID-71`, giữ liên kết mã cũ qua `MAP-71@v1` |
| Nguồn tại mốc `CUT-71` | Cố định các phiên bản trong mục 6.3; tập hiện hành dùng `DOC-A@v2`, `CHG-71@v2`, `ALLOC-71@v2` |
| Tập được tính và tập giải thích | A, B được tính; C giữ để giải thích hủy; lịch hẹn trùng và `DOC-A@v1` chỉ là lịch sử, không tạo thêm dòng giá trị |
| Tổng hợp điểm không quy đổi | Còn lại 700; NB-DEMO 250; BH-DEMO 450; nhận NB-DEMO 450, hoàn 200, thu ròng 250; xác nhận nhận BH-DEMO bằng 0 |
| Chênh lệch phải giữ riêng | NB-DEMO còn chênh 0; BH-DEMO chưa nhận 450; không đổi bên chịu |
| Kết quả rà soát | `REVIEW-71` đối chiếu lại cùng tập nguồn của `MAKER-71`: không còn lỗi chặn tại `CUT-71`; cho phép chốt nội bộ |
| Dấu vết quyết định | Giữ bản gói v1 chưa được chốt; ghi lý do chọn lại tài liệu A và vai xác nhận; v2 đã chốt không được sửa trực tiếp |
| Giới hạn sử dụng | Chỉ vai được cấp quyền trong lớp học; không gửi cho bên ngoài, không làm căn cứ thanh toán thật |

**Ba điểm thiết kế và lý do lựa chọn:**

1. **Chốt theo tập phiên bản, không theo tên tệp.** Người rà soát có thể lặp lại kết luận tại `CUT-71`; bản nháp mới hơn không tự trở thành bằng chứng hiện hành.
2. **Tách tập tính tổng khỏi tập giải thích.** C và bản tài liệu cũ vẫn hiện diện trong lịch sử nhưng không làm tăng số hoạt động hoặc trừ điểm lần hai; tổng 700 vẫn truy được về 900 trừ 200.
3. **Tách người lập, người rà soát và chủ nguồn.** Người lập không vừa sửa nguồn vừa tự chứng nhận; các quyết định truy cập và rà soát gắn với đúng vai, đúng bản gói.

**Tiêu chí nghiệm thu Given–When–Then của sản phẩm mẫu:**

| Mã | Given: dữ kiện | When: thao tác trong mô phỏng | Then: đầu ra bắt buộc |
|---|---|---|---|
| AC-1 | A, B hoàn thành; C đã hủy và có sự kiện hoàn; các nguồn đã cố định như mục 6.3 | `REVIEW-71` rà soát v2 | Chọn A, B; tổng 700, phân bổ 250/450, thu ròng 250; cho phép chốt nội bộ sau khi kiểm tra quyền |
| AC-2 | Nguồn xác nhận `DOC-A@v2` đã thay v1, nhưng gói chọn v1 như hiện hành | Người rà soát kiểm tra nguồn | Chặn chốt, ghi lỗi phiên bản và giao nhóm quản lý tài liệu; không sửa nội dung tài liệu |
| AC-3 | Nguồn đã hủy C nhưng chưa xác nhận `RFD-71@v1` | Người lập tính thu/hoàn | Giữ trạng thái chờ xử lý nguồn, không ghi đã hoàn 200; số nhận 450 không bị sửa để che khoản chờ |
| AC-4 | V2 đã chốt, sau đó có `DOC-A@v3` | Nhận thông báo thay đổi giả lập | Giữ nội dung v2, gắn cờ đánh giá ảnh hưởng; chỉ tạo bản tiếp theo khi có quyết định và nguồn cần thiết |

AC-2 và AC-3 là các nhánh độc lập để thử lỗi; không cộng chúng thành dữ kiện mới của kết luận đã chốt ở bảng trên. Việc đạt các tiêu chí này chỉ chứng minh thiết kế lớp học nhất quán.

## 7. Quyền truy cập và phân công xử lý

Đọc được danh sách tài liệu không đồng nghĩa được đọc toàn bộ tài liệu. Bản tổng hợp số liệu cũng có thể nhạy cảm nếu liên kết được với người thật; vì vậy bài chỉ dùng mã và nội dung hoàn toàn giả lập.

| Vai trò giả lập | Được làm | Giới hạn quan trọng |
|---|---|---|
| Tiếp nhận | Xác nhận lượt, lịch hẹn và quan hệ định danh trong phạm vi công việc | Không tự quyết định gộp hồ sơ hoặc đổi phân bổ |
| Quản lý định danh | Rà soát và phê duyệt ánh xạ hồ sơ trùng theo kịch bản | Không xóa dấu vết mã cũ; không gộp chỉ vì tên giống nhau |
| Chủ nguồn dịch vụ | Xác nhận hoàn thành/hủy và cung cấp bản nguồn đúng | Không sửa gói đã chốt; không tự đổi chứng từ thu/hoàn |
| Quản lý tài liệu | Xác nhận bản phát hành và quan hệ thay thế | Không để người lập gói tự sửa nội dung kết quả |
| Nhóm đối chiếu giá trị | Cung cấp dòng giá trị, phân bổ và thu/hoàn của bài tập | Không suy quyền lợi thật hoặc lấp chênh lệch bằng giá trị tự đặt |
| Người lập gói | Lập danh mục, phát hiện mâu thuẫn, chuyển chủ nguồn | Không sửa nguồn và không tự duyệt bản do mình lập |
| Người rà soát | Kiểm tra một phiên bản gói, ghi quyết định nội bộ | Chỉ mở nội dung cần cho mục đích được cấp quyền |
| Người kiểm tra dấu vết | Kiểm tra ai đã thao tác gì, khi nào, với bản nào | Không mặc nhiên được xem mọi nội dung chuyên môn |

Thiết kế cần tách hai loại dấu vết:

- **Dấu vết nguồn gốc:** bản gói này được tạo từ những nguồn, phiên bản và hoạt động nào.
- **Nhật ký thao tác/truy cập:** ai xem, lập, thay tham chiếu hoặc duyệt bản gói; thao tác thành công hay bị từ chối.

FHIR R4 AuditEvent tập trung vào ghi nhận sự kiện phục vụ kiểm tra an ninh và sử dụng dữ liệu; Provenance tập trung vào bối cảnh hình thành đối tượng. Bài chỉ mượn sự phân biệt này, không coi một loại nhật ký thay thế được loại còn lại. Xem [AuditEvent, Scope and Usage và Background and Context](https://hl7.org/fhir/R4/auditevent.html).

Nếu quyền xem bị thu hồi, hệ thống phải kiểm tra lại khi người dùng mở nguồn hoặc gói. Giữ lịch sử để kiểm tra không có nghĩa tiếp tục cấp quyền nội dung đã bị thu hồi. Trong mô hình này, không gửi gói, sao chép nội dung hoặc mở quyền cho bên ngoài.

## 8. Các nhánh ngoại lệ cần đưa vào yêu cầu

### 8.1. Có lịch hẹn trùng, chưa rõ số lượt thực tế

Đừng tạo hai dòng dịch vụ chỉ vì có hai mã lịch hẹn. Gắn lỗi phạm vi và yêu cầu nhóm tiếp nhận xác nhận số lượt hợp lệ, quan hệ hủy/thay thế và nguồn thực hiện. Nếu thật sự có hai lượt khác nhau, mỗi lượt phải có bằng chứng riêng; không được tự gộp chỉ để tổng nhỏ hơn.

### 8.2. Nguồn mang mã hồ sơ cũ nhưng chưa có quyết định gộp

Giữ nguồn trong danh sách chờ đối chiếu, không tự nối theo tên hoặc số điện thoại. Chưa có phê duyệt thì chưa sử dụng giả định hai hồ sơ là một. Sau phê duyệt, dùng tham chiếu ánh xạ có phiên bản, giữ ID gốc để truy lại.

### 8.3. Dịch vụ đã hủy nhưng chưa có bằng chứng hoàn

Tách trạng thái hủy hoạt động khỏi trạng thái hoàn. Có nguồn hủy không đủ để ghi “đã hoàn”. Theo quy tắc lớp học, nhánh này là lỗi chặn chốt gói vì còn sự kiện thu/hoàn chưa xác nhận. Người lập ghi rõ phụ thuộc, chủ xử lý và giá trị đang chờ; không tự tạo sự kiện hoàn hay sửa số thu ban đầu.

### 8.4. Một nguồn chưa có phiên bản hoặc tham chiếu không truy được

Gói chưa đủ khả năng tái lập. Chủ nguồn phải cung cấp cách xác định bản cụ thể hoặc bản chụp nguồn được quản lý phù hợp trong môi trường giả lập. Không đổi trạng thái sang đã chốt chỉ vì tên tệp giống tài liệu ở một lần rà soát trước.

### 8.5. Tài liệu thay thế nhưng giá trị không đổi

Đánh giá ảnh hưởng tới bằng chứng, không tự phát sinh dòng phí mới. Ghi rõ tài liệu cũ bị thay thế, bản được chọn và nguồn xác nhận. Nếu phát sinh thay đổi giá trị, chỉ dùng dữ kiện bổ sung từ chủ nguồn; không suy từ việc “có kết quả mới”.

### 8.6. Nguồn thay đổi khi người rà soát đang mở gói

Quyết định phải gắn với đúng phiên bản đã đọc. Nếu một nguồn trọng yếu đổi trước khi xác nhận chốt, yêu cầu kiểm tra lại và ghi rõ lỗi phiên bản; không âm thầm thay nội dung dưới một quyết định cũ. Khi bản mới đã được chốt, bản cũ vẫn có lịch sử nhưng không được hiển thị như bản hiện hành.

## 9. Những câu hỏi BA cần làm rõ với chủ quy trình giả lập

Các câu hỏi dưới đây dùng để hoàn thiện thiết kế mô phỏng, không nhằm xây dựng hồ sơ thực tế:

- Đơn vị gom gói là một lượt khám, một nhóm lượt đã được xác nhận hay một phạm vi khác? Ai có quyền phê duyệt phạm vi đó?
- Những trạng thái thực hiện nào được chọn, bị loại hoặc cần chờ? Nguồn nào quyết định?
- Loại dịch vụ nào cần tài liệu đầu ra trong bài; trường hợp nào “không áp dụng” là hợp lệ?
- Quyết định gộp định danh có hiệu lực với những nguồn nào; có giữ được mã và liên kết trước gộp không?
- Bảng giá trị và phân bổ có phiên bản riêng không? Hệ thống xử lý nguồn tới muộn thế nào?
- Một chứng từ liên quan nhiều dòng được phân tách để đối chiếu thế nào mà không nhân tổng thu/hoàn?
- Ai có thể chốt gói? Người lập và người rà soát có được tách biệt không?
- Thay đổi nào chỉ cần đánh giá ảnh hưởng, thay đổi nào buộc lập bản gói mới?
- Người xem nào chỉ cần trạng thái và số tổng, người nào cần truy cập nguồn? Khi quyền bị thu hồi thì màn hình phải thể hiện ra sao?

Yêu cầu nên mô tả cả trường hợp được phép và bị chặn. Ví dụ: “Người lập chọn `DOC-A@v1` làm bản hiện hành trong khi nguồn đã xác nhận `DOC-A@v2` thay thế” phải bị phát hiện; “giữ liên kết v1 dưới mục lịch sử” có thể được chấp nhận theo quyền. Hai tình huống cùng liên quan một tài liệu nhưng khác mục đích sử dụng.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Tạo hai dòng thực hiện từ hai lịch hẹn trùng | Nhầm lịch hẹn với lượt khám, làm tăng giả số hoạt động và điểm tổng | Sai: đếm `APT-71` và `APT-71-D` thành hai lượt. Đúng: dùng `ENC-71@v1` đã xác nhận; lịch bị hủy chỉ giải thích loại trùng |
| Nối nguồn mang mã cũ bằng tên giống nhau | Bỏ qua phê duyệt định danh, có thể gán bằng chứng sai người giả lập | Chờ quyết định ánh xạ có phiên bản; chỉ nối `PID-71B` qua `MAP-71@v1`, giữ mã tại nguồn |
| Dùng tệp “mới nhất” hoặc không ghi phiên bản | Không phân biệt bản nháp, bản phát hành và bản bị thay thế; không tái lập được quyết định | Ghi ID@phiên bản, trạng thái, vai trò nguồn; trong ca mẫu dùng `DOC-A@v2`, giữ v1 riêng ở lịch sử |
| Tính nhận 450 ba lần khi nối một sự kiện với ba dòng | Tổng hợp ở sai mức chi tiết tạo 1.350 điểm nhận không tồn tại | Đếm theo khóa sự kiện `RCV-71@v1` đúng một lần, rồi mới đối chiếu bảng dòng; không khử trùng chỉ bằng giá trị số |
| Trừ C thêm 200 từ tổng đã điều chỉnh 700 | Nhầm số ban đầu với số còn lại, ghi giảm hai lần thành 500 | Đánh dấu cơ sở tính: dùng 900 − 200 = 700 hoặc dùng trực tiếp `CHG-71@v2`; không ghép cả hai cách |
| Ghi đã hoàn hoặc chuyển 450 chưa nhận sang NB-DEMO | Lấy trạng thái hủy hay thiếu dữ liệu thay cho bằng chứng thu/hoàn, tự đổi phân bổ | Chỉ ghi hoàn khi có sự kiện nguồn được xác nhận; giữ phần BH-DEMO chờ nhận theo `ALLOC-71@v2`, yêu cầu nguồn mới nếu phân bổ thay đổi |
| Ghi đè bản đã chốt hoặc cho mở nguồn chỉ vì thấy manifest | Đánh đồng lịch sử cần giữ với quyền xem hiện tại; mất khả năng truy vết và vượt phạm vi truy cập | Giữ bản chốt bất biến, đánh giá ảnh hưởng để lập bản mới; kiểm tra quyền khi mở từng nguồn, ghi nhận cả thao tác bị từ chối |

## Bài thực hành

Các bài độc lập, tăng dần độ khó. Mọi mã dưới đây là thẻ dữ kiện trừu tượng; mọi số là **điểm lớp học không quy đổi**. Chỉ lập bảng phân tích nội bộ, không tạo biểu mẫu, mã hóa hay gửi hồ sơ thật.

### Bài 1. Phân loại nguồn và chọn phạm vi

Đầu vào: `ENC-X@v1` là lượt duy nhất đã xác nhận của `PID-X`; `APT-X@v1` và `APT-X-D@v2` đặt trùng, bản D đã hủy. `ORD-X@v1` yêu cầu một hoạt động; `ACT-X@v1` xác nhận hoàn thành; `DOC-X@v1` là tài liệu phát hành theo quy tắc lớp học. `DOC-Y@v1` thuộc `ENC-Y`, không có quan hệ với X. Chưa có dữ kiện điểm thu/hoàn.

Yêu cầu: lập bảng 7 nguồn ngoài `PID-X`, ghi loại đối tượng và cách dùng hoặc lý do loại. Kết luận số lượt, số hoạt động hoàn thành và liệu có thể kết luận đã thu điểm hay chưa.

### Bài 2. Đối chiếu hủy và thu/hoàn

Đầu vào: `ENC-R@v1` có U hoàn thành 180 điểm, V đã hủy trước thực hiện 60 điểm; `CHG-R@v2` còn 180. `ALLOC-R@v2` cho NB-DEMO 80 và BH-DEMO 100. Nguồn nhận của NB-DEMO là `RCV-R@v1` bằng 140; nguồn hoàn `RFD-R@v1` bằng 60 liên kết V đã xác nhận. Nguồn xác nhận nhận BH-DEMO bằng 0. Các điều kiện khác của gói đều đạt.

Yêu cầu: tính tổng ban đầu, tổng còn lại, thu ròng, phần chưa nhận từng bên và phép đối chiếu toàn bộ. Nêu hai cách tính sai cần chặn, không tự đề xuất phân bổ khác.

### Bài 3. Nguồn đổi trong lúc rà soát

Đầu vào: bản nháp `PKT-S@v1` tham chiếu `DOC-S@v1`. Trước khi người rà soát xác nhận, chủ tài liệu phát hành `DOC-S@v2`, xác nhận v2 thay v1; nguồn điểm và phân bổ không đổi. Quy tắc lớp học yêu cầu dùng bản tài liệu được phát hành có hiệu lực tại lúc chốt. Sau khi `PKT-S@v2` dùng đúng nguồn và được chốt, một người bị thu hồi quyền mở `DOC-S`.

Yêu cầu: viết chuỗi ít nhất 5 bước cho giai đoạn trước chốt và khi thu hồi quyền; ghi bản tài liệu hiện hành, bản giữ lịch sử, điều kiện rà soát lại và thao tác phải bị từ chối. Không cần nêu nội dung tài liệu.

### Bài 4. Thiết kế điều kiện chốt gói

Đầu vào: `PKT-T@v1` gồm nguồn mang `PID-T-OLD` nhưng chưa có quyết định gộp với `PID-T`; một hoạt động đã hủy sau khi nhận 40 điểm nhưng nguồn hoàn chưa xác nhận; người tạo gói `MAKER-T` xin tự duyệt. Quy tắc mô phỏng yêu cầu ánh xạ được phê duyệt, hoàn được xác nhận trước chốt và hai vai lập/rà soát khác nhau. Giả sử không có vấn đề khác.

Yêu cầu: lập bảng 3 lỗi chặn với chủ xử lý và bằng chứng cần có để đóng lỗi; viết 3 tiêu chí Given–When–Then, gồm một ca đủ điều kiện sau khi cả ba lỗi được giải quyết. Không dùng điểm chờ hoàn làm số 0 và không thực hiện liên hệ bên ngoài.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Bảy nguồn được phân loại như sau:

| Nguồn | Loại / cách dùng |
|---|---|
| `ENC-X@v1` | Lượt khám, neo phạm vi |
| `APT-X@v1` | Lịch hẹn, giải thích kế hoạch, không chứng minh thực hiện |
| `APT-X-D@v2` | Lịch hẹn hủy do trùng, giữ lý do loại trùng |
| `ORD-X@v1` | Yêu cầu dịch vụ, nối tới hoạt động |
| `ACT-X@v1` | Xác nhận một hoạt động hoàn thành |
| `DOC-X@v1` | Tài liệu phát hành gắn hoạt động X, chọn làm nguồn đầu ra |
| `DOC-Y@v1` | Tài liệu thuộc lượt khác, loại khỏi phạm vi vì không có quan hệ đã xác nhận |

Kết luận có một lượt hợp lệ, một hoạt động hoàn thành. Chưa kết luận đã nhận hay chưa nhận điểm vì không có dữ kiện thu/hoàn; thiếu dữ kiện không đồng nghĩa số nhận bằng 0.

**Bài 2.** Ban đầu `180 + 60 = 240`; sau hủy còn `240 − 60 = 180`. Phân bổ `80 + 100 = 180`. Thu ròng NB-DEMO `140 − 60 = 80`; còn chênh `80 − 80 = 0`. BH-DEMO chưa nhận `100 − 0 = 100` do đầu vào đã xác nhận số nhận bằng 0. Toàn bộ `thu ròng 80 + chưa nhận 100 = 180`. Phải chặn trừ 60 thêm lần nữa khỏi `CHG-R@v2` và suy “đã hủy” thành “đã hoàn” mà không dùng nguồn hoàn; trạng thái và dòng sự kiện là hai bằng chứng khác nhau.

**Bài 3.** Một chuỗi đạt yêu cầu: (1) phát hiện bản được phát hành đã thay đổi trước chốt; (2) chặn xác nhận bản nháp v1 và chuyển chủ tài liệu xác nhận quan hệ thay thế; (3) tạo bản gói v2 chọn `DOC-S@v2`, giữ tham chiếu v1 chỉ dưới lịch sử và ghi lý do; (4) người khác rà soát lại đúng tập phiên bản, không đổi nguồn điểm khi chưa có dữ kiện thay đổi; (5) chốt v2 bất biến sau khi đủ điều kiện; (6) khi quyền bị thu hồi, từ chối người đó mở `DOC-S` kể cả qua liên kết trong gói, ghi nhật ký từ chối. Giữ lịch sử không gia hạn quyền xem; trạng thái chốt vẫn mô tả quyết định trước đó, không biến thành quyền truy cập vĩnh viễn.

**Bài 4.** Bảng lỗi chặn tối thiểu:

| Lỗi | Chủ xử lý trong mô phỏng | Điều kiện đóng lỗi |
|---|---|---|
| Liên kết mã cũ chưa được phê duyệt | Vai quản lý định danh | Có quyết định ánh xạ được duyệt, có phiên bản, giữ ID gốc |
| Hoàn 40 chưa xác nhận | Vai phụ trách dữ kiện thu/hoàn | Có sự kiện hoàn 40 được xác nhận, liên kết lần nhận và hoạt động hủy; không sửa số nhận cũ |
| Người lập xin tự duyệt | Vai điều phối rà soát | Gán người rà soát khác `MAKER-T`, có quyền phù hợp, ghi quyết định trên đúng phiên bản |

Ba tiêu chí mẫu: **GWT-1:** Given chưa có quyết định ánh xạ, When người lập nối hai mã để chốt, Then chặn và giữ nguồn chờ đối chiếu vì quan hệ định danh chưa có bằng chứng. **GWT-2:** Given đã xác nhận hủy nhưng hoàn chưa xác nhận, When yêu cầu chốt, Then giữ chờ xử lý và hiển thị 40 đang chờ xác nhận, không ghi đã hoàn vì hủy không thay sự kiện hoàn. **GWT-3:** Given cả ánh xạ và hoàn đều đã có nguồn xác nhận, người rà soát khác người lập và các điều kiện khác đạt, When người rà soát kiểm tra cùng phiên bản, Then cho phép chốt bất biến kèm dấu vết; sự phân công khác vai ngăn tự chứng nhận. Trong ca tự duyệt còn tồn tại, yêu cầu phải bị từ chối dù hai lỗi nguồn đã đóng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một gói có tổng điểm khớp vẫn có thể bị chặn chốt?
2. Tham chiếu `DOC-Z` khác `DOC-Z@v2` ở khả năng tái lập như thế nào?
3. Khi nào tài liệu cũ được giữ trong manifest mà không được dùng làm nguồn hiện hành?
4. Vì sao phải phân biệt “chưa có dữ kiện nhận” với “đã xác nhận nhận bằng 0”?
5. Dấu vết nguồn gốc và nhật ký truy cập trả lời hai câu hỏi khác nhau nào?
6. “Đã chốt nội bộ” có chứng minh bên bảo hiểm thật đã chấp nhận hoặc cho phép mọi người mở nguồn không? Vì sao?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Tổng chỉ kiểm tra quan hệ số học. Sai lượt, nguồn chưa xác nhận, tài liệu sai phiên bản hay thiếu quyền vẫn làm kết luận không đủ căn cứ, nên phải chặn theo đúng lỗi.
2. `DOC-Z` chỉ định danh logic, có thể trỏ tới nhiều bản theo thời gian. `DOC-Z@v2` chỉ rõ bản đã dùng, giúp hai người đối chiếu cùng dữ kiện thay vì vô tình xem hai bản khác nhau.
3. Khi cần giải thích quan hệ thay thế hoặc kết luận cũ, có thể giữ bản cũ với vai trò lịch sử và quyền phù hợp. Nó không được tham gia như bằng chứng hiện hành vì đã có bản thay thế được xác nhận.
4. Thiếu dữ kiện là chưa biết, phải giữ phụ thuộc mở; số 0 được xác nhận là một dữ kiện có nguồn để tính. Gán thiếu thành 0 che mất sự kiện đến muộn và làm sai phần chưa nhận.
5. Nguồn gốc trả lời gói được tạo từ đối tượng, phiên bản và hoạt động nào. Nhật ký truy cập trả lời ai thao tác gì, khi nào và có được phép/thành công hay bị từ chối; không loại nào tự thay đầy đủ cho loại kia.
6. Không. Đây chỉ là quyết định trong mô phỏng, không có việc gửi hoặc chấp nhận của bên ngoài. Quyền mở nguồn phải được kiểm tra riêng ở thời điểm truy cập, kể cả khi gói giữ lịch sử đã chốt.

</details>

## Checklist nghiệm thu

- [ ] Xác định một phạm vi lượt khám rõ ràng; mọi nguồn ngoài phạm vi có quan hệ được xác nhận hoặc bị loại kèm lý do.
- [ ] Không lấy lịch hẹn hoặc chỉ định làm bằng chứng hoàn thành; lịch hẹn trùng không sinh thêm dòng thực hiện.
- [ ] Nguồn dùng mã hồ sơ cũ có ánh xạ được phê duyệt, định danh phiên bản và giữ dấu vết mã gốc.
- [ ] Mỗi tham chiếu được dùng có ID, phiên bản, vai trò hiện hành/lịch sử và trạng thái tại mốc chốt.
- [ ] Dịch vụ hủy được giữ để giải thích nhưng không tính lại; tài liệu không áp dụng có lý do nghiệp vụ của bài tập.
- [ ] Tổng còn lại bằng tổng phân bổ; thu ròng và phần chưa nhận từng bên có phép đối chiếu, không đổi bên chịu khi chưa có nguồn mới.
- [ ] Mỗi sự kiện nhận/hoàn chỉ đếm một lần theo ID sự kiện; phân biệt giá trị trước điều chỉnh với sau điều chỉnh.
- [ ] Thiếu dữ kiện hoặc hoàn chưa xác nhận được ghi là phụ thuộc mở và chặn chốt theo quy tắc, không gán thành 0.
- [ ] Người rà soát khác người lập, đọc đúng tập phiên bản; mỗi quyết định gắn với bản gói đã xem.
- [ ] Nguồn đổi trước chốt buộc kiểm tra lại; nguồn đổi sau chốt có đánh giá ảnh hưởng, giữ bản cũ bất biến.
- [ ] Kiểm tra quyền khi mở gói/nguồn, kể cả liên kết lịch sử; ghi nhật ký cả thao tác bị từ chối.
- [ ] Chỉ dùng thẻ dữ kiện giả tạo và điểm không quy đổi; không có dữ liệu người thật, biểu mẫu nộp, mã hóa, liên hệ bên bảo hiểm hoặc giao dịch thật.

## 10. Tổng kết

Một gói bằng chứng tốt kết nối được **đúng người giả lập, đúng lượt khám, đúng hoạt động và đúng phiên bản nguồn**. Nó giữ riêng trạng thái thực hiện, tài liệu đầu ra, phân bổ và thu/hoàn; không lấy một trạng thái thay cho tất cả. Khi gặp mâu thuẫn, người lập chuyển về đúng chủ nguồn thay vì sửa bản tổng hợp cho đẹp.

Tình huống PKT-DEMO-71 cho thấy phép cộng đúng chưa đủ: tài liệu sai phiên bản vẫn chặn chốt; hủy một dịch vụ cần nối tới sự kiện hoàn riêng; gộp hồ sơ phải có phê duyệt và giữ mã nguồn; lịch hẹn trùng không được biến thành dịch vụ trùng. Mọi kết luận của bài chỉ có giá trị trong bộ dữ liệu lớp học.

## Tài liệu tham khảo

Các nguồn dưới đây là tài liệu chính thức về mô hình thông tin và dấu vết dữ liệu. Chúng không quy định thành phần hồ sơ bảo hiểm tại Việt Nam hoặc xác nhận thiết kế gói học tập này tuân thủ quy trình thanh toán thực tế.

1. [HL7 FHIR R4 v4.0.1: Encounter](https://hl7.org/fhir/R4/encounter.html) — phân biệt lượt khám với lịch hẹn và lưu ý ranh giới phạm vi lượt.
2. [HL7 FHIR R4 v4.0.1: DocumentReference](https://hl7.org/fhir/R4/documentreference.html) — phân biệt metadata tham chiếu và tài liệu được tham chiếu.
3. [HL7 FHIR R4 v4.0.1: Provenance](https://hl7.org/fhir/R4/provenance.html) — truy nguyên đối tượng, hoạt động, tác nhân và phiên bản.
4. [HL7 FHIR R4 v4.0.1: AuditEvent](https://hl7.org/fhir/R4/auditevent.html) — phân biệt nhật ký sự kiện với nguồn gốc hình thành đối tượng.
