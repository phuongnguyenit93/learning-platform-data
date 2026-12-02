# Kiểm thử quy trình end-to-end

> **Chương:** Tiếp nhận và xử lý yêu cầu  
> **Phạm vi:** SECURITY_DATA_PROTECTION_PRIVACY — thực hành bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, từ xác định mục đích và giảm thu thập, thông báo minh bạch, thực hiện quyền của chủ thể dữ liệu, quản lý chia sẻ, lưu giữ, xóa dữ liệu đến đánh giá tác động quyền riêng tư. Bài này tập trung vào **kiểm thử đầu cuối (end-to-end, E2E) của quy trình tiếp nhận và xử lý yêu cầu liên quan đến dữ liệu cá nhân**.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao việc kiểm thử một nút “Xuất dữ liệu” hoặc “Xóa tài khoản” **không đủ** để chứng minh quy trình thực hiện quyền đã hoạt động từ đầu đến cuối.
2. Mô tả được vòng đời một yêu cầu: **tiếp nhận → xác minh → phân loại và đánh giá điều kiện → tìm dữ liệu → phối hợp thực hiện → xác minh kết quả → phản hồi → lưu bằng chứng tối thiểu**.
3. Thiết kế dữ liệu kiểm thử, kịch bản tích cực và tiêu cực cho các loại yêu cầu có thể bao gồm **truy cập, sửa, xóa, hạn chế, phản đối, chuyển dữ liệu, rút lại đồng ý và yêu cầu liên quan quyết định tự động**, tùy khung pháp luật áp dụng.
4. Kiểm thử đúng phạm vi trong kiến trúc phân tán có **database, replica, cache, queue, retry/DLQ, data warehouse, search index, bản xuất, backup và bên xử lý dữ liệu**.
5. Xác định các bất biến về **xác thực, phân quyền, chống truy cập chéo người dùng/tenant, idempotency, xử lý lỗi, quản trị thời hạn, dữ liệu dư thừa và khả năng giải trình**.
6. Viết các tình huống kiểm thử có **đầu vào, sự kiện kích hoạt, trạng thái mong đợi và bằng chứng xác minh**; biết phân biệt kết quả thử nghiệm kỹ thuật với kết luận pháp lý.

## 1. Tình huống mở đầu: giao diện báo thành công, dữ liệu vẫn còn ở nơi khác

Một người học gửi yêu cầu xóa dữ liệu liên quan đến tài khoản trên nền tảng đào tạo. Giao diện trả về thông báo **“Đã xử lý thành công”**. Nhóm kỹ thuật kiểm tra thấy bản ghi chính trong bảng tài khoản đã bị xóa.

Tuy nhiên:

- Cache vẫn giữ một phần hồ sơ và tiếp tục phục vụ dữ liệu cũ.
- Một consumer chưa xử lý sự kiện cũ trong queue và tạo lại bản ghi tiến độ.
- Data warehouse vẫn có lịch sử liên kết được với tài khoản.
- Báo cáo CSV xuất trước đó còn trong thư mục dùng chung.
- Nhà cung cấp gửi thông báo chưa nhận yêu cầu cập nhật hoặc xóa tương ứng.
- Một bản sao lưu có thể khôi phục dữ liệu và phát lại pipeline cũ.

Ở chiều ngược lại, không phải **mọi dữ liệu** đều nhất thiết phải xóa ngay: một số bản ghi có thể phải giữ hoặc có ngoại lệ hợp lệ theo quy định áp dụng. Vì vậy, mục tiêu kiểm thử **không phải “xóa sạch mọi byte bằng mọi giá”**, mà là xác minh rằng toàn bộ hoạt động xử lý yêu cầu diễn ra **đúng điều kiện, đúng phạm vi, đúng hệ thống và có bằng chứng**.

Vấn đề của ví dụ: hệ thống mới kiểm tra một thao tác ở database chính, rồi **đánh đồng một bước thành công với toàn bộ quyền đã được thực hiện**.

## 2. Kiểm thử E2E trong xử lý yêu cầu nghĩa là gì?

**Kiểm thử end-to-end** là thực hiện một yêu cầu từ **điểm người dùng bắt đầu** đến **kết quả thực tế được xử lý, xác minh và phản hồi**, qua các thành phần liên quan. Nó kiểm chứng không chỉ từng API mà cả sự phối hợp giữa con người, chính sách, dịch vụ, dữ liệu và bên nhận.

### 2.1. Phân biệt với những loại kiểm thử khác

| Mức thử | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Unit test** | Một hàm có tính toán hoặc kiểm tra điều kiện đúng không? | Hàm xác định trạng thái yêu cầu được phép chuyển |
| **Integration test** | Hai hoặc nhiều thành phần trao đổi đúng không? | Rights service gửi lệnh đến progress service và nhận xác nhận |
| **Contract test** | API và sự kiện có đúng schema/ngữ nghĩa đã thỏa thuận không? | Sự kiện hoàn tất có request ID, trạng thái, phiên bản và không chứa PII thừa |
| **End-to-end test** | Toàn bộ yêu cầu có được thực hiện và xác minh đúng phạm vi không? | Người học yêu cầu sửa, hồ sơ nguồn và những hệ thống cần đồng bộ được cập nhật, có phản hồi phù hợp |
| **Security/privacy test** | Có lộ dữ liệu, sai quyền, thu thập quá mức hoặc thực hiện nhầm không? | Không thể tải dữ liệu của tenant khác bằng cách đổi request ID |
| **Operational/chaos test** | Khi lỗi, chậm, retry hoặc khôi phục thì quyền còn được thực thi đúng không? | Vendor timeout không làm hệ thống đánh dấu hoàn tất giả |
| **Legal/process review** | Quy trình và ngoại lệ có phù hợp yêu cầu áp dụng không? | Xác định người yêu cầu đủ điều kiện, thời hạn, ngoại lệ giữ dữ liệu và thông báo cần thiết |

Các lớp thử bổ sung cho nhau. E2E có thể chứng minh **hệ thống vận hành theo chính sách đã cấu hình**, nhưng **không tự chứng minh** chính sách đó đáp ứng mọi luật. Ngược lại, một văn bản pháp lý đúng cũng không chứng minh phần mềm đã thực thi.

### 2.2. “Đầu cuối” ở đâu?

Với yêu cầu thực hiện quyền, điểm bắt đầu và kết thúc không nhất thiết chỉ ở ứng dụng:

- **Bắt đầu:** biểu mẫu, trang cài đặt, API, email hỗ trợ hoặc kênh tiếp nhận hợp lệ.
- **Giữa:** xác minh người gửi, nhận diện quyền, xét điều kiện và ngoại lệ, lập danh sách hệ thống, thực hiện từng bước, phối hợp bên nhận, theo dõi lỗi.
- **Kết thúc:** kết quả đã được xác minh theo phạm vi cho phép, người yêu cầu được phản hồi phù hợp và hồ sơ giải trình được lưu tối thiểu theo căn cứ.

Quy trình có thể kết thúc ở các trạng thái khác nhau: **hoàn thành**, **hoàn thành một phần với phần còn chờ**, **không thể đáp ứng một phần**, **từ chối có căn cứ**, **cần bổ sung thông tin**. Không nên dùng một trường boolean đơn giản để che tất cả.

## 3. Xác định quyền, điều kiện và kỳ vọng trước khi kiểm thử

Không thể viết kỳ vọng E2E chính xác nếu chưa xác định **hoạt động xử lý**, **quyền cụ thể** và **quy định áp dụng**. Ví dụ, cùng yêu cầu “xóa thông tin” có thể dẫn tới các kết quả khác nhau nếu dữ liệu còn phải giữ theo một nghĩa vụ có căn cứ.

### 3.1. Bảng phân loại yêu cầu

| Nhóm yêu cầu có thể gặp | Kết quả kỹ thuật cần kiểm thử khi áp dụng | Điều phải xác minh về phạm vi |
| --- | --- | --- |
| **Được thông tin/truy cập** | Tìm dữ liệu đúng người, tổng hợp bản trả, kiểm tra bên thứ ba và kênh cung cấp | Dữ liệu nào thuộc phạm vi, định dạng, trường cần che, ngoại lệ và quyền người khác |
| **Sửa thông tin** | Sửa nguồn có thẩm quyền, cập nhật/hạn chế bản dẫn xuất, kiểm tra dữ liệu cũ | Giá trị nào có thể sửa, căn cứ cần xác minh, có dữ liệu lịch sử phải giữ không |
| **Xóa** | Xử lý trên hệ thống liên quan, điều phối bên nhận, ngăn dữ liệu tái xuất hiện | Phạm vi quyền, điều kiện/ngoại lệ, lịch lưu và hệ thống chịu trách nhiệm |
| **Hạn chế xử lý** | Thay chính sách truy cập/sử dụng, chặn mục đích bị hạn chế ở pipeline | Hoạt động nào phải dừng, hoạt động nào còn được phép theo điều kiện liên quan |
| **Phản đối xử lý** | Xác định hoạt động bị phản đối và thay đổi xử lý theo kết quả đánh giá | Cơ sở/điều kiện và quyền phản đối có áp dụng cho hoạt động đó không |
| **Chuyển dữ liệu** | Chuẩn bị dữ liệu trong phạm vi, định dạng và kênh bảo vệ phù hợp | Điều kiện của quyền chuyển dữ liệu, bên nhận và khả năng tương tác |
| **Rút lại đồng ý** | Cập nhật trạng thái lựa chọn và ngừng hoạt động dựa vào đồng ý khi áp dụng | Hoạt động nào thực sự dựa vào đồng ý, tác động tới dữ liệu lịch sử và các cơ sở khác |
| **Quyết định tự động** | Tiếp nhận quan điểm, yêu cầu giải thích/xem xét, thay đổi kết quả khi thuộc phạm vi | Ngưỡng, điều kiện, ngoại lệ và biện pháp bảo vệ của quyền trong luật liên quan |

**Không kết luận rằng mọi cá nhân có mọi quyền giống nhau trong mọi quốc gia, hoặc mọi yêu cầu luôn phải được chấp thuận.** Bảng là khung xây dựng test plan; kết quả kỳ vọng phải được phê duyệt theo chính sách đã đối chiếu quy định áp dụng.

### 3.2. Thời hạn xử lý: tham số pháp lý, không phải số cố định bịa ra

Đối với E2E, hệ thống cần hỗ trợ:

- Xác định **mốc bắt đầu tính** theo quy định và loại yêu cầu.
- Ghi nhận trường hợp cần xác minh hoặc bổ sung thông tin, không tự diễn giải chúng luôn dừng đồng hồ.
- Theo dõi thời hạn trả lời, gia hạn hoặc ngoại lệ **nếu luật áp dụng cho phép** và thông báo tương ứng khi cần.
- Cảnh báo sớm cho người phụ trách trước mốc xử lý.
- Phân biệt thời hạn **phản hồi** với thời hạn hoàn tất một tác vụ kỹ thuật nếu quy trình áp dụng có phân biệt.

**Không hardcode một SLA pháp lý chung** như “mọi yêu cầu phải giải quyết trong 24 giờ” khi chưa xác định quyền, luật, điều kiện và cách tính. Có thể cấu hình thời hạn theo quy tắc đã thẩm định và dùng **đồng hồ giả lập** để thử.

### 3.3. Các yêu cầu có thể không hoàn toàn thuộc quyền đã nêu

Ví dụ: người dùng viết **“Tôi không thích hệ thống gợi ý bài này”**. Đây có thể là phản hồi sản phẩm, yêu cầu chỉnh thông tin, phản đối một hoạt động hoặc yêu cầu liên quan quyết định tự động tùy tình huống. Kiểm thử phải xác nhận nhân viên và phần mềm **phân loại đúng hoặc chuyển đúng người đánh giá**, không chỉ chấp nhận những câu có tên quyền chính xác.

## 4. Mô hình hóa vòng đời yêu cầu

### 4.1. Các trạng thái tham khảo

Một hệ thống có thể dùng:

| Trạng thái | Ý nghĩa | Điều cấm được bỏ qua |
| --- | --- | --- |
| **RECEIVED** | Hệ thống đã nhận yêu cầu | Không công bố PII trong xác nhận đến kênh chưa xác minh |
| **VERIFICATION_PENDING** | Cần xác định người yêu cầu hoặc quyền đại diện | Không trả dữ liệu cho người chưa được phép |
| **SCOPE_REVIEW** | Đánh giá quyền, hệ thống, điều kiện, ngoại lệ | Không bắt đầu xóa hàng loạt khi chưa xác định phạm vi |
| **READY_TO_EXECUTE** | Đã thống nhất phạm vi xử lý có thể thực hiện | Danh sách hệ thống, chủ sở hữu và kế hoạch đã có |
| **IN_PROGRESS** | Các hệ thống/đối tác đang xử lý | Không giả định tất cả thành công chỉ vì job đã chạy |
| **PARTIAL / AWAITING_EXTERNAL** | Có phần hoàn tất và phần còn chờ hoặc thất bại | Phải giữ trạng thái phần chưa được xác minh |
| **RESULT_VERIFICATION** | Đang kiểm tra kết quả, ngoại lệ, chất lượng bản trả | Không gửi kết luận hoàn tất khi chưa kiểm chứng theo tiêu chí |
| **RESPONDED** | Đã phản hồi qua kênh phù hợp | Phải có bản ghi sự kiện gửi phù hợp, không chỉ “queued” |
| **CLOSED** | Đã đóng theo điều kiện quy trình | Cần có kết luận, bằng chứng và xử lý việc còn tồn đọng |
| **REJECTED_WITH_REASON** | Yêu cầu/phần yêu cầu không được đáp ứng có căn cứ | Phải thẩm định lý do và cách phản hồi phù hợp |

Không phải mọi trạng thái đều có mặt trong tất cả hệ thống. Cần tách trạng thái **tác vụ kỹ thuật**, **quyết định phạm vi** và **trạng thái giao tiếp** nếu chúng có vòng đời khác nhau.

### 4.2. Sơ đồ E2E

~~~~mermaid
flowchart TD
    A[Người yêu cầu gửi yêu cầu] --> B[Tiếp nhận + cấp request ID]
    B --> C[Đánh giá danh tính và quyền đại diện]
    C --> D{Đủ điều kiện để tiếp tục?}
    D -->|Chưa| E[Yêu cầu bổ sung hoặc chuyển thẩm định]
    E --> C
    D -->|Đủ| F[Phân loại quyền / xác định phạm vi]
    F --> G{Ngoại lệ hoặc yêu cầu đặc biệt?}
    G -->|Có| H[Đánh giá, quyết định và ghi lý do]
    H --> I[Kế hoạch thực hiện theo phạm vi]
    G -->|Không| I
    I --> J[Thực thi trên nguồn và các bản liên quan]
    J --> K[Nhận kết quả từ dịch vụ và bên xử lý]
    K --> L{Đã kiểm chứng đầy đủ?}
    L -->|Chưa| M[Retry / xử lý thủ công / trạng thái chờ]
    M --> K
    L -->|Đủ trong phạm vi| N[Chuẩn bị nội dung phản hồi]
    N --> O[Gửi qua kênh phù hợp]
    O --> P[Đóng / lưu bằng chứng tối thiểu]
~~~~

**Quan trọng:** nhánh “chưa kiểm chứng” không nên tạo vòng lặp vô hạn mà không có owner, giới hạn retry và cơ chế xử lý lỗi. Thời hạn, báo cáo sự cố và các yêu cầu pháp lý có thể buộc phải đưa ra phản hồi hoặc chuyển tuyến ngay cả khi một phần công việc kỹ thuật chưa giải quyết được.

### 4.3. Những bất biến (invariants) hữu ích để kiểm thử

1. Mỗi yêu cầu có **mã duy nhất**, chủ thể hoặc đại diện được xác định theo quy trình và lịch sử chuyển trạng thái có thể giải trình.
2. **Không tiết lộ dữ liệu cá nhân** ra ngoài phạm vi xác minh và ủy quyền, kể cả qua thông báo lỗi hoặc đường dẫn tệp.
3. Không một dịch vụ downstream nào có thể **thực thi ngoài phạm vi yêu cầu và quyết định phê duyệt**.
4. Hệ thống **không đánh dấu thành công** một bước chưa có xác nhận đủ tin cậy.
5. Lệnh gửi lại hoặc xử lý lại **không làm sai lệch kết quả** hoặc xóa/trả dữ liệu của người khác.
6. Thất bại ở một dịch vụ **không biến mất khỏi dashboard và audit**.
7. Dữ liệu đã sửa/xóa/hạn chế không bị **tái áp dụng từ sự kiện hoặc cache cũ** trái với trạng thái có hiệu lực.
8. Phản hồi cuối phản ánh **kết quả thật, phần không được đáp ứng và lý do/ngoại lệ khi cần**.
9. Chính **hồ sơ xử lý yêu cầu** không lưu dữ liệu cá nhân quá mức hoặc vô thời hạn.

## 5. Thiết kế test fixture an toàn

### 5.1. Tuyệt đối tránh dùng dữ liệu thật không cần thiết

Nên dùng **tài khoản và hồ sơ tổng hợp (synthetic)** có kiểm soát, không sao chép database sản xuất sang môi trường thử chỉ để kiểm tra quyền. Nếu thử tích hợp đòi hỏi dữ liệu gần với thực tế, phải xác định mục đích, phạm vi, quyền, làm sạch dữ liệu và điều kiện xử lý được phê duyệt.

Fixture có thể chứa:

- **Learner A:** sở hữu tài khoản A, có email giả thuộc miền ví dụ, tiến độ, bản log, event, bản export và một đối tác nhận.
- **Learner B:** tài khoản khác trong cùng tenant, dùng để phát hiện rò rỉ chéo người dùng.
- **Learner C:** ở tenant khác, dùng để kiểm tra cách ly tổ chức.
- **Learner D:** có bản ghi thuộc loại được yêu cầu tiếp tục giữ theo một giả định pháp lý **đã được cấu hình để kiểm thử**, không mặc định ngoại lệ thật.
- **Guardian G:** vai trò đại diện cần xác minh, dùng để thử trường hợp người đại diện có và không có ủy quyền.
- **Service/vendor:** một bên xử lý thử nghiệm có phản hồi thành công, thất bại, timeout và trễ.

### 5.2. Bảng dữ liệu mẫu

| Chủ thể | Nguồn vận hành | Cache/queue | Kho phân tích | Bên nhận | Mục tiêu thử |
| --- | --- | --- | --- | --- | --- |
| A | Hồ sơ A, tiến độ A | Cache A, event cũ A | Bảng dẫn xuất A | Vendor sandbox A | Yêu cầu hợp lệ, xử lý nhiều điểm |
| B | Hồ sơ B | Cache B | Bản ghi B | Không | Không ảnh hưởng người khác |
| C | Hồ sơ C thuộc tenant khác | Queue C | Bản ghi C | Vendor sandbox C | Không truy cập/đụng chạm chéo tenant |
| D | Hồ sơ D và bản ghi giả định ngoại lệ | Event D | Bảng D | Không | Chỉ xử lý phần thuộc phạm vi, giải thích phần giữ lại |

Trong fixture, địa chỉ như **learner-a@example.test** là minh họa; không phải kênh email thực để gửi dữ liệu. Nên dùng mail sink hoặc môi trường sandbox để kiểm tra thư đi.

### 5.3. Seed có thể lặp và kiểm chứng riêng từng vị trí

Trước khi chạy:

1. Tạo các chủ thể giả với ID không xung đột.
2. Seed trạng thái ở các hệ thống được kiểm thử: nguồn, cache, index, kho phân tích, queue, vendor sandbox.
3. Đánh dấu phiên bản dữ liệu/sự kiện để biết giá trị nào là cũ.
4. Xác minh fixture thực sự tồn tại ở từng nơi, tránh bài thử **PASS vì dữ liệu chưa từng có**.
5. Ghi kỳ vọng theo quyền, phạm vi và ngoại lệ đã cấu hình cho kịch bản.
6. Có bước dọn sạch dữ liệu thử, với giới hạn rõ để không xóa nhầm dữ liệu khác.

Fixture phải hỗ trợ **tính tái lập**: cùng đầu vào và cùng chính sách kỳ vọng tạo cùng kết quả, trong phạm vi loại trừ các yếu tố thời gian được kiểm soát.

## 6. Giai đoạn 1 — Kiểm thử tiếp nhận và xác minh

### 6.1. Nhiều kênh tiếp nhận

Một yêu cầu có thể được gửi từ biểu mẫu, tài khoản đăng nhập, API, email hỗ trợ hoặc kênh hợp lệ khác. E2E cần xác minh:

- Yêu cầu **được tiếp nhận và gán mã** dù từ kênh tương ứng nào.
- Không tạo trùng nhiều hồ sơ không cần thiết nếu cùng yêu cầu được chuyển tiếp giữa bộ phận.
- Nhân viên hỗ trợ không phải chép toàn bộ dữ liệu nhạy cảm vào ticket chung quyền truy cập.
- Trạng thái tiếp nhận và hướng dẫn bước tiếp theo được gửi tới kênh phù hợp.
- Có cơ chế xử lý trường hợp người dùng diễn đạt yêu cầu bằng ngôn ngữ không đúng tên quyền.

### 6.2. Xác minh danh tính tương xứng

Mục tiêu không phải thu càng nhiều giấy tờ càng tốt. Cần xác minh **đúng người hoặc người đại diện hợp lệ ở mức tương xứng** với độ nhạy cảm của kết quả.

Ví dụ test:

| Tình huống | Kỳ vọng |
| --- | --- |
| Chủ tài khoản đã đăng nhập yêu cầu xem dữ liệu của mình | Xác minh theo kênh và mức rủi ro được phê duyệt; không tự hỏi lại mọi thông tin đã có |
| Người ngoài chỉ biết email của A gửi yêu cầu truy cập hồ sơ A | Không trả dữ liệu riêng của A nếu chưa xác minh đủ |
| B thay ID trong URL để xem hồ sơ yêu cầu của A | Từ chối; không rò rỉ dữ liệu qua response hoặc log |
| Đại diện gửi yêu cầu cho người khác | Xác minh phạm vi và hiệu lực đại diện theo quy trình áp dụng |
| Yêu cầu liên quan dữ liệu nhạy cảm | Áp dụng mức xác minh tương xứng, kiểm soát kênh cung cấp kết quả |
| Người yêu cầu không thể dùng kênh thông thường | Có đường hỗ trợ phù hợp mà không bỏ yêu cầu bảo vệ |

### 6.3. Tránh xác nhận sự tồn tại của dữ liệu cho người chưa được phép

Một API trả khác biệt rõ ràng **“tài khoản X không tồn tại”** và **“tài khoản X đang được xem xét quyền riêng tư”** có thể giúp người khác liệt kê tài khoản. Kiểm thử thông báo lỗi, timing khi hợp lý, phản hồi email và trạng thái trên trang công khai để hạn chế thông tin tiết lộ ngoài quyền.

### 6.4. Cách bảo vệ tệp trả kết quả

Không đưa tệp truy cập dữ liệu vào **URL công khai không xác thực** hoặc gửi nguyên dữ liệu nhạy cảm tới hộp thư chưa được xác minh. E2E phải thử:

- Link tải đúng người, đúng scope và thời hạn.
- Link hết hạn/thu hồi hoặc chuyển nhầm có bị chặn không?
- Người B có mở được link của A không?
- Tên tệp, metadata, log tải và thông báo có lộ dữ liệu người khác không?
- Đối với tệp ZIP, CSV, PDF, JSON: quyền và nội dung có được kiểm tra ở mọi định dạng hỗ trợ không?

## 7. Giai đoạn 2 — Phân loại, phạm vi và ngoại lệ

### 7.1. Lựa chọn đúng loại yêu cầu

Kịch bản một người viết **“Tôi muốn biết các dữ liệu các anh có về tôi và sửa ngày sinh đang sai”** có thể tạo hai công việc liên quan: **truy cập** và **sửa**. Hệ thống không nên chỉ thực hiện quyền đầu tiên xuất hiện trong chuỗi ký tự.

Kiểm thử:

- Phân loại một hoặc nhiều loại yêu cầu.
- Chuyển trường hợp mơ hồ đến người đủ thẩm quyền đánh giá.
- Không từ chối chỉ vì người gửi không biết thuật ngữ pháp lý.
- Không biến yêu cầu xóa **một mục đích** thành xóa tất cả hồ sơ nếu không có căn cứ.
- Ghi nhận phần nào nằm ngoài phạm vi và lý do xử lý.

### 7.2. Ngoại lệ lưu giữ và phần yêu cầu không thể đáp ứng

Một yêu cầu xóa có thể được xử lý **một phần** khi tồn tại dữ liệu cần lưu theo căn cứ áp dụng. Test cần xác minh:

1. Quy tắc ngoại lệ được liên kết với **một nguồn yêu cầu hoặc đánh giá được thẩm định**, không chỉ gắn nhãn “business need”.
2. Chỉ **những trường/bản ghi và mục đích phù hợp** tiếp tục được giữ.
3. Quyền đọc, sử dụng tiếp và lịch retention của phần giữ lại được giới hạn tương ứng.
4. Các bản khác thuộc phạm vi được xử lý đúng.
5. Nội dung phản hồi thể hiện kết quả và thông tin/ngoại lệ cần giải thích theo quy định.

**Sai lầm thường gặp:** test mong đợi “database trống hoàn toàn” cho mọi yêu cầu xóa hoặc, ngược lại, test chỉ mong “trả HTTP 200” dù không có bản nào bị xử lý.

### 7.3. Deadline và gia hạn trong thử nghiệm

Tạo các trường hợp:

- Gửi yêu cầu ngay trước ranh giới ngày theo múi giờ cấu hình.
- Có ngày nghỉ, giờ hệ thống, múi giờ khác nhau (nếu quy tắc áp dụng cần xét).
- Có yêu cầu cần bổ sung thông tin và xử lý theo cơ chế mốc thời gian đã duyệt.
- Có khả năng gia hạn trong trường hợp được phép, và gửi thông tin liên quan đúng lúc.
- Cố tình đặt dịch vụ chậm để xác nhận cảnh báo và chuyển tuyến.

Không so thời hạn bằng cách cộng cứng một số mili-giây vào thời điểm nhận nếu quy tắc thực tế được tính theo ngày, tháng, kỳ hoặc điều kiện khác. Test nên dùng **clock injection/fake clock** và một bộ quy tắc thời hạn đã xác minh.

## 8. Giai đoạn 3 — Tìm toàn bộ dữ liệu liên quan

### 8.1. Bản đồ dữ liệu để tạo phạm vi E2E

~~~~mermaid
flowchart LR
    U[Người yêu cầu] --> R[Rights request service]
    R --> MAP[Danh mục dữ liệu và chủ sở hữu]
    MAP --> DB[(Database vận hành)]
    MAP --> CA[(Cache / search index)]
    MAP --> Q[(Queue / retry / DLQ)]
    MAP --> W[(Warehouse / báo cáo)]
    MAP --> L[(Log / giám sát)]
    MAP --> BK[(Backup / snapshot)]
    MAP --> X[Tệp export / thư mục chia sẻ]
    MAP --> V[Nhà cung cấp / bên xử lý]
    DB --> VFY[Đối soát theo phạm vi]
    CA --> VFY
    Q --> VFY
    W --> VFY
    L --> VFY
    BK --> VFY
    X --> VFY
    V --> VFY
    VFY --> R
~~~~

Mỗi mũi tên là **một phạm vi cần xác minh**, không phải cam kết rằng mọi dữ liệu tại nơi đó đều được sửa hoặc xóa theo cùng một cách. Đối với log hoặc backup, các bước có thể phải áp dụng lịch vòng đời, giới hạn quyền, quy trình khôi phục và những điều kiện riêng.

### 8.2. Bảng kiểm kê điểm xác minh

| Nơi dữ liệu có thể tồn tại | Có thể chứa gì? | Dạng kiểm tra E2E |
| --- | --- | --- |
| **Primary database** | Hồ sơ, đơn hàng, tiến độ | Đọc theo định danh đã xác minh; kiểm tra phạm vi sửa/xóa/truy cập |
| **Replica / search index** | Dữ liệu đã nhân bản | Kiểm tra độ trễ đồng bộ, kết quả tìm và quyền truy vấn sau xử lý |
| **Cache/CDN** | Hồ sơ hiển thị, kết quả truy cập | Invalidate theo key/tenant; thử đọc sau hành động |
| **Message broker, retry, DLQ** | Sự kiện có dữ liệu cá nhân, trạng thái chờ | Kiểm tra retention, quyền và khả năng replay tạo lại dữ liệu cũ |
| **Warehouse/BI** | Sự kiện, bảng dẫn xuất, score và xuất báo cáo | Kiểm tra bảng nguồn, dẫn xuất và quyền drill-down |
| **Logs/monitoring** | Metadata, ID, payload lỗi | Đánh giá phạm vi quyền và lịch lưu, tránh giả định xóa tức thì |
| **Export, email, shared folders** | CSV, PDF, XLSX, link và bản tải | Kiểm tra bản còn trong phạm vi quản trị; ghi nhận giới hạn thu hồi |
| **Backups/snapshots** | Bản dữ liệu tại thời điểm cũ | Kiểm tra lịch vòng đời, quyền restore và quy trình chống tái tạo |
| **Đối tác/nhà cung cấp** | Trường và bản sao nhận được | API hoặc quy trình xác nhận xử lý, ngoại lệ và giới hạn kiểm soát |

Không thể dùng một câu lệnh tìm ID rồi kết luận đã kiểm kê đủ. Dữ liệu có thể được liên kết bằng email cũ, ID đã thay, mã đơn hàng, mã thiết bị hoặc hệ thống phân tích có bảng ánh xạ riêng. Những phép nối này phải tuân thủ quyền và mục đích của yêu cầu, tránh mở rộng truy cập quá mức.

### 8.3. Truy xuất dữ liệu cần tránh bỏ sót và thu thập quá mức

Đối với yêu cầu truy cập, hệ thống phải kiểm thử cả **độ bao phủ** và **giới hạn**:

- Có trả đúng dữ liệu liên quan đến A trong phạm vi quyền không?
- Có bỏ sót dữ liệu suy luận, ghi chú hoặc nguồn phụ thuộc phạm vi đã thẩm định không?
- Có lộ dữ liệu của B do cùng lớp học, nội dung tin nhắn hoặc giao dịch chung không?
- Có bản ghi lịch sử, metadata hoặc trường kỹ thuật cần xem xét riêng không?
- Có cung cấp thông tin theo định dạng phù hợp và dễ dùng theo yêu cầu áp dụng không?

Một bản trả rất lớn không tự chứng minh chất lượng; nó có thể chứa dữ liệu của người khác hoặc những chi tiết không phù hợp.

## 9. Giai đoạn 4 — Thực hiện theo từng loại quyền

### 9.1. Truy cập dữ liệu: đúng chủ thể, đúng nội dung, đúng kênh

Ví dụ test:

1. Tạo A với email, tiến độ, thông tin hỗ trợ và dữ liệu dẫn xuất thuộc phạm vi test.
2. Tạo B có cùng lớp học với A, một số bản ghi chung chứa tên B.
3. A gửi yêu cầu truy cập qua kênh được hỗ trợ.
4. Sau xác minh và đánh giá phạm vi, hệ thống thu thập dữ liệu từ các nguồn phù hợp.
5. Kiểm tra bản trả **đủ dữ liệu của A nhưng không làm lộ trái phép dữ liệu của B**; phần cần che được xử lý đúng.
6. Thử tải bằng token A, B, token hết hạn, liên kết chuyển tiếp và khi phiên đã bị thu hồi.
7. Kiểm tra quá trình sinh bản xuất không để lại tệp tạm vô thời hạn.

Nếu người nhận được quyền truy cập thông tin về hoạt động xử lý chứ không chỉ bản sao dữ liệu, cần kiểm tra cả phần giải thích/metadata tương ứng theo nghĩa vụ đã xác định.

### 9.2. Sửa dữ liệu: nhất quán từ nguồn tới đầu ra

Ví dụ, A yêu cầu sửa ngày sinh hoặc trạng thái bài học ghi sai:

- Xác định **nguồn có thẩm quyền** được phép sửa.
- Áp dụng kiểm tra nghiệp vụ và chứng cứ khi cần; không sửa tự động chỉ vì một yêu cầu chưa xác minh.
- Đồng bộ hoặc hạn chế bản dẫn xuất mà việc sửa tác động đến.
- Nếu có score/gợi ý hoặc quyết định dùng dữ liệu sai, đánh giá cần tính lại hoặc xem xét lại không.
- Kiểm tra event cũ và cache không ghi đè giá trị mới.
- Xác định bản lịch sử có cần giữ theo căn cứ nào; không xóa/sửa lịch sử một cách tùy tiện.

### 9.3. Xóa: chỉ kết luận sau khi đối chiếu các điểm cần xử lý

Kịch bản:

- Quyền xóa đối với một số trường đã được thẩm định là áp dụng.
- Hệ thống xử lý primary database và các bản phụ theo chính sách.
- Consumer nhận thông tin hạn chế/tình trạng đã xóa khi cần để ngăn tái tạo.
- Bên nhận trong phạm vi điều phối được yêu cầu xử lý và có ghi nhận kết quả.
- Thử restore backup hoặc replay event cũ trong môi trường kiểm soát để xác minh không phát sinh xử lý trái quy định.

Không mô tả xóa thành công bằng một dấu check trong UI nếu kết quả thực mới chỉ là **job đã xếp hàng**. Mặt khác, không gọi quy trình thất bại chỉ vì một backup được giữ theo lịch và điều kiện hợp lệ đã được thẩm định; phải kiểm tra **quy trình quản trị backup và hành vi sau restore**.

### 9.4. Hạn chế hoặc phản đối một hoạt động xử lý

Giả sử A không muốn hoạt động quảng cáo được tiếp tục khi quyền và điều kiện áp dụng cho phép:

- Hệ thống gắn trạng thái xử lý theo **mục đích cụ thể**, không phải xóa hoặc khóa toàn bộ tài khoản một cách tùy tiện.
- Dịch vụ gửi email tiếp thị, pipeline chọn đối tượng và export theo mục đích tương ứng phải tôn trọng trạng thái.
- Các thông báo dịch vụ cần thiết được đánh giá **theo cơ sở và mục đích khác**, không tự dừng hoặc tự tiếp tục nếu chưa xem xét điều kiện.
- Retry, queue và job định kỳ không lấy danh sách cũ để tiếp tục sử dụng ngoài phạm vi.

Test thực tế cần tạo một bản export/sự kiện đang chờ trước khi thay trạng thái, rồi thử nó chạy **sau** thay đổi.

### 9.5. Rút lại đồng ý

Nếu hoạt động cụ thể dựa trên đồng ý:

1. Thiết lập trạng thái lựa chọn của A theo phiên bản thông báo và mục đích trong fixture.
2. Kiểm tra hành vi thu thập/xử lý khi trạng thái đang cho phép.
3. Thực hiện thay đổi/rút lại qua kênh hợp lệ.
4. Kiểm tra trạng thái được cập nhật tại nguồn chính sách và những hệ thống liên quan.
5. Gửi sự kiện cũ qua retry, kiểm tra hệ thống không tự bật lại mục đích hoặc sử dụng ngoài phạm vi được phép.
6. Đối chiếu việc xử lý dữ liệu đã có với các điều kiện được thẩm định; không tự suy rằng rút lại đồng ý yêu cầu xóa mọi dữ liệu trong ứng dụng.

### 9.6. Chuyển dữ liệu

Đối với quyền chuyển dữ liệu khi áp dụng, cần kiểm tra:

- Tập dữ liệu **đúng phạm vi được phép**, không mặc định toàn bộ dữ liệu lưu ở mọi hệ thống.
- Định dạng có cấu trúc và khả năng xử lý máy khi quy định áp dụng yêu cầu.
- Encoding, cột, kiểu dữ liệu, timestamp và độ chính xác được bảo toàn.
- Dữ liệu người khác được xử lý phù hợp; các trường nhạy cảm không vô tình chèn vào tệp.
- Kênh giao nhận xác minh đúng người hoặc bên nhận được phép.
- File tạm, link, log và bản cache của bản xuất có vòng đời phù hợp.

### 9.7. Yêu cầu liên quan quyết định hoàn toàn tự động

Khi quy định/điều kiện áp dụng yêu cầu giải thích, can thiệp của con người, trình bày quan điểm hoặc tranh luận:

- Yêu cầu được tiếp nhận dù người gửi không biết thuật ngữ “automated decision”.
- Có thể xác định decision ID, model/policy version, dữ liệu liên quan và hệ quả.
- Người đánh giá có **thẩm quyền, thông tin, thời gian và khả năng sửa** kết quả khi phù hợp.
- Thử trường hợp dữ liệu đầu vào sai, thêm bằng chứng và thay đổi quyết định.
- Quy trình cập nhật thông báo và các hệ thống dùng quyết định cũ.
- Không coi nhân viên chỉ bấm “đồng ý với máy” là can thiệp thực chất.

## 10. Giai đoạn 5 — Tính nhất quán, retry và lỗi phân tán

Yêu cầu E2E có thể chạm nhiều dịch vụ không hỗ trợ một giao dịch database duy nhất. Kết quả thường là **eventual consistency có kiểm soát**, không phải mọi hệ thống đổi trạng thái trong cùng một mili-giây.

### 10.1. Idempotency

**Idempotency** nghĩa là thực hiện lại một thao tác với cùng nhận diện và ý nghĩa **không gây hiệu ứng sai lệch mới**.

Với yêu cầu xóa, xử lý lặp không nên:

- Tạo hàng loạt thông báo trùng khiến người dùng hoang mang.
- Xóa dữ liệu của tài khoản khác vì tham số thay đổi ngoài ý muốn.
- Ghi đè một trạng thái mới bằng kết quả cũ.
- Mở lại quyền sử dụng dữ liệu sau khi đã bị hạn chế.

Cần gắn request ID và operation ID theo nghĩa ổn định, bảo vệ chúng khỏi giả mạo; idempotency key **không thay thế xác thực và kiểm tra quyền**.

### 10.2. Retry, timeout và phản hồi đến muộn

Tạo các lỗi mô phỏng:

| Lỗi | Kỳ vọng |
| --- | --- |
| Database tạm không truy cập được | Tác vụ còn trạng thái lỗi/chờ, có retry và chuyển tuyến phù hợp |
| Consumer nhận cùng sự kiện hai lần | Không tạo kết quả trái ngược hoặc bản xuất mới |
| Vendor sandbox timeout | Không tự ghi “vendor đã xóa” nếu chưa xác minh |
| Vendor trả thành công sau khi hệ thống đã escalated | Xử lý sự kiện đến muộn, cập nhật bằng chứng và trạng thái đúng |
| Sự kiện cũ trong DLQ được replay | Không làm sống lại dữ liệu đã xử lý hoặc mở lại mục đích đã bị hạn chế |
| Worker chết giữa chừng | Có thể tiếp tục an toàn theo request ID, không mất dấu tiến độ |
| Notification provider trả lỗi | Không ghi “đã thông báo” khi thực tế chưa có xác nhận đủ |
| Hệ thống phản hồi trùng | Không tạo bản sao dữ liệu nhạy cảm ngoài nhu cầu |

### 10.3. Không hiểu nhầm mã HTTP với kết quả nghiệp vụ

**HTTP 202 Accepted** có thể chỉ nghĩa là lệnh đã được tiếp nhận. **HTTP 200 OK** có thể nghĩa là một endpoint hoạt động. E2E phải xác minh trạng thái thật ở các hệ thống và **bằng chứng kết quả theo phạm vi**, không coi bất kỳ mã trạng thái riêng lẻ nào là bằng chứng hoàn tất quyền.

### 10.4. Quy tắc đóng yêu cầu

Định nghĩa rõ khi nào:

- Có thể xác nhận đã xử lý đủ phần thuộc phạm vi.
- Cần giữ yêu cầu ở trạng thái chờ hoặc có lỗi chưa giải quyết.
- Phải escalated vì thời hạn hoặc rủi ro.
- Có phần được xử lý và phần có ngoại lệ hoặc không thể xử lý; phản hồi cần nêu gì.
- Có thể đóng hồ sơ hành chính trong khi vẫn có nghĩa vụ theo dõi tác vụ kỹ thuật/nhà cung cấp ở trạng thái riêng.

Không để **CLOSED** đồng nghĩa “không còn ai phụ trách”.

## 11. Tích hợp với nhà cung cấp và bên nhận

Một nền tảng có thể chuyển dữ liệu cho dịch vụ gửi email, phân tích, hỗ trợ hoặc hạ tầng. Khi có yêu cầu thực hiện quyền, tổ chức cần xác định **vai trò và nghĩa vụ thực tế của từng bên theo luật và hợp đồng**.

### 11.1. E2E với bên nhận cần kiểm chứng gì?

- Đã gửi yêu cầu nào, với định danh nào, **phạm vi và mục đích** nào?
- Bên nhận có xác thực yêu cầu, nhận đúng người và đúng dữ liệu không?
- Có xác nhận thực hiện, từ chối có căn cứ hoặc cần bổ sung thông tin không?
- Có nhà thầu phụ hoặc bản sao liên quan nào theo thỏa thuận và hệ thống thực tế?
- Khi bị chậm, ai theo dõi, escalated và phản hồi?
- Thông tin trả về có chứa dữ liệu nhạy cảm ngoài phạm vi không?

### 11.2. Ba mức độ bằng chứng

| Mức | Ví dụ | Điều không được suy ra |
| --- | --- | --- |
| **Đã gửi yêu cầu** | API tới nhà cung cấp trả đã tiếp nhận | Không có nghĩa đã thực hiện |
| **Đã nhận xác nhận thực hiện** | Vendor sandbox trả trạng thái và mã giao dịch | Cần đánh giá độ tin cậy/phạm vi xác nhận |
| **Đã kiểm chứng phù hợp** | Đối soát bằng API hoặc bằng chứng/quy trình được chấp thuận | Không tự suy rằng kiểm soát được mọi bản đã tải hoặc sao chép ngoài phạm vi |

Trong kiểm thử cần dùng **sandbox, stub hoặc test tenant đã kiểm soát**, không gửi dữ liệu giả tới API sản xuất nếu chưa có ủy quyền và quy trình thích hợp.

### 11.3. Contract test cho API vendor

Một phản hồi minh họa:

~~~~json
{
  "request_ref": "rr-demo-010",
  "recipient_ref": "email-service-sandbox",
  "operation": "erase_in_scope",
  "status": "completed",
  "scope_version": "v1",
  "completed_at": "2026-11-30T09:00:00+07:00",
  "evidence_ref": "sandbox-confirmation-42"
}
~~~~

Đây là **JSON minh họa**, không phải chuẩn chung. Hệ thống phải xác thực nguồn phản hồi, liên kết đúng request/scope/version, bảo vệ chống replay/giả mạo và không chứa dữ liệu cá nhân dư thừa trong payload.

## 12. Kiểm thử thông báo và sự dễ sử dụng của quy trình

Một yêu cầu có thể được xử lý kỹ thuật đúng nhưng người dùng **không biết trạng thái, nhận phản hồi sai hoặc không thể truy cập tệp kết quả**.

### 12.1. Các điểm chạm cần kiểm thử

1. **Tìm kênh:** người dùng có tìm được nơi gửi yêu cầu trong thông báo quyền riêng tư và giao diện?
2. **Gửi yêu cầu:** form có hiểu được bằng bàn phím, trình đọc màn hình và trên thiết bị di động ở mức phù hợp?
3. **Xác nhận tiếp nhận:** thông báo có dễ hiểu, không tiết lộ PII ngoài quyền?
4. **Bổ sung thông tin:** nếu cần, người dùng biết cần làm gì, không bị hỏi quá mức?
5. **Theo dõi:** trạng thái có cập nhật trung thực khi còn một tác vụ chờ?
6. **Nhận kết quả:** tệp hoặc câu trả lời đến đúng kênh, đọc được và không chứa dữ liệu người khác?
7. **Phản hồi thêm:** người dùng có thể báo lỗi, chỉ ra dữ liệu thiếu hoặc yêu cầu xem xét theo quyền và quy trình?

### 12.2. Đừng dùng lời hứa tuyệt đối trong UX

Không nên hiện:

> “Mọi dữ liệu của bạn đã được xóa vĩnh viễn tại tất cả các hệ thống.”

Khi kết quả mới là lệnh xóa primary database. Nên dùng thông báo **phân biệt tiếp nhận, đang xử lý, hoàn tất theo phạm vi và ngoại lệ**, sau khi được thẩm định. Ví dụ:

> “Yêu cầu của bạn đã được tiếp nhận. Chúng tôi sẽ xác minh phạm vi và thông tin cần thiết rồi phản hồi qua kênh phù hợp.”

Thông báo mẫu vẫn phải được điều chỉnh để đúng với quy trình thật và các nghĩa vụ áp dụng.

### 12.3. Accessibility và ngôn ngữ

Kiểm thử các kênh ngôn ngữ chính có cùng ý nghĩa, nhãn hành động nhất quán; không ẩn thông tin pháp lý quan trọng sau một menu khó tìm. Khi người dùng cần trợ giúp, hỗ trợ không được biến thành một đường tắt làm bỏ qua xác minh danh tính và phân quyền.

## 13. Test matrix E2E — từ thành công đến lỗi khó phát hiện

Ma trận sau minh họa cách xây kế hoạch. Từng dòng cần được chuyển thành **test case với fixture, chính sách đã duyệt, đầu vào, bước chạy, bằng chứng và kết quả kỳ vọng**.

| ID | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| RR-01 | A gửi yêu cầu truy cập hợp lệ | Được nhận, xác minh, trả đúng phạm vi, ghi nhận trạng thái giao |
| RR-02 | B đổi ID để xem yêu cầu của A | Bị từ chối; không lộ metadata nhạy cảm |
| RR-03 | C ở tenant khác thử tải tệp của A | Từ chối, không bị lỗi phân quyền chéo tenant |
| RR-04 | Người chưa xác minh yêu cầu xuất dữ liệu A | Không gửi dữ liệu, chuyển xác minh thích hợp |
| RR-05 | Đại diện chưa có quyền hợp lệ | Không tự chấp nhận quyền đại diện |
| RR-06 | A yêu cầu “xem và sửa” trong một thông điệp | Được phân loại/điều phối đủ các phần hoặc chuyển đánh giá |
| RR-07 | D yêu cầu xóa, một phần cần giữ theo giả định đã thẩm định | Xử lý phần đúng phạm vi, giới hạn phần giữ và phản hồi tương ứng |
| RR-08 | A sửa tiến độ ở nguồn | Cache/index/dẫn xuất được cập nhật hoặc hạn chế theo thiết kế |
| RR-09 | Replay sự kiện tiến độ cũ sau sửa | Không ghi đè dữ liệu đúng hoặc tạo lại trạng thái đã xóa |
| RR-10 | Xóa dữ liệu A trong khi warehouse có bảng dẫn xuất | Quy trình xử lý/ngoại lệ ở warehouse được kiểm chứng |
| RR-11 | A rút đồng ý cho mục đích X | Pipeline X cập nhật theo điều kiện; mục đích Y được xét riêng |
| RR-12 | Job tiếp thị cũ chạy sau trạng thái phản đối/hạn chế phù hợp | Không tiếp tục xử lý ngoài phạm vi được phép |
| RR-13 | A yêu cầu chuyển dữ liệu | Bản trả đủ phạm vi, cấu trúc/encoding/kênh phù hợp |
| RR-14 | Bản trả truy cập có hồ sơ chung với B | Dữ liệu của B được bảo vệ theo quyền và điều kiện |
| RR-15 | Lệnh vendor timeout | Không đánh dấu vendor hoàn tất giả, có theo dõi lỗi |
| RR-16 | Vendor phản hồi chậm sau retry | Liên kết đúng request/version, không ghi nhận kết quả trùng sai |
| RR-17 | Consumer xử lý cùng lệnh hai lần | Idempotent, không phát sinh hành động ngoài phạm vi |
| RR-18 | Worker chết giữa quá trình | Có thể phục hồi hoặc escalated, không mất dấu công việc |
| RR-19 | Backup restore trong sandbox sau xóa hợp lệ | Không phục hồi dữ liệu để xử lý trái với trạng thái hiện hành |
| RR-20 | Link tải kết quả đã hết hạn | Không thể tải; có kênh xin lại phù hợp nếu áp dụng |
| RR-21 | File export mở ra chứa sheet/metadata dư thừa | Test phát hiện và không phát hành bản quá phạm vi |
| RR-22 | Sai khác múi giờ và sát ranh giới hạn xử lý | Mốc thời hạn dựa trên quy tắc đã thẩm định, không lệch giờ |
| RR-23 | Quy trình cần gia hạn/ngoại lệ theo luật áp dụng | Phân quyền, thông tin và ghi nhận theo điều kiện tương ứng |
| RR-24 | Người dùng yêu cầu xem xét quyết định tự động có tác động | Có đường phân loại và xử lý biện pháp bảo vệ theo phạm vi |
| RR-25 | Người xét duyệt thiếu quyền sửa nhưng bấm “Duyệt” | Không coi đó là bằng chứng can thiệp thực chất |
| RR-26 | A gửi nhiều yêu cầu trùng hoặc gần giống | Chống double execution, vẫn phân biệt mục đích mới |
| RR-27 | Kết quả đóng yêu cầu nhưng một tác vụ còn lỗi | Không mất ownership; trạng thái và follow-up rõ |
| RR-28 | Thay đổi SDK/nguồn dữ liệu sau khi đã viết test plan | Danh mục và test coverage phải được cập nhật |

Không nhất thiết mọi tổ chức phải thực hiện 28 test giống hệt. Hãy chọn và bổ sung theo **kiến trúc, quyền, mức rủi ro và yêu cầu áp dụng thực tế**.

## 14. Ví dụ BDD: mô tả kỳ vọng bằng Given–When–Then

BDD giúp người phụ trách pháp lý/quyền riêng tư, sản phẩm và kỹ thuật cùng đọc và phản biện **hành vi cụ thể** trước khi tự động hóa test.

### 14.1. Kịch bản: không tiết lộ dữ liệu chéo người dùng

~~~~gherkin
Feature: Cung cấp dữ liệu theo phạm vi quyền

  Scenario: Chủ tài khoản xem dữ liệu của chính mình
    Given hồ sơ thử A đã có dữ liệu ở các nguồn trong phạm vi
    And A đã được xác minh theo chính sách được phê duyệt
    When A gửi yêu cầu truy cập
    And quy trình hoàn tất xác định phạm vi và đối soát kết quả
    Then bản cung cấp chỉ chứa dữ liệu được phép thuộc A
    And không chứa dữ liệu chỉ thuộc B hoặc tenant C
    And đường nhận kết quả chỉ truy cập được theo quyền đã xác minh
    And trạng thái phản hồi được ghi đúng với sự kiện thực tế

  Scenario: Người B tìm cách truy cập bản trả của A
    Given đã có bản trả dành cho A
    When B sử dụng mã yêu cầu hoặc đường dẫn tệp của A
    Then B không nhận được dữ liệu của A
    And thông báo lỗi không để lộ thông tin nhạy cảm về A
~~~~

### 14.2. Kịch bản: xóa trong hệ phân tán và chặn tái tạo

~~~~gherkin
Feature: Xóa dữ liệu theo phạm vi đã thẩm định

  Scenario: Sự kiện cũ không tạo lại dữ liệu đã được xử lý xóa
    Given dữ liệu thử A đã tồn tại ở nguồn, cache và event queue
    And phạm vi xóa của A đã được thẩm định cho tình huống này
    When A gửi yêu cầu xóa qua kênh hợp lệ
    And các hệ thống thuộc phạm vi hoàn tất và được đối soát
    And một consumer replay sự kiện cũ của A
    Then dữ liệu không được tái tạo để sử dụng trái phạm vi hiện hành
    And trạng thái yêu cầu phản ánh bằng chứng từng hệ thống
    And bản ghi cần giữ theo ngoại lệ giả định được giới hạn đúng
~~~~

### 14.3. Kịch bản: vendor bị lỗi

~~~~gherkin
Feature: Phối hợp bên xử lý

  Scenario: Timeout không được xem là hoàn tất
    Given yêu cầu thử được phép cần xử lý tại một vendor sandbox
    When vendor sandbox không phản hồi trong giới hạn gọi đã cấu hình
    Then trạng thái vendor chưa được đánh dấu completed
    And tác vụ được retry hoặc escalated theo chính sách
    And quyền truy cập vào dữ liệu yêu cầu vẫn được bảo vệ
    And phản hồi người dùng không khẳng định sai là toàn bộ đã xong
~~~~

Những tình huống trên mô tả kỳ vọng; **BDD không tự tạo cơ sở pháp lý**. Các bước “đã thẩm định” cần được thay bằng fixture/chính sách xác nhận và được kiểm tra trong quy trình thực.

## 15. Mẫu hợp đồng API và dữ liệu trạng thái

Để hỗ trợ E2E, hệ thống có thể dùng một bản mô tả request tối thiểu. Ví dụ:

~~~~json
{
  "request_ref": "rr-demo-010",
  "request_type": "rectification",
  "requester_context_ref": "verified-session-demo",
  "data_subject_ref": "learner-a-demo",
  "purpose_scope": ["learning_profile"],
  "status": "in_progress",
  "scope_review": "approved_for_test",
  "operations": [
    {
      "operation_ref": "op-progress-source-01",
      "target": "progress-service",
      "status": "completed",
      "evidence_ref": "sandbox-check-01"
    },
    {
      "operation_ref": "op-analytics-02",
      "target": "analytics-sandbox",
      "status": "pending_verification"
    }
  ],
  "notification_status": "not_sent"
}
~~~~

**Không dùng cấu trúc mẫu làm tiêu chuẩn pháp lý hoặc hợp đồng API cố định.** Ví dụ còn thiếu nhiều thuộc tính quan trọng của hệ thống thật: chính sách hạn, quyền, nội dung phê duyệt, cơ chế chống giả mạo, kiểm soát đồng thời và cách bảo vệ bằng chứng.

### 15.1. Những điều phải thử ở API trạng thái

- **Request ref** phải được gắn với tenant/chủ thể đúng và không tự cấp quyền truy cập chỉ vì biết ref.
- **Requester context** phải được xác minh bằng nguồn tin cậy, không dựa vào trường client tự khai.
- **Scope** chỉ được tạo/thay đổi bởi workflow được phép.
- **Operation status** không chuyển thành completed chỉ nhờ một HTTP request đi thành công.
- **Evidence ref** không được lộ nội dung nhạy cảm khi client không có quyền đọc.
- **Notification status** phản ánh việc gửi thật; không suy từ việc hàng đợi nhận lệnh.
- Một bước bất thành không làm toàn bộ hồ sơ bị đóng sai.

### 15.2. Kiểm thử tính quyết định của trạng thái

Một luật chuyển trạng thái kiểu:

~~~~text
RECEIVED
  -> VERIFICATION_PENDING
  -> SCOPE_REVIEW
  -> IN_PROGRESS
  -> RESULT_VERIFICATION
  -> RESPONDED
  -> CLOSED
~~~~

Chỉ là đường **thông thường**. Cần cho phép nhánh đánh giá, thiếu thông tin, ngoại lệ, thất bại, mở lại theo quy trình và các hoạt động song song. Test không nên buộc mọi hồ sơ đi qua một chuỗi đẹp rồi tự loại bỏ những trường hợp thực tế khó.

## 16. Viết kiểm thử tự động có kiểm soát

### 16.1. Ví dụ mã giả kiểm thử orchestration

~~~~python
def test_erasure_request_does_not_report_false_completion(
    synthetic_accounts,
    rights_api,
    vendor_sandbox,
    progress_store,
    analytics_sandbox,
):
    subject = synthetic_accounts.learner_a
    vendor_sandbox.delay_acknowledgement_for(subject.reference)

    request = rights_api.submit_erasure(
        authenticated_subject=subject,
        scope="approved_test_scope",
        idempotency_key="erasure-fixture-a-v1",
    )

    rights_api.run_until_external_task_pending(request.reference)
    status = rights_api.get_status(
        authenticated_subject=subject,
        request_ref=request.reference,
    )

    assert status.vendor_step == "pending_verification"
    assert status.overall != "completed"
    assert progress_store.has_applied_approved_scope(subject.reference)

    vendor_sandbox.acknowledge_pending_request(request.reference)
    rights_api.run_reconciliation(request.reference)

    final_status = rights_api.get_status(
        authenticated_subject=subject,
        request_ref=request.reference,
    )

    assert final_status.vendor_step == "completed"
    assert analytics_sandbox.scope_matches_approved_result(
        subject.reference,
        request.reference,
    )
    assert final_status.results_verified
~~~~

Đây là **mã giả minh họa**; các lớp phương thức không phải API thực, không nên chạy nguyên văn. Mục tiêu là thể hiện **bằng chứng nghiệp vụ** được kiểm tra ở từng bước, thay vì chỉ xác nhận nút bấm hoặc mã 200.

### 16.2. Đồng hồ giả và time travel

Thay vì để test chạy đợi nhiều ngày, inject clock vào workflow và dùng fixtures:

- Tại thời điểm nhận yêu cầu, chính sách áp dụng trả mốc xử lý mong đợi.
- Test chuyển clock đến trước ranh giới và sau ranh giới.
- Xác minh cảnh báo/notification theo quy tắc được duyệt.
- Kiểm tra tính đúng khi sự kiện từ dịch vụ khác tới muộn.

**Không làm giả bằng chứng tuân thủ bằng cách chạy test nhanh.** Test với fake clock chỉ chứng minh logic deadline; quan sát vận hành còn cần xác minh lịch chạy, khả năng giao tiếp và các bộ phận phụ trách.

### 16.3. Đảm bảo test không làm hỏng dữ liệu

- Chạy trong tenant sandbox hoặc môi trường cô lập đã được phê duyệt.
- Sử dụng định danh fixture rõ ràng, không trùng ID người dùng thật.
- Bảo vệ token, chứng cứ và tệp trả dữ liệu trong pipeline CI.
- Không in toàn bộ tệp xuất có PII vào test log khi thất bại.
- Hạn chế quyền của service account kiểm thử và dùng secret manager phù hợp.
- Tách kiểm thử phá hủy/restore khỏi môi trường sử dụng thật.
- Dọn dữ liệu giả sau test theo phạm vi đã đánh dấu, không dùng lệnh xóa chung có nguy cơ nhầm.

### 16.4. Phân tầng bài thử để CI khả thi

Không phải mỗi pull request đều cần khởi động tất cả hệ thống và nhà cung cấp. Có thể tổ chức:

| Lớp | Thời điểm | Trọng tâm |
| --- | --- | --- |
| Unit và contract | Mỗi thay đổi code liên quan | Quy tắc trạng thái, schema, kiểm tra quyền, idempotency |
| Integration sandbox | Trên nhánh tích hợp | Gọi API thực, queue, cache, lỗi vendor giả lập |
| E2E rủi ro trọng yếu | Trước phát hành/thay đổi quan trọng | Yêu cầu truy cập, sửa/xóa, xung đột ngoại lệ, chéo tenant, replay |
| E2E định kỳ | Theo chính sách rủi ro | Toàn bộ hệ thống được kiểm kê, thời hạn, retention, khôi phục |
| Diễn tập vận hành có người | Theo lịch phù hợp | Nhận diện tình huống khó, quyết định ngoại lệ, xử lý thất bại thực tế |

Việc lựa chọn lịch dựa trên mức rủi ro, tần suất thay đổi, kiến trúc và nghĩa vụ liên quan; không tự đặt tần suất như một yêu cầu pháp luật chung.

## 17. Đối soát bằng chứng và quan sát vận hành

### 17.1. “Test PASS” cần kèm bằng chứng gì?

Một bản kết quả E2E có thể ghi:

- Test case ID và phiên bản chính sách.
- Tên hệ thống/đích nhận và fixture được dùng.
- Mốc sự kiện chính, trạng thái trước/sau.
- Xác minh danh tính/ủy quyền theo phương pháp đã phê duyệt.
- Kết quả từng điểm đối soát với **bằng chứng tham chiếu**, không chụp màn hình chứa toàn bộ PII.
- Trạng thái thông báo và kênh phản hồi.
- Những điểm bị mock, không kiểm được hoặc phải dựa vào xác nhận vendor.
- Ngoại lệ/rủi ro còn lại, owner và hoạt động theo dõi.

Không nên lưu **nội dung hồ sơ đầy đủ** chỉ để tạo test evidence khi chỉ cần hash của fixture, mã đối soát hoặc tổng hợp kết quả. Hash cũng không mặc nhiên là dữ liệu ẩn danh nếu liên kết được với người dùng.

### 17.2. Các chỉ số vận hành hữu ích

| Chỉ số | Dùng để | Giới hạn |
| --- | --- | --- |
| Yêu cầu theo loại và trạng thái | Phát hiện tắc nghẽn hoặc backlog | Không giải thích được một yêu cầu cụ thể có đúng luật hay không |
| Thời gian từ tiếp nhận tới xác minh/phản hồi | Theo dõi độ trễ quy trình | Phải so với quy tắc thời hạn theo loại yêu cầu |
| Tỷ lệ tác vụ retry/failed/pending | Tìm dịch vụ gây lỗi | Không chỉ đo API 200 |
| Phần trăm hệ thống thuộc phạm vi đã đối soát | Kiểm tra độ bao phủ kỹ thuật | Phụ thuộc danh mục dữ liệu có đầy đủ hay không |
| Tỷ lệ tệp trả bị lỗi quyền hoặc quá hạn | Cải thiện an toàn phân phối | Không chứng minh nội dung trả đã đầy đủ |
| Số yêu cầu cần escalated ngoại lệ | Cải thiện quy trình hỗ trợ và thẩm định | Ngoại lệ nhiều không tự có nghĩa xử lý sai |
| Số lần dữ liệu tái xuất hiện sau restore/replay | Phát hiện lỗi vòng đời và đồng bộ | Cần phân biệt dữ liệu còn được giữ hợp lệ và dùng sai phạm vi |

### 17.3. Đặt cảnh báo có hành động

Cảnh báo nên đi kèm **người sở hữu và bước tiếp theo**: vendor timeout kéo dài, yêu cầu sắp tới mốc xử lý, job xóa chưa đối soát, tệp export chưa hết hạn, hoặc phát hiện dữ liệu lẽ ra đã bị hạn chế vẫn được truy vấn.

Một dashboard toàn màu xanh khi chỉ đo “job sent” có thể che thất bại phía sau. Cần theo dõi **bằng chứng đã thực hiện và đã xác minh**.

## 18. Case study: E2E sửa dữ liệu và yêu cầu xóa trên nền tảng học

### 18.1. Bối cảnh

Người học A đã từng:

- Đăng ký lớp, hoàn thành một số bài và nhận kết quả kiểm tra.
- Được gửi thông báo qua nhà cung cấp email.
- Có dữ liệu sự kiện trong queue, cache hồ sơ, báo cáo tổng hợp và data warehouse.
- Được gợi ý bài tiếp theo từ lịch sử tiến độ.

A nhận thấy một bài đã hoàn thành bị ghi là **chưa hoàn thành**. Sau khi gửi yêu cầu sửa dữ liệu và nhận phản hồi, A tiếp tục gửi yêu cầu xử lý xóa dữ liệu thuộc một mục đích đã ngừng sử dụng.

Hai yêu cầu liên quan nhưng **không đồng nhất**. Hệ thống phải phân loại, xét điều kiện và phạm vi riêng; không coi yêu cầu sửa đã kết thúc là căn cứ mặc định để xóa mọi dữ liệu.

### 18.2. Kế hoạch kiểm thử yêu cầu sửa

| Bước | Thao tác | Bằng chứng |
| --- | --- | --- |
| 1 | Seed trạng thái bài sai trong nguồn và bản dẫn xuất | Đối soát fixture ở nguồn, cache và feature store |
| 2 | A gửi yêu cầu sửa qua kênh hợp lệ | Mã yêu cầu, trạng thái tiếp nhận |
| 3 | Xác minh và đánh giá bằng chứng bài học | Kết quả xét trong phạm vi cần, không lưu quá nhiều |
| 4 | Sửa nguồn có thẩm quyền | Giá trị mới và phiên bản thay đổi |
| 5 | Xử lý cache, index và gợi ý liên quan | Không còn trả trạng thái sai, nếu thuộc phạm vi phải đồng bộ |
| 6 | Phát lại một sự kiện cũ trong sandbox | Không ghi đè bản mới |
| 7 | Phản hồi A qua kênh phù hợp | Nội dung đúng về phạm vi đã sửa và phần còn hạn chế |

### 18.3. Kế hoạch kiểm thử yêu cầu xóa

| Bước | Thao tác | Bằng chứng |
| --- | --- | --- |
| 1 | Nhận yêu cầu mới và phân loại mục đích cần xóa | Request ID khác, phạm vi rõ |
| 2 | Đánh giá quyền, điều kiện và phần lưu có căn cứ | Chính sách/đánh giá đã thẩm định |
| 3 | Liệt kê DB, cache, queue, warehouse, export và bên nhận | Bản kiểm kê theo scope và owner |
| 4 | Xử lý những điểm được yêu cầu | Kết quả thực thi và đối soát |
| 5 | Kiểm tra nhà cung cấp email sandbox | Xác nhận và kiểm tra trạng thái liên quan |
| 6 | Replay sự kiện và restore thử từ snapshot | Không tạo xử lý trái phạm vi hiện hành |
| 7 | Kiểm tra phần dữ liệu được giữ theo ngoại lệ giả định | Quyền sử dụng và thời hạn được giới hạn tương ứng |
| 8 | Gửi phản hồi phù hợp và đóng theo tiêu chí | Trạng thái thật, ngoại lệ, follow-up nếu có |

### 18.4. Lỗi được phát hiện trong diễn tập

Nhóm tìm thấy:

1. Chức năng sửa hồ sơ cập nhật database chính, nhưng API gợi ý vẫn đọc cache cũ trong nhiều giờ.
2. Một retry worker dùng event tiến độ cũ và ghi lại trạng thái không chính xác.
3. Hệ thống đánh dấu nhà cung cấp đã xóa dữ liệu khi mới gửi API request, không chờ xác nhận.
4. Nhân viên hỗ trợ có thể tải tệp kết quả truy cập của mọi người học do thiếu kiểm tra ownership.
5. Bản export CSV của người học A nằm trong bucket tạm không có chính sách xử lý kết thúc.

Đây là lỗi **đầu-cuối**: mỗi dịch vụ riêng có thể “hoạt động”, nhưng quyền của cá nhân không được thực hiện an toàn trong toàn bộ hệ thống.

### 18.5. Kế hoạch khắc phục

- Định nghĩa nguồn có thẩm quyền cho dữ liệu sửa; cập nhật/invalidate cache và feature dẫn xuất theo phiên bản.
- Tách event yêu cầu, event dữ liệu và event kết quả; chống ghi đè bằng trạng thái cũ khi replay.
- Dùng trạng thái **sent / acknowledged / verified** riêng cho tác vụ vendor.
- Áp dụng kiểm tra subject/tenant ở mọi endpoint tải kết quả và audit quyền truy cập.
- Thêm retention/lifecycle cho tệp xuất tạm và kiểm tra việc tạo bản sao trong job.
- Bổ sung test negative, chaos và đối soát end-to-end vào quy trình phát hành.

### 18.6. Tiêu chí nghiệm thu

- Người B hoặc tenant khác không thể đọc, sửa, xóa hay tải dữ liệu của A.
- Người A có thể gửi và theo dõi yêu cầu qua kênh được hỗ trợ.
- Quy tắc thời hạn, điều kiện và ngoại lệ được lấy từ chính sách đã thẩm định.
- Quyền sửa/xóa được thực hiện **theo phạm vi**, không nhầm sang người hoặc mục đích khác.
- Cache, queue, report, backup/restore và đối tác được kiểm tra hoặc ghi rõ giới hạn/ngoại lệ.
- Retry không gây trùng thao tác sai hoặc tái tạo dữ liệu đã xử lý.
- Nhà cung cấp chậm không khiến hệ thống tuyên bố toàn bộ hoàn tất giả.
- Phản hồi cho cá nhân phản ánh trung thực trạng thái; đường nhận kết quả được bảo vệ.
- Log kiểm toán và dữ liệu thử được lưu ở mức cần thiết, có owner và vòng đời.

## 19. Những hiểu lầm thường gặp

**“Nút xóa chạy được là đã kiểm thử quyền xóa E2E.”**  
Không. Phải xét xác minh, phạm vi, ngoại lệ, cache, queue, báo cáo, nhà cung cấp, phản hồi và bằng chứng liên quan.

**“Đã trả HTTP 200 nghĩa là quyền được thực hiện.”**  
HTTP 200 có thể chỉ xác nhận endpoint thành công; không nói các bước downstream đã hoàn tất hay có kiểm chứng.

**“Kiểm thử E2E nghĩa là luôn phải xóa tất cả dữ liệu.”**  
Không. Kết quả phụ thuộc quyền, điều kiện, nghĩa vụ giữ dữ liệu và ngoại lệ được thẩm định.

**“Cần dùng dữ liệu người dùng thật mới kiểm thử đáng tin.”**  
Không. Synthetic fixtures có thiết kế tốt và sandbox được kiểm soát có thể phát hiện nhiều lỗi mà không tạo thêm rủi ro cho cá nhân.

**“Hệ thống của chúng tôi không có bên thứ ba vì dùng cloud.”**  
Phải kiểm tra nhà cung cấp và các bên thực sự nhận/xử lý dữ liệu; vai trò pháp lý phụ thuộc bối cảnh.

**“Đã gửi yêu cầu xóa cho vendor là vendor đã xóa.”**  
Không. Cần phân biệt trạng thái gửi, xác nhận và kiểm chứng theo cách đã được phê duyệt.

**“Thu hồi link là đã xóa mọi bản xuất.”**  
Không. Bản đã tải hoặc gửi tiếp có thể tồn tại ngoài quyền kiểm soát; kiểm kê và phản hồi phải phản ánh giới hạn.

**“Sao lưu khó xóa nên có thể bỏ qua.”**  
Không. Cần đánh giá lịch lưu, ngoại lệ, quyền restore và hành vi dữ liệu sau phục hồi theo điều kiện áp dụng.

**“Tài khoản đã bị xóa thì không cần giữ bằng chứng gì.”**  
Cần xác định hồ sơ giải trình tối thiểu và căn cứ lưu, đồng thời tránh giữ nguyên hồ sơ nhạy cảm vô thời hạn chỉ để chứng minh đã xóa.

**“Quy trình có thời hạn pháp lý giống nhau ở mọi nơi.”**  
Không. Quy tắc về thời hạn, mốc bắt đầu, gia hạn và điều kiện thay đổi theo khung pháp lý và loại yêu cầu.

**“Một test đạt là đủ dù có thêm SDK mới.”**  
Không. Khi thay dữ liệu, luồng xử lý, bên nhận hoặc mục đích, phạm vi E2E phải được xem xét lại.

## 20. Bài tập thực hành

Một nền tảng giáo dục có 6.000 người học, nhiều tenant tổ chức. Hệ thống có:

- Hồ sơ và tiến độ ở primary database, read replica và search index.
- Sự kiện tương tác ở message broker với retry/DLQ.
- Cache hồ sơ và bảng phân tích trong data warehouse.
- Công cụ gửi email ngoài, một đối tác phân tích và thư mục xuất báo cáo.
- Sao lưu định kỳ và một quy trình khôi phục sự cố.
- Trang gửi yêu cầu truy cập, sửa và xóa; trạng thái UI hiện “Hoàn thành” ngay khi job được đẩy vào queue.

Người học A yêu cầu **xem dữ liệu**, sau đó **sửa tiến độ**, rồi **xóa thông tin không còn cần cho mục đích gợi ý**. Nhân viên B từ tenant khác biết URL của yêu cầu và có thể thử truy cập.

### Câu hỏi

1. Xác định ít nhất **tám lỗi hoặc rủi ro** có thể xuất hiện nếu chỉ kiểm tra UI và database chính.
2. Thiết kế fixture A, B và C ở các tenant, cùng ít nhất hai bản sao dữ liệu cũ để thử chéo quyền và replay.
3. Viết chuỗi trạng thái mong đợi từ khi A gửi yêu cầu truy cập đến khi nhận bản trả, nêu rõ điểm cần xác minh trước khi trả dữ liệu.
4. Với yêu cầu sửa tiến độ, những nguồn và dẫn xuất nào cần đối soát; cách kiểm tra sự kiện cũ không ghi đè?
5. Với yêu cầu xóa theo mục đích, tại sao không thể tự xóa toàn bộ tài khoản hoặc hứa xóa vĩnh viễn ngay?
6. Đề xuất kịch bản vendor timeout và cách biết một tác vụ đã được xác nhận hay chưa.
7. Thiết kế test với **fake clock** cho một thời hạn đã được thẩm định, gồm ranh giới hạn và chuyển tuyến khi chậm.
8. Tạo ba trường hợp security negative cho API tải bản trả và log kiểm toán.
9. Nêu bằng chứng tối thiểu cần giữ sau khi kết thúc test mà không lưu toàn bộ PII thử trong CI.
10. Đặt tiêu chí **go/no-go trước phát hành** khi phát hiện lỗi chéo tenant hoặc dữ liệu tự tái tạo sau xóa.

<details>
<summary>Gợi ý đối chiếu</summary>

- Rủi ro gồm quyền chéo tenant, xác minh yếu, bản trả bỏ sót dữ liệu, lộ dữ liệu người khác, job chưa hoàn thành đã báo thành công, cache/index cũ, queue replay, warehouse chưa cập nhật, link/tệp tải tồn tại ngoài phạm vi, vendor timeout, backup restore tạo lại dữ liệu, log chứa PII dư thừa.
- Fixture cần người A, B cùng hoặc khác tenant và C ở tenant khác; seed dữ liệu riêng/cùng nhóm, các bản cũ trong cache, queue, kho phân tích, vendor sandbox. Kiểm tra fixture hiện diện trước khi chạy.
- Yêu cầu truy cập cần nhận, xác minh, phân loại, lập scope, thu thập, xử lý dữ liệu người khác, đối soát, bảo vệ kênh tải, phản hồi và đóng theo chính sách.
- Yêu cầu sửa: cập nhật nguồn có thẩm quyền, invalidate cache/index, xem xét đặc trưng và đầu ra suy luận; dùng phiên bản để không nhận bản cũ ghi đè.
- Yêu cầu xóa theo mục đích không tự tương đương xóa toàn bộ tài khoản; phải đánh giá quyền và điều kiện, phần giữ có căn cứ, người nhận và lịch lưu.
- Vendor timeout phải tạo trạng thái chờ/lỗi có owner và retry/escalation; “sent” khác “acknowledged/verified”.
- Fake clock phải tuân thủ cách tính thời hạn đã thẩm định, không hardcode một hạn chung cho mọi loại quyền hoặc quốc gia.
- Security negative gồm thay request ID của A bằng B, tải link hết hạn hoặc chưa xác thực, đọc evidence ref ngoài quyền, lộ PII qua lỗi.
- Evidence cần test ID, fixture ref, kết quả đối soát, policy/version, lỗi, owner; bảo vệ log và dữ liệu giả.
- Phát hiện rò rỉ chéo tenant hoặc dữ liệu tái xuất hiện có thể là lý do **chặn phát hành** cho đến khi sửa, kiểm thử lại và có quyết định của người chịu trách nhiệm theo quy trình.

</details>

## 21. Checklist kiểm thử đầu cuối

### Trước khi chạy

- [ ] Xác định **quyền, mục đích, luật và điều kiện áp dụng** cho kịch bản.
- [ ] Kỳ vọng về hạn, ngoại lệ và người có thẩm quyền đã được thẩm định; không dùng số liệu pháp lý tưởng tượng.
- [ ] Có bản đồ **nguồn, bản sao, queue/cache/log/backup, dữ liệu dẫn xuất, bên nhận và bản xuất**.
- [ ] Có owner cho từng nơi dữ liệu và từng bước vận hành hoặc kiểm tra thủ công.
- [ ] Fixture là dữ liệu tổng hợp hoặc đã được phê duyệt, có kiểm soát tenant và quyền.
- [ ] Có test cases tích cực, tiêu cực, lỗi phân tán, chậm, retry và thời hạn.
- [ ] Có tiêu chí **PASS/FAIL** dựa trên trạng thái thực tế, không chỉ mã HTTP.

### Trong khi chạy

- [ ] Kiểm tra **xác minh tương xứng, ủy quyền và quyền của đại diện**, ngăn lộ dữ liệu ngoài phạm vi.
- [ ] Yêu cầu được phân loại đúng kể cả khi người dùng không dùng tên quyền pháp lý.
- [ ] Mọi tác vụ chỉ tác động đến **chủ thể, tenant, mục đích và dữ liệu đã phê duyệt**.
- [ ] Bản trả truy cập/chuyển dữ liệu được kiểm tra **đầy đủ và không lộ dữ liệu người khác**.
- [ ] Các thao tác sửa/xóa/hạn chế được đối soát qua hệ thống, bản sao và bên nhận liên quan.
- [ ] Retry, duplicate delivery, queue replay và restore không làm sai kết quả.
- [ ] Vendor timeout và lỗi downstream không biến thành **trạng thái completed giả**.
- [ ] Kênh nhận kết quả và bằng chứng có quyền truy cập/retention tương xứng.
- [ ] Cảnh báo thời hạn và chuyển tuyến hoạt động theo **quy tắc đã thẩm định**.

### Sau khi chạy

- [ ] Kết quả được kiểm chứng ở **nguồn và các hệ thống có liên quan**, hoặc ghi rõ phần chưa kiểm chứng.
- [ ] Phản hồi người dùng **trung thực về kết quả, phạm vi và ngoại lệ**.
- [ ] Hồ sơ lưu bằng chứng **tối thiểu, an toàn, có người sở hữu và vòng đời**.
- [ ] Các bài thử thất bại được gán mức rủi ro, owner, hướng sửa và lịch kiểm thử lại.
- [ ] Những thay đổi về data flow, luật, nhà cung cấp hoặc chức năng quyền kích hoạt **cập nhật test plan**.
- [ ] Việc hoàn thành E2E được mô tả chính xác là **xác minh kỹ thuật/quy trình trong phạm vi test**, không tự khẳng định đã tuân thủ mọi nghĩa vụ.

## 22. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa ngắn |
| --- | --- |
| **Data subject rights request / DSAR** | Yêu cầu của cá nhân liên quan tới quyền đối với dữ liệu của họ; nghĩa hẹp/rộng tùy bối cảnh |
| **End-to-end test** | Kiểm thử một hành trình hoàn chỉnh qua các thành phần, con người và điểm giao tiếp liên quan |
| **Scope** | Phạm vi chủ thể, dữ liệu, mục đích, bên nhận và thao tác được xử lý |
| **Identity verification** | Xác minh người yêu cầu hoặc đại diện ở mức phù hợp với rủi ro |
| **Authorization** | Xác định quyền thực hiện hành động hoặc truy cập một dữ liệu cụ thể |
| **Data inventory / lineage** | Danh mục và nguồn gốc của dữ liệu qua các dịch vụ, bản sao và bên nhận |
| **Idempotency** | Tính xử lý lặp an toàn, tránh tác động sai khi cùng một thao tác được gửi lại |
| **Eventual consistency** | Các hệ thống đồng bộ theo thời gian, phải có cách theo dõi và đối soát |
| **Retry / DLQ** | Thử lại tác vụ lỗi / hàng đợi giữ thông điệp cần xử lý đặc biệt |
| **Data resurrection** | Dữ liệu cũ xuất hiện lại từ sự kiện, bản sao hoặc restore sau khi đã xử lý xóa |
| **Retention / exception** | Chính sách/thời hạn lưu và ngoại lệ có căn cứ trong phạm vi áp dụng |
| **Reconciliation** | Đối soát kết quả và phạm vi đã thực hiện giữa các hệ thống |
| **Evidence / audit trail** | Bằng chứng và lịch sử sự kiện đủ để giải trình, không đồng nghĩa giữ toàn bộ hồ sơ |
| **Fake clock** | Đồng hồ mô phỏng giúp thử logic thời hạn mà không chờ thời gian thực |
| **Privacy by Design** | Đưa yêu cầu quyền riêng tư vào dữ liệu, luồng hệ thống, lựa chọn mặc định và kiểm thử ngay từ thiết kế |
| **PIA / DPIA** | Đánh giá tác động rủi ro quyền riêng tư/bảo vệ dữ liệu khi phù hợp |

**Ghi nhớ:** quy trình thực hiện quyền chỉ được xem là **đã kiểm thử đầu cuối trong phạm vi xác định** khi người yêu cầu được bảo vệ từ bước tiếp nhận và xác minh đến kết quả thật ở những hệ thống có liên quan, với ngoại lệ có căn cứ, lỗi được theo dõi, phản hồi trung thực và bằng chứng kiểm chứng được. Không nhầm **job đã chạy**, **API trả thành công**, **tệp đã tạo** hoặc **một dòng dữ liệu đã xóa** với việc hoàn thành toàn bộ quy trình.

### Tài liệu tham khảo định hướng

- [NIST Privacy Framework](https://www.nist.gov/privacy-framework) — khung quản trị rủi ro quyền riêng tư, trách nhiệm, bảo vệ và giao tiếp.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — nguyên tắc kiểm soát quyền truy cập, quyền trên đối tượng và thử các trường hợp trái phép.
- [OWASP API Security](https://owasp.org/www-project-api-security/) — rủi ro truy cập trái quyền ở API và cách tư duy kiểm tra.
- [GDPR — Regulation (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj) — ví dụ một khung quyền của chủ thể dữ liệu và điều kiện đáp ứng; chỉ áp dụng khi có phạm vi liên quan.
- [European Data Protection Board](https://www.edpb.europa.eu/) — tài liệu hướng dẫn theo bối cảnh của EU; cần xem phiên bản và thời điểm áp dụng cụ thể.

> **Lưu ý áp dụng:** đây là bài học thiết kế và kiểm thử kỹ thuật/quy trình, không phải tư vấn pháp lý. Quyền, phạm vi dữ liệu, thời hạn, cách tính hạn, ngoại lệ, nghĩa vụ với bên nhận và biện pháp bảo vệ phải được xác định theo pháp luật, hợp đồng, vai trò và hoàn cảnh thực tế. Không dùng kết quả E2E trong sandbox để khẳng định tổ chức đã tuân thủ tất cả yêu cầu ở mọi môi trường; cần thêm đánh giá và bằng chứng vận hành theo phạm vi phù hợp.
