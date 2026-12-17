# Quản lý yêu cầu thay đổi và ngăn mở rộng phạm vi ngoài kế hoạch

## 1. Vì sao dự án BI cần kiểm soát yêu cầu thay đổi?

Business Intelligence (BI) biến dữ liệu thành báo cáo hỗ trợ quyết định kinh doanh. Khi thiết kế bảng tính và dashboard bằng Excel, Power BI, Tableau hoặc Looker, người dùng thường tiếp tục đề xuất tính năng mới sau khi nhìn thấy bản mẫu: thêm bộ lọc, đổi định nghĩa doanh thu, bổ sung dữ liệu tồn kho, mở rộng quyền xem hoặc tăng tần suất làm mới. Nhiều yêu cầu có ích, nhưng mỗi yêu cầu có thể kéo theo công việc về **định nghĩa KPI, dữ liệu nguồn, mô hình dữ liệu, kiểm tra số liệu, bảo mật và vận hành**.

**Scope creep** là tình trạng phạm vi được mở rộng dần ngoài cam kết ban đầu mà không có đánh giá tác động, quyết định và điều chỉnh nguồn lực tương ứng. Một ví dụ là nhóm được giao dashboard doanh thu nhưng “tiện thể” bổ sung dự báo lợi nhuận. Điều đó có thể cần giá vốn, định nghĩa phân bổ chi phí, dữ liệu lịch sử, mô hình dự báo và kiểm thử khác hoàn toàn.

Quản lý thay đổi không nhằm ngăn mọi ý tưởng mới. Nó giúp:

- Đảm bảo mọi thay đổi vẫn phục vụ **quyết định kinh doanh** ưu tiên.
- Biết rõ khi nào phải thay đổi KPI, dữ liệu, lịch phát hành hoặc ngân sách.
- Phân biệt **lỗi phải sửa** với **chức năng mới cần phê duyệt**.
- Tránh việc nhiều người dùng một chỉ số nhưng tính theo các công thức khác nhau.
- Tạo bằng chứng từ lúc nhận yêu cầu đến nghiệm thu và phát hành báo cáo.

Kết thúc bài học, người học có thể lập phạm vi gốc, phân loại yêu cầu, sử dụng phiếu CR (*change request*), phân tích tác động, lựa chọn phương án xử lý và thiết lập biện pháp hạn chế scope creep trong dự án BI.

## 2. Thiết lập phạm vi gốc có thể kiểm chứng

Muốn nhận biết yêu cầu nào nằm ngoài phạm vi, trước tiên phải có **scope baseline**: bản mô tả phạm vi được các bên có thẩm quyền thống nhất ở thời điểm xác định. Phạm vi nên bao gồm cả chức năng và yêu cầu phi chức năng.

| Thành phần | Câu hỏi cần chốt | Ví dụ trong dự án báo cáo |
|---|---|---|
| Mục tiêu nghiệp vụ | Báo cáo hỗ trợ ai ra quyết định gì? | Trưởng vùng theo dõi doanh thu cửa hàng trước cuộc họp sáng |
| KPI | Công thức, phạm vi, kỳ ghi nhận, đơn vị và ngoại lệ? | Doanh thu thuần chưa VAT sau giảm giá và hoàn tiền |
| Đối tượng sử dụng | Ai xem, ai xác nhận, ai quản lý? | Ban điều hành và trưởng vùng có quyền theo khu vực |
| Nguồn dữ liệu | Nguồn nào được tích hợp, chủ nguồn là ai? | POS, bảng hoàn tiền, danh mục cửa hàng |
| Mức chi tiết | Một dòng dữ liệu đại diện điều gì? | Một dòng sản phẩm trong giao dịch bán |
| Chiều phân tích | Theo ngày, cửa hàng, kênh, sản phẩm hay khách hàng? | Ngày, cửa hàng, kênh và khu vực |
| Đầu ra | Báo cáo, dashboard, bảng tính, chức năng cụ thể? | Dashboard tổng quan và bảng chi tiết doanh thu |
| Chất lượng/vận hành | Độ chính xác, thời gian cập nhật, hiệu năng, phân quyền? | Dữ liệu hết ngày trước, làm mới trước 08:00 |
| Ngoài phạm vi | Chưa làm những gì trong đợt này? | Chưa có tồn kho, lợi nhuận gộp, dự báo |
| Nguồn lực và mốc | Bao nhiêu thời gian, nhân sự, ngân sách, tiêu chí nghiệm thu? | Sáu tuần, UAT cuối tuần năm, nghiệm thu theo bộ số liệu mẫu |

Các thành phần này cần liên kết tới tài liệu yêu cầu, từ điển KPI, mô hình dữ liệu dự kiến, bản mẫu giao diện, backlog và tiêu chí nghiệm thu. Mỗi bản phạm vi có **mã phiên bản, ngày hiệu lực và người phê duyệt**.

### Phân biệt mục tiêu, yêu cầu, tiêu chí nghiệm thu và cách làm

Ví dụ:

- **Mục tiêu:** Giảm thời gian tìm ra cửa hàng có doanh thu giảm so với tuần trước.
- **Yêu cầu:** Xem doanh thu thuần theo cửa hàng, so sánh tuần hiện tại với tuần trước.
- **Tiêu chí nghiệm thu:** Số tổng và số theo bộ lọc khớp dữ liệu đã đối soát; trưởng vùng chỉ thấy cửa hàng thuộc phạm vi quyền.
- **Cách làm:** Tạo biểu đồ cột có bộ lọc tuần trong Power BI.

Đổi loại biểu đồ có thể là điều chỉnh thiết kế; thêm KPI lợi nhuận hoặc yêu cầu cập nhật 5 phút một lần có thể làm thay đổi baseline. Không nên xem mọi thay đổi giao diện đều là CR lớn, cũng không nên xem mọi yêu cầu có vẻ nhỏ là không ảnh hưởng phạm vi.

## 3. Phân biệt lỗi, làm rõ và thay đổi phạm vi

| Loại đề xuất | Dấu hiệu | Ví dụ BI | Hướng xử lý |
|---|---|---|---|
| **Làm rõ** (*clarification*) | Chưa đổi cam kết, chỉ giải thích điểm mơ hồ | Xác nhận “doanh thu” có trừ hoàn tiền không | Ghi lại định nghĩa và lấy xác nhận; nếu đã xây sai kỳ vọng thì đánh giá tác động |
| **Lỗi** (*defect*) | Sản phẩm không đáp ứng yêu cầu đã duyệt | Tổng bị nhân đôi sau khi lọc theo sản phẩm | Ghi lỗi, sửa và kiểm thử hồi quy |
| **Điều chỉnh trong phạm vi** | Thay cách thể hiện, không đổi KPI/nguồn/quyền/cam kết | Chuyển biểu đồ tròn thành biểu đồ cột | Product owner quyết định trong quyền được giao |
| **Yêu cầu thay đổi** (*CR*) | Thêm hoặc sửa KPI, nguồn, quyền, đầu ra, SLO hay kế hoạch | Thêm báo cáo lợi nhuận theo SKU | Đánh giá tác động, chọn phương án, xin duyệt |
| **Ý tưởng backlog** | Có tiềm năng nhưng chưa đủ dữ liệu hoặc chưa cam kết | Dự báo doanh số quý sau | Ghi vào backlog, chưa mặc định lên lịch |
| **Sự cố vận hành** | Báo cáo đã phát hành không đạt cam kết | Làm mới thất bại, người dùng mất quyền cần thiết | Xử lý sự cố theo mức nghiêm trọng; lưu dấu vết |

**Đặc tả đã duyệt là căn cứ phân loại.** Nếu KPI đã chốt tính hoàn tiền theo ngày hoàn nhưng dashboard đang tính theo ngày đơn bán, đó là lỗi. Nếu dashboard đúng đặc tả cũ mà nghiệp vụ muốn đổi cách ghi nhận, đó là CR thay đổi định nghĩa KPI.

Trường hợp lỗi số liệu nghiêm trọng, phân quyền sai hoặc dữ liệu nhạy cảm bị lộ cần được ưu tiên xử lý theo quy trình sự cố; không trì hoãn chỉ để hoàn tất phiếu CR thông thường. Tuy vậy, biện pháp xử lý và tác động vẫn phải được ghi nhận.

## 4. Tiếp nhận yêu cầu qua một nguồn chuẩn

Trong thực tế, yêu cầu đến từ cuộc họp, chat, email, bình luận trên dashboard. Nếu nhận bằng lời rồi tự thực hiện, nhóm sẽ khó phân biệt **đã đề xuất**, **đã phê duyệt**, **đang làm** và **đã phát hành**. Vì vậy, mọi đề xuất nên có một mã theo dõi trong sổ CR, backlog hoặc hệ thống quản lý công việc.

### Mẫu phiếu yêu cầu thay đổi

| Trường | Nội dung cần ghi |
|---|---|
| Mã CR và người gửi | Ví dụ `CR-017`; ngày tạo, bộ phận, người phụ trách làm rõ |
| Vấn đề cần giải quyết | Quyết định kinh doanh nào bị hạn chế, hiện tượng cụ thể nào xảy ra? |
| Hiện trạng và kết quả mong muốn | Đang có gì, cần khác đi như thế nào? |
| Phân loại | Lỗi, làm rõ, điều chỉnh trong phạm vi, thay đổi phạm vi, ý tưởng |
| Thành phần liên quan | Mã KPI, dashboard, nguồn, mô hình, quyền, phiên bản phát hành |
| Giá trị và thời hạn | Ai hưởng lợi? Hạn có gắn với cuộc họp/quy định nào hay chỉ là mong muốn? |
| Tiêu chí nghiệm thu | Kịch bản, dữ liệu mẫu, giá trị kỳ vọng và điều kiện kiểm tra |
| Tác động và phụ thuộc | Công-ngày, lịch, chi phí, chất lượng, an toàn, chủ nguồn cần phối hợp |
| Phương án | Làm ngay, chia nhỏ, thay hạng mục, hoãn, từ chối |
| Quyết định | Người duyệt, ngày duyệt, lý do, phiên bản áp dụng và điều kiện |
| Truy vết | Công việc thực hiện, kiểm thử, UAT, bản phát hành và thông báo |

Yêu cầu **“thêm lợi nhuận vào dashboard cho đẹp”** chưa đủ. Hãy làm rõ: người nào cần lợi nhuận để quyết định, lợi nhuận gộp hay lợi nhuận sau chi phí, sử dụng giá vốn từ đâu, kỳ ghi nhận như thế nào, sản phẩm/cửa hàng nào và ai có quyền xem. Khi chưa đủ dữ kiện, gắn trạng thái **Chờ làm rõ**, không suy diễn và đưa thẳng vào sprint.

### Liên kết từ mục tiêu tới phiên bản

Ví dụ một chuỗi truy vết:

`BR-01` (quyết định kinh doanh) → `REQ-04` (yêu cầu) → `KPI-02` (định nghĩa) → `DATA-03` (nguồn/mô hình) → `DASH-01` (báo cáo) → `TEST-07` (kiểm thử) → `REL-1.0` (phát hành).

Khi `CR-017` tác động `KPI-02`, đội BI phải tìm được các dashboard, bảng tính, công thức DAX hay trường tính toán đang dùng KPI đó. Không dựa vào tên biểu đồ để kết luận phạm vi ảnh hưởng.

## 5. Quy trình quyết định thay đổi tám bước

```mermaid
flowchart TD
    A[Tiếp nhận và cấp mã] --> B{Đủ thông tin?}
    B -->|Không| C[Làm rõ với nghiệp vụ]
    C --> B
    B -->|Có| D[Phân loại và đối chiếu baseline]
    D --> E[Đánh giá giá trị và tác động]
    E --> F{Quyết định có thẩm quyền}
    F -->|Hoãn / từ chối| G[Ghi lý do và thông báo]
    F -->|Duyệt| H[Cập nhật baseline và kế hoạch]
    H --> I[Triển khai và kiểm thử]
    I --> J{Đạt nghiệm thu?}
    J -->|Chưa| I
    J -->|Đạt| K[Phát hành, lưu phiên bản, đóng CR]
```

1. **Tiếp nhận:** ghi mã, người yêu cầu, mô tả và mục tiêu.
2. **Làm rõ:** xác định KPI, bộ lọc, thời gian, nguồn, vai trò, lợi ích và ví dụ dữ liệu.
3. **Phân loại:** đối chiếu baseline để chuyển đúng luồng lỗi, điều chỉnh hoặc CR.
4. **Phân tích tác động:** nhóm nghiệp vụ, data owner, BI developer, QA, IT/bảo mật cùng đánh giá theo phần liên quan.
5. **Ra quyết định:** chấp nhận, hoãn, từ chối có lý do hoặc yêu cầu rút gọn; ghi rõ người có thẩm quyền.
6. **Cập nhật cam kết:** thay baseline, backlog, kế hoạch nguồn lực và tiêu chí nghiệm thu nếu được duyệt.
7. **Thực hiện và kiểm thử:** kiểm tra chức năng, số liệu, quyền, vận hành và ảnh hưởng hồi quy.
8. **Phát hành và đóng:** ghi phiên bản, thời điểm hiệu lực, người nghiệm thu, thông báo và hồ sơ đối soát.

Nhóm có thể tổ chức buổi **triage** ngắn mỗi tuần để phân loại yêu cầu mới, và một buổi quyết định với sponsor khi cần đổi phạm vi hoặc mốc phát hành. Với vấn đề khẩn, áp dụng đường phê duyệt rút gọn theo thẩm quyền đã thống nhất; vẫn lưu dấu vết và đánh giá tác động tối thiểu.

## 6. Phân tích tác động chuyên biệt cho BI

Đánh giá không dừng ở câu hỏi “làm biểu đồ này mất mấy giờ?”. Cần đi qua các lớp bên dưới.

| Lớp cần kiểm tra | Câu hỏi | Tác động thường gặp |
|---|---|---|
| **Quyết định và KPI** | Đổi công thức, mẫu số/tử số, đơn vị, thời điểm ghi nhận? | Chỉ số mới không so sánh được trực tiếp với kỳ cũ |
| **Nguồn dữ liệu** | Thêm ERP, CRM, POS, Excel hay API? Quyền truy cập, độ trễ? | Cần kết nối, làm sạch, chủ nguồn và lịch nạp mới |
| **Mô hình** | Grain, khóa, quan hệ, lịch sử và bảng fact/dimension có đổi? | Join sai tạo doanh thu trùng, tồn kho bị cộng qua ngày |
| **Biến đổi và KPI dùng chung** | SQL/Power Query/DAX/LookML/calculated field nào liên quan? | Sửa một measure làm ảnh hưởng nhiều dashboard |
| **Báo cáo** | Trang, bộ lọc, drill-down, xuất file, tương tác? | Tăng thời gian thiết kế và kiểm thử trải nghiệm |
| **Kiểm tra số liệu** | Có đối soát nguồn chuẩn và trường hợp ngoại lệ không? | Cần tạo bộ dữ liệu chuẩn và phép thử mới |
| **Bảo mật** | Ai được xem dữ liệu theo vùng, cửa hàng, khách hàng? | Thay đổi RLS/permission, nguy cơ lộ dữ liệu |
| **Vận hành** | Tần suất refresh, hạ tầng, hiệu năng, cảnh báo? | Thêm tải, phát sinh gián đoạn hoặc chi phí |
| **Nguồn lực** | Công-ngày phát triển, kiểm thử, UAT, đào tạo, hỗ trợ? | Vượt năng lực hoặc trễ hạn nếu không điều chỉnh |

### Đổi quy tắc KPI không chỉ là sửa công thức

Giả sử doanh thu thuần được định nghĩa bằng **doanh thu trước giảm giá và hoàn tiền − giảm giá − hoàn tiền**, tất cả giá trị **chưa VAT**. Nếu người dùng muốn chuyển khoản hoàn tiền về **ngày bán gốc** thay vì **ngày ghi nhận hoàn**, nhóm cần xem lại:

- Liên kết giao dịch hoàn với giao dịch gốc, kể cả hoàn một phần và hoàn muộn.
- Dữ liệu lịch sử có cần được tính lại không; báo cáo cũ có còn so sánh được không.
- Logic thời gian của bảng fact, bảng ngày và dữ liệu đến muộn.
- Đối soát với tài chính/kế toán theo cùng kỳ và cùng nguyên tắc ghi nhận.
- Định nghĩa KPI, chú thích dashboard, cách thông báo cho người dùng.

Thay đổi này có thể làm chênh doanh thu từng ngày hoặc từng tháng ngay cả khi tổng dài hạn không đổi trên tập giao dịch đầy đủ. Phải thống nhất **ngày hiệu lực**, có hay không tính lại dữ liệu lịch sử, cách lưu phiên bản KPI và kế hoạch kiểm chứng.

### Viết tiêu chí chấp nhận có thể thử nghiệm

Tiêu chí “đúng, đẹp, tải nhanh” quá mơ hồ. Mẫu tốt có **điều kiện, hành động, kết quả kỳ vọng**:

```gherkin
Given người dùng thuộc nhóm Trưởng vùng A
And dữ liệu bán và hoàn đến hết ngày D đã được đối soát
When mở dashboard lúc 08:00 ngày D+1
Then chỉ các cửa hàng thuộc vùng A được hiển thị
And tổng doanh thu thuần khớp nguồn đối soát trong ngưỡng đã phê duyệt
And dashboard hiển thị thời gian làm mới và trạng thái dữ liệu
```

Trong bộ kiểm thử nên có đơn hủy, hoàn một phần, giảm giá, giao dịch đến muộn, thiếu khóa, thay đổi bộ lọc và người dùng ở vai trò khác nhau. Khi CR đổi KPI dùng chung, cần **kiểm thử hồi quy** các báo cáo khác trước phát hành.

## 7. Ưu tiên, đánh đổi và thẩm quyền phê duyệt

Các CR nên được so sánh theo **giá trị cho quyết định kinh doanh, mức độ cấp thiết, rủi ro nếu không làm, mức sẵn sàng dữ liệu, công sức, phụ thuộc và rủi ro triển khai**. Một đề xuất có giá trị nhưng thiếu nguồn hoặc chủ KPI vẫn có thể cần hoãn để làm rõ.

Có thể dùng MoSCoW để thảo luận:

- **Must have:** bắt buộc để đáp ứng mục tiêu hay điều kiện phát hành đã duyệt.
- **Should have:** rất có ích, nhưng có thể chuyển sang đợt sau.
- **Could have:** thực hiện khi nguồn lực còn dư và không ảnh hưởng nghiệm thu cốt lõi.
- **Won't have in this release:** chủ động loại khỏi phiên bản đang cam kết; có thể xem xét tương lai.

Đây là **cách xếp thứ tự**, không thay thế phê duyệt thay đổi phạm vi. Hạng mục được gắn “Must” sau khi chốt baseline vẫn phải được phân tích tác động nếu nó làm đổi cam kết.

| Quyết định | Vai trò phê duyệt phù hợp | Cần phối hợp |
|---|---|---|
| Thay loại biểu đồ trong cùng tiêu chí nghiệm thu | Product owner/BI lead theo thẩm quyền | Người sử dụng |
| Khắc phục lỗi số liệu so với công thức đã duyệt | BI lead điều phối; chủ KPI xác nhận | Data owner, QA |
| Sửa định nghĩa KPI chính thức | Chủ KPI nghiệp vụ | Tài chính, bộ phận dùng báo cáo, nhóm dữ liệu |
| Thêm nguồn dữ liệu hoặc mở rộng người được xem | Chủ dữ liệu và người có thẩm quyền bảo mật | BI/IT |
| Thêm tính năng khiến lịch, ngân sách, phạm vi đổi | Sponsor/nhóm điều hành dự án | Product owner, BI lead, QA, chủ dữ liệu |

Tổ chức nên định nghĩa quyền cụ thể trong ma trận trách nhiệm. Yêu cầu từ người có chức vụ cao cũng cần ghi rõ **duyệt phương án gì, cho phiên bản nào và đổi cam kết ra sao**. Tránh coi một câu đồng ý trong cuộc họp là chấp thuận toàn bộ chi phí và lịch mới.

## 8. Ngăn mở rộng phạm vi ngay trong cách làm hằng ngày

1. **Chốt phạm vi có cả “in/out”:** mỗi trang, KPI, bộ lọc, nguồn và vai trò đều có mô tả; ghi rõ dữ liệu chưa có và phần chưa làm.
2. **Duyệt bản mẫu sớm:** cho người dùng xem wireframe và ví dụ số liệu trước khi xây dựng; xác nhận câu hỏi quyết định và quy tắc tính.
3. **Demo có ghi phản hồi:** mỗi nhận xét phải được phân loại; demo xong gửi danh sách “sẽ sửa bản này”, “chờ quyết định”, “backlog”.
4. **Đặt mốc khóa yêu cầu từng bản phát hành:** CR sau mốc chốt mặc định xét cho bản sau, trừ trường hợp được duyệt điều chỉnh hoặc lỗi/sự cố cần xử lý.
5. **Đánh đổi công khai:** mỗi việc phát sinh phải được bù bằng hoãn việc khác, giảm phạm vi, thêm nguồn lực hoặc dời lịch; không mặc nhiên cắt kiểm thử hay đối soát.
6. **Áp dụng Definition of Done:** hạng mục hoàn thành khi KPI được xác nhận, số liệu được đối soát, bộ lọc và phân quyền được thử, refresh đạt yêu cầu, người dùng nghiệm thu, tài liệu cập nhật.
7. **Giới hạn việc nhận trực tiếp:** nhà phát triển không tự nhận yêu cầu “tiện thể” từ từng phòng ban mà bỏ qua product owner/sổ CR.
8. **Duy trì chủ sở hữu:** chỉ rõ ai chịu trách nhiệm nghiệp vụ KPI, nguồn dữ liệu, mô hình, báo cáo và hỗ trợ vận hành.

Ví dụ “thêm bộ lọc khu vực” thường chỉ thay giao diện khi dữ liệu đã có và tất cả người dùng được phép xem. Nếu thực chất là “trưởng vùng chỉ được nhìn thấy khu vực được giao”, đó là yêu cầu **phân quyền dữ liệu**, cần thiết kế và kiểm thử riêng; tên yêu cầu giống nhau nhưng tác động khác nhau.

## 9. Tình huống minh họa: CR thêm tồn kho giữa dự án

Giả sử Công ty Minh Hòa có **12 cửa hàng**, đang triển khai báo cáo doanh thu trên Power BI trong sáu tuần. Bản phát hành 1.0 đã chốt: doanh thu thuần theo ngày/cửa hàng/kênh; nguồn POS, hoàn tiền và danh mục cửa hàng; làm mới trước 08:00; trưởng vùng chỉ xem cửa hàng thuộc vùng mình. **Tồn kho, dự báo và lợi nhuận chưa thuộc phạm vi.**

Tuần thứ tư, một trưởng vùng đề xuất thêm “tồn kho hiện tại và cảnh báo hết hàng” vào dashboard trước cuộc họp tuần sau. Nhóm đăng ký `CR-017`.

### 9.1. Phân tích yêu cầu

| Hạng mục | Phát hiện |
|---|---|
| Nhu cầu | Cần biết cửa hàng có hàng để quyết định điều chuyển |
| Phạm vi | Ngoài baseline: thêm dữ liệu và KPI tồn kho |
| Nguồn | ERP chưa được tích hợp, chưa xác định độ trễ và chủ dữ liệu |
| Mô hình | Cần fact tồn kho theo thời điểm, khóa cửa hàng và sản phẩm |
| Quy tắc | Phân biệt tồn thực tế, tồn có thể bán, hàng giữ chỗ và hàng đang vận chuyển |
| Đối soát | Kiểm thử chụp tồn theo SKU/cửa hàng ở một thời điểm xác định |
| Rủi ro | Cảnh báo sai nếu dữ liệu cập nhật trễ, nhầm mức chi tiết hoặc trùng dòng |

Tồn kho là **đại lượng trạng thái tại thời điểm**. Ví dụ tồn cuối thứ Hai là 10 chiếc, cuối thứ Ba là 8 chiếc; không cộng thành “18 chiếc tồn trong hai ngày”. Do đó, thêm tồn kho thường không chỉ là thêm một biểu đồ.

### 9.2. Đánh giá công sức và phương án

Giả định sau khi khảo sát sơ bộ, đến mốc phát hành còn **30 công-ngày năng lực thực tế**:

| Nội dung | Công-ngày |
|---|---:|
| Công việc đã cam kết còn lại | 26 |
| Dự phòng rủi ro còn lại | 4 |
| **Tổng năng lực** | **30** |
| Công sức ước lượng thêm cho `CR-017` (kể cả kiểm thử) | **9** |

Nếu giữ toàn bộ việc cũ và thêm CR: **26 + 9 = 35 công-ngày**, vượt năng lực **5 công-ngày**, dù dùng hết dự phòng. Ngoài ra, quyền truy cập ERP và xác nhận định nghĩa tồn kho có thời gian chờ, nên việc thêm người không nhất thiết bảo đảm kịp lịch.

Các lựa chọn cần trình người có thẩm quyền:

1. **Hoãn CR sang 1.1:** giữ mục tiêu bản 1.0; khảo sát nguồn ERP và KPI tồn kho trước.
2. **Thay thế phạm vi:** hoãn ít nhất 5 công-ngày hạng mục khác, sử dụng hết phần dự phòng và chấp nhận rủi ro mới; phải đảm bảo nghiệm thu cốt lõi.
3. **Điều chỉnh tiến độ hoặc năng lực:** cập nhật mốc, ngân sách, thời gian đối soát và người tham gia UAT.
4. **Giảm độ rộng CR:** chỉ hiển thị tồn kho chốt theo ngày tại một vùng thí điểm; không gắn nhãn “thời gian thực” nếu nguồn chưa đáp ứng.

**Quyết định minh họa:** sponsor chọn **hoãn sang bản 1.1**. Sổ CR ghi trạng thái “Deferred for 1.1 planning”, người chịu trách nhiệm xác minh ERP và ngày dự kiến xem xét lại. **Trạng thái này không phải là cam kết chắc chắn CR sẽ có trong 1.1**; phải qua làm rõ, ước lượng và phê duyệt kế hoạch phiên bản đó.

### 9.3. Biên bản quyết định tối thiểu

```text
CR: CR-017
Người yêu cầu: Trưởng vùng
Đề xuất: Thêm tồn kho và cảnh báo hết hàng
Phân loại: Ngoài phạm vi phát hành 1.0
Tác động: ERP mới; KPI tồn có thể bán; 9 công-ngày ước lượng
Năng lực còn lại: 30 công-ngày; phạm vi cũ 26 công-ngày
Chênh lệch nếu thêm CR: +5 công-ngày vượt năng lực
Quyết định: Hoãn, đánh giá cho kế hoạch 1.1
Người phê duyệt: Sponsor
Việc tiếp theo: Data owner xác minh nguồn và định nghĩa tồn kho
```

Nếu sau này sponsor thay đổi quyết định, phải tạo baseline phiên bản mới với mốc, nguồn lực, tiêu chí nghiệm thu và danh sách công việc bị ảnh hưởng. Không sửa ngầm lịch cũ rồi báo “dự án vẫn đúng kế hoạch”.

## 10. Lưu ý khi thực hiện thay đổi trên các công cụ BI

| Công cụ | Điểm tác động nên kiểm tra | Kiểm soát nên có |
|---|---|---|
| **Excel / Power Query** | Vùng dữ liệu, công thức giữa sheet, query, bảng tổng hợp, macro, dữ liệu nguồn | Lưu phiên bản workbook; đối soát tổng trước/sau; kiểm soát người sửa công thức; tránh nhiều file “bản cuối” |
| **Power BI** | Quan hệ trong semantic model, measure DAX, Power Query, RLS, gateway và refresh | Kiểm tra KPI dùng chung, quyền theo vai trò, kết quả dưới bộ lọc và làm mới trên môi trường kiểm thử |
| **Tableau** | Calculated fields, join/relationship, extract, filter và quyền workbook | Kiểm tra mức chi tiết của phép tính, tính nhất quán với dữ liệu nguồn, refresh và quyền truy cập |
| **Looker** | LookML, Explore, join/measure, dashboard, quyền và cache | Kiểm tra grain và measure, sự ảnh hưởng đến Explore/dashboard dùng chung và phân quyền |

Ba quy tắc luôn áp dụng:

- **Thay đổi tại định nghĩa chung có kiểm soát.** Không sửa riêng công thức một dashboard rồi để KPI cùng tên khác số ở dashboard khác.
- **Kiểm thử trước khi đưa lên môi trường chính.** Với thay đổi KPI hoặc dữ liệu, có tập dữ liệu đối soát và thử hồi quy; với quyền truy cập, thử bằng tài khoản/nhóm vai trò thích hợp.
- **Có kế hoạch khôi phục và thông báo.** Ghi phiên bản, thời điểm phát hành, người duyệt, cách quay lui và cách xử lý nếu dữ liệu quá khứ được tính lại.

Chuyển từ Excel sang Power BI, Tableau hoặc Looker cũng có thể là một thay đổi phạm vi đáng kể vì kéo theo kết nối nguồn, phân quyền, đào tạo và chi phí vận hành; không mặc định coi đó là yêu cầu “đổi giao diện”.

## 11. Trạng thái CR, truyền thông và quản trị phiên bản

| Trạng thái | Ý nghĩa |
|---|---|
| `New` | Đã tiếp nhận, chưa đánh giá |
| `Needs clarification` | Chờ thông tin về KPI, nguồn, mục đích hoặc tiêu chí nghiệm thu |
| `Under assessment` | Đang đánh giá giá trị, rủi ro và công sức |
| `Awaiting decision` | Đã có phương án, chờ phê duyệt |
| `Approved for release X` | Chỉ được duyệt cho **đúng phiên bản X** |
| `Deferred` | Hoãn, chưa cam kết thực hiện |
| `Rejected` | Từ chối, lưu lý do và người quyết định |
| `In progress / In UAT` | Đang xây dựng / thử nghiệm chấp nhận |
| `Released / Closed` | Đã phát hành, lưu kết quả nghiệm thu và đóng hồ sơ |

Khi thông báo thay đổi KPI, cần nêu **công thức cũ/mới, phiên bản, ngày hiệu lực, kỳ dữ liệu được tính lại, người phê duyệt, báo cáo bị ảnh hưởng và nơi xem kết quả đối soát**. Những chuỗi số liệu theo hai quy tắc có thể không so sánh trực tiếp; dashboard phải hiển thị chú thích phù hợp.

Ví dụ changelog:

```text
Release: BI-SALES 1.1
CR: CR-021
KPI: Doanh thu thuần (KPI-02)
Thay đổi: Loại phí vận chuyển khỏi thành phần doanh thu
Hiệu lực minh họa: Từ kỳ tháng 10
Lịch sử: Các tháng trước được tính lại cùng quy tắc
Đối soát: PASS trên bộ dữ liệu đã được nghiệp vụ xác nhận
Phê duyệt: Chủ KPI và sponsor
Ảnh hưởng: Dashboard doanh thu, file xuất tháng, từ điển KPI
```

Thông báo nên đến **tất cả người bị ảnh hưởng**, không chỉ người gửi CR: người xem dashboard, bên nhận file định kỳ, bộ phận tài chính đối soát, nhóm vận hành và quản trị quyền.

## 12. Theo dõi chất lượng quy trình thay đổi

| Chỉ số | Cách tính/thu thập | Cách đọc |
|---|---|---|
| Tỷ lệ CR ngoài phạm vi | Số CR ngoài phạm vi / số CR đã phân loại | Cao có thể do khảo sát thiếu hoặc ưu tiên doanh nghiệp thay đổi |
| CR sau mốc khóa | Số CR được duyệt vào bản hiện tại sau mốc khóa / tổng CR được duyệt cho bản | Giúp nhận diện tác động tới kế hoạch và UAT |
| Thời gian ra quyết định | Từ khi CR đủ thông tin tới khi có quyết định | Phát hiện tắc nghẽn ở đánh giá và phê duyệt |
| Sai lệch công sức | (Công-ngày thực tế − công-ngày duyệt) / công-ngày duyệt | Đánh giá ước lượng, chỉ tính khi mẫu số khác 0 |
| Lỗi hồi quy liên quan CR | Số CR phát hành gây lỗi liên quan / tổng CR đã phát hành | Phản ánh mức kiểm thử và chất lượng ghi nhận |
| CR có đo giá trị | Số CR hoàn thành có đo kết quả / số CR thuộc diện cần đo | Xác minh thay đổi có phục vụ quyết định hay chỉ thêm chức năng |

Không đặt mục tiêu “càng ít yêu cầu thay đổi càng tốt”: ít CR có thể do người dùng không được phản hồi. Hãy đánh giá **tỷ lệ yêu cầu được quyết định có căn cứ, số liệu đúng, mức ổn định phát hành và giá trị nghiệp vụ đạt được**.

Sau mỗi đợt, rà soát những yêu cầu đáng lẽ phát hiện từ khảo sát, những trường hợp thiếu thông tin khi ước lượng, KPI thường bị định nghĩa lại và vấn đề quyền truy cập bị phát hiện muộn. Dùng kết quả để cải thiện bản mẫu, bộ dữ liệu thử và cách xác nhận yêu cầu.

## 13. Bài thực hành: xử lý ba yêu cầu trong 10 ngày cuối

**Tình huống giả định:** Nhóm BI chuẩn bị phát hành dashboard doanh thu cho 8 vùng. Phạm vi được duyệt: doanh thu thuần theo ngày và vùng; POS và hoàn tiền cập nhật hằng ngày; làm mới trước 08:00; trưởng vùng chỉ nhìn thấy vùng của mình. Còn **10 công-ngày năng lực**, gồm **8 công-ngày việc đã cam kết** và **2 công-ngày dự phòng**. UAT bắt đầu sau năm ngày làm việc.

Nhóm nhận:

| Mã | Yêu cầu | Ước lượng sơ bộ |
|---|---|---|
| **A** | Tổng doanh thu bị nhân đôi khi lọc hai nhóm sản phẩm, trái đặc tả đã duyệt | Sửa và kiểm thử hồi quy: 2 công-ngày |
| **B** | Thêm “tỷ lệ khách quay lại” từ CRM, nhưng chưa định nghĩa khách quay lại và chưa kết nối CRM | Ít nhất 7 công-ngày, chưa tính chờ nguồn |
| **C** | Chuyển vị trí bộ lọc vùng lên trên và đổi nhãn hiển thị; không đổi dữ liệu hoặc quyền | 0,5 công-ngày |

**Nhiệm vụ:**

1. Phân loại A, B, C và chỉ ra căn cứ từ baseline.
2. Viết phiếu CR cho B: vấn đề kinh doanh, câu hỏi về KPI, nguồn, dữ liệu và điều kiện nghiệm thu.
3. Nếu A và C **chưa tính vào 8 công-ngày đã cam kết**, hãy tính tổng nhu cầu khi thực hiện A và C và nêu biện pháp xử lý nếu vượt năng lực.
4. Đề xuất hai cách xử lý B cùng cấp phê duyệt cần thiết, không làm mất thời gian kiểm thử số liệu.
5. Viết một thông báo ngắn cho người gửi B, phân biệt rõ **đã nhận** và **đã duyệt để thực hiện**.

### Gợi ý tự đối chiếu

- **A là lỗi** cần ưu tiên vì sai KPI theo đặc tả; phải kiểm tra join/grain và các bộ lọc khác. **B là CR ngoài phạm vi** do thêm CRM và KPI; cần chốt khái niệm khách quay lại, đơn hợp lệ, khoảng thời gian, định danh trùng/khuyết và quyền dùng dữ liệu. **C là điều chỉnh trong phạm vi**, product owner có thể quyết định nếu thẩm quyền cho phép.
- Năng lực nếu làm A và C: **8 + 2 + 0,5 = 10,5 công-ngày** so với 10 công-ngày, vượt **0,5 công-ngày**. Cần hoãn/giảm một hạng mục khác, có thêm năng lực hoặc điều chỉnh lịch theo phê duyệt. Không được cộng thêm B rồi vẫn báo đúng kế hoạch.
- B có thể **hoãn sang phiên bản sau để làm rõ CRM**, hoặc **thay thế phạm vi/điều chỉnh lịch và nguồn lực** sau đánh giá kỹ. Sponsor duyệt ảnh hưởng cam kết; chủ KPI và chủ dữ liệu xác nhận nội dung.
- Thông báo: “`CR-B` đã được ghi nhận và đang cần làm rõ định nghĩa tỷ lệ khách quay lại, quyền kết nối CRM và ảnh hưởng tới UAT. Yêu cầu **chưa được duyệt** vào phiên bản hiện tại. Nhóm sẽ trình phương án cho sponsor sau khi có xác nhận từ chủ dữ liệu và chủ KPI.”

## 14. Checklist trước khi chốt một phiên bản BI

- [ ] Baseline đã được duyệt, có **mục tiêu, KPI, nguồn, người dùng, quyền, lịch refresh, đầu ra, ngoại lệ và tiêu chí nghiệm thu**.
- [ ] Mọi đề xuất từ họp/chat/email đều có **mã CR** hoặc mã lỗi và trạng thái rõ ràng.
- [ ] Đã phân loại yêu cầu theo **đặc tả**, tránh biến lỗi phải sửa thành tính năng tính phí hoặc âm thầm làm phạm vi mới.
- [ ] CR có giá trị kinh doanh, ví dụ cụ thể, người yêu cầu, chủ sở hữu và câu hỏi chưa được giải đáp.
- [ ] Phân tích tác động gồm **KPI, dữ liệu, grain, mô hình, công thức, dashboard, đối soát, quyền, refresh, công sức và lịch**.
- [ ] Phương án ưu tiên hoặc đánh đổi công việc được ghi rõ; thay đổi cam kết có **người phê duyệt**.
- [ ] Khi duyệt, đã cập nhật **phiên bản baseline, backlog, từ điển KPI và kế hoạch kiểm thử**.
- [ ] Đã kiểm thử số liệu, quyền truy cập, hồi quy, làm mới và có **nghiệm thu nghiệp vụ**.
- [ ] Changelog cho biết thay đổi gì, từ khi nào, báo cáo và người dùng nào bị ảnh hưởng.
- [ ] Hạng mục hoãn không bị truyền đạt như một cam kết phát hành chắc chắn.

Kiểm soát yêu cầu thay đổi tốt cho phép dự án BI thích ứng với nhu cầu quyết định kinh doanh mới mà vẫn bảo vệ **độ tin cậy của số liệu, tiến độ và nguồn lực**. Mọi yêu cầu quan trọng cần có một đường đi minh bạch: **mục tiêu → đánh giá tác động → quyết định → cập nhật cam kết → kiểm thử → phát hành**.
