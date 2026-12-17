# Xác định các yêu cầu, mô hình và tài liệu cần cập nhật

## 1. Mục tiêu: biết phải sửa ở đâu và vì sao

Một thay đổi được mô tả là “thêm kênh API” có thể làm đổi hợp đồng dữ liệu, đường tiếp nhận, cách xử lý gửi lại, ca kiểm tra, log và hướng dẫn hỗ trợ. Nếu chỉ thêm một endpoint vào danh sách chức năng, các bên vẫn có thể dùng những bản mô tả không còn cùng nghĩa. Ngược lại, sửa tất cả tài liệu theo một danh sách cố định vừa tốn công vừa có thể tạo thêm sai lệch.

Bài này tập trung vào việc **xác định phạm vi cập nhật**: từ phần thay đổi cụ thể, tìm yêu cầu, mô hình và tài liệu liên quan; giải thích quan hệ ảnh hưởng; ghi hành động, người nhận và bằng chứng cần. Xác định cần sửa chưa có nghĩa thay đổi đã được cho phép, nội dung đã được cập nhật hoặc hệ thống đã được kiểm chứng đạt.

Sau bài này, bạn có thể:

- mô tả chênh lệch giữa trước và sau đủ rõ để tìm ảnh hưởng;
- lập danh mục sản phẩm phân tích, thiết kế, kiểm chứng và vận hành có thể liên quan;
- truy tác động qua yêu cầu, quy trình, quyết định, dữ liệu, tích hợp và số đo;
- phân biệt cần sửa, cần thêm, thay thế, ngừng dùng, giữ nguyên có căn cứ và chưa rõ;
- lập danh sách cập nhật có vị trí cụ thể, phiên bản, người nhận và tiêu chí hoàn tất;
- phát hiện bản sao, tài liệu không còn nguồn và liên kết thiếu;
- chuẩn bị cập nhật đồng bộ, chuyển tiếp và kiểm chứng đúng phạm vi.

**Quy ước:** mọi mã, đơn vị, phiên bản, phương án, trạng thái và số liệu bổ sung trong bài đều là **giả lập hoặc đề xuất học tập**. Bài không báo đã rà soát hay cập nhật một hệ thống thật. Dữ kiện quy tắc phiếu được nêu riêng tại mục 4. Những tình huống hoàn tiền, Fit-Gap, nhà cung cấp và API giao hàng là độc lập, không ghép số liệu hoặc hồ sơ.

## 2. Chốt phần thay đổi trước khi tìm tài liệu

### 2.1. Một tên thay đổi chưa đủ

“Đổi nguồn chứng từ” có thể là đổi địa chỉ kỹ thuật nhưng giữ cùng hợp đồng; cũng có thể là thay dữ kiện từ đã xác minh thành chỉ có tệp. Hai trường hợp có phạm vi cập nhật khác nhau. Trước khi tìm nơi sửa, cần biết:

| Câu hỏi | Nội dung cần ghi |
|---|---|
| Bản hiện tại là gì? | yêu cầu/phạm vi, mô hình, hợp đồng và cách vận hành đang được xét |
| Phần đề nghị sau là gì? | hành vi, người dùng, đơn vị, loại hồ sơ, kênh hoặc cơ chế thay đổi |
| Điều gì được giữ? | mục tiêu, quy tắc, điều kiện và giới hạn không đổi |
| Điều gì chưa rõ? | nghĩa dữ kiện, quyết định, phương án, hiệu lực hoặc trách nhiệm còn thiếu |
| Vì sao thay? | vấn đề, kết quả, nguồn và căn cứ, không chỉ tên tính năng |
| Trạng thái/quyền là gì? | đề xuất đang phân tích hay phạm vi đã được chọn; ai có trách nhiệm quyết định |

Không tự coi bản đề xuất là bản đang áp dụng. Nếu phương án chưa chốt, có thể xác định các mục ứng viên và điều kiện khiến chúng cần cập nhật; ghi trạng thái “phụ thuộc lựa chọn” thay vì viết như mọi việc đều phải làm.

### 2.2. Bảng chênh lệch trước–sau

Mẫu **đề xuất**:

```text
changeId và lý do:
Bản/phạm vi trước:
Bản/phạm vi sau được đề nghị hoặc đã chọn:
Thêm:
Sửa:
Bỏ/thay thế:
Giữ nguyên:
Chưa rõ/phụ thuộc phương án:
Nguồn/quyết định, phạm vi quyền và hiệu lực đã biết:
```

Từ bảng này mới hỏi nơi nào đang mô tả, sử dụng, thực hiện hoặc kiểm chứng những nội dung đổi. Đừng bắt đầu bằng “sửa BRD, SRS, BPMN, DMN…” rồi cố tìm một lý do cho từng tài liệu. Tổ chức có thể dùng các tên tài liệu khác hoặc lưu trực tiếp trong công cụ; đối tượng cần duy trì là nội dung và quan hệ của nó.

### 2.3. Phân biệt thay đổi nội dung và thay đổi phạm vi áp dụng

Một quy tắc ngưỡng có thể giữ nguyên chữ nhưng được áp dụng qua thêm API. Bảng quy tắc chưa cần đổi giá trị ngưỡng, nhưng phạm vi, liên kết tới hợp đồng, ca xuyên kênh và hướng dẫn vận hành có thể cần thêm.

Một tài liệu không đổi chữ vẫn có thể cần được xem xét để xác nhận phù hợp. Kết quả “đã xem, giữ nguyên vì …” khác với chưa phân tích. Ngược lại, đừng tăng phiên bản nghiệp vụ ngưỡng chỉ để phản ánh một thay đổi màu giao diện không tác động tới nó, trừ khi cách quản lý tài liệu của nhóm yêu cầu ghi nhận bản phát hành chung.

## 3. Những nhóm nội dung cần cân nhắc

### 3.1. Nhìn theo chức năng của nội dung

| Nhóm | Ví dụ nơi lưu có thể có | Vì sao có thể bị ảnh hưởng |
|---|---|---|
| Nhu cầu, phạm vi và quyết định | mô tả vấn đề, mục tiêu, phạm vi, biên bản quyết định | thêm/bỏ người dùng, kết quả hoặc giới hạn |
| Yêu cầu | danh mục, use case, user story, tiêu chí chấp nhận, yêu cầu chất lượng | hành vi, điều kiện, ngoại lệ hoặc cách kiểm chứng đổi |
| Thuật ngữ và quy tắc | từ điển, danh mục chứng từ, bảng quyết định/DMN | nghĩa đủ/thiếu, dữ kiện, ngưỡng, hiệu lực |
| Quy trình và trạng thái | BPMN, luồng thao tác, sơ đồ trạng thái, trách nhiệm | đường đi, người thực hiện, sự kiện, lỗi và bàn giao |
| Dữ liệu | từ điển, mô hình dữ liệu, ánh xạ, nguồn chuẩn | kiểu, đơn vị, định danh, trạng thái, lịch sử và chất lượng |
| Giao diện/tích hợp | hợp đồng API, sự kiện, file, tương tác giữa hệ thống | trường, lỗi, định danh gửi lại, thời hạn và phiên bản |
| Thiết kế trải nghiệm | prototype, nội dung thông báo, màn hình, hướng dẫn trong sản phẩm | người dùng cần hiểu/thực hiện bước mới |
| Kiểm chứng | kế hoạch, ca, dữ liệu chuẩn, script, expected, evidence | nghĩa vụ mới/đổi, bản cũ chưa đủ kết luận |
| Quan sát và báo cáo | log, định nghĩa chỉ số, truy vấn, dashboard, đối soát | mốc/tập đo, khóa nối và cách diễn giải |
| Vận hành/chuyển tiếp | phân công, hỗ trợ, khôi phục, tài liệu đào tạo, hồ sơ mở | ai nhận việc, xử lý lỗi, cùng tồn tại, tra lịch sử |
| Kế hoạch và liên kết | backlog, phụ thuộc, roadmap, ma trận truy vết | thứ tự, nguồn lực, phạm vi và nơi cần làm mới |

Danh sách là gợi ý tìm kiếm theo tác động, không yêu cầu mọi dự án phải tạo đủ các tài liệu đó. Nếu một nguồn nội dung nằm trong công cụ quản lý yêu cầu và được nhiều báo cáo đọc, cần xác định cả nội dung gốc lẫn các góc nhìn/phát hành liên quan; không tạo thêm bản sao không có cơ chế duy trì.

### 3.2. Theo quan hệ sử dụng, không chỉ theo từ khóa

Tài liệu có chứa chữ “chứng từ” là ứng viên, chưa chắc cần sửa. Một báo cáo không có chữ đó vẫn bị ảnh hưởng nếu mẫu số “phiếu đủ điều kiện” lấy từ kết quả xác minh. Cần truy theo các câu hỏi:

- nội dung nào định nghĩa khái niệm hoặc điều kiện đang đổi;
- nội dung nào dùng đầu ra của nó để chọn hành động;
- bên nào gửi/nhận dữ kiện hoặc chịu trách nhiệm;
- ca nào kiểm tra điều đó và bằng chứng nào dựa vào nó;
- phép đo/hướng dẫn nào giả định cách làm cũ;
- hồ sơ đang mở/lịch sử nào còn cần bản cũ.

NASA nhấn mạnh việc đánh giá tác động và giữ nhất quán giữa yêu cầu, mô tả vận hành, thiết kế cùng các tài liệu liên quan khi thay đổi. Bài dùng nguyên tắc này để xác định nơi cập nhật; không áp các hội đồng hay mốc phê duyệt riêng của NASA cho tình huống nội bộ. Xem [NASA — Requirements Management](https://www.nasa.gov/reference/6-2-requirements-management/).

### 3.3. Một mục cần cập nhật phải có vị trí và lý do

“Sửa tài liệu API” còn quá rộng. Một mục cụ thể hơn là:

> “Hợp đồng tiếp nhận phiếu, phần trạng thái chứng từ: làm rõ trường nào chứng minh đã xác minh đủ, nhánh thiếu/chưa rõ/lỗi và trách nhiệm nguồn. Lý do: nguồn dự kiến hiện chỉ biểu diễn có tệp, chưa đủ căn cứ cho điều kiện chọn cấp.”

Nêu điểm đổi và lý do giúp người nhận làm đúng, người kiểm tra biết đối chiếu gì và người quyết định thấy tác động thực. Chỉ có tên file và người được giao chưa đủ mô tả công việc.

## 4. Tình huống xuyên suốt: thêm API và đổi nguồn chứng từ

### 4.1. Quy tắc phải bảo toàn

Dữ kiện giả lập được giao:

1. Số tiền phải được kiểm tra là số nguyên dương trước tiên, theo đơn vị đồng.
2. Tiền hợp lệ nhưng phiếu thiếu chứng từ thì trả lại bổ sung trước khi chọn cấp.
3. Với phiếu hợp lệ và đủ chứng từ: trưởng bộ phận duyệt dưới `20000000` đồng, giám đốc duyệt từ `20000000` đồng.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Đúng 20 triệu thuộc giám đốc. Không làm tròn phần lẻ để đi tiếp. Chọn cấp không đồng nghĩa chọn cá nhân, phê duyệt xong hoặc thanh toán.

`FULL` trong bài nghĩa đã xác minh đủ theo danh mục áp dụng; `MISSING` nghĩa thiếu. Có tệp chưa tự là FULL. Với `UNKNOWN`, giá trị rỗng hoặc lỗi nguồn, bài **đề xuất** giữ để xác minh và chưa chọn cấp; cần xác nhận cách cụ thể khi dùng thật vì dữ kiện gốc chưa mô tả đầy đủ nhánh đó.

### 4.2. Chênh lệch giả lập CR-05

Phương án được đưa ra để phân tích, **chưa ghi là đã được cho phép hoặc triển khai**:

| Khía cạnh | Trước, giả lập | Sau được đề nghị, giả lập |
|---|---|---|
| Phạm vi | đơn vị A, một loại phiếu, biểu mẫu | giữ biểu mẫu, thêm API cho cùng loại phiếu tại A |
| Xác minh | người được phân công kiểm tra danh mục và ghi kết quả | dùng dữ kiện một nguồn dịch vụ cho một phần kiểm tra, còn vai trò thủ công cần xác định |
| Dữ kiện nguồn | kết quả xác minh đủ/thiếu | dịch vụ hiện được mô tả có trường `hasAttachment`, nghĩa xác minh chưa được chứng minh |
| Gửi lại | luồng hiện tại có mã hồ sơ/lần nộp theo cách đang dùng | API có thể gửi lại khi chưa nhận phản hồi; hợp đồng định danh/chống tạo việc trùng cần làm rõ |
| Quy tắc tiền/cấp | như mục 4.1 | giữ nguyên |
| Đo | yêu cầu đo chờ/sai cấp | giữ mục tiêu đo; nguồn mốc, tập và báo cáo cần xem lại |

CR-05 chứa hai thay đổi có thể tương tác: thêm kênh và đổi nguồn. Nếu chỉ thêm API dùng đúng kết quả người xác minh hiện có, tập cập nhật có thể nhỏ hơn phương án tự động hóa mới. Nếu chọn giữ nguồn thủ công, không cần sửa mọi thứ như đã thay nó bằng dịch vụ.

### 4.3. Yêu cầu tham chiếu trong bài

Mã được đặt **giả lập** để lập liên kết:

| Mã | Nội dung cần giữ/đối chiếu |
|---|---|
| R-MONEY | tiền nguyên dương trước các bước chứng từ/cấp |
| R-DOC | thiếu chứng từ sau tiền hợp lệ thì bổ sung, chưa chọn cấp |
| R-LEVEL | đủ điều kiện chọn đúng cấp theo dưới/từ 20 triệu |
| R-ASSIGN | vai trò cấp duyệt có người nhận đúng phạm vi quyền, đề xuất cần xác nhận |
| R-TRACE | giữ dữ kiện, phiên bản, cấp lần đầu, tác vụ và mốc cần đối soát, đề xuất cần xác nhận chi tiết |
| R-MEASURE | đo chờ/sai cấp; định nghĩa mốc/tập cụ thể cần được xác nhận |

Nguồn R-MONEY/R-DOC/R-LEVEL và mục tiêu đo nằm trong dữ kiện bài. Các chi tiết vận hành/ghi vết được suy ra để thực hiện/kiểm chứng hành trình, không phải toàn bộ đã có sẵn trong nguồn. Giữ lý do và người xác nhận cho yêu cầu suy ra.

## 5. Truy tác động để tạo danh sách ứng viên

### 5.1. Từ một dữ kiện tới các nơi dùng nó

Sơ đồ khái niệm dưới đây là đường tìm ảnh hưởng của nghĩa FULL, không phải BPMN thực thi:

```mermaid
flowchart LR
    A[Nguồn và nghĩa FULL] --> B[R-DOC và từ điển]
    B --> C[Quy trình xác minh, bổ sung]
    B --> D[Điều kiện của R-LEVEL và bảng quyết định]
    A --> E[Hợp đồng, ánh xạ dữ liệu]
    E --> C
    E --> D
    C --> F[Tác vụ, thông báo và người nhận]
    D --> F
    C --> G[Tập đủ điều kiện, mốc hàng đợi]
    D --> G
    F --> H[Ca và bằng chứng xuyên luồng]
    G --> I[Số đo, truy vấn, báo cáo]
    H --> J[Hướng dẫn, hỗ trợ và chuyển tiếp]
    I --> J
```

Ngưỡng 20 triệu không đổi nhưng điều kiện trước ngưỡng có thể bị thực thi sai nếu nguồn bị hiểu sai. Do đó cần xem ca ngưỡng và đường gọi, không chỉ sửa từ điển. Mốc hàng đợi và mẫu số sai cấp cũng có thể ảnh hưởng vì chúng phụ thuộc việc xác định đủ điều kiện.

### 5.2. Đi cả xuôi và ngược

Đi xuôi từ CR-05 tới nguồn/yêu cầu/mô hình/ca/báo cáo để tìm nơi cần thêm hoặc sửa. Đi ngược từ một tác vụ, màn hình, truy vấn hoặc ca để hỏi nó dựa vào yêu cầu, dữ kiện và phiên bản nào. Hai hướng giúp phát hiện:

- một tài liệu đang dùng khái niệm cũ nhưng chưa được nối;
- một ca không còn nguồn hoặc đang kiểm tra bản lưu trữ;
- một hướng dẫn có bản sao quy tắc mà danh mục chính không liệt kê;
- một hạng mục đề xuất không có nhu cầu/căn cứ phù hợp;
- một nơi trong giải pháp thực tế chưa được phản ánh trong mô hình.

Ma trận truy vết là điểm bắt đầu, không bảo đảm mọi liên quan đã có link. Không thấy đường nối chưa chứng minh không ảnh hưởng. Cần người hiểu nghiệp vụ, tích hợp, kiểm thử và vận hành đối chiếu các ứng viên, đặc biệt khi tài liệu đang thiếu hoặc cũ.

### 5.3. Giữ nhãn kết luận cho từng ứng viên

Các nhãn **đề xuất**:

| Nhãn | Ý nghĩa |
|---|---|
| Sửa | nội dung/thuộc tính/quan hệ đã biết cần đổi |
| Thêm | thiếu nội dung cần cho phạm vi mới, có căn cứ |
| Thay thế/ngừng áp dụng | một bản/cách làm hết dùng cho phạm vi xác định, có kế hoạch lịch sử/chuyển tiếp |
| Giữ nguyên có căn cứ | đã xem và giải thích vì sao vẫn đúng trong phạm vi |
| Phụ thuộc lựa chọn | chỉ đổi nếu chọn một phương án cụ thể |
| Chưa rõ/cần xác minh | thiếu dữ kiện, nguồn, bản hiện tại hoặc người xác nhận |
| Không liên quan có căn cứ | không có quan hệ ảnh hưởng trong phạm vi đang xét, kèm lý do |

“Chưa rõ” không được ghi thành “không ảnh hưởng”. “Giữ nguyên” cần phạm vi và lý do, không chỉ dấu tích. “Thay thế” không tự cho phép xóa lịch sử hoặc bỏ hồ sơ đang mở.
## 6. Lập danh mục cập nhật để người khác thực hiện được

### 6.1. Cấu trúc một dòng công việc

Mẫu **đề xuất**:

```text
updateId:
changeId và phần chênh lệch gây ảnh hưởng:
artifactId / tên / phiên bản / nơi lưu đang xét:
vị trí cụ thể trong nội dung:
quan hệ với yêu cầu/nguồn và lý do ảnh hưởng:
hành động: sửa / thêm / thay thế / giữ / phụ thuộc / chưa rõ:
nội dung dự kiến, phần giữ nguyên và câu hỏi:
người thực hiện, người xác nhận theo vai trò:
phụ thuộc và thứ tự cần trước sử dụng:
phiên bản/hiệu lực/phạm vi sau cần xác định:
ca hoặc cách kiểm tra hoàn tất, bằng chứng cần:
trạng thái / vấn đề / người nhận bước tiếp:
```

Không nhất thiết mọi dòng đều có một file riêng. Một thay đổi từ điển có thể nằm trong một bảng dùng chung và tác động nhiều mô hình; giữ đối tượng gốc và các nơi tham chiếu, tránh sao chép toàn bộ nội dung vào từng dòng.

“Hoàn tất” ở danh mục cần có nghĩa rõ: đã xác định nội dung cần sửa, đã sửa tài liệu, đã kiểm tra tính nhất quán hay đã kiểm chứng thực thi. Có thể tách các trạng thái đó hoặc các nhiệm vụ con. Đánh dấu “đã lập danh sách” không được hiểu là “đã triển khai đạt”.

### 6.2. Danh mục minh họa cho CR-05

Bảng dưới là **đề xuất ứng viên**, không xác nhận phạm vi thay đổi đã được chọn. Vai trò được dùng vì không có tên người hoặc hạn thực tế trong dữ kiện.

| ID | Nội dung/vị trí | Hành động và lý do | Vai trò liên quan | Bằng chứng cần khi hoàn tất phần việc |
|---|---|---|---|---|
| U01 | phạm vi: kênh tiếp nhận và phần loại trừ | sửa nếu chọn API; người đọc phải biết kênh nào được hỗ trợ | BA, người phụ trách sản phẩm/nghiệp vụ | phạm vi/API/luồng còn lại nhất quán, nguồn quyết định rõ |
| U02 | R-MONEY: kiểu/đơn vị và áp dụng qua kênh | giữ quy tắc nguyên dương trước; bổ sung liên kết hợp đồng/ca API | nghiệp vụ, BA, kỹ thuật/QA | hợp đồng và ca 0/âm/lẻ/thiếu, không làm tròn hoặc đi cấp |
| U03 | R-DOC, từ điển FULL/MISSING/UNKNOWN, danh mục áp dụng | sửa/thêm theo nguồn xác minh được chọn; hiện chưa rõ nghĩa hasAttachment | nghiệp vụ, bên nguồn, BA | nghĩa/nguồn/người trách nhiệm, nhánh thiếu/chưa rõ/lỗi được xác nhận |
| U04 | BPMN/luồng tiếp nhận: xác minh, bổ sung, lỗi và bàn giao | sửa nếu cơ chế/vai trò đổi; giữ tiền trước và thiếu trước cấp | BA, vận hành, kỹ thuật/QA | walkthrough bằng ca, không có đường bỏ điều kiện hoặc hồ sơ mất |
| U05 | bảng quyết định/DMN: điều kiện vào và dữ kiện | giữ ngưỡng 20 triệu; xem lại ánh xạ dữ kiện/nhánh chưa rõ và liên kết kiểm tra | BA, chủ quy tắc, người xây/QA | biên và điều kiện trước cấp đúng; mô hình phù hợp cách thực thi |
| U06 | hợp đồng API: request, response, lỗi, định danh, gửi lại | thêm/sửa nếu chọn API; cần hành vi quan sát được xuyên kênh | kỹ thuật, bên tích hợp, BA/QA | ca dữ kiện hợp lệ/sai, replay, lỗi và không tạo việc trùng theo hợp đồng |
| U07 | mô hình/từ điển dữ liệu và lịch sử | sửa/thêm trường/liên kết cần cho nguồn xác minh, lần nộp, bản, cấp lần đầu | dữ liệu, kỹ thuật, BA/QA | khóa/nguồn/kiểu/đơn vị và cách đối soát không mất lịch sử |
| U08 | thông báo bổ sung/lỗi, hành vi giao diện | phụ thuộc lựa chọn; người nộp phải hiểu kết quả mới hoặc giữ kết quả tương đương | thiết kế, BA, nghiệp vụ, QA | nội dung/đường hành động đúng, không tiết lộ cấp như đã đủ khi chưa đạt |
| U09 | ca, expected và dữ liệu chuẩn | thêm kênh/nguồn/lỗi/gửi lại; giữ chuẩn tiền/chứng từ/ngưỡng | QA, BA/nghiệp vụ, kỹ thuật | ca có nguồn, phiên bản và khía cạnh; actual/evidence ghi riêng khi thực hiện |
| U10 | log, định nghĩa chỉ số, truy vấn/báo cáo | xem mốc/tập/khóa và tách kênh/bản; chưa đổi định nghĩa âm thầm | dữ liệu, vận hành, BA/QA | dữ liệu mẫu đối soát từ hồ sơ tới báo cáo, số chưa rõ/bao phủ đúng |
| U11 | hỗ trợ, phân công, chuyển tiếp/khôi phục | sửa để biết nguồn lỗi, hồ sơ cũ/mới và người nhận | vận hành, bên nguồn, nghiệp vụ/kỹ thuật | diễn tập/kiểm tra đường xử lý phù hợp; tác vụ/hồ sơ có người chịu trách nhiệm |
| U12 | backlog, phụ thuộc, truy vết và ghi chú phát hành | sửa theo phạm vi được chọn; các bên dùng đúng bản và biết còn thiếu gì | BA, người phụ trách sản phẩm, nhóm thực hiện | liên kết không đứt, trạng thái/phiên bản/phạm vi và điều kiện áp dụng rõ |

Không lấy bảng này làm một bộ việc đã được chấp nhận. Ví dụ U04/U05 có thể chỉ cần xác nhận giữ nguyên một phần nếu API dùng chung luồng hiện tại. U03 vẫn là câu hỏi chặn phương án dịch vụ; chưa được điền “đã đổi sang FULL” khi nguồn không đủ nghĩa.

### 6.3. Ghi phần giữ nguyên cũng cần đúng mức

Các giá trị ngưỡng và thứ tự tiền/chứng từ/cấp giữ nguyên từ dữ kiện bài. Không đổi expected đúng 20 triệu thành trưởng bộ phận cho tiện triển khai. Nhưng cần kiểm tra các đường gọi mới thực hiện đúng những điều giữ nguyên đó.

Một dòng giữ nguyên có thể ghi:

> “R-LEVEL: giá trị ngưỡng giữ theo nguồn đã cho; thêm tham chiếu phạm vi API và bộ ca xuyên kênh. Chưa có yêu cầu đổi chính sách. Bảng ngưỡng không tự chứng minh adapter cung cấp FULL đúng nghĩa.”

Cách ghi này tách nội dung quy tắc khỏi cách áp dụng. “Không đổi bảng ngưỡng” chưa có nghĩa không có công việc liên quan tới kiểm tra ngưỡng.

## 7. Xác định phần cần xem trong từng mô hình

### 7.1. Quy trình/BPMN

Không chỉ thêm một ô “API” vào sơ đồ. Xem các điểm:

- ai khởi tạo và ai chịu trách nhiệm tiếp nhận;
- dữ liệu vào bước tiền, xác minh và chọn cấp;
- nhánh sai tiền, bổ sung, đủ điều kiện, chưa rõ và lỗi nguồn;
- người/hệ thống nhận bàn giao, đặc biệt phần xác minh còn thủ công;
- vòng bổ sung/gửi lại và quan hệ với lần nhận trước;
- tác vụ duyệt chỉ xuất hiện sau đủ điều kiện;
- cách giữ hồ sơ khi phụ thuộc lỗi hoặc xử lý chưa xong;
- mốc/sự kiện cần cho đo và đối soát.

Mô hình khái niệm không thể hiện mọi nhánh không được dùng để kết luận chúng không cần. Nếu dùng BPMN có khả năng thực thi, cần kiểm tra cả cấu hình thực thi và các hệ thống mà nó gọi; nếu chỉ là mô hình phân tích, ghi rõ giới hạn. Không đánh đồng việc sơ đồ đã sửa với việc luồng thật đã đổi.

### 7.2. Bảng quyết định/DMN

Ngưỡng cấp không đổi, nhưng cần xem:

- quyết định chọn cấp được gọi trong điều kiện nào;
- kiểu/đơn vị tiền và định nghĩa các trạng thái chứng từ;
- ánh xạ dữ kiện nguồn vào đầu vào quyết định;
- quy tắc về dữ kiện không hợp lệ/chưa rõ, xử lý lỗi và kết quả rỗng;
- phạm vi/phiên bản danh mục và nguồn quy tắc;
- kết quả quyết định được dùng để tạo tác vụ ra sao.

Không xem thứ tự dòng trên một bảng là bằng chứng toàn hệ thống đã kiểm tra tiền trước chứng từ hoặc chọn cấp. Thứ tự nghiệp vụ cần được bảo đảm trong mô hình/đặc tả và cơ chế gọi phù hợp, rồi kiểm tra bằng dữ liệu và tác động. Nếu thiết kế tách kiểm tra tiếp nhận khỏi chọn cấp, giữ hợp đồng giữa hai phần rõ.

Một bảng chọn cấp chỉ nhận phiếu đủ điều kiện có thể giữ hai nhánh dưới/từ 20 triệu. Khi đó đặc tả và ca phải truy được phần bảo đảm đủ điều kiện trước nó, không bỏ các ca thiếu chứng từ vì “không thuộc bảng”.

### 7.3. Dữ liệu và hợp đồng

Ở CR-05, `hasAttachment` chưa đủ nghĩa FULL. Cần xác định nguồn có kết quả xác minh thật hay cần bước người xác minh. Các đối tượng dữ liệu ứng viên gồm:

- giá trị/kiểu/đơn vị tiền, miền hợp đồng và phản hồi khi sai;
- mã phiếu, lần nộp/yêu cầu và quy tắc định danh gửi lại;
- trạng thái chứng từ, danh mục/phiên bản, nguồn/người xác minh;
- thời điểm có ý nghĩa nghiệp vụ, trạng thái lỗi/chưa rõ;
- cấp lần đầu, cấp hiện tại, người nhận và lý do thay đổi;
- phiên bản quy tắc/luồng/hợp đồng áp dụng và khóa đối soát.

Tên trường và cấu trúc là đề xuất theo nhu cầu, không mặc định phải tạo một schema duy nhất. Không thêm thông tin không dùng chỉ để bảng dữ liệu trông đầy. Nếu thiếu dữ liệu gốc cần cho đo, ghi đúng chỗ chặn và lựa chọn khắc phục; không dựng lại lịch sử bằng suy đoán.

Hợp đồng cần phân biệt kết quả nghiệp vụ với lỗi kỹ thuật/chưa đủ dữ kiện. Lỗi gọi nguồn không được tự ghi thành “tiền sai” hoặc FULL mặc định. Cùng mã nhưng nội dung khác và phạm vi xử lý gửi lại cần quy định, không chỉ một ghi chú “API hỗ trợ retry”.

### 7.4. Tương tác và hướng dẫn

Một trạng thái mới hoặc thay người xử lý có thể làm thông báo/hướng dẫn cũ gây hiểu nhầm. Xem người dùng cần biết hành động tiếp theo, trạng thái, phạm vi trách nhiệm và đầu mối hỗ trợ nào. Không đưa mọi chi tiết triển khai vào màn hình nếu nó không giúp họ quyết định.

Tài liệu vận hành/bên tích hợp có thể cần biết hợp đồng lỗi, định danh, đối soát và phiên bản sâu hơn người nộp. Chọn nội dung theo công việc của người nhận. Một file hướng dẫn mới nhưng mẫu email/trợ giúp trong sản phẩm còn cách làm cũ vẫn có thể làm người dùng thao tác sai.

## 8. Kiểm chứng, báo cáo và chuyển tiếp cũng thuộc phạm vi cập nhật

### 8.1. Cập nhật ca theo nghĩa vụ, giữ expected độc lập

Các ca nền cần giữ, trong phạm vi kênh được chọn:

| Dữ kiện | Expected có căn cứ từ tình huống |
|---|---|
| 0/FULL | sai tiền, chưa chọn cấp |
| -100/MISSING | sai tiền trước, chưa cấp |
| 12500000.50/FULL | tiền không nguyên đồng, không làm tròn, chưa cấp |
| 12000000/MISSING hoặc 20000000/MISSING | bổ sung, cấp rỗng, chưa tạo việc duyệt |
| 19999999/FULL | trưởng bộ phận |
| 20000000/FULL hoặc 20000001/FULL | giám đốc |

Bổ sung ca có tệp nhưng chưa đủ/được xác minh, nguồn lỗi/UNKNOWN, gửi lại, xung đột định danh và quan sát tác vụ theo phương án/hợp đồng được xác nhận. Các nhánh chưa có chuẩn cần giữ câu hỏi; chưa tự ghi expected chắc chắn.

Một ca hàm chọn cấp có thể giữ nguyên expected nhưng chưa kiểm chứng kênh API. Cần xác định ca nào ở mức thành phần, tích hợp, xuyên luồng hoặc vận hành. Có thể dùng lại bằng chứng cũ khi có phân tích thay đổi và căn cứ phù hợp; không tự đổi nhãn bản cũ thành bản mới hoặc buộc chạy lại mọi thứ vô nghĩa.

Bảng ca đã sửa chưa phải kết quả chạy. Giữ riêng phiên bản ca, expected, actual, bản dựng/môi trường/dữ liệu/lần chạy và bằng chứng. Nhãn PASS với expected sai không chứng minh quy tắc đạt. Nếu ca lỗi/bị chặn/chưa chạy, ghi đúng trạng thái, không gọi đó là nghiệp vụ đã chặn đúng.

### 8.2. Cập nhật số đo theo mốc và tập

Định nghĩa **đề xuất**:

```text
Chờ đã kết thúc = bắt đầu xử lý tại cấp duyệt − vào hàng đợi cấp duyệt
Tuổi mở tại báo cáo = mốc báo cáo − vào hàng đợi cấp duyệt
```

Mốc vào hàng đợi cấp duyệt ở sau tiền/chứng từ đạt; bắt đầu xử lý khác phê duyệt xong. Chờ tiếp nhận/xác minh/bổ sung cần chỉ số khác nếu muốn đo. Nếu đổi nguồn/cơ chế, cần xem sự kiện nào giữ mốc, nơi lưu, khóa nối và truy vấn có còn cùng nghĩa.

Ví dụ độc lập **giả lập**, cùng ngày/múi giờ: W1 vào 08:00, bắt đầu 08:30 nên chờ đã kết thúc 30 phút. W2 vào 08:10, được xác nhận đang chờ tại 11:00 nên tuổi mở 170 phút; chưa có chờ đã kết thúc. Thiếu mốc và chưa rõ trạng thái cần xác minh, chưa tự coi còn mở hoặc bằng 0.

Không trộn tuổi mở với chờ đã kết thúc. Danh mục cập nhật có thể phải bao gồm hợp đồng sự kiện, log, truy vấn, định nghĩa chỉ số, bộ dữ liệu chuẩn và chú thích báo cáo; sửa công thức trong dashboard thôi chưa đủ nếu nguồn mốc sai nghĩa.

Định nghĩa **đề xuất** về sai cấp lần đầu là số phiếu hợp lệ/đủ chứng từ chọn sai cấp lần đầu chia cho số phiếu hợp lệ/đủ chứng từ đã định tuyến lần đầu. Sửa sau không xóa lần đầu; đổi dữ kiện hợp lệ cần lịch sử để phân biệt. Phiếu sai tiền/thiếu chứng từ vẫn được chọn cấp là vi phạm tiếp nhận riêng cần báo, không bị che vì ngoài mẫu số này.

Ví dụ độc lập **hoàn toàn giả lập** có 60 phiếu đủ điều kiện: 58 đủ log cấp lần đầu, trong đó 57 đúng/1 sai; 2 thiếu log. Báo cáo mong đợi:

```text
Sai cấp quan sát được = 1/58 × 100% ≈ 1.72%
Bao phủ log = 58/60 × 100% ≈ 96.67%
Tỷ lệ sai cấp toàn 60 = chưa xác định từ dữ liệu hiện có
```

Không dùng 1/60 như hai ca thiếu log đều đúng. Mẫu số 0 là chưa có dữ liệu phù hợp, không tự 0%. 96.67% là kết quả phép tính, không là ngưỡng chấp nhận. Đổi nguồn FULL có thể đổi tập đủ điều kiện nên phải xem định nghĩa/truy vấn và khả năng so sánh trước–sau, không chỉ số phần trăm.

### 8.3. Chuyển tiếp và hồ sơ đang mở

Danh mục cập nhật cần xem kế hoạch cho:

- hồ sơ mới thuộc API/phạm vi được chọn;
- hồ sơ đang xác minh hoặc đã trả bổ sung;
- phiếu đủ điều kiện đang chờ/đang xử lý;
- thông điệp/tác vụ đã nhận nhưng chưa kết luận;
- lịch sử đã kết thúc và luồng ngoài phần mới.

Cần biết bản/cơ chế áp dụng, mốc chọn bản, người nhận, định danh và dữ kiện giữ lại. Không mặc định bản mới nhất áp mọi hồ sơ; ngày sửa file không tự là ngày hiệu lực nghiệp vụ. Không reset mốc chờ/cấp lần đầu hoặc phát lại mọi yêu cầu khi chuyển hệ thống.

Chạy lại để so sánh kết quả khác chạy lại tạo tác vụ. Nếu cần tái xử lý thực, phải có cơ chế tránh tác động trùng và người có trách nhiệm quyết định trong quyền. Nếu đã có tác vụ sai, quay lại mã/cấu hình không tự thu hồi tác vụ/thông báo hay phục hồi dữ liệu. Tài liệu khôi phục và đối soát cần phản ánh điều này.

### 8.4. Bản sao và lịch sử

Tìm cả nội dung gốc và nơi lặp: ví dụ tài liệu yêu cầu, bảng ngưỡng trong slide đào tạo, trợ giúp trên biểu mẫu và mẫu phản hồi hỗ trợ. Chọn nơi là nguồn tham chiếu và cách cập nhật hoặc bỏ bản sao có lý do. Không chỉ sửa bản trong công cụ rồi để bản phát hành cho người dùng vẫn được gọi là mới nhất.

Tài liệu bị thay thế cần nhãn/hiệu lực và liên kết tới bản mới. Giữ bản cũ cho hồ sơ/lần chạy lịch sử khi cần. Không xóa để che sai lệch, cũng không để nhiều bản cùng mang tên “final” mà không ai biết bản áp dụng. Danh mục nên chỉ rõ ai duy trì nơi tra bản hiện hành.
## 9. Từ danh sách ứng viên tới phạm vi cập nhật có người nhận

### 9.1. Cùng xác nhận quan hệ ảnh hưởng

Một cuộc trao đổi ngắn có thể đi theo ba câu hỏi cho từng mục:

1. Phần thay đổi nào khiến mục này cần được xem?
2. Nội dung cụ thể đổi/giữ/chưa rõ là gì, dựa trên nguồn nào?
3. Ai thực hiện/xác nhận và bằng chứng nào cho biết phần việc hoàn tất?

BA giúp giữ chênh lệch, nguồn và liên kết. Người sở hữu nghiệp vụ xác nhận quy tắc/nghĩa dữ kiện; người xây/bên tích hợp xác nhận thực thi/hợp đồng; QA xem cách kiểm chứng; vận hành/dữ liệu xem tác vụ, mốc và chuyển tiếp. Vai trò có thể do cùng người giữ, nhưng cần biết trách nhiệm/quyền tương ứng. Không tự giao người chưa có trong dữ kiện hoặc tạo ngày hoàn thành giả.

Nếu các bên chưa xác định được bản hiện tại, ghi đó là một khoảng trống có người nhận. Nếu phương án thay đổi chưa chọn, có thể tách phần phải làm chung và phần phụ thuộc mỗi lựa chọn. Không ép mọi ô thành một kết luận chắc chắn để kết thúc buổi họp.

### 9.2. Xếp thứ tự cập nhật theo điều kiện sử dụng

Một thứ tự **đề xuất cho CR-05**:

```text
Chốt phạm vi và nghĩa nguồn/xác minh
→ xác nhận yêu cầu, thuật ngữ và hợp đồng liên quan
→ cập nhật mô hình, dữ liệu và hành vi cần xây
→ chuẩn/ca/log/hướng dẫn/chuyển tiếp được chuẩn bị đồng bộ
→ kiểm chứng phần thay đổi và liên quan
→ áp dụng đúng bản/phạm vi, đối soát và theo dõi
```

Nhiều việc có thể làm song hành nếu độc lập. Có thể phác thảo ca trong lúc làm rõ hợp đồng; có thể xây thành phần bằng mock theo hợp đồng dự kiến. Mock chưa chứng minh nguồn thật hoặc luồng tích hợp. Trước sử dụng, phần phụ thuộc phải có căn cứ và bằng chứng phù hợp.

Điểm cần có trước dùng khác thứ tự viết tài liệu hoặc lập trình. Không để dòng “tài liệu lỗi/gửi lại cập nhật sau” nếu kênh mới đã có thể tạo hành động trùng hoặc bỏ hồ sơ. Có thể hoãn hình thức dashboard nâng cao nếu dữ liệu/báo cáo tối thiểu đã đáp ứng mục tiêu, nhưng không hoãn mốc gốc rồi mong tính lại chính xác về sau.

### 9.3. Khi nào danh mục xác định cập nhật đủ rõ?

Các dấu hiệu **đề xuất**:

- phần chênh lệch và phạm vi/quyền/trạng thái thay đổi được biết;
- các liên quan đã được xét theo luồng nghiệp vụ, dữ kiện, tích hợp, kiểm chứng, số đo và vận hành;
- mỗi ứng viên có kết luận, vị trí, lý do hoặc câu hỏi còn mở có người nhận;
- các điều kiện giữ nguyên và phần thiếu nguồn không bị che;
- biết bản gốc, bản sao, lịch sử và cách tra bản áp dụng;
- biết phụ thuộc và bằng chứng hoàn tất, đặc biệt điều kiện trước dùng;
- các bên nhận công việc hiểu giới hạn kết luận và bước tiếp.

Không có một con số tài liệu cố định chứng minh đầy đủ. Một danh sách dài có thể chỉ lặp tên file; một danh sách ngắn có thể đúng nếu giải thích được phạm vi và quan hệ. Khi phát hiện liên quan mới, cập nhật danh mục và lý do thay vì bảo vệ nó như một danh sách không được đổi.

### 9.4. Phản hồi khi phạm vi được chọn khác đề xuất

Nếu quyết định chỉ thêm API dùng kết quả xác minh thủ công, cập nhật các dòng phụ thuộc dịch vụ để tránh nhóm khác làm tiếp phương án chưa được chọn. Nếu thay đổi bị hoãn, giữ bản ghi và vấn đề/điều kiện xem lại, chưa phát hành tài liệu draft như bản hiện hành.

Danh mục có thể trở thành đầu vào backlog/kế hoạch, nhưng trạng thái phải khớp: “đã xác định nơi cập nhật” chưa phải “đã sửa”, “đã sửa” chưa phải “đã kiểm chứng thực thi”. Thông tin cho người dùng/bên tích hợp phải phản ánh phạm vi cuối, không chỉ bài trình bày đề xuất ban đầu.

## 10. Xác định nơi cập nhật trong các ca độc lập

Các ca sau độc lập với nhau và với CR-05. Mã/thay đổi/cách thiết kế bổ sung là giả lập. Chỉ minh họa cách tìm đối tượng cập nhật, không thực hiện giao dịch hoặc chọn nhà cung cấp thật.

### 10.1. Hoàn tiền: thêm kênh có gửi lại

Đơn hàng `900000` đồng có hai lần hoàn `300000` và `200000`, yêu cầu thứ hai gửi trùng. Kết quả mong đợi là đã hoàn `500000`, còn `400000`; gửi lại không tạo lần hoàn thứ ba.

Nếu thêm kênh/đổi dịch vụ hoàn, các ứng viên gồm yêu cầu nhận diện ý định và kết quả, hợp đồng mã/nội dung, trạng thái chưa rõ, dữ liệu lịch sử, cơ chế ghi nhận, ca replay/mất phản hồi, đối soát giao dịch/số dư và hướng dẫn xử lý xung đột. Cùng số tiền chưa đủ nhận diện trùng; cùng mã khác nội dung cần cách xử lý được xác nhận.

Không chỉ sửa giao diện. Ca phản hồi thành công hoặc số dư hiển thị 400000 chưa chứng minh chỉ một lần ghi tiền ở nguồn thực. Trước mở luồng có gửi lại, cần bằng chứng không ghi tiền lần hai; không để bảo vệ đó sang sau chỉ vì lịch sử đẹp hơn được ưu tiên. Đây là phân tích học tập, không hoàn tiền thật.

### 10.2. Fit-Gap: đổi phiên bản một trong hai CRM

Bài Fit-Gap có **hai phương án CRM**, đặt tên giả lập CRM-A/CRM-B. Nếu một phương án đổi phiên bản, xem nhu cầu/tiêu chí, nhận định fit/gap, cấu hình/mở rộng, tích hợp, chi phí, bộ ca và bằng chứng theo phiên bản.

Nhu cầu không tự đổi để phù hợp sản phẩm mới. Nếu nhu cầu thật đổi, cần nguồn/quyết định và cập nhật phép so cho cả hai phương án tương ứng. Có link tới demo cũ chưa chứng minh bản mới; bằng chứng có thể dùng lại khi có căn cứ phần không đổi. Chưa có dữ liệu đáp ứng/chi phí thì chưa chọn bên thắng hoặc báo phù hợp toàn bộ từ một hành trình.

### 10.3. Nhà cung cấp: bổ sung hồ sơ và lần xét

Có **ba hồ sơ riêng, độc lập với Fit-Gap**. Bên chưa chứng minh đủ điều kiện bị loại trước chấm. Giả lập NCC-1/NCC-3 đã chứng minh đủ, NCC-2 chưa chứng minh một điều kiện.

Nếu nhận bằng chứng bổ sung, danh mục cần xem điều kiện/phiên bản bằng chứng, kết luận của lần xét, tập được chấm, điểm nếu đủ, biên bản/lý do và lịch sử/thông tin cho bên liên quan. Việc xét lại phải theo cơ chế được cho phép; không ghi đè kết luận cũ hoặc cho giá/điểm bù điều kiện chưa chứng minh.

Ở trạng thái giả lập ban đầu, chỉ NCC-1/NCC-3 được vào chấm. Chưa có điểm/trọng số nên chưa xếp hai bên đó. Chưa chứng minh tại một lần xét không có nghĩa mãi mãi không thể đáp ứng; giữ đúng phạm vi và thời điểm kết luận.

### 10.4. API giao hàng: đổi nguồn và chuyển lịch sử

Đối soát sự kiện sai thứ tự, trùng hoặc thất lạc theo mã vận đơn và mã sự kiện. Giả lập nguồn xác nhận thứ tự nghiệp vụ `E1 → E2 → E3` cho `WB001`, đích nhận `E1, E3, E3, E2`: bốn lần nhận, ba khóa duy nhất `(mã vận đơn, mã sự kiện)`; E3 trùng, E2 muộn.

Khi đổi nguồn, xem hợp đồng mã/ngữ nghĩa/thứ tự/kỳ vọng/thời hạn, mô hình trạng thái, ánh xạ dữ liệu/khóa, lưu vết nhận, cơ chế ngăn tác động lặp, ca chuỗi, đối soát và trách nhiệm nguồn–đích. Nếu chuyển lịch sử, cần liên kết để replay không tạo tác động lần hai.

Không suy thứ tự nghiệp vụ từ tên mã hoặc mạng nhận, không tự cập nhật lùi vì E2 cũ tới sau E3. Cùng khóa khác nội dung là xung đột theo hợp đồng. Chưa thấy E2 ngay sau E3 chưa đủ gọi mất; cần tập kỳ vọng và thời hạn đối soát đã thỏa thuận. Sau chuỗi E2 đã đến; mã rỗng trong bản nhận khác sự kiện không đến. Một ca của một vận đơn chưa chứng minh mọi nguồn.

## 11. Bài tập thực hành

Làm các đề trước khi đọc mục 12. Dùng CR-05 và dữ kiện phiếu của bài; các biến thể tiếp tục là giả lập. Không cần tạo tài liệu mẫu đầy đủ cho mọi đối tượng, nhưng mỗi mục cập nhật phải có lý do và bằng chứng cần.

### Bài 1 — Viết chênh lệch đủ rõ

Người đề nghị ghi: “Thêm API và lấy trạng thái chứng từ từ dịch vụ mới, phần còn lại giữ nguyên.” Phạm vi trước là A, biểu mẫu, một loại phiếu, người xác minh. Dịch vụ mới có hasAttachment, chưa chứng minh nghĩa xác minh. API có thể gửi lại khi mất phản hồi.

Hãy lập bảng trước–sau, thêm/sửa/giữ/chưa rõ. Tách hai phần thay đổi và nêu một phương án làm nhỏ phạm vi. Giải thích vì sao chưa được coi hasAttachment=true là FULL, hoặc giữ nguyên mọi ca/log chỉ vì ngưỡng không đổi.

### Bài 2 — Lập danh mục cập nhật

Từ CR-05, lập ít nhất tám dòng bao gồm yêu cầu, quy trình/BPMN, bảng quyết định/DMN, dữ liệu, hợp đồng, kiểm chứng, số đo và vận hành. Mỗi dòng có:

```text
đối tượng/phiên bản/vị trí
quan hệ ảnh hưởng và lý do
hành động, phần giữ nguyên và câu hỏi
vai trò nhận/xác nhận
phụ thuộc trước dùng
bằng chứng hoàn tất và trạng thái
```

Phải có ít nhất một mục giữ nguyên có căn cứ, một mục phụ thuộc lựa chọn và một mục chưa rõ. Không tự điền tên người, ngày hoặc nguồn quyết định chưa có.

### Bài 3 — Tìm liên quan bị bỏ sót

Giả lập danh sách ban đầu chỉ có “sửa API”, “sửa BPMN”, “cập nhật hướng dẫn”. Những thông tin khác:

- báo cáo tính tập đủ điều kiện từ FULL;
- một slide đào tạo có bảng ngưỡng và tên người xác minh cũ;
- trợ giúp trên biểu mẫu nói cứ có tệp là đủ;
- test đúng 20000000/FULL đang kỳ vọng trưởng bộ phận;
- chưa có phương án cho hồ sơ đã trả bổ sung trước mốc mới.

Nêu mục cần thêm/sửa/giữ lịch sử hoặc làm rõ, nguồn đối chiếu và người cần tham gia. Phân biệt sửa tài liệu với sửa actual trái chuẩn. Giải thích vì sao không thấy link trong ma trận chưa có nghĩa không bị ảnh hưởng.

### Bài 4 — Ca và số đo sau đổi nguồn

Viết ca cho tiền âm kèm thiếu chứng từ, tiền lẻ, đúng 20 triệu đủ, đúng 20 triệu thiếu, có tệp chưa xác minh và nguồn lỗi. Nêu phần expected có nguồn từ bài, phần cần xác nhận và lớp bằng chứng.

Một tập đo độc lập giả lập có 60 phiếu đủ điều kiện, 58 đủ log cấp lần đầu, 57 đúng/1 sai, 2 thiếu log. Tính sai cấp quan sát được và bao phủ log; có biết tỷ lệ toàn 60 không? Một ví dụ chờ riêng: vào 08:00/bắt đầu 08:30 và vào 08:10/còn mở đã xác nhận tại 11:00, cùng ngày/múi giờ. Tính đại lượng phù hợp và nêu các mục log/truy vấn/tài liệu chỉ số cần kiểm tra nếu nguồn mốc đổi.

### Bài 5 — Chuyển tiếp và phiên bản

Đề xuất dùng bản API mới từ một mốc chưa được quyết định. Có hồ sơ đang xác minh, trả bổ sung, đang chờ cấp và đã kết thúc. Một người muốn phát lại tất cả để “đồng bộ”, đổi mốc hàng đợi thành ngày triển khai và bỏ bản hướng dẫn cũ.

Hãy nêu câu hỏi/đối tượng cập nhật cần thêm, cách phân biệt chạy so sánh với thực thi, định danh và lịch sử phải giữ. Giải thích phần cần làm nếu đã tạo tác vụ sai; không tự xóa dữ liệu, reset mốc hoặc chọn bản mới nhất cho mọi hồ sơ.

### Bài 6 — Áp dụng sang các ca độc lập

Với từng ca tại mục 10, lập bốn nhóm đối tượng cần xem: yêu cầu/mô hình, dữ liệu/hợp đồng, ca/bằng chứng, vận hành/báo cáo. Nêu một phần giữ nguyên, một phần có thể phải sửa và một kết luận chưa được phép. Giữ hai CRM độc lập với ba hồ sơ nhà cung cấp và giữ kết quả hoàn/sự kiện đúng dữ kiện.

## 12. Tự đối chiếu

### Bài 1

Hai phần chính là thêm kênh API và thay nguồn/cơ chế xác minh. Giữ tiền nguyên dương trước, thiếu chứng từ bổ sung trước cấp, ngưỡng dưới/từ 20 triệu và mục tiêu đo. Chưa rõ nghĩa hasAttachment, trách nhiệm xác minh, trạng thái lỗi/chưa rõ, định danh gửi lại và nguồn mốc.

Một phương án nhỏ hơn có thể là API dùng kết quả xác minh hiện có đủ nghĩa, hoặc giữ một phần người xác minh trong phạm vi có công suất/quyền/ghi vết. Đây là lựa chọn cần phân tích, không mặc định phải xây mọi phương án. Nếu thu hẹp, luồng ngoài phần mới vẫn có trách nhiệm.

Có tệp chưa chứng minh đủ danh mục. Ngưỡng không đổi nhưng đường cung cấp dữ kiện/cách gọi/tác vụ/mốc đo có thể đổi, nên ca và log phải được xem tương ứng. Không tự giảm điều kiện để giữ câu “phần còn lại nguyên”.

### Bài 2

Một lời giải có thể dùng U01–U12 nhưng cần viết vị trí/lý do theo phạm vi đề xuất, không chép tên các tài liệu. Ví dụ:

- giữ nội dung ngưỡng R-LEVEL có căn cứ, thêm liên kết/ca cho API;
- R-DOC/từ điển/hợp đồng đang cần xác minh nghĩa FULL/hasAttachment;
- BPMN phụ thuộc phương án người/dịch vụ, giữ các nhánh bắt buộc;
- hợp đồng API thêm kiểu/đơn vị/lỗi/định danh/gửi lại theo nguồn được xác nhận;
- dữ liệu/lịch sử và ca/log cần phục vụ truy từ lần nhận tới tác vụ/báo cáo;
- định nghĩa chỉ số/truy vấn cần tập/mốc đúng, chuyển tiếp/hỗ trợ cần người nhận;
- thông báo/đào tạo/bản sao/truy vết phải tương ứng bản/phạm vi cuối.

Mỗi mục cần hành động, trách nhiệm theo vai trò, phụ thuộc và bằng chứng; chưa có quyết định thì ghi đúng trạng thái. “Đã xác định cần sửa” chưa được gọi “đã sửa/đã kiểm chứng”. Không tạo hạn hoặc tên thiếu nguồn.

### Bài 3

Báo cáo phụ thuộc FULL nên cần xem định nghĩa tập, nguồn/khóa, truy vấn, dữ liệu chuẩn và cách so sánh. Slide có quy tắc/người cũ cần đối chiếu nguồn: giữ ngưỡng, sửa vai trò nếu phương án đổi, quản lý bản phát hành/lịch sử. Trợ giúp nói có tệp là đủ cần sửa nghĩa theo nguồn và kiểm tra actual liên quan, không chỉ văn bản.

Expected đúng 20000000/FULL phải là giám đốc. Giữ lần/phiên bản ca cũ, sửa chuẩn có căn cứ và kiểm tra thực thi/phần ảnh hưởng; nhãn xanh từ expected sai không chứng minh đạt. Chưa có chuyển tiếp cho trả bổ sung cần bổ sung quyết định bản/định danh/dữ kiện/người nhận và cách đánh giá lại, không mặc định tạo phiếu mới.

BA/nghiệp vụ, bên nguồn/kỹ thuật, QA, dữ liệu/vận hành và người có quyền quyết định phạm vi tham gia theo câu hỏi. Ma trận có thể thiếu link; cùng hiểu biết nghiệp vụ và kiểm tra thực thi tìm liên quan còn thiếu rồi cập nhật. Chỉ sửa danh mục không xử lý actual trái chuẩn đã tạo tác động.

### Bài 4

| Ca | Tự đối chiếu |
|---|---|
| -100/MISSING | sai tiền trước, chưa cấp; cần loại kết quả/dấu vết/tác động đủ chứng minh không bỏ bước tiền |
| 12500000.50/FULL | không nguyên đồng, không làm tròn, chưa cấp |
| 20000000/FULL | giám đốc, không trưởng bộ phận |
| 20000000/MISSING | bổ sung, cấp rỗng, chưa tạo việc duyệt |
| có tệp chưa xác minh | chưa được suy FULL; cần nguồn/danh mục/trạng thái và cách xử lý được xác nhận |
| nguồn lỗi/UNKNOWN | theo đề xuất giữ để xác minh, chưa cấp; chuẩn cụ thể cần xác nhận, khác kết quả tiền sai |

Ca thành phần giúp kiểm tra logic, nhưng cần tầng tích hợp/xuyên luồng cho nguồn, adapter, thứ tự, tác vụ và log trong phạm vi kết luận. Bất đồng bộ cần khóa/điều kiện/thời hạn quan sát theo hợp đồng, không tự nhìn ngay rồi kết luận không có việc.

Sai cấp quan sát được `1/58×100%≈1.72%`; bao phủ log `58/60×100%≈96.67%`. Tỷ lệ toàn 60 chưa xác định, hai phiếu thiếu không tự đúng. Những con số không là ngưỡng chấp nhận. Cần đối soát ca sai/log thiếu và phần ảnh hưởng, không tự cho phép vi phạm hoặc suy nguyên nhân.

Chờ đã kết thúc là 30 phút ở ca đã bắt đầu. Ca còn mở có tuổi mở 170 phút tại 11:00, chưa có chờ đã kết thúc. Không điền 0/trộn hai loại. Nếu đổi nguồn mốc, xem hợp đồng sự kiện, log, khóa nối, truy vấn, ca/dữ liệu chuẩn, định nghĩa phiên bản và chú thích báo cáo. So sánh trước–sau cần định nghĩa/phạm vi tương đương hoặc ghi giới hạn, cùng xem các yếu tố khác.

### Bài 5

Cần danh mục hồ sơ/phạm vi và quyết định mốc chọn bản, xử lý gửi lại, danh mục/nguồn xác minh, tác vụ còn mở/người nhận, lịch sử đã kết thúc và nơi tra bản. Ngày triển khai kỹ thuật không tự thay mốc hàng đợi nghiệp vụ. Bản cũ có thể còn cần cho lịch sử/hồ sơ chuyển tiếp, phải quản lý trạng thái chứ không xóa tùy ý.

Chạy so sánh chỉ tạo kết quả phân tích; chạy thực thi có thể tạo tác vụ/thông báo và cần cơ chế tránh tác động trùng cùng quyền phù hợp. Không phát lại tất cả để đồng bộ nếu chưa có thiết kế/đối soát. Khi đã có tác vụ sai, xác định bản/kênh/thời kỳ/hồ sơ, trạng thái thực, người nhận và phương án khắc phục có trách nhiệm. Quay lại mã/cấu hình không tự thu hồi tác động; giữ lịch sử và chưa tự chọn bản mới nhất cho mọi hồ sơ.

### Bài 6

| Ca | Tự đối chiếu |
|---|---|
| Hoàn tiền | giữ tổng hai lần hợp lệ 500000/còn 400000, không hoàn lần ba vì replay. Xem yêu cầu/luồng/định danh/nội dung/kết quả, dữ liệu giao dịch, ca mất phản hồi/gửi lại và đối soát/hỗ trợ. Một màn hình đúng chưa chứng minh chỉ một lần ghi tiền; thêm kênh không được hoãn bảo vệ gửi lại. |
| Fit-Gap | hai CRM, giữ nhu cầu/nguồn/chuẩn so. Xem nhận định theo phiên bản, cấu hình/tích hợp/chi phí, ca/demo/bằng chứng và báo cáo quyết định. Chưa có dữ liệu đáp ứng/chi phí thì chưa chọn bên thắng; bản mới không tự chứng minh bằng demo cũ. |
| Nhà cung cấp | ba hồ sơ độc lập; bên chưa chứng minh bị loại trước chấm. Xem điều kiện/bằng chứng/lần xét/tập chấm/điểm/hướng dẫn và lịch sử. Không cho điểm/giá bù điều kiện, không ghi đè kết quả cũ; chưa có điểm/trọng số thì chưa xếp hai bên đủ ban đầu. |
| API giao hàng | 4 lần nhận/3 khóa duy nhất, E3 trùng/E2 muộn theo giả định nguồn. Xem hợp đồng/ngữ nghĩa/thứ tự/kỳ vọng/thời hạn, trạng thái/khóa/lịch sử, ca chuỗi/tác động và đối soát. Chưa thấy E2 ngay chưa đủ gọi mất; sau chuỗi E2 đã đến. Không áp mù mạng nhận hoặc coi một vận đơn chứng minh mọi nguồn. |

## 13. Những lỗi khiến phạm vi cập nhật bị thiếu hoặc phình to

| Lỗi | Điều chỉnh đề xuất |
|---|---|
| Bắt đầu bằng danh sách file cố định | chốt chênh lệch và truy quan hệ để tìm ứng viên |
| Chỉ tìm từ khóa trong tài liệu | xem nơi định nghĩa, dùng dữ kiện, tạo hành động và tính số đo |
| Mọi liên quan đều bị sửa | phân biệt sửa/thêm/giữ có căn cứ/phụ thuộc/chưa rõ |
| “Chỉ đổi công nghệ” nên bỏ phân tích | kiểm tra dữ kiện, trách nhiệm, lỗi, ca, log và vận hành |
| Ngưỡng giữ nguyên nên không xem ca | kiểm tra đường áp dụng/điều kiện trước và kênh mới |
| Mã nguồn/link tồn tại được coi đủ | đọc đúng nghĩa, phiên bản, phạm vi và bằng chứng |
| Có tệp/lỗi nguồn tự thành FULL | xác nhận nguồn/trạng thái và nhánh chưa rõ, chưa chọn mặc định |
| Tên file là toàn bộ nhiệm vụ | nêu vị trí, nội dung, lý do, người nhận và bằng chứng hoàn tất |
| Chỉ sửa nguồn gốc, quên bản sao | tìm slide, trợ giúp, mẫu phản hồi, tài liệu phát hành và cách quản lý bản |
| Test có ca hoặc PASS cũ được coi thực thi mới đạt | giữ expected độc lập, phạm vi/phiên bản và actual/evidence tương ứng |
| Hoãn dashboard kéo theo bỏ dữ liệu | giữ log/định nghĩa/báo cáo tối thiểu cần cho mục tiêu |
| Không thấy link nghĩa là không ảnh hưởng | kết hợp truy vết với hiểu biết nghiệp vụ/thực thi và bổ sung liên kết thiếu |
| Chưa chốt chuyển tiếp vẫn gọi xong | biết hồ sơ/bản/mốc/người nhận và cách đối soát tác động |
| Danh sách cập nhật được coi là đã triển khai | tách xác định, sửa nội dung, kiểm chứng và áp dụng |

Xác định đúng nơi cập nhật giúp thay đổi trở thành một phạm vi công việc có thể giao và kiểm tra. BA nối phần chênh lệch với yêu cầu, mô hình, hợp đồng, ca, số đo và vận hành; mỗi mục có lý do, trạng thái và bằng chứng để các bên tiếp tục dùng cùng một hiểu biết.
