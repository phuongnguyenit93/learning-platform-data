# Explicit purpose: Xác định tường minh mục đích xử lý dữ liệu

> **Chương:** Mục đích xử lý  
> **Phạm vi:** Thiết kế chính sách phân loại và tối thiểu hóa dữ liệu cho hệ thống thông tin, từ kiểm kê, gắn nhãn nhạy cảm, thu thập và chia sẻ đến masking, thời hạn lưu giữ, xóa và kiểm soát log, bản sao, dữ liệu thử nghiệm.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **explicit purpose** (mục đích xử lý được xác định rõ ràng, tường minh) và vai trò của nó trong phân loại, tối thiểu hóa và giới hạn sử dụng dữ liệu.
2. Phân biệt **mục đích xử lý**, **căn cứ cho phép xử lý**, **công việc kỹ thuật**, **lợi ích kinh doanh** và **quyền truy cập**.
3. Viết tuyên bố mục đích đủ cụ thể để xác định trường dữ liệu cần thiết, phạm vi người nhận và điều kiện kết thúc xử lý.
4. Xây dựng ma trận `purpose → processing activity → data → recipient → retention` có thể rà soát và kiểm chứng.
5. Nhận biết việc mở rộng hoặc tái sử dụng dữ liệu vượt mục đích ban đầu và thiết kế quy trình đánh giá thay đổi.
6. Liên kết mục đích rõ ràng với API, truy vấn, event, log, analytics, cache, backup và môi trường kiểm thử.

## 1. Explicit purpose là gì?

**Explicit purpose** là mục đích xử lý dữ liệu được **nêu ra cụ thể, dễ hiểu và có thể xác định được phạm vi**, để người thiết kế hệ thống, chủ dữ liệu và người chịu trách nhiệm kiểm soát có thể trả lời: *vì sao dữ liệu được thu thập hoặc sử dụng, cho hoạt động và kết quả nào, khi nào bắt đầu và khi nào hoàn tất?*

Ví dụ:

- Chưa rõ: “Thu thập dữ liệu để nâng cao trải nghiệm.”
- Rõ hơn: “Sử dụng địa chỉ giao hàng mà khách cung cấp để định tuyến và bàn giao kiện hàng của đơn đặt mua sản phẩm vật lý.”
- Chưa rõ: “Dùng thông tin để phục vụ vận hành.”
- Rõ hơn: “Ghi mã yêu cầu, trạng thái xử lý, độ trễ và mã lỗi để phát hiện và khắc phục lỗi kỹ thuật khi cung cấp dịch vụ.”
- Chưa rõ: “Phân tích dữ liệu người dùng.”
- Rõ hơn: “Tổng hợp số đơn hoàn thành theo khu vực và tháng để lập báo cáo năng lực giao hàng.”

Từ “explicit” nhấn mạnh **mục đích phải được biểu đạt rõ ràng**, không chỉ nằm trong suy nghĩ của người triển khai hoặc suy ra từ tên cột. Một mục đích rõ ràng phải giúp **đánh giá được** một trường có cần thu thập, một dịch vụ có cần truy cập, một báo cáo có cần bản ghi chi tiết hay một bản sao có cần tồn tại không.

### 1.1. Mối quan hệ với mục đích cụ thể và giới hạn mục đích

Trong thực hành bảo vệ dữ liệu, ba ý liên quan nhau thường được đánh giá cùng lúc:

| Thuộc tính | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| **Specified (được xác định)** | Hoạt động và kết quả cần đạt là gì? | Giao kiện hàng của đơn đã xác nhận. |
| **Explicit (được diễn đạt tường minh)** | Mục đích có được viết đủ rõ để các bên hiểu và đối chiếu? | Nêu rõ giao hàng, thông tin người nhận, bên vận chuyển và giai đoạn xử lý. |
| **Legitimate (phù hợp căn cứ và quy tắc áp dụng)** | Hoạt động xử lý có đáp ứng yêu cầu pháp lý/chính sách và điều kiện áp dụng? | Phải đánh giá theo bối cảnh và nghĩa vụ liên quan. |

Đặt mục đích rõ ràng **không tự động tạo ra căn cứ hợp pháp** cho việc xử lý. Một mục đích cũng không trở thành hợp lệ chỉ vì được ghi trong tài liệu. Trong các khung pháp lý về bảo vệ dữ liệu, chẳng hạn nguyên tắc giới hạn mục đích, việc dùng dữ liệu về sau có thể cần đánh giá sự tương thích với mục đích ban đầu hoặc một điều kiện/căn cứ phù hợp. Cách đánh giá cụ thể phụ thuộc pháp luật và loại hoạt động, không thể kết luận chỉ từ tên nhãn.

### 1.2. Mục đích là điểm xuất phát của tối thiểu hóa

Không thể biết một tập dữ liệu là **đủ, liên quan và giới hạn ở mức cần thiết** nếu không biết nó phục vụ việc gì.

```text
Mục đích cụ thể
  -> hành động/kết quả phải thực hiện
  -> dữ liệu và mức chi tiết cần thiết
  -> đối tượng được phép sử dụng/nhận dữ liệu
  -> điều kiện giữ và kết thúc sử dụng
  -> kiểm soát kỹ thuật và bằng chứng kiểm chứng
```

Chẳng hạn, hệ thống tính phí giao hàng theo khu vực có thể chỉ cần mã vùng và thông số kiện hàng. Nếu mục đích là bàn giao kiện hàng thực tế, địa chỉ chi tiết hơn có thể cần ở giai đoạn giao hàng. Cùng một dữ liệu có thể phù hợp với mục đích này nhưng vượt quá nhu cầu của mục đích khác.

## 2. Phân biệt mục đích với các khái niệm dễ nhầm

| Khái niệm | Ý nghĩa | Ví dụ | Vì sao không thay được mục đích? |
| --- | --- | --- | --- |
| **Mục đích xử lý** | Kết quả hoặc hoạt động cần đạt nhờ xử lý dữ liệu | Giao đơn hàng đến người nhận | Là căn cứ đánh giá dữ liệu cần dùng |
| **Căn cứ xử lý** | Điều kiện pháp lý/chính sách cho phép hoạt động, tùy khung áp dụng | Nghĩa vụ áp dụng, hợp đồng hoặc điều kiện khác | Có căn cứ chưa chứng minh mọi trường đều cần |
| **Chức năng hệ thống** | Khả năng kỹ thuật của sản phẩm | Endpoint `POST /shipments` | Một endpoint có thể phục vụ nhiều mục đích, mỗi mục đích có phạm vi riêng |
| **Công đoạn kỹ thuật** | Cách phần mềm xử lý | Ghi vào database, tạo event, gọi API | Cách xử lý không nói vì sao cần dữ liệu |
| **Lợi ích kinh doanh** | Mong muốn tổng quát | Tăng trưởng doanh thu, nâng cao chất lượng | Quá rộng để quyết định từng trường dữ liệu |
| **Quyền truy cập** | Ai được phép đọc/ghi tại một thời điểm | Nhân viên hỗ trợ có role `support` | Có quyền không đồng nghĩa mọi thao tác đều cần thiết cho mục đích |
| **Thời hạn lưu giữ** | Giữ dữ liệu đến điều kiện nào | Theo vòng đời đơn và nghĩa vụ liên quan | Là hệ quả thiết kế từ mục đích và yêu cầu lưu, không phải mục đích |
| **Thông báo đến người dùng** | Cách truyền đạt hoạt động xử lý | Nội dung thông báo quyền riêng tư | Phải nhất quán với mục đích và cách hệ thống thực sự vận hành |

Một chức năng có thể có nhiều mục đích cần quản lý riêng. Ví dụ cùng một ứng dụng bán hàng có hoạt động **giao hàng**, **hỗ trợ khiếu nại**, **đối soát giao dịch** và **thống kê nhu cầu theo vùng**. Không thể gộp tất cả thành “xử lý đơn hàng” rồi chuyển mọi thuộc tính tới mọi dịch vụ.

**Sự đồng ý của người dùng (khi được áp dụng)** cũng không thay thế yêu cầu diễn đạt mục đích. Một lựa chọn “tôi đồng ý xử lý dữ liệu để cải thiện dịch vụ” không giải thích chính xác dữ liệu nào, dùng cho hoạt động nào và trong điều kiện gì; cần đánh giá độ cụ thể của từng mục đích và quy định áp dụng.

## 3. Tiêu chí viết mục đích đủ tường minh

Một câu mô tả tốt thường có các thành phần sau:

1. **Hành động/kết quả:** Giao hàng, gửi thông báo trạng thái, phát hiện thanh toán bất thường, tổng hợp báo cáo...
2. **Đối tượng hoặc phạm vi:** Đơn hàng nào, người dùng nào, một phiên hoạt động hay khoảng thời gian nào?
3. **Ngữ cảnh kích hoạt:** Khi người dùng tạo đơn, khi yêu cầu hỗ trợ được mở, khi hệ thống gặp lỗi kỹ thuật...
4. **Dữ liệu cần thiết:** Nhóm thông tin đủ phục vụ hành động và độ chi tiết phù hợp.
5. **Bên sử dụng/nhận:** Dịch vụ nội bộ, nhân sự được phân quyền, đối tác nào khi thực sự cần?
6. **Điều kiện hoàn tất và vòng đời:** Khi nào mục đích kết thúc, cần giữ dữ liệu tiếp vì nghĩa vụ hoặc ngoại lệ hợp lệ nào?
7. **Giới hạn và ngoại lệ:** Những cách dùng không thuộc mục đích, trường hợp cần đánh giá bổ sung.

Không nhất thiết nhồi tất cả chi tiết vào một câu dài. Có thể dùng một **tuyên bố mục đích ngắn** và bảng metadata đi kèm. Điều cốt lõi là các bên có thể đối chiếu tuyên bố với luồng dữ liệu thực tế.

### 3.1. So sánh tuyên bố yếu và mạnh

| Mô tả chưa đủ rõ | Hạn chế | Tuyên bố có thể kiểm tra |
| --- | --- | --- |
| “Để phục vụ khách hàng tốt hơn” | Không rõ dịch vụ hay hành động cụ thể | “Gửi thông báo trạng thái giao hàng đến kênh liên hệ mà người mua đã chọn cho đơn đang xử lý.” |
| “Để phân tích” | Không chỉ ra câu hỏi báo cáo | “Tính số lượng đơn hoàn thành theo tháng và khu vực để hoạch định năng lực giao hàng.” |
| “Để bảo mật” | Có thể bao trùm mọi hình thức theo dõi | “Phát hiện đăng nhập thất bại bất thường để ngăn truy cập trái phép vào tài khoản.” |
| “Để đáp ứng yêu cầu kinh doanh” | Không biết kết quả cần đạt | “Đối chiếu mã giao dịch, số tiền và trạng thái thanh toán nhằm xử lý chênh lệch với nhà cung cấp thanh toán.” |
| “Để phát triển tính năng mới” | Có khả năng hợp thức hóa thu thập trước mục đích | “Thử nghiệm chức năng gợi ý kích thước kiện hàng trên tập dữ liệu tổng hợp, không sử dụng hồ sơ định danh thật nếu không cần.” |
| “Cho các bên thứ ba của chúng tôi” | Không biết bên nào và hành động nào | “Chuyển thông tin giao nhận cần thiết cho đối tác vận chuyển đã được duyệt để giao đơn hàng cụ thể.” |

Nếu một tuyên bố vẫn phù hợp nguyên xi với gần như mọi hoạt động thu thập của doanh nghiệp, nó thường **chưa đủ đặc thù**.

### 3.2. Khuôn mẫu soạn thảo

Có thể dùng mẫu:

> “Khi **[sự kiện/điều kiện]**, **[bộ phận/dịch vụ]** sử dụng **[nhóm dữ liệu và mức chi tiết]** để **[hành động/kết quả]** đối với **[đối tượng/phạm vi]**; chỉ chia sẻ với **[bên nhận cần thiết]**; kết thúc sử dụng khi **[điều kiện]**, trừ những yêu cầu lưu giữ hợp lệ đã được xác định.”

Ví dụ: “Khi người mua xác nhận giao hàng, dịch vụ vận chuyển sử dụng mã tham chiếu đơn, thông tin người nhận và địa chỉ đủ để bàn giao kiện hàng; dữ liệu giao nhận được chuyển tới đối tác đã được phê duyệt cho chuyến giao tương ứng; phạm vi sử dụng được đánh giá lại khi giao hàng kết thúc, có xét các nghĩa vụ lưu trữ liên quan.”

Mẫu trên là gợi ý phân tích kỹ thuật; tuyên bố cung cấp cho cá nhân có dữ liệu phải được viết rõ, phù hợp với ngữ cảnh, chính sách và quy định hiện hành.

## 4. Mục đích ở cấp hệ thống và cấp hoạt động

Một ứng dụng có thể phục vụ nhiều mục đích, mỗi mục đích có **đường dữ liệu** riêng. Không nên chỉ gắn một chuỗi `purpose=operations` trên toàn bộ database.

```mermaid
flowchart TD
    A[Ứng dụng bán hàng] --> P1[Mục đích: tính phí giao hàng]
    A --> P2[Mục đích: giao kiện hàng]
    A --> P3[Mục đích: thông báo trạng thái]
    A --> P4[Mục đích: thống kê theo vùng]
    P1 --> D1[Mã vùng + đặc tính kiện]
    P2 --> D2[Thông tin người nhận + điểm giao]
    P3 --> D3[Mã đơn + trạng thái + kênh được chọn]
    P4 --> D4[Dữ liệu tổng hợp theo vùng/tháng]
```

Đối với từng hoạt động, cần xác định **mức dữ liệu đủ**. Mục đích không nhất thiết trùng với một API, một microservice hay một bảng: cùng một trường có thể tham gia nhiều hoạt động, nhưng việc có mặt ở hoạt động A không tự cho phép chuyển nó sang hoạt động B.

### 4.1. Mã hóa và quản lý danh mục mục đích

Một `purpose catalog` có thể chứa:

| Thuộc tính | Diễn giải |
| --- | --- |
| `purpose_id` | Mã định danh ổn định, chẳng hạn `ORDER_DELIVERY` |
| `purpose_statement` | Mô tả cụ thể bằng ngôn ngữ nghiệp vụ |
| `business_owner` | Người chịu trách nhiệm xác nhận mục đích và phạm vi |
| `processing_activity` | Các hoạt động dùng dữ liệu cho mục đích |
| `data_categories` | Nhóm dữ liệu cần thiết, mức chi tiết |
| `collection_trigger` | Khi nào thu thập hoặc bắt đầu xử lý |
| `allowed_actors` / `recipients` | Chủ thể và hệ thống nhận theo điều kiện |
| `processing_basis_ref` | Tham chiếu kết quả đánh giá căn cứ xử lý phù hợp, nếu có |
| `retention_policy_ref` | Quy tắc vòng đời, mốc bắt đầu và ngoại lệ |
| `classification` | Nhãn nhạy cảm/thuộc tính bảo vệ liên quan |
| `notice_ref` | Liên kết đến mô tả/thông báo cho đối tượng dữ liệu nếu cần |
| `review_event` | Khi nào phải xem lại mục đích |
| `status` / `version` | Duy trì lịch sử thay đổi, tránh chính sách lỗi thời |

Cần ghi nhận **mục đích rõ ràng trước khi quyết định giữ lại trường dữ liệu**. Metadata phát sinh từ quét tự động có thể gợi ý rằng trường đang được dùng trong API nào, nhưng không thể tự kết luận nó được phép dùng cho mọi hành động của API đó.

## 5. Ánh xạ mục đích tới từng trường và từng dòng dữ liệu

Một cách thực hành là lập bảng **mục đích → hoạt động → dữ liệu → người nhận → thời hạn**. Bảng này tạo cầu nối giữa phân loại và tối thiểu hóa.

Giả sử mục đích là `ORDER_DELIVERY`:

| Trường / dữ liệu | Nhu cầu cụ thể | Mức cần thiết | Người nhận và thời điểm |
| --- | --- | --- | --- |
| `order_reference` | Đối chiếu kiện hàng với đơn | Mã tham chiếu đủ để tra cứu có kiểm soát | Dịch vụ vận chuyển khi tạo yêu cầu |
| `recipient_name` | Hỗ trợ bàn giao đúng người | Tên người nhận phù hợp với phương thức giao | Đối tác vận chuyển được duyệt |
| `delivery_address` | Định tuyến tới điểm nhận | Địa chỉ đủ cho tuyến giao thực tế | Chỉ chuyển khi yêu cầu giao hàng được tạo |
| `contact_channel` | Liên hệ khi có trở ngại giao nhận | Chỉ kênh cần thiết theo phương thức giao | Có điều kiện, đúng tác vụ |
| `date_of_birth` | Không phục vụ giao hàng thông thường | Không đọc/không chuyển theo mục đích này | Chỉ xem xét mục đích ngoại lệ riêng khi có căn cứ |
| `purchase_history` | Không cần lịch sử toàn bộ để giao một kiện | Không chuyển | Không dùng làm đầu vào của dịch vụ giao |
| `delivery_status` | Cập nhật người mua | Trạng thái và mốc thời gian phù hợp | Kênh được quyền xem trạng thái |

**Mục đích rõ ràng tạo phép thử:** nếu bỏ một trường, tác vụ có tiếp tục hoàn thành chính xác, an toàn và đáp ứng điều kiện áp dụng không? Nếu có, hãy cân nhắc loại bỏ hoặc thay bằng biểu diễn ít chi tiết hơn. Nếu thiếu trường làm việc giao hàng thất bại, tập dữ liệu chưa **adequate (đủ)**.

Không nên biến trường chỉ cần trong một ngoại lệ thành trường bắt buộc cho tất cả trường hợp. Ví dụ, quy trình giao hàng có yêu cầu kiểm tra độ tuổi trong trường hợp đặc thù nên được đánh giá thành luồng có điều kiện và có kiểm soát riêng.

### 5.1. Một trường có thể có nhiều mục đích, nhưng phải ghi riêng

Ví dụ `customer_email` có thể được dùng cho:

- Gửi xác nhận và trạng thái giao dịch theo dịch vụ đã yêu cầu.
- Phục hồi tài khoản khi người dùng chọn email làm phương thức phục hồi.
- Gửi nội dung tiếp thị nếu việc xử lý đó được phép theo điều kiện áp dụng.

Các mục đích có **căn cứ, phạm vi người nhận, thời gian lưu và kiểm soát** khác nhau. Đừng gộp thành “liên lạc khách hàng” rồi dùng email tùy ý cho các chiến dịch mới. Một mô hình tốt lưu quan hệ **nhiều mục đích với một loại dữ liệu**, có đánh giá riêng cho từng cách xử lý.

## 6. Purpose limitation: Ranh giới sử dụng và tái sử dụng

**Purpose limitation** yêu cầu đánh giá việc dữ liệu được sử dụng trong phạm vi mục đích đã xác định. Khi xuất hiện hoạt động mới, cần xác minh có tương thích với các mục đích ban đầu và điều kiện áp dụng hay phải xác lập mục đích mới cùng căn cứ, thông tin và biện pháp kiểm soát tương ứng.

Ví dụ, địa chỉ giao hàng được lấy để bàn giao kiện hàng. Một nhóm đề nghị dùng địa chỉ nguyên bản để xây mô hình dự đoán thu nhập khách hàng. Dù dữ liệu đã có trong database, cách dùng mới có mục tiêu và tác động khác, cần được xem xét riêng; **việc có sẵn dữ liệu không tự cho phép tái sử dụng**.

Quy trình đánh giá trước khi mở rộng:

1. Mô tả kết quả muốn đạt và lý do nghiệp vụ cụ thể.
2. Xác định các loại dữ liệu, mức chi tiết và số bản ghi dự định dùng.
3. So sánh mục đích mới với mục đích đã ghi nhận; làm rõ mức độ liên quan, kỳ vọng của người có dữ liệu, tác động và các yêu cầu pháp lý/chính sách áp dụng.
4. Xem liệu có thể dùng dữ liệu tổng hợp, giảm định danh, mẫu giả lập hoặc một phép tính tại nguồn thay cho dữ liệu gốc không.
5. Xác định điều kiện xử lý hợp lệ, thông báo và lựa chọn của người dùng nếu cần, cùng biện pháp bảo vệ.
6. Ghi quyết định, chủ sở hữu, thay đổi về nhãn, người nhận, retention và hợp đồng dữ liệu.
7. Chỉ triển khai đường dữ liệu mới khi các điều kiện liên quan được đáp ứng; thiết lập kiểm tra và mốc xem xét lại.

Không được tự động kết luận mọi tái sử dụng đều bị cấm hoặc mọi tái sử dụng nội bộ đều được phép. Sự phù hợp phụ thuộc từng hoàn cảnh; điều quan trọng trong bài học này là **việc đánh giá được thực hiện rõ ràng và có bằng chứng**, không diễn ra ngầm trong mã nguồn.

### 6.1. Thay đổi mục đích khác với thay đổi cách triển khai

Đổi từ REST sang gRPC để gửi cùng một tập dữ liệu cho cùng hoạt động giao hàng có thể chỉ thay đổi kỹ thuật. Nhưng thêm dịch vụ phân tích hành vi với người nhận và đầu ra mới có thể làm thay đổi mục đích hoặc phạm vi sử dụng. Mỗi yêu cầu thay đổi nên kiểm tra:

| Thay đổi | Có cần xem lại purpose không? | Lý do |
| --- | --- | --- |
| Thay thư viện HTTP giữ nguyên phạm vi dữ liệu | Rà soát tác động, thường không tạo mục đích mới | Có thể làm thay đổi log, trace hoặc egress |
| Thêm trường `date_of_birth` vào form giao hàng thường | Có | Phải chứng minh nhu cầu và điều kiện áp dụng |
| Đổi nhà vận chuyển | Có thể cần cập nhật phạm vi người nhận | Đối tác mới là ranh giới chia sẻ mới |
| Tạo báo cáo số đơn tổng hợp theo tháng | Có | Cần mô tả mục đích thống kê và cách giảm chi tiết |
| Bật raw request logging trong production | Có | Dữ liệu được sao chép sang nơi nhận và mục đích khác |
| Tạo snapshot dữ liệu thật cho môi trường test | Có | Tạo hoạt động dùng dữ liệu và bản sao mới |
| Đổi thời hạn lưu ở backup | Có | Tác động đến tính cần thiết và vòng đời |

## 7. Thiết kế thực thi mục đích trong ứng dụng

Mục đích tường minh nên dẫn đến **hợp đồng dữ liệu và quyền truy cập có thể thực thi**, thay vì chỉ được ghi trong tài liệu.

### 7.1. Hạn chế đầu vào theo mục đích

Endpoint tính phí giao hàng theo vùng không nên nhận hồ sơ khách đầy đủ:

```json
{
  "destinationRegion": "VN-HCM",
  "parcel": {
    "weightGrams": 800,
    "sizeClass": "SMALL"
  }
}
```

Backend cần xác định các trường bắt buộc và có điều kiện, từ chối hoặc xử lý rõ ràng các trường thừa, kiểm tra quyền và hạn chế kích thước. Việc ẩn trường khỏi giao diện không ngăn client tự gửi thêm thuộc tính.

### 7.2. Chọn cột theo mục đích

Ví dụ truy vấn lấy dữ liệu cho tính phí:

```sql
SELECT destination_region, parcel_weight_grams, size_class
FROM pending_shipments
WHERE shipment_id = :shipment_id;
```

Trong hệ thống thực, còn phải kiểm tra quyền truy cập theo đơn hàng và phạm vi tenant/người dùng. Không dùng `SELECT *` rồi mặc định chuyển nguyên entity đến mọi service; ngay cả khi sau đó đã cắt bớt trường, dữ liệu không cần có thể bị tải vào bộ nhớ, log hoặc debugger.

Với ORM, ưu tiên DTO/projection theo tác vụ và kiểm tra quan hệ eager/lazy không vô tình tải các đối tượng nhạy cảm.

### 7.3. Payload theo người nhận

```text
ORDER_DELIVERY:
    input: order_reference + recipient_name + delivery_address
    optional: contact_channel only when required by approved delivery mode
    recipient: approved_carrier
    condition: active_delivery_task

DELIVERY_FEE_QUOTE:
    input: destination_region + weight + size_class
    recipient: pricing_service
    prohibited_in_payload: recipient_name, full_address, customer_profile
```

Mô tả trên là **quy tắc thiết kế**, không phải engine áp dụng tự động. Tại runtime cần lớp dựng payload, kiểm soát phân quyền và điểm thực thi chính sách theo điều kiện. Một actor có quyền xem dữ liệu trong một tình huống không mặc nhiên được phép sử dụng nó cho mục đích khác.

## 8. Metadata mục đích và policy-as-code

Có thể lưu mục đích thành metadata versioned để hỗ trợ review và kiểm thử. Ví dụ sau minh họa cấu trúc, **không phải chuẩn cấu hình bắt buộc của một công cụ**:

```yaml
purpose_id: DELIVERY_FEE_QUOTE
version: 1
description: "Tính phí giao hàng theo vùng cho kiện hàng đã chọn"
owner: shipping_product_owner
trigger: customer_requests_quote
input_fields:
  required:
    - destination_region
    - parcel_weight_grams
    - parcel_size_class
  excluded:
    - recipient_name
    - recipient_phone
    - delivery_address
    - date_of_birth
recipients:
  - pricing_service
allowed_outputs:
  - quote_amount
  - quote_reference
  - quote_expiry
data_classification:
  input_level: internal
retention_policy_ref: quote_lifecycle_policy
review_triggers:
  - new_input_field
  - new_recipient
  - new_processing_goal
  - changed_retention_rule
```

Tên nhãn `internal` chỉ là ví dụ; việc gắn nhãn dữ liệu phải thực hiện theo taxonomy và đánh giá thực tế. Số tham chiếu báo giá có thể liên kết với một đơn hàng hoặc một người nên vẫn cần kiểm soát phù hợp.

### 8.1. Kiểm soát theo ngữ cảnh, không chỉ bằng purpose ID

Chỉ thêm header `X-Purpose: DELIVERY_FEE_QUOTE` **không đủ bảo vệ** nếu client có thể tự khai báo mục đích tùy ý.

Một quyết định hợp lệ cần dựa trên nguồn đáng tin cậy:

```text
request -> authentication -> authorization / resource scope
        -> derive permitted purpose from operation + actor + workflow
        -> validate fields and necessary recipients
        -> build minimal DTO
        -> transmit and record restricted audit metadata
```

Một số hệ thống có thể dùng policy engine, attribute-based access control hoặc data catalog. Nhưng enforcement phải được nối vào đường truy vấn, phản hồi, export và event. Thiếu đường thực thi sẽ khiến mục đích chỉ là nhãn mô tả mà không hạn chế được hành vi.

### 8.2. Purpose binding và purpose drift

- **Purpose binding:** gắn dữ liệu hoặc luồng xử lý với mục đích đã duyệt, ở mức đủ để quyết định chính sách.
- **Purpose drift:** dần dần sử dụng một trường cho nhiều hoạt động hơn mà không rà soát lại mục đích, nhãn, người nhận hoặc retention.

Ví dụ, event `OrderCreated` ban đầu chỉ phục vụ hệ thống giao hàng. Sau đó đội phân tích đăng ký consumer và dùng toàn bộ event cho báo cáo hành vi. Chính việc thêm consumer có thể tạo ra nhu cầu đánh giá mới dù schema event không đổi.

## 9. Mục đích qua các ranh giới chia sẻ

Một phần dữ liệu có thể cần ở bước xử lý A nhưng không nên lan sang bước B.

```mermaid
flowchart LR
    U[Người mua] --> A[Đặt hàng]
    A --> B[(Dữ liệu đơn có phân quyền)]
    B --> C[Dịch vụ báo giá: mã vùng]
    B --> D[Dịch vụ giao: thông tin giao nhận]
    B --> E[Thống kê: dữ liệu tổng hợp]
    A --> L[Log: mã tương quan và lỗi]
    D --> P[Đối tác vận chuyển được duyệt]
```

Mỗi nhánh có **mục đích, trường dữ liệu và người nhận** riêng. Khi một nhánh mới được thêm, cần đánh giá: quyền sử dụng, schema, mức chi tiết, chia sẻ tiếp, nơi lưu và thời hạn.

### 9.1. Event, hàng đợi và xử lý bất đồng bộ

Event chỉ mang trạng thái có thể đủ cho tác vụ cập nhật đơn:

```json
{
  "eventType": "ShipmentStatusChanged",
  "orderRef": "ORDER-DEMO-001",
  "status": "DELIVERED",
  "occurredAt": "2026-01-01T10:00:00Z"
}
```

Không thêm tự động địa chỉ, điện thoại hay lịch sử mua hàng “để consumer có thể cần về sau”. Khi consumer thật sự cần giá trị bổ sung, xác định rõ mục đích và quyền truy cập, cân nhắc truy vấn theo yêu cầu thay cho nhân bản lên mọi event.

`orderRef` vẫn có thể là dữ liệu liên kết đến một người, nên phải giới hạn quyền truy cập, số lần retry, dead-letter queue (DLQ) và thời gian lưu.

### 9.2. API và đối tác

Khi chuyển dữ liệu đến một đối tác, mô tả **đối tác nhận cho tác vụ nào**, **đúng tập trường nào**, **chỉ trong trạng thái nào** và **được giữ/chia sẻ tiếp thế nào**. Một bên vận chuyển có thể cần địa chỉ để giao đơn; điều đó không tự cấp quyền dùng địa chỉ cho mục đích tiếp thị của đối tác.

Hợp đồng API, điều kiện xử lý với bên nhận, cơ chế phân quyền và kế hoạch kết thúc chia sẻ nên phù hợp với tuyên bố mục đích.

## 10. Ranh giới mục đích với log, telemetry và xử lý lỗi

Ghi log và trace thường có mục đích vận hành riêng, chẳng hạn **chẩn đoán lỗi**, **phát hiện truy cập bất thường** hoặc **điều tra sự cố**. Mô tả quá rộng “ghi log để debug” không tự chứng minh cần lưu mọi request body.

Với lỗi tạo yêu cầu giao hàng, log có thể chỉ cần:

```json
{
  "event": "shipment.create.failed",
  "correlationId": "CORR-DEMO-017",
  "carrierCode": "CARRIER_A",
  "errorCategory": "TIMEOUT",
  "retryable": true
}
```

Không ghi mặc định `delivery_address`, `recipient_phone`, token xác thực hoặc toàn bộ payload. Cần kiểm tra cả log do reverse proxy, framework, SDK, APM và exception stack message tạo ra. **Masking tại trang xem log là quá muộn** nếu hệ thống đã sao chép giá trị gốc sang các nơi khác.

| Nơi tạo bản sao | Mục đích cần được nêu | Kiểm soát tối thiểu hóa |
| --- | --- | --- |
| Log ứng dụng | Chẩn đoán sự kiện và lỗi | Schema log allowlist, loại PII không cần |
| Trace phân tán | Theo dõi độ trễ và luồng request | Hạn chế baggage/span attribute chứa định danh |
| Metrics | Phát hiện bất thường vận hành | Tránh label chứa email, ID người dùng hoặc dữ liệu nhạy cảm |
| Snapshot phục vụ điều tra | Điều tra sự cố xác định | Quyền được duyệt, giới hạn thời gian và phạm vi, xóa sau khi kết thúc |
| DLQ / retry | Khôi phục tác vụ thất bại | Giảm payload, TTL và kiểm soát replay |
| Audit | Bằng chứng quyết định và truy cập | Mã tài sản, loại hành động, thời điểm; không chép toàn bộ dữ liệu nguồn |

Mục đích chẩn đoán có thể chính đáng trong nhiều hệ thống nhưng vẫn phải xác định dữ liệu **đủ để chẩn đoán**, nơi lưu, người xem và khi nào hết cần.

## 11. Retention và kết thúc mục đích

**Explicit purpose** giúp xác định điều kiện kết thúc xử lý, nhưng không tự đưa ra một thời hạn lưu chung cho tất cả dữ liệu.

Đối với mỗi mục đích, cần phân biệt:

- **Thời gian thực hiện công việc:** ví dụ trong lúc một đơn đang được giao.
- **Nhu cầu theo sau:** hỗ trợ, đối soát, giải quyết tranh chấp hoặc nghĩa vụ lưu giữ được xác định riêng.
- **Thời hạn của từng loại bản sao:** database, cache, log, event, export, warehouse, bản backup và dữ liệu thử nghiệm có thể có vòng đời khác nhau.
- **Cách kết thúc:** xóa, ẩn, tổng hợp hoặc giảm chi tiết theo chính sách và khả năng kỹ thuật; kiểm tra ngoại lệ hợp lệ trước khi thực thi.

Ví dụ, sau khi giao hàng, dữ liệu địa chỉ có thể không còn cần ở một worker vận chuyển, nhưng một bản ghi giao dịch khác có thể có lịch giữ riêng vì mục đích hợp lệ khác. Cần **liên kết rõ mỗi trường/bản sao với nhu cầu lưu**, không tự dùng chung lịch giữ cho mọi nơi.

### 11.1. Một mẫu retention theo mục đích

```text
purpose: ORDER_DELIVERY
start_event: delivery_request_accepted
active_phase_end: shipment_closed
follow_up_need: defined_casework_or_obligation_if_applicable
data_stores: order_store, carrier_payload, cache, logs, backup
on_end:
  - remove unnecessary service copies
  - close access for inactive delivery tasks
  - apply approved retention/deletion schedule per store
  - verify related copies and restore procedures
```

Mô tả này là **khung phân tích**, chưa xác định lịch ngày cụ thể. Chính sách thực tế phải ghi rõ chủ sở hữu, căn cứ và thời hạn. Với backup bất biến, có thể phải sử dụng quy trình hết hạn backup và kiểm soát dữ liệu khi restore; không nên hứa rằng xóa ở bảng chính sẽ lập tức xóa mọi byte khỏi tất cả backup.

## 12. Mục đích xử lý trong môi trường kiểm thử và phát triển

Việc phát triển và kiểm thử có mục đích riêng: xác minh một chức năng hoạt động đúng. Nhu cầu đó **không mặc nhiên đòi hỏi dữ liệu cá nhân thật**.

- **Unit/integration test:** ưu tiên fixture giả lập đủ để bao phủ logic và ca lỗi.
- **Staging:** sử dụng dữ liệu tổng hợp và dữ liệu đã kiểm soát; nếu cần bản sao thực, phải có mục đích, quyền, mức giảm định danh và thời hạn được đánh giá.
- **Performance/load test:** dữ liệu có phân phối thực tế về kích thước và tần suất vẫn có thể được mô phỏng mà không giữ định danh cá nhân.
- **CI/CD artifact và crash dump:** có thể chứa token hoặc dữ liệu đầu vào; hạn chế ghi và lưu theo nhu cầu kiểm thử.
- **Dữ liệu phân tích cho thử nghiệm sản phẩm:** mục đích khác với chạy kiểm thử chức năng, cần đánh giá riêng trước khi dùng dữ liệu có thể liên kết người dùng.

Đổi họ tên thành giá trị giả trong bản copy không tự bảo đảm ẩn danh nếu còn địa chỉ, thời gian, lịch sử giao dịch hoặc các khóa liên kết khác.

## 13. Kiểm kê và gắn nhãn mục đích

Khi kiểm kê dữ liệu, ngoài vị trí vật lý và mức nhạy cảm, nên liên kết **nhãn mục đích**:

| Thuộc tính | Ví dụ | Kiểm tra |
| --- | --- | --- |
| `data_category` | `personal.location.address` | Đúng bản chất dữ liệu? |
| `sensitivity` | `confidential` | Mức bảo vệ phù hợp? |
| `purpose_id` | `ORDER_DELIVERY` | Có mô tả tường minh, chủ sở hữu? |
| `required_for` | `create_shipment` | Nếu không có trường, tác vụ có thất bại? |
| `allowed_recipients` | `shipping_service`, `approved_carrier` | Bên nhận có thực sự cần? |
| `source_system` | `order-service` | Truy được nguồn và đường biến đổi? |
| `retention_policy_ref` | `order_delivery_lifecycle` | Có điều kiện kết thúc và ngoại lệ? |
| `review_state` | `confirmed` | Ai xác nhận, khi nào xem lại? |

Nhãn `purpose_id` nên được quản lý như **metadata kiểm soát**, không chỉ là một chuỗi trong JSON mà bất kỳ client nào cũng có thể tự khai. Việc thay đổi mục đích có thể kích hoạt đánh giá lại nhãn, quyền, các bên nhận và thời gian giữ.

### 13.1. Lineage giúp phát hiện mục đích bị trôi

Nếu `delivery_address` đi từ cơ sở dữ liệu vào API vận chuyển, log và data warehouse, mỗi điểm đến cần được gắn với một hoạt động có lý do. Lineage giúp phát hiện đường mới chưa được xem xét, nhưng công cụ tự động có thể thiếu luồng thủ công, export CSV hoặc SDK ngoài. Do đó kết hợp inventory, hợp đồng, kiểm tra mã nguồn và đối soát với owner.

**Không thấy đường dữ liệu trong catalog không chứng minh là dữ liệu không được truyền.** Cần nêu phạm vi quan sát và lỗ hổng của từng connector.

## 14. Quy trình duyệt và thay đổi mục đích

Một tổ chức có thể xây dựng quy trình ngắn gọn nhưng có thể kiểm chứng:

```mermaid
flowchart TD
    A[Đề xuất mục đích hoặc hoạt động mới] --> B[Mô tả hành động, dữ liệu, người nhận]
    B --> C[Đánh giá cần thiết và biểu diễn ít dữ liệu hơn]
    C --> D[Đánh giá điều kiện xử lý và chính sách áp dụng]
    D --> E{Đủ căn cứ và kiểm soát?}
    E -->|Chưa| F[Sửa yêu cầu hoặc dừng]
    E -->|Có| G[Phê duyệt metadata, quyền, thời hạn]
    G --> H[Triển khai schema, DTO, policy, monitoring]
    H --> I[Kiểm thử đường dữ liệu thành công và lỗi]
    I --> J[Giám sát drift và xem lại khi thay đổi]
```

**Chủ nghiệp vụ** xác nhận kết quả cần đạt và tính cần thiết; **chủ hệ thống** mô tả nơi xử lý, schema, event, log và bản sao; **bảo mật/quyền riêng tư hoặc bộ phận chuyên trách** đánh giá các điều kiện áp dụng theo cơ cấu tổ chức; **đội phát triển/vận hành** đảm bảo chính sách được triển khai và kiểm thử.

Để tránh tạo quy trình giấy tờ không có tác dụng, quyết định cần gắn với một thay đổi cụ thể: `API field`, `DB schema`, consumer event, job export, công cụ quan sát, retention policy hoặc luồng tạo dữ liệu test.

### 14.1. Khi nào phải đánh giá lại?

Nên kích hoạt rà soát khi:

1. Thu thập thêm trường hoặc tăng độ chi tiết đã xử lý.
2. Mở rộng người nhận, đối tác, quyền hoặc khu vực xử lý.
3. Tạo consumer mới của event, report, SDK, data pipeline hoặc log sink.
4. Chuyển dữ liệu production sang dev/test hoặc bên xử lý mới.
5. Kéo dài thời hạn lưu, thay điều kiện xóa hoặc thay đổi backup.
6. Tái sử dụng dữ liệu cho mục tiêu mới như phân tích hành vi, gợi ý sản phẩm hoặc huấn luyện mô hình.
7. Thay đổi điều kiện áp dụng, quy trình nghiệp vụ hoặc thông báo liên quan.

Không phải mọi thay đổi là một mục đích mới, nhưng mỗi thay đổi có thể tác động đến phạm vi thực tế và cần được đánh giá theo mức độ liên quan.

## 15. Kiểm thử khả năng tuân thủ mục đích

Có thể viết kiểm thử hợp đồng để xác minh một tác vụ chỉ đọc, truyền và lưu trường cần thiết.

Ví dụ ở mức yêu cầu kiểm thử:

```text
Given:
  - purpose = DELIVERY_FEE_QUOTE được phép cho thao tác báo giá
  - đơn hàng có cả địa chỉ chi tiết và thông tin khách hàng
When:
  - người dùng được phép yêu cầu báo giá vận chuyển
Then:
  - input gửi sang pricing_service chỉ chứa region + parcel attributes
  - không có recipient_name, phone, date_of_birth, full_address
  - response không phản chiếu dữ liệu không phục vụ báo giá
  - log/trace chỉ chứa metadata chẩn đoán đã duyệt
  - cache chỉ giữ thông tin cần thiết với TTL phù hợp
  - quyền truy cập và phạm vi đơn hàng được kiểm tra ở server
```

Cũng cần kiểm thử đường lỗi, timeout, retry, DLQ và cấu hình debug, bởi các đường này có thể ghi raw payload mà luồng thành công không ghi.

### 15.1. Tiêu chí đánh giá một mục đích đã được hiện thực hóa

| Tiêu chí | Bằng chứng |
| --- | --- |
| Có tuyên bố mục đích cụ thể và owner | Purpose catalog đã duyệt |
| Có danh sách trường cần và lý do từng trường | Ma trận `field → activity → necessity` |
| Có ranh giới người nhận và phạm vi quyền | API contract, policy, kiểm thử authorization |
| Có dữ liệu đủ nhưng không thừa | Kết quả kiểm thử ca thiếu và ca thừa |
| Có kiểm soát dữ liệu phụ ở runtime | Log schema, tracing config, event/queue schema, cache TTL |
| Có điều kiện kết thúc và quy trình vòng đời | Retention policy, job evidence, bản sao và lịch backup |
| Có quản lý thay đổi | Review các trường, nguồn, sink, mục đích và người nhận mới |
| Có thể giải trình việc tái sử dụng | Biên bản đánh giá, điều kiện áp dụng, chủ sở hữu và lịch sử quyết định |

Một chỉ số hữu ích là **tỷ lệ trường dữ liệu được liên kết với ít nhất một mục đích cụ thể đã được duyệt**. Tuy nhiên, chỉ số đẹp không thay cho kiểm tra việc hệ thống có đọc và truyền dữ liệu đúng phạm vi hay không.

## 16. Sai lầm thường gặp

**1. “Có căn cứ xử lý rồi thì thu thập bao nhiêu cũng được.”**  
Căn cứ xử lý và tính cần thiết là những câu hỏi khác nhau. Cần chứng minh từng loại dữ liệu phục vụ hoạt động nào và mức chi tiết bao nhiêu là đủ.

**2. “Mục đích là tăng trưởng hoặc cải thiện trải nghiệm.”**  
Mô tả quá rộng không giúp xác định ranh giới thu thập, người nhận, thời hạn hay kiểm thử. Phân rã thành các kết quả cụ thể.

**3. “Dữ liệu do nhóm tôi thu thập thì các nhóm khác được dùng chung.”**  
Mỗi lần dùng lại cần đánh giá mục đích và điều kiện sử dụng; ranh giới nội bộ vẫn có khác biệt về quyền và nhu cầu.

**4. “Thêm purpose tag ở client là đủ.”**  
Client có thể tự gửi nhãn sai. Mục đích được phép phải suy ra từ tác vụ, quyền, nguồn đáng tin và quy trình đã duyệt.

**5. “Chỉ cần làm rõ mục đích trên trang thông báo.”**  
Nếu ứng dụng vẫn tải mọi cột, ghi toàn bộ request và chuyển dữ liệu cho consumer mới, tuyên bố không phản ánh thực tế. Cần kiểm chứng đường dữ liệu.

**6. “Dữ liệu được mã hóa hoặc đã mask thì việc sử dụng nào cũng ổn.”**  
Mã hóa/masking giảm một số rủi ro nhưng không thay cho nguyên tắc giới hạn mục đích và phạm vi thu thập.

**7. “Mục đích đã kết thúc nghĩa là xóa ngay mọi thứ không cần đánh giá.”**  
Cần xét nghĩa vụ lưu giữ, tác vụ còn mở, tính nhất quán giữa các kho, cache, log, backup và quy trình phục hồi.

**8. “Báo cáo tổng hợp luôn không chứa dữ liệu cá nhân.”**  
Nhóm quá nhỏ hoặc kết hợp nguồn có thể khiến suy đoán danh tính. Đánh giá rủi ro đầu ra thay vì mặc định hạ nhãn.

## 17. Bài tập tình huống có hướng giải

Một ứng dụng quản lý lớp học trực tuyến có hai chức năng: nhắc lịch buổi học và thống kê tỷ lệ tham gia. Nhóm sản phẩm đề xuất thu thập họ tên, email, số điện thoại, ngày sinh, địa chỉ nhà và lịch sử truy cập của mọi học viên. Sau đó nhóm phân tích muốn lấy toàn bộ dữ liệu theo từng người để “nghiên cứu trải nghiệm” và nhóm QA đề nghị sao chép bảng production sang staging.

**Nhiệm vụ:** Viết ít nhất hai mục đích tường minh; phân tích trường nào cần cho mỗi mục đích; đề xuất đường dữ liệu tối giản, giới hạn chia sẻ và chính sách vòng đời.

### Hướng giải tham khảo

**Mục đích A — Nhắc lịch:** “Gửi thời gian và đường dẫn tham dự buổi học tới kênh thông báo người học đã chọn trước buổi học tương ứng.”

Dữ liệu có thể đủ: mã người học hoặc kênh liên hệ đã chọn, mã buổi học, lịch và trạng thái nhắc. Không thể mặc định cần ngày sinh hoặc địa chỉ nhà. Nếu người học nhận thông báo trong ứng dụng, email/số điện thoại có thể không cần cho tác vụ gửi nhắc đó.

**Mục đích B — Thống kê tỷ lệ tham gia:** “Tính tỷ lệ học viên tham dự theo lớp và kỳ báo cáo để đánh giá năng lực tổ chức buổi học.”

Dữ liệu có thể đủ: mã lớp, trạng thái tham dự và số lượng theo kỳ; có thể tổng hợp tại nguồn trước khi chuyển tới báo cáo. Nếu cần loại trừ đếm trùng, chỉ dùng định danh nội bộ trong phạm vi tính toán rồi xuất kết quả tổng hợp phù hợp. Kiểm tra nhóm nhỏ và nguy cơ liên kết ngược.

**Yêu cầu “nghiên cứu trải nghiệm”:** Chưa tường minh. Cần chỉ ra câu hỏi, chỉ số, trường dữ liệu và điều kiện sử dụng cụ thể. Không xuất lịch sử duyệt web hoặc hồ sơ cá nhân đầy đủ chỉ dựa trên mô tả chung đó.

**Môi trường staging:** Mục đích kiểm thử không tự cho phép sao chép production. Dùng dữ liệu giả lập hoặc tổng hợp đủ bao phủ ca nghiệp vụ. Nếu dữ liệu thật thực sự cần, phải có đánh giá riêng về mục đích, phạm vi, bảo vệ và thời hạn.

| Luồng | Tập dữ liệu đề xuất | Người nhận | Điều kiện vòng đời |
| --- | --- | --- | --- |
| Nhắc lịch | Kênh thông báo đã chọn + thông tin buổi học | Notification service | Theo lịch nhắc và các nhu cầu lưu phù hợp |
| Tính tỷ lệ | Mã lớp/kỳ + số tham gia/đăng ký | Analytics service | Lưu mức tổng hợp theo lịch được duyệt |
| QA | Dữ liệu giả mô phỏng học viên/buổi học | Môi trường test được kiểm soát | Xóa theo vòng đời test |
| Điều tra lỗi | Correlation ID + mã lỗi + trạng thái | Log/observability được phân quyền | Theo chính sách log |

### Câu hỏi tự kiểm tra

1. Vì sao “cải thiện dịch vụ” thường không đủ để xác định một trường dữ liệu có cần thiết?
2. Một email có thể phục vụ nhiều mục đích không? Cần quản lý chúng ra sao?
3. Điểm khác nhau giữa `purpose_id` và `role` trong quyết định truy cập là gì?
4. Nếu bên vận chuyển cần địa chỉ giao hàng, dịch vụ báo giá theo vùng có được tự lấy cùng địa chỉ không?
5. Cần xem xét điều gì trước khi dùng dữ liệu thu thập cho giao hàng để phục vụ một mô hình phân tích mới?
6. Mục đích “khắc phục sự cố” có cho phép ghi nguyên request/response vào log vĩnh viễn không?
7. Khi mục đích kết thúc nhưng một bản sao backup chưa tới hạn xóa, phải giải thích và kiểm soát ra sao?

## 18. Ghi nhớ

**Explicit purpose** là một tuyên bố mục đích xử lý **rõ ràng, cụ thể, có chủ sở hữu và có thể đối chiếu với các hoạt động thực tế**. Nó là nền tảng để xác định dữ liệu nào *đủ và liên quan*, dữ liệu nào cần loại khỏi biểu mẫu, truy vấn, API, event, log, bản sao, dữ liệu test và thời hạn lưu.

Việc ghi mục đích trong catalog chỉ là bước đầu. Để thực hiện phân loại và tối thiểu hóa dữ liệu, cần **ánh xạ mục đích đến trường dữ liệu, người nhận, trạng thái xử lý và vòng đời; áp dụng ranh giới vào code và hệ thống; đánh giá lại khi mục đích thay đổi; kiểm chứng với bằng chứng vận hành**. Một mục đích được viết rõ nhưng không có cơ chế kiểm soát thực tế vẫn để lại nguy cơ dùng dữ liệu vượt phạm vi đã xác định.

