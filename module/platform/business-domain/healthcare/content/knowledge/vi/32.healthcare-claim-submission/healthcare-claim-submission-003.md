# Ánh xạ dịch vụ, thuốc, đơn vị tính và số lượng sang danh mục bên chi trả

> **Trọng tâm bài học:** Chọn đúng bản ánh xạ theo ý nghĩa nguồn, phạm vi bên chi trả, phiên bản và mốc hiệu lực, rồi lưu đủ bằng chứng để tái lập kết quả. **Nguyên tắc cốt lõi:** Ánh xạ chỉ tạo ứng viên kiểm tra nội bộ, không xác nhận quyền lợi hoặc nghĩa vụ viện phí; phép đổi chỉ minh họa bằng bản sao hành chính, còn tham chiếu lịch sử mờ phải dừng trước mọi diễn giải.

## Mục tiêu học tập

- Phân biệt vai trò của hồ sơ người bệnh, lịch hẹn, lượt khám, yêu cầu, bằng chứng hoàn thành và phiên bản kết quả trong một dòng ánh xạ.
- Thiết kế bản ánh xạ có phạm vi, hiệu lực, phiên bản và bằng chứng phê duyệt; phát hiện trường hợp thiếu hoặc chồng lấn quy tắc.
- Kiểm chứng phép đổi giữa bộ bản sao hành chính và bản sao hành chính, không tự làm tròn hoặc thay số lượng hoàn thành bằng số lượng yêu cầu.
- Xây dựng dòng ứng viên có thể truy ngược nguồn và chạy lại không tạo trùng, kể cả sau gộp hồ sơ được phê duyệt.
- Đề xuất cách giữ lịch sử, phân quyền và phân luồng ngoại lệ mà không tự quyết định phần viện phí từng bên chịu hoặc mở nội dung tham chiếu lịch sử mờ.

## Phạm vi bài học

Bài này xem xét điểm nối giữa danh mục nội bộ của cơ sở y tế và danh mục được một bên chi trả sử dụng trong quy trình đề nghị thanh toán. Trọng tâm là xác định đúng đối tượng, phiên bản, điều kiện áp dụng và dấu vết của phép ánh xạ. Các khái niệm BA nền tảng như yêu cầu, tác nhân và quy tắc nghiệp vụ không được trình bày lại.

Toàn bộ mã trong ví dụ đều thuộc **bộ dữ liệu giả lập nội bộ**, có tiền tố `MOCK_`; chúng không đại diện cho mã bảo hiểm, mã dịch vụ hay danh mục đang được sử dụng thực tế. Không tạo, gửi hoặc điều chỉnh hồ sơ thanh toán thật. Các số liệu chỉ mô tả **bản sao giấy hẹn hành chính tự nguyện**, không chứa thông tin sức khỏe, không phải tài liệu bắt buộc để được chăm sóc và không kèm số tiền.

Từ “thuốc” trong tiêu đề chỉ được xử lý dưới dạng **tham chiếu mờ tới một mục danh mục lịch sử đã được phê duyệt**. Bài không mở nội dung tham chiếu đó, không diễn giải hoặc chuyển đổi dữ liệu định lượng của nó, không hướng dẫn sử dụng hay mã hóa thực tế. Không suy ra bất kỳ quyết định lâm sàng nào từ bảng ánh xạ. Các quy tắc dưới đây là thiết kế cho mô hình học tập, không phải tư vấn y tế, pháp lý hoặc tài chính.

Sau bài học, người học cần phân biệt được ánh xạ danh mục với xác định quyền lợi, mô tả được điều kiện chọn bản ánh xạ, kiểm tra phép đổi số lượng bản sao hành chính và truy ngược một dòng kết quả về bằng chứng nguồn.

## Ánh xạ đang giải quyết vấn đề gì?

Một mục nội bộ có thể được đặt tên theo cách phục vụ vận hành của cơ sở. Danh mục của bên chi trả có thể phân nhóm hoặc sử dụng cách gọi khác. Dòng đề nghị thanh toán giả lập vì thế cần một bước diễn giải có kiểm soát trước khi đi sang bước kiểm tra quyền lợi.

Ví dụ, nội bộ mô phỏng việc hoàn thành “bộ bản sao giấy hẹn hành chính tự nguyện”, còn bên chi trả giả lập chấp nhận “bản sao giấy hẹn hành chính tự nguyện” làm đơn vị ghi nhận. Việc tên gọi gần giống nhau chưa trả lời được:

- Nội dung hành chính có thực sự tương đương không?
- Quy tắc đó áp dụng cho bên chi trả và phiên bản thỏa thuận nào?
- Một bộ bản sao hành chính được định nghĩa ra sao trong đúng phiên bản nguồn?
- Sự kiện hoàn thành hay yêu cầu đặt trước là căn cứ lấy số lượng?
- Dòng đã được ghi nhận trong một lần xử lý trước chưa?
- Nếu thông tin nguồn bị điều chỉnh, làm sao biết kết quả cũ đã sử dụng quy tắc nào?

Trong mô hình này, ánh xạ tạo ra **ứng viên dòng dữ liệu** để kiểm tra tiếp. Nó không tự xác nhận bên chi trả chấp nhận hồ sơ, không quyết định phần phải thu của người bệnh và không gây ra giao dịch tiền.

## Phân biệt đối tượng trước khi chọn mã

| Đối tượng nghiệp vụ | Vai trò đối với ánh xạ | Điều không được suy ra |
|---|---|---|
| Hồ sơ người bệnh | Giữ định danh giả lập và liên kết lịch sử khi có gộp hồ sơ được phê duyệt | Có hồ sơ không có nghĩa đã phát sinh dịch vụ được ghi nhận |
| Lịch hẹn | Cho biết ý định sử dụng dịch vụ và giúp phát hiện đặt trùng | Lịch hẹn hoặc lần sửa lịch không phải bằng chứng hoàn thành |
| Lượt khám | Là bối cảnh vận hành, nếu dòng nguồn có liên quan | Không tự tạo dòng ánh xạ chỉ vì lượt khám tồn tại |
| Chỉ định/yêu cầu dịch vụ | Chỉ rõ mục nội bộ đã được yêu cầu | Yêu cầu chưa hoàn thành không được lấy làm số lượng đã thực hiện |
| Sự kiện hoàn thành hành chính | Là bằng chứng nguồn cho số bản sao trong ví dụ | Không thay thế được điều kiện quyền lợi của bên chi trả |
| Kết quả và phiên bản kết quả | Khi có liên kết, giúp theo dõi tài liệu nào đã được dùng làm căn cứ | Không diễn giải nội dung chuyên môn hoặc ghi đè phiên bản cũ |
| Dòng đề nghị thanh toán giả lập | Là đầu ra có mã đích, đơn vị đích và liên kết nguồn | Không phải hóa đơn, xác nhận chi trả hoặc biên nhận tiền |

Ví dụ bản sao giấy hẹn hành chính không cần chỉ định lâm sàng hay kết quả chuyên môn. Không tạo các đối tượng đó chỉ để làm đầy bộ dữ liệu. Khi khảo sát luồng nghiệp vụ rộng hơn, BA vẫn phải giữ riêng các khóa liên kết để tránh đồng nhất hồ sơ, lịch hẹn, lượt khám, chỉ định và kết quả.

## Hợp đồng dữ liệu của bản ánh xạ

Một dòng bảng ánh xạ cần nhiều thông tin hơn cặp “mã nguồn → mã đích”. Với ví dụ hành chính, có thể thiết kế các nhóm dữ liệu sau:

| Nhóm | Nội dung cần giữ | Lý do nghiệp vụ |
|---|---|---|
| Định danh quy tắc | Mã bản ánh xạ, phiên bản, trạng thái | Truy lại đúng quy tắc từng được áp dụng |
| Phạm vi áp dụng | Bên chi trả giả lập, phiên bản thỏa thuận, cơ sở/phạm vi tổ chức nếu cần | Tránh dùng bảng đúng mã nhưng sai phạm vi |
| Nguồn | Mã mục nội bộ, phiên bản danh mục, đơn vị bản sao hành chính | Tên hiển thị có thể thay đổi trong khi ý nghĩa nguồn cần ổn định |
| Đích | Mã `MOCK_` của danh mục đích và đơn vị bản sao hành chính | Chỉ rõ kết quả mà bộ kiểm tra nội bộ đang sử dụng |
| Quan hệ tương đương | Giữ nguyên hoặc đổi cách đóng gói bản sao hành chính đã được phê duyệt | Không suy luận hệ số từ chuỗi tên |
| Hiệu lực | Mốc bắt đầu, mốc kết thúc và sự kiện nghiệp vụ làm căn cứ chọn | Tái lập kết quả của dữ liệu lịch sử |
| Giới hạn áp dụng | Trường hợp cho phép và trường hợp cần dừng | Chặn sử dụng quy tắc ngoài ý định phê duyệt |
| Bằng chứng và phê duyệt | Tham chiếu nội bộ tới bản đặc tả, người duyệt, lý do thay đổi | Giải thích được vì sao quy tắc tồn tại |

Ở bộ mô phỏng này, mốc chọn hiệu lực là thời điểm **hoàn thành bản sao hành chính**, được lưu từ nguồn. Đây là giả định của bài tập, không phải quy định chung cho hồ sơ thật. Nếu một dự án chọn mốc khác, mốc đó phải được xác nhận và ghi rõ trước khi xây dựng phép ánh xạ.

Khoảng hiệu lực được quy ước “bao gồm mốc bắt đầu, không bao gồm mốc kết thúc”. Khi thay phiên bản, quy tắc mới bắt đầu đúng tại ranh giới mà quy tắc cũ hết hiệu lực. Với cùng tổ hợp phạm vi và nguồn, hệ thống không được tự chọn một bản bất kỳ khi có các bản được duyệt cùng có hiệu lực chồng nhau.

## Quy tắc chọn bản ánh xạ

Quy trình kiểm tra có thể diễn đạt như sau:

```mermaid
flowchart TD
    A[Dòng nguồn giả lập] --> B{Đúng phạm vi và có bằng chứng nguồn?}
    B -->|Không| X[Giữ chờ làm rõ]
    B -->|Có| C{Loại tham chiếu được phép xử lý?}
    C -->|Tham chiếu lịch sử mờ| O[Giữ nguyên tham chiếu trong sổ nội bộ]
    O --> H[Chờ quy trình chuyên trách, không tạo dòng định lượng]
    C -->|Bản sao hành chính| D[Chọn quy tắc được duyệt và còn hiệu lực]
    D --> E{Có đúng một kết quả phù hợp?}
    E -->|Không| X
    E -->|Có| F[Kiểm tra đơn vị và số bản sao]
    F --> G{Nhất quán và không trùng nguồn?}
    G -->|Không| X
    G -->|Có| I[Tạo ứng viên kèm dấu vết]
    I --> J[Chuyển sang kiểm tra quyền lợi giả lập độc lập]
```

Cần kiểm tra đồng thời mã nguồn, phiên bản nguồn, bên chi trả giả lập, phiên bản thỏa thuận, phạm vi tổ chức và hiệu lực. Không tìm thấy bản phù hợp thì ghi lý do “chưa có ánh xạ được duyệt”. Có nhiều bản phù hợp thì ghi lý do “xung đột ánh xạ”. Cả hai trường hợp đều dừng dòng liên quan; không mượn quy tắc của bên chi trả khác và không lấy bản mới nhất chỉ vì nó vừa được sửa.

Mỗi lần xử lý phải giữ nguyên mã quy tắc và phiên bản đã chọn. Lần chạy lại cùng dữ liệu nguồn và cùng bộ quy tắc đã đóng băng phải tạo cùng kết quả. Một bản ánh xạ mới chỉ áp dụng lại cho dữ liệu cũ thông qua một yêu cầu rà soát riêng, có người phê duyệt và lưu lý do.

## Đơn vị và số lượng: chỉ minh họa bằng bản sao hành chính

### Giữ nguyên đơn vị

Ca độc lập: nguồn ghi nhận đã hoàn thành **4 bản sao giấy hẹn hành chính tự nguyện**. Quy tắc được duyệt giữ nguyên đơn vị “bản sao giấy hẹn hành chính tự nguyện”. Ứng viên đích ghi **4 bản sao giấy hẹn hành chính tự nguyện**.

Không dùng số bản đã yêu cầu hoặc số bản trên lịch hẹn để thay cho số bản thực sự hoàn thành. Không đếm cả bản ghi tạo yêu cầu và bản ghi xác nhận hoàn thành như các dịch vụ khác nhau.

### Đổi cách đóng gói có định nghĩa rõ

Ca độc lập: phiên bản nguồn quy định **mỗi bộ bản sao hành chính gồm 2 bản sao giấy hẹn hành chính tự nguyện**. Nguồn xác nhận hoàn thành **3 bộ bản sao hành chính**. Đích ghi nhận theo bản sao, nên:

```text
Số bản sao hành chính đích
  = Số bộ bản sao hành chính đã hoàn thành
    × Số bản sao hành chính trong mỗi bộ được duyệt

  = 3 bộ bản sao hành chính × 2 bản sao hành chính/bộ bản sao hành chính
  = 6 bản sao hành chính
```

Hệ số này chỉ có ý nghĩa cho cách đóng gói bản sao hành chính đã nêu. Không áp dụng nó cho mục khác, bên chi trả khác, phiên bản khác hoặc tham chiếu lịch sử mờ.

Nếu quy tắc đích cũng ghi nhận theo bộ, không nhân tiếp như thể đích ghi nhận theo bản. Chiều của quan hệ đơn vị phải nằm trong bản ánh xạ; một hệ số không có chiều chưa đủ để kiểm tra.

### Không tự làm tròn hoặc thay dữ liệu thiếu

Ca độc lập: nguồn chỉ xác nhận hoàn thành **3 bản sao hành chính**, còn mục đích là “bộ bản sao hành chính gồm 2 bản sao”. Nếu quy tắc mô phỏng chỉ cho ghi nhận bộ đầy đủ, dòng phải chờ xử lý vì bản sao còn lẻ. Không tự nâng thành **2 bộ bản sao**, cũng không hạ thành **1 bộ bản sao** rồi bỏ mất bản sao còn lại.

Nếu số bản sao hoàn thành chưa có, giữ trạng thái “thiếu bằng chứng số lượng”; không thay bằng số bản sao yêu cầu. Phép quy đổi hợp lệ cũng chưa đủ để cho phép dòng đi tiếp nếu nguồn đang bị hủy, đang có tranh chấp hoặc đã được ghi nhận trước đó.

### Không gộp khác ý nghĩa chỉ vì cùng mã đích

Các dòng nguồn chỉ được tổng hợp khi có quy tắc tổng hợp riêng, cùng ý nghĩa hành chính, cùng đơn vị đích và giữ được liên kết tới từng nguồn. Hai tên nội bộ gần giống nhau chưa chứng minh được điều này.

Ví dụ, “bản sao giấy hẹn hành chính” và “bản sao biên nhận hành chính” không được coi là tương đương chỉ vì một người nhập nhầm cùng mã đích. Cần sửa và phê duyệt bảng ánh xạ thay vì âm thầm gộp rồi để bên chi trả giả lập phân biệt sau.

## Nhánh tham chiếu lịch sử mờ

Nhánh này dùng để giữ ranh giới dữ liệu đối với phần “thuốc” trong tiêu đề. Đầu vào chỉ là **tham chiếu mờ đã được phê duyệt trong lịch sử** cùng tham chiếu tới bằng chứng phê duyệt. Không truy xuất nội dung danh mục qua tham chiếu trong bài thực hành này.

Quy tắc xử lý giới hạn ở:

- Giữ nguyên tham chiếu nguồn và dấu vết phiên bản lịch sử theo quyền được cấp.
- Không tạo mô tả suy đoán từ chuỗi mã hoặc nhãn hiển thị.
- Không đưa tham chiếu qua nhánh quy đổi bản sao hành chính.
- Không phát sinh dòng định lượng hoặc mã đích mới từ tham chiếu.
- Nếu không kiểm chứng được liên kết phê duyệt, ghi “chờ xác minh tham chiếu”; không tự sửa giá trị.
- Dừng tại sổ đối chiếu nội bộ và chuyển yêu cầu tới vai trò chuyên trách đã được quy trình tổ chức xác định, không gửi ra ngoài.

Giữ được tham chiếu lịch sử chỉ chứng minh rằng hệ thống không làm mất liên kết đã có. Nó không chứng minh tính tương đương của danh mục và không tạo quyền đề nghị chi trả. BA cần mô tả rõ giới hạn này để đội xây dựng không biến thao tác bảo toàn dữ liệu thành một quy tắc nghiệp vụ chưa được phê duyệt.

## Sản phẩm mẫu: bộ bản sao giấy hẹn tự nguyện

### Dữ kiện giả lập

Một cơ sở mô phỏng cung cấp bản sao giấy hẹn hành chính theo yêu cầu tự nguyện. Các bản sao không có thông tin sức khỏe. Nhân vật, hồ sơ, lịch hẹn và danh mục bên chi trả đều là dữ liệu giả. Tình huống không ghi giá hoặc thực hiện thu, hoàn hay thanh toán tiền.

| Thành phần | Giá trị trong bộ giả lập nội bộ |
|---|---|
| Hồ sơ giả lập | `MOCK_PERSON_A` |
| Lịch hẹn tham chiếu | `MOCK_APPOINTMENT_A` |
| Yêu cầu bản sao tự nguyện | `MOCK_ADMIN_REQUEST_A` |
| Sự kiện hoàn thành | `MOCK_ADMIN_COMPLETION_A` |
| Mục nguồn | `MOCK_ADMIN_COPY_SET_A` |
| Phiên bản nguồn | `MOCK_SOURCE_RELEASE_A` |
| Bên chi trả giả lập | `MOCK_PAYER_A` |
| Phiên bản thỏa thuận giả lập | `MOCK_AGREEMENT_A` |
| Bản ánh xạ được duyệt | `MOCK_MAP_ADMIN_A`, phiên bản `MOCK_MAP_RELEASE_A` |
| Mục đích | `MOCK_PAYER_ADMIN_COPY_A` |
| Định nghĩa bộ nguồn | Mỗi bộ gồm **2 bản sao giấy hẹn hành chính** |
| Đã hoàn thành | **3 bộ bản sao giấy hẹn hành chính** |
| Đơn vị đích | Bản sao giấy hẹn hành chính |

Giả định của tình huống: bản ánh xạ được duyệt, phù hợp bên chi trả và phiên bản thỏa thuận, có hiệu lực ở sự kiện hoàn thành. Yêu cầu không bị hủy, không có dòng ứng viên hiện hành sử dụng cùng sự kiện hoàn thành và kết quả kiểm tra quyền lợi chưa được thực hiện.

### Lần theo dữ liệu từ nguồn đến ứng viên

**Xác nhận nguồn.** Dòng lấy số lượng từ sự kiện `MOCK_ADMIN_COMPLETION_A`, không từ lịch hẹn. Khóa lịch hẹn chỉ giúp liên kết bối cảnh, không được dùng một mình làm khóa chống trùng vì cùng lịch hẹn có thể có các yêu cầu hành chính khác nhau.

**Chọn bản ánh xạ.** Hệ thống mô phỏng đối chiếu đầy đủ tổ hợp nguồn, phiên bản nguồn, bên chi trả, thỏa thuận và mốc hiệu lực. Bản được chọn là `MOCK_MAP_ADMIN_A` tại `MOCK_MAP_RELEASE_A`. Không dựa vào việc tên hiển thị có từ “bản sao”.

**Kiểm tra phép đổi.** Theo định nghĩa đã duyệt, **3 bộ bản sao hành chính** tương ứng **6 bản sao hành chính**. Cả đơn vị nguồn, đơn vị đích và hệ số đều được giữ trong dấu vết của dòng ứng viên.

**Ghi nhận ứng viên.** Dòng `MOCK_CANDIDATE_A` trỏ tới mục đích `MOCK_PAYER_ADMIN_COPY_A`, ghi **6 bản sao hành chính**, liên kết sự kiện nguồn và bản ánh xạ. Trạng thái ánh xạ là “đã kiểm tra”; trạng thái quyền lợi vẫn là “chưa đánh giá”. Dòng chỉ tồn tại trong kho mô phỏng nội bộ.

**Tách trách nhiệm viện phí.** Bước quyền lợi phải xác định riêng phần bên chi trả chấp nhận, phần cơ sở chịu và phần người bệnh được phép chịu nếu có căn cứ phù hợp. Trong tình huống này các phần đó đều **chưa xác định**, không được suy ra từ số bản sao. Việc bên chi trả giả lập từ chối một dòng cũng không tự chuyển nghĩa vụ sang người bệnh. Không tự sinh khoản thu, khoản hoàn hay bút toán từ kết quả ánh xạ.

### Sản phẩm đầu ra hoàn chỉnh trong sổ mô phỏng

Bảng sau là biên bản ứng viên của chính tình huống trên, không phải cấu trúc thông điệp gửi hồ sơ hoặc mã danh mục thật. Các tên bổ sung cũng chỉ là nhãn trong bộ giả lập nội bộ.

| Trường kiểm soát | Giá trị đã ghi nhận |
|---|---|
| Ứng viên | `MOCK_CANDIDATE_A` |
| Yêu cầu và sự kiện nguồn | `MOCK_ADMIN_REQUEST_A` / `MOCK_ADMIN_COMPLETION_A` |
| Phiên bản bằng chứng hoàn thành | `MOCK_COMPLETION_RELEASE_A`; bản chụp xác nhận hoàn thành 3 bộ bản sao hành chính |
| Mục nguồn và phiên bản danh mục | `MOCK_ADMIN_COPY_SET_A` / `MOCK_SOURCE_RELEASE_A` |
| Phạm vi | `MOCK_PAYER_A` / `MOCK_AGREEMENT_A` / cơ sở giả lập `MOCK_FACILITY_A` |
| Quy tắc đã đóng băng | `MOCK_MAP_ADMIN_A` / `MOCK_MAP_RELEASE_A`; tham chiếu phê duyệt `MOCK_APPROVAL_A` |
| Căn cứ hiệu lực | Mốc hoàn thành lấy từ `MOCK_ADMIN_COMPLETION_A`, nằm trong khoảng hiệu lực đã duyệt |
| Quan hệ đơn vị | Mỗi bộ nguồn gồm 2 bản sao giấy hẹn hành chính; đích ghi nhận theo bản sao |
| Mục đích và kết quả | `MOCK_PAYER_ADMIN_COPY_A`; 6 bản sao giấy hẹn hành chính |
| Trạng thái kiểm tra | Ánh xạ: đã kiểm tra; quyền lợi: chưa đánh giá |
| Trách nhiệm viện phí | Bên chi trả: chưa xác định; cơ sở: chưa xác định; người bệnh: chưa xác định |
| Khóa xử lý và chống trùng | Sự kiện hoàn thành + phiên bản bằng chứng + phạm vi xử lý; chạy lại cùng bản chụp quy tắc trả lại ứng viên hiện có |
| Dấu vết kiểm tra | Nhật ký giả lập `MOCK_AUDIT_A` giữ tác nhân, mốc xử lý, hành động, lý do và các tham chiếu nguồn/quy tắc đã dùng |
| Phạm vi đầu ra | Chỉ sổ mô phỏng nội bộ; không phát sinh thông điệp gửi đi hoặc giao dịch tiền |

Nếu xuất hiện phiên bản bằng chứng hoặc bản ánh xạ khác, không chỉ đổi khóa để tạo thêm ứng viên song song. Cần yêu cầu rà soát có phê duyệt, liên kết với ứng viên cũ và kiểm soát việc thay thế để cùng một nguồn không bị ghi nhận hai lần.

### Vì sao chọn thiết kế này?

1. **Đóng băng cả nguồn và quy tắc:** Chỉ giữ mã quy tắc mà không giữ phiên bản bằng chứng vẫn có thể cho kết quả khác sau khi nguồn được sửa. Biên bản giữ cả hai để giải thích đúng kết quả lịch sử.
2. **Tách định danh hồ sơ khỏi căn cứ chống trùng:** Gộp hồ sơ được duyệt chỉ thay liên kết định danh; sự kiện hoàn thành vẫn là căn cứ nghiệp vụ ổn định. Thiết kế này tránh tạo thêm bản sao đã thực hiện chỉ vì người bệnh có định danh mới.
3. **Tách kết quả ánh xạ khỏi quyền lợi:** Dòng có 6 bản sao hợp lệ về đơn vị chưa cho biết ai chịu phí. Ba phần trách nhiệm giữ “chưa xác định” để không biến lỗi dữ liệu thành khoản phải thu người bệnh.
4. **Giới hạn dữ liệu theo vai trò:** Người rà soát chỉ cần tham chiếu bằng chứng hành chính và nhật ký được cấp quyền. Không mở hồ sơ sức khỏe hoặc tham chiếu lịch sử mờ để giải thích một dòng bản sao.

**Nhánh ngoại lệ đầu-cuối:** Nếu cùng tổ hợp nguồn và phạm vi có thêm một bản ánh xạ được duyệt chồng hiệu lực, bộ kiểm tra ghi “xung đột ánh xạ”, giữ dòng chờ và giao quản trị danh mục điều tra, người duyệt xác nhận cách sửa. Không ghi kết quả định lượng như đã đạt kiểm tra, không suy ra người bệnh phải trả. Sau khi bản sửa được phê duyệt, lần rà soát dùng bản chụp được xác nhận, lưu liên kết xử lý cũ và mới rồi mới tạo hoặc cập nhật phiên bản ứng viên theo kiểm soát thay thế.

### Điều kiện chấp nhận của tình huống

- Ứng viên giữ đúng **6 bản sao hành chính**, không nhầm thành **3 bản sao hành chính** hoặc **6 bộ bản sao hành chính**.
- Có thể truy ngược về sự kiện hoàn thành, yêu cầu bản sao và phiên bản nguồn mà không cần mở hồ sơ người bệnh.
- Chạy lại sự kiện không tạo thêm dòng hiện hành cho cùng phạm vi xử lý. Kết quả cũ được trả lại hoặc lần chạy được ghi là đã xử lý.
- Thay nhãn hiển thị của danh mục không tự làm thay đổi kết quả lịch sử đã lưu.
- Xóa liên kết bằng chứng hoặc tạo xung đột hiệu lực khiến dòng dừng, có lý do cụ thể.
- Không có thông điệp gửi ra ngoài, dữ liệu sức khỏe, số tiền hoặc giao dịch thanh toán.

## Các nhánh ngoại lệ cần khảo sát

| Ngoại lệ | Rủi ro đối với ánh xạ | Cách xử lý trong mô hình học tập |
|---|---|---|
| Đặt lịch trùng rồi hủy một lịch | Đếm yêu cầu hoặc lịch hẹn như dịch vụ đã hoàn thành | Dựa vào sự kiện hoàn thành bản sao; rà soát liên kết các yêu cầu có dấu hiệu trùng; không tự cộng số lượng |
| Gộp hồ sơ người bệnh trùng | Tạo lại dòng vì định danh hiện tại thay đổi | Chỉ gộp khi được người có thẩm quyền phê duyệt; giữ quan hệ định danh cũ và mới cùng nhật ký; khóa chống trùng dựa vào nguồn nghiệp vụ ổn định |
| Hủy dịch vụ hành chính đã được ghi nhận thu tiền trong hệ thống giả lập | Nhầm xóa dòng ánh xạ là đã giải quyết hoàn tiền | Đánh dấu yêu cầu điều chỉnh và giữ dòng lịch sử; chuyển việc đánh giá phần phải hoàn về luồng tài chính được phê duyệt; bài không thực hiện giao dịch |
| Hủy sau khi ứng viên đã được đóng băng | Làm bộ dữ liệu trước đó thay đổi mà không có dấu vết | Tạo phiên bản điều chỉnh liên kết bản trước, tách rõ bản đang chờ duyệt và bản hiện hành; không sửa im lặng |
| Điều chỉnh bản ghi kết quả có liên kết | Dòng cũ mất bằng chứng hoặc sử dụng bản đã được thay thế mà không biết | Giữ chuỗi phiên bản và đánh dấu cần rà soát tác động; không tự thay nội dung hay suy ra thêm dịch vụ |
| Bản ánh xạ hết hiệu lực | Lấy bản hiện tại áp cho dữ liệu lịch sử | Dùng đúng mốc chọn đã công bố; chỉ tái xử lý theo yêu cầu được phê duyệt |
| Bên chi trả giả lập thay đổi | Mang mã đích cũ sang phạm vi mới | Chọn lại bản ánh xạ theo phạm vi mới và giữ lịch sử lựa chọn cũ |
| Dữ liệu nguồn bị điều chỉnh số bản sao | Chạy lại trên đầu vào đã thay đổi nhưng vẫn dùng khóa lần xử lý cũ | Đưa phiên bản nguồn vào khóa xử lý; phiên bản điều chỉnh phải liên kết và thay thế có kiểm soát, không cộng cả bản cũ lẫn bản mới |

Một sự kiện chỉ thay liên kết hồ sơ không đồng nghĩa với một sự kiện hoàn thành mới. Ngược lại, cùng mã mục nguồn nhưng có bằng chứng hoàn thành khác nhau chưa đủ để kết luận trùng. Nếu nghiệp vụ chưa rõ, giữ chờ rà soát thay vì tự xóa hoặc tự gộp.

## Quyền truy cập và phân tách trách nhiệm

| Vai trò giả lập | Quyền cần cho bài toán | Ranh giới |
|---|---|---|
| Quản trị danh mục nội bộ | Đề xuất mục nguồn và định nghĩa bản sao hành chính | Không tự phê duyệt đề xuất của chính mình |
| Người duyệt ánh xạ | Kiểm tra bằng chứng, phạm vi, hiệu lực và quan hệ đơn vị | Không sửa dữ liệu hoàn thành để làm cho ánh xạ khớp |
| Nhân viên hồ sơ đề nghị thanh toán | Xem dòng ứng viên và lý do giữ chờ | Không mở rộng quyền lợi hoặc tự đổi mã đích đã duyệt |
| Vai trò phụ trách quyền lợi | Đánh giá quyền lợi theo quy trình riêng | Không coi “ánh xạ đạt” là “bên chi trả đã chấp nhận” |
| Vai trò tài chính | Đối chiếu trách nhiệm từng bên sau khi có căn cứ hợp lệ | Không dùng bản ánh xạ làm lệnh thu hoặc hoàn tiền |
| Kiểm soát/kiểm toán | Xem bản chụp quy tắc và chuỗi thay đổi cần thiết | Chỉ đọc dữ liệu tối thiểu trong phạm vi được cấp |

Nhật ký tối thiểu giữ tác nhân thực hiện, thời điểm, hành động, lý do, giá trị trước/sau hoặc tham chiếu phiên bản, và liên kết phê duyệt. Người chỉ xử lý ánh xạ bản sao hành chính không cần xem nội dung hồ sơ sức khỏe. Báo cáo lỗi nên dùng khóa giả lập và nguyên nhân, không sao chép thông tin cá nhân vào ô ghi chú.

Đề xuất, phê duyệt, áp dụng và ngừng áp dụng là các hành động riêng. Bản đã được dùng phải còn truy xuất được sau khi ngừng áp dụng, trong phạm vi quyền phù hợp; không xóa bản lịch sử để làm sạch màn hình chọn hiện tại.

## Lỗi thường gặp và cách sửa

**Chỉ lưu mã đích.** Khi kết quả có tranh luận, không giải thích được vì sao mã đó được chọn. Cần giữ nguồn, phạm vi, bản ánh xạ và phiên bản đã dùng.

**Lấy tên hiển thị làm khóa.** Tên dễ được viết lại hoặc rút gọn, làm một nguồn bị ánh xạ sai mục hoặc mất liên kết lịch sử. Dùng định danh ổn định, phiên bản và định nghĩa được phê duyệt; tìm theo tên chỉ hỗ trợ tra cứu.

**Lấy một quy tắc đổi đơn vị làm quy tắc toàn cục.** Phép đổi giữa bộ bản sao và bản sao chỉ đúng cho định nghĩa hành chính đã duyệt; dùng ngoài phạm vi làm sai số bản sao đích dù phép nhân vẫn đúng. Đặt phép đổi trong chính bản ánh xạ có phạm vi, không để ở bảng tiện ích chung rồi áp dụng cho mọi danh mục.

**Tự gán nghĩa vụ cho người bệnh khi chưa có ánh xạ.** Thiếu ánh xạ là vấn đề dữ liệu cần giải quyết, không phải kết luận về quyền lợi hoặc nghĩa vụ thanh toán; gán tự động có thể tạo nghĩa vụ không có căn cứ. Cách sửa: giữ dòng chờ có lý do, giao người quản trị danh mục làm rõ và để riêng cả ba phần trách nhiệm ở trạng thái chưa xác định cho tới khi có căn cứ quyền lợi được phê duyệt.

**Sửa trực tiếp kết quả cũ sau khi đổi danh mục.** Cách này làm mất khả năng tái lập. Tạo thay đổi có phê duyệt, giữ phiên bản cũ và chỉ rõ tác động đến các dòng đã xử lý.

**Coi dữ liệu hủy là dữ liệu chưa từng tồn tại.** Việc hủy cần dấu vết, liên kết điều chỉnh và phân luồng trách nhiệm. Xóa bản ghi có thể làm mất cả bằng chứng chống trùng lẫn căn cứ đối chiếu. Cách sửa: giữ dòng lịch sử, ghi trạng thái hủy và tham chiếu điều chỉnh được duyệt; chuyển đánh giá trách nhiệm tài chính sang vai trò phụ trách thay vì xóa dòng.

## Bài thực hành

Các bài là những ca giả lập độc lập, không cộng dồn số bản sao hoặc kết quả giữa các bài. Chỉ lập sản phẩm phân tích trên giấy hoặc sổ mô phỏng, không truy xuất dữ liệu thật hay gửi hồ sơ ra ngoài.

1. **Bản sao hành chính, mức cơ bản.** Một ca độc lập ghi nhận hoàn thành **4 bộ bản sao giấy hẹn hành chính**, mỗi bộ được định nghĩa có **2 bản sao hành chính**. Danh mục đích ghi nhận theo bản sao; có đúng một bản ánh xạ được duyệt, còn hiệu lực trong đúng phạm vi, nguồn không bị hủy và chưa được ghi nhận trước đó. Hãy xác định kết quả, liệt kê bằng chứng cần có trước khi cho dòng đi tiếp và giải thích vì sao chưa thể kết luận bên nào chịu viện phí. Đầu ra: một dòng ứng viên mô tả số bản sao, nguồn/quy tắc cần lưu và trạng thái quyền lợi.
2. **Xung đột hiệu lực.** Ca độc lập có bằng chứng hoàn thành **2 bản sao giấy hẹn hành chính** và đích giữ nguyên đơn vị. Hai bản ánh xạ đã được duyệt cho cùng nguồn, bên chi trả, thỏa thuận và cơ sở cùng có hiệu lực tại mốc hoàn thành. Hãy viết lý do giữ chờ, nêu những vai trò cần tham gia giải quyết và điều kiện được xử lý lại. Đầu ra: biên bản lỗi có trạng thái, chủ sở hữu và điều kiện đóng lỗi; không chọn bản tùy ý.
3. **Bản sao còn lẻ.** Ca độc lập xác nhận đã hoàn thành **5 bản sao giấy hẹn hành chính**. Đích chỉ nhận bộ đầy đủ, mỗi bộ gồm **2 bản sao hành chính**; quy tắc đã duyệt không cho làm tròn hoặc bỏ bản lẻ. Hãy xác định dòng có được đi tiếp không và viết điều kiện chấp nhận cho cách xử lý. Đầu ra: lý do giữ chờ và một tiêu chí Given–When–Then, không sửa bằng chứng hoàn thành cho vừa đơn vị đích.
4. **Lịch sử và gộp hồ sơ.** Một dòng bản sao hành chính đã được tạo bằng nguồn và bản ánh xạ cũ có phiên bản được lưu. Sau đó hồ sơ người bệnh được gộp theo phê duyệt; danh mục có phiên bản mới nhưng chưa có yêu cầu phê duyệt tái xử lý dòng cũ. Hãy chỉ rõ thông tin nào phải bảo toàn, thông tin nào được liên kết bổ sung và vì sao không chạy lại mọi dòng tự động. Đầu ra: bảng “giữ nguyên / bổ sung / chưa được phép” cùng một quy tắc chống trùng sau gộp.
5. **Thiết kế nhánh tham chiếu và phân quyền.** Sổ nội bộ nhận `MOCK_OPAQUE_REFERENCE_A`, chỉ là tham chiếu lịch sử mờ; nhân viên xử lý bản sao hành chính không có quyền mở nội dung. Liên kết phê duyệt chưa kiểm chứng được. Người quản trị đề nghị đưa tham chiếu vào nhánh bản sao để hệ thống hết báo chờ và coi người bệnh chịu phí nếu không có mã đích. Hãy thiết kế cách từ chối đề nghị đó mà vẫn bảo toàn dấu vết. Đầu ra: bảng quyết định gồm trạng thái, dữ liệu được giữ, hành động bị chặn, vai trò nhận việc và điều kiện kết thúc rà soát. Không bổ sung bất kỳ nội dung nào bên trong tham chiếu.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. **8 bản sao hành chính**, từ 4 bộ đã hoàn thành và định nghĩa 2 bản sao hành chính mỗi bộ. Dòng giữ tham chiếu sự kiện và phiên bản bằng chứng, yêu cầu, nguồn/danh mục, quy tắc/phiên bản, phê duyệt, phạm vi và căn cứ hiệu lực. Chỉ đi tiếp nếu bằng chứng hợp lệ, không hủy, không trùng; quyền lợi vẫn chưa đánh giá, phần bên chi trả/cơ sở/người bệnh đều chưa xác định vì phép đổi đơn vị không xác lập nghĩa vụ viện phí.
2. Trạng thái **giữ chờ, xung đột ánh xạ**; biên bản liên kết hai bản quy tắc và mốc hoàn thành liên quan. Quản trị danh mục điều tra phạm vi/hiệu lực; người duyệt độc lập xác nhận bản sửa, nhân viên hồ sơ theo dõi dòng chờ. Chỉ xử lý lại khi còn đúng một quy tắc được duyệt phù hợp, có liên kết phê duyệt và ghi nhận lần rà soát; không chọn bản mới nhất vì không có căn cứ rằng bản đó đúng.
3. Dòng **chưa được đi tiếp**, lý do “không biểu diễn được bằng bộ đầy đủ theo quy tắc đã duyệt”. Given bằng chứng hoàn thành 5 bản sao và đích chỉ nhận bộ 2 bản sao không cho làm tròn, When kiểm tra đơn vị, Then giữ nguyên bằng chứng, giữ dòng chờ và giao chủ sở hữu quy tắc rà soát; không tạo ứng viên đạt kiểm tra từ số bộ bị nâng hoặc hạ. Cách này bảo toàn bản lẻ thay vì làm mất hoặc tạo thêm bản sao trong sổ.
4. **Giữ nguyên:** sự kiện/phiên bản nguồn, kết quả, bản ánh xạ/phiên bản và bằng chứng phê duyệt từng dùng. **Bổ sung:** liên kết định danh cũ–mới, phê duyệt gộp và nhật ký tác nhân/lý do. **Chưa được phép:** thay quy tắc lịch sử, tạo dịch vụ mới hoặc tái xử lý toàn bộ khi chưa được duyệt. Chống trùng dựa vào sự kiện hoàn thành, phiên bản bằng chứng và phạm vi, không chỉ vào định danh hồ sơ hiện tại; gộp hồ sơ không phải bằng chứng hoàn thành mới.
5. **Trạng thái:** chờ xác minh tham chiếu. **Giữ:** nguyên tham chiếu mờ, liên kết phê duyệt hiện có và nhật ký việc xác minh chưa đạt. **Chặn:** mở nội dung ngoài quyền, diễn giải, chuyển sang nhánh bản sao, tạo dòng định lượng/mã đích và tự gán nghĩa vụ cho người bệnh. **Nhận việc:** vai trò chuyên trách đã được tổ chức chỉ định xác minh liên kết theo quyền; người có thẩm quyền xử lý yêu cầu quyền nếu cần, không tự cấp quyền. **Kết thúc rà soát:** ghi kết quả xác minh và người chịu trách nhiệm; nếu xác minh đạt vẫn chỉ bảo toàn liên kết trong sổ, không tự mở rộng sang quyền đề nghị chi trả. Thiếu mã đích không là căn cứ tạo khoản phải thu.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một cặp tên nguồn–đích giống nhau chưa đủ để khẳng định ánh xạ hợp lệ?
2. Lịch hẹn, yêu cầu dịch vụ và bằng chứng hoàn thành khác nhau thế nào khi xác định số bản sao hành chính?
3. Với quy ước hiệu lực bao gồm đầu, không bao gồm cuối, tại đúng ranh giới thay phiên bản thì bản nào được xét?
4. Vì sao không dùng duy nhất định danh hồ sơ hiện tại làm khóa chống trùng dòng ánh xạ?
5. Một dòng “ánh xạ đã kiểm tra” có đủ để kết luận phần người bệnh phải chịu không? Vì sao?
6. Dấu vết nguồn/phiên bản và nhật ký truy cập giải đáp hai loại câu hỏi khác nhau nào?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Tên hiển thị không xác nhận ý nghĩa, phạm vi bên chi trả, phiên bản hoặc hiệu lực. Cần đối chiếu định danh và định nghĩa được duyệt cùng bằng chứng áp dụng, vì cùng tên vẫn có thể là mục khác.
2. Lịch hẹn thể hiện kế hoạch, yêu cầu thể hiện nội dung được đề nghị, còn bằng chứng hoàn thành xác nhận số bản sao đã thực sự hoàn thành trong ví dụ. Chỉ dùng bằng chứng hoàn thành hợp lệ; dùng kế hoạch hoặc yêu cầu sẽ dễ ghi nhận thừa.
3. Bản cũ đã hết hiệu lực tại ranh giới; bản mới được xét từ mốc bắt đầu nếu các điều kiện khác đều hợp lệ. Quy ước tránh chồng hiệu lực ngay tại điểm tiếp nối; vẫn giữ chờ nếu còn bản được duyệt khác cùng phù hợp.
4. Gộp hồ sơ có thể thay định danh hiện tại nhưng không tạo một lần hoàn thành mới. Dựa vào nguồn nghiệp vụ ổn định và phiên bản/phạm vi giúp tránh ghi nhận trùng mà vẫn giữ được liên kết định danh lịch sử.
5. Không. Trạng thái đó chỉ phản ánh kiểm tra ánh xạ; cần quy trình quyền lợi và căn cứ được phê duyệt để xác định riêng phần bên chi trả, cơ sở và người bệnh. Bên chi trả từ chối cũng không tự chuyển nghĩa vụ sang người bệnh.
6. Dấu vết nguồn/phiên bản trả lời “dòng này được tạo hoặc điều chỉnh từ bằng chứng và quy tắc nào?”. Nhật ký trả lời “ai đã xem hoặc thay đổi gì, khi nào, với kết quả nào?”. Cần cả hai để tái lập kết quả và kiểm tra việc dùng dữ liệu đúng quyền, không dùng một loại thay thế hoàn toàn loại kia.

</details>

## Checklist trước khi xuất bản

- [ ] Bản ánh xạ giữ định danh, phiên bản, nguồn/đích và định nghĩa được duyệt, không chỉ giữ tên hiển thị.
- [ ] Phạm vi có bên chi trả, thỏa thuận, cơ sở và phiên bản nguồn phù hợp; không mượn quy tắc ngoài phạm vi.
- [ ] Mốc chọn hiệu lực đã được công bố; tại mốc hoàn thành chỉ có đúng một bản quy tắc được duyệt phù hợp.
- [ ] Không có hoặc có nhiều bản phù hợp đều làm dòng giữ chờ kèm lý do và chủ sở hữu xử lý.
- [ ] Mọi phép đổi chỉ dùng bản sao hành chính tự nguyện với định nghĩa đơn vị và chiều chuyển đổi rõ ràng.
- [ ] Số bản sao lấy từ bằng chứng hoàn thành hợp lệ; thiếu dữ liệu hoặc bản lẻ không bị tự thay thế hay làm tròn.
- [ ] Ứng viên lưu phiên bản nguồn/quy tắc; chạy lại cùng đầu vào đã đóng băng không tạo thêm dòng hiện hành.
- [ ] Gộp hồ sơ có phê duyệt và liên kết định danh lịch sử, không bị coi là một lần hoàn thành mới.
- [ ] Hủy hoặc điều chỉnh kết quả được giữ chuỗi phiên bản và chuyển rà soát tác động, không xóa hoặc sửa im lặng.
- [ ] Trạng thái quyền lợi và ba phần trách nhiệm viện phí tách khỏi ánh xạ; không tự sinh khoản thu, hoàn hoặc bút toán.
- [ ] Tham chiếu lịch sử mờ chỉ được bảo toàn theo quyền; không mở nội dung hoặc tạo dòng định lượng/mã đích từ nó.
- [ ] Phân tách đề xuất/phê duyệt, giới hạn quyền xem và nhật ký kiểm tra đã có; toàn bộ ví dụ là dữ liệu giả lập nội bộ, không gửi ra ngoài.

## Kết luận

Ánh xạ danh mục trong quy trình đề nghị thanh toán cần giữ được quan hệ giữa ý nghĩa nguồn, phạm vi bên chi trả, hiệu lực, đơn vị và bằng chứng hoàn thành. Với bản sao hành chính, mọi phép đổi phải truy ngược được về định nghĩa đã duyệt. Với tham chiếu lịch sử mờ, chỉ bảo toàn liên kết được phép và dừng trước mọi diễn giải. Kết quả ánh xạ là dữ liệu đầu vào có kiểm soát cho bước tiếp theo, không phải sự chấp nhận chi trả và không tự phát sinh nghĩa vụ hoặc giao dịch tài chính.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây chỉ dùng để đối chiếu khái niệm ánh xạ, nguồn gốc dữ liệu và kiểm toán. Bộ quy tắc trong bài là thiết kế mô phỏng, không phải hồ sơ triển khai FHIR, danh mục chi trả thật hoặc hướng dẫn thực hiện giao dịch; chỉ đọc các phần khái niệm nêu dưới đây.

1. [HL7 FHIR R5 — ConceptMap, Scope and Usage](https://hl7.org/fhir/R5/conceptmap.html): Tra cứu quan hệ khái niệm theo chiều nguồn–đích và ngữ cảnh sử dụng; không mặc định ánh xạ ngược hoặc tương đương chỉ dựa vào tên. Bài không sử dụng mã thực tế hay thao tác dịch mã.
2. [HL7 FHIR R5 — Provenance, Scope and Usage / Boundaries and Relationships](https://hl7.org/fhir/R5/provenance.html): Tra cứu cách mô tả nguồn gốc một phiên bản dữ liệu, hoạt động tạo/sửa và bên tham gia; dùng để đối chiếu nhu cầu giữ liên kết nguồn và phiên bản trong biên bản ứng viên.
3. [HL7 FHIR R5 — AuditEvent, Background and Context](https://hl7.org/fhir/R5/auditevent.html): Tra cứu mục đích nhật ký sự kiện, tác nhân, đối tượng, thời điểm và giới hạn truy cập nhật ký; phân biệt kiểm toán hành động với nguồn gốc hình thành dữ liệu. Không khai thác các ví dụ giao dịch trong nguồn.
