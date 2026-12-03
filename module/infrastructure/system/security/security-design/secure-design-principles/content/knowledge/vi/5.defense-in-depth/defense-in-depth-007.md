# Defense in depth không phải lặp cấu hình

> **Chương:** Defense in depth  
> **Module:** `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`  
> **Phạm vi:** Áp dụng phòng vệ chiều sâu để thiết kế các lớp kiểm soát có giá trị bảo vệ bổ sung, gắn với ranh giới tin cậy, đặc quyền tối thiểu, mặc định an toàn, giảm bề mặt tấn công và hành vi khi lỗi. Trọng tâm là **đánh giá quyết định kiến trúc trước khi triển khai**.

## 1. Vì sao “thêm nhiều lớp” chưa chắc an toàn hơn?

Giả sử một hệ thống có ba nơi cùng cấu hình “chỉ cho phép người dùng đăng nhập”: gateway, API và giao diện. Người thiết kế gọi đó là ba lớp phòng vệ. Tuy nhiên, nếu một người dùng đã đăng nhập gửi yêu cầu đọc tài liệu thuộc tài khoản khác, cả ba nơi có thể cùng cho qua. Chúng kiểm tra **cùng một điều kiện**, bỏ sót **cùng một kiểu truy cập trái phép**.

**Defense in depth (phòng vệ chiều sâu)** là chiến lược bố trí nhiều biện pháp bảo vệ ở các điểm có ý nghĩa trong kiến trúc, để khi một biện pháp không hoạt động hoặc bị vượt qua, các biện pháp còn lại vẫn có thể ngăn chặn, phát hiện, hạn chế hoặc giúp phục hồi sau sự cố. Giá trị của chiến lược nằm ở **sự khác biệt về chức năng, ranh giới và dạng lỗi được bao phủ**, không nằm ở số lượng checkbox, firewall hay câu lệnh cấu hình.

Ví dụ, với tài liệu riêng tư:

- Gateway xác thực **ai đang gọi** và giới hạn lưu lượng.
- Document API kiểm tra **ai được làm gì với tài liệu cụ thể**.
- Kho lưu trữ được cấu hình **riêng tư theo mặc định** và chỉ cấp quyền dịch vụ tối thiểu.
- Khóa mã hóa và quyền giải mã hạn chế tác động nếu một đường truy cập lưu trữ bị lộ.
- Nhật ký kiểm toán và cảnh báo hỗ trợ **phát hiện hành vi bất thường**, còn kế hoạch thu hồi khóa/quyền và phục hồi giúp **giới hạn thời gian ảnh hưởng**.

Các cơ chế trên không giống nhau và cũng không thể thay thế hoàn toàn cho nhau. Phân quyền ở API không thay cho cấu hình kho; cấu hình kho không thay cho kiểm tra quyền của từng tài liệu; mã hóa không sửa được lỗi API tự giải mã rồi trả dữ liệu cho sai người.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt lớp phòng vệ có cơ chế hoặc phạm vi bảo vệ bổ sung với việc lặp lại cùng quy tắc cấu hình.
2. Nhận diện **nguyên nhân lỗi chung** (*common-mode failure*), phụ thuộc dùng chung và đường đi vòng qua lớp kiểm soát.
3. Vẽ các đường tấn công đi qua ranh giới tin cậy và chọn biện pháp ngăn chặn, phát hiện, hạn chế tác động, phục hồi phù hợp.
4. Đánh giá sự phối hợp giữa xác thực, ủy quyền, phân tách mạng, đặc quyền tối thiểu, bảo vệ dữ liệu và giám sát.
5. Đưa ra bộ tiêu chí kiểm chứng cho từng lớp, bao gồm tình huống giả định **một lớp đã thất bại**.

## 2. Thế nào là một lớp bảo vệ có ý nghĩa?

Một lớp bảo vệ có ý nghĩa khi ta mô tả được **rủi ro nó xử lý**, **nơi nó thực thi**, **tài sản nó bảo vệ**, **điều kiện để nó thất bại** và **lớp nào còn tác dụng sau thất bại đó**.

| Tiêu chí | Câu hỏi đánh giá | Dấu hiệu thiết kế tốt |
|---|---|---|
| **Mục tiêu** | Lớp này ngăn, phát hiện hay giới hạn hậu quả của tình huống nào? | Có tình huống lạm dụng và bất biến bảo mật rõ ràng. |
| **Ranh giới** | Lớp nằm trước/sau ranh giới tin cậy nào? | Đặt tại nơi thực sự kiểm soát được luồng dữ liệu hoặc quyền. |
| **Quyền thực thi** | Ai có thể thay đổi, bỏ qua hoặc vô hiệu hóa lớp này? | Quyền quản trị được tách hợp lý, mặc định từ chối. |
| **Độ độc lập** | Lỗi ở lớp A có đồng thời làm hỏng lớp B không? | Các lớp không cùng phụ thuộc hoàn toàn vào một giả định hoặc cấu hình dễ sai. |
| **Tác dụng khi thất bại** | Khi A bị vượt qua, B còn ngăn hoặc giới hạn được gì? | Có kịch bản kiểm thử cụ thể và kết quả kỳ vọng. |
| **Khả năng quan sát** | Làm sao phát hiện lớp hỏng hoặc bị bỏ qua? | Có tín hiệu, cảnh báo, cơ chế kiểm tra liên tục. |
| **Chi phí và vận hành** | Lớp này thêm bao nhiêu độ trễ, công sức, rủi ro cấu hình? | Lợi ích giảm rủi ro rõ hơn chi phí và phức tạp tạo ra. |

**Lớp phòng vệ không bắt buộc phải là một công cụ riêng.** Một ràng buộc truy vấn ở tầng dữ liệu và một kiểm tra quyền ở API có thể cùng tham gia bảo vệ dữ liệu nhưng thất bại theo những cách khác nhau. Ngược lại, hai sản phẩm bảo mật khác nhau vẫn có thể cùng mất tác dụng nếu đều dựa trên một danh sách cho phép sai hoặc cùng được cấu hình mở rộng quyền từ một nơi.

### 2.1. Ba trạng thái dễ bị nhầm

**Trạng thái A — Lặp thao tác:** Hai proxy cùng kiểm tra “có token hợp lệ” theo một cấu hình sao chép. Điều này có thể giúp một proxy chặn khi proxy kia vô tình không thực thi, nhưng **không** chống được việc token đúng người mà người đó không có quyền với dữ liệu. Không thể gọi đây là hai lớp độc lập toàn diện.

**Trạng thái B — Cùng mục tiêu, khác điểm thực thi:** API kiểm tra quyền tải tài liệu; kho riêng tư không chấp nhận truy cập trực tiếp bằng danh tính người dùng. Nếu có URL đối tượng bị lộ, cấu hình kho vẫn có thể hạn chế đường truy cập trực tiếp. Hai lớp đóng góp ở hai ranh giới khác nhau, nhưng còn phải xét liệu API có dùng quyền kho quá rộng để tự trở thành con đường rò rỉ hay không.

**Trạng thái C — Khác mục tiêu, phối hợp:** Gateway giới hạn tần suất yêu cầu; API phân quyền theo đối tượng; dịch vụ nền dùng quyền tối thiểu; hoạt động xuất dữ liệu được ghi nhận để phát hiện truy xuất bất thường. Không lớp nào đơn độc chứng minh hệ thống an toàn, nhưng chúng ngăn hoặc giới hạn nhiều tình huống riêng biệt.

**Kết luận thiết kế:** Việc lặp một kiểm soát có thể là dự phòng hữu ích nếu cách triển khai và đường đi khác nhau; tuy nhiên phải phân tích rõ nó che được lỗi nào, lỗi nào vẫn là nguyên nhân chung. Đừng tự động cộng thêm “một lớp” vào mức độ an toàn chỉ vì có một cấu hình nữa.

## 3. Nhìn từ đường tấn công thay vì danh mục công cụ

Một cách kiểm tra phòng vệ chiều sâu là mô tả **đường đi cần thiết để kẻ tấn công đạt mục tiêu**. Với chức năng tải tài liệu, đường tấn công có thể là: có tài khoản hợp lệ → đoán ID tài liệu của người khác → gọi API tải → truy cập dữ liệu. Gateway xác thực không chặn được đường này vì kẻ tấn công có tài khoản thật. Biện pháp cần đặt ở **kiểm tra quyền theo đối tượng** và ràng buộc truy cập kho.

```mermaid
flowchart LR
    U["Người dùng / kẻ tấn công"] --> G["Gateway: xác thực, giới hạn lưu lượng"]
    G --> A["Document API: ủy quyền theo đối tượng"]
    A --> D["Data access: lọc theo tenant/quyền"]
    D --> S["Kho riêng tư: quyền dịch vụ tối thiểu"]
    S --> K["Dữ liệu cần bảo vệ"]
    A -. "Sự kiện bảo mật" .-> M["Audit / phát hiện"]
    D -. "Sự kiện bất thường" .-> M
    M --> R["Ứng cứu: thu hồi quyền, khóa, cô lập"]
```

Đây là sơ đồ **khái niệm**, không khẳng định rằng mỗi hệ thống đều phải dùng một kho dữ liệu hay dịch vụ ghi log riêng. Quan trọng là làm rõ **mỗi điểm kiểm soát bảo vệ điều kiện nào** và có bị vượt qua qua đường khác không.

### 3.1. Bản đồ đường đi và lớp bảo vệ

| Đường tấn công / thất bại | Lớp có tác dụng chính | Lớp bổ sung có thể giới hạn tác động |
|---|---|---|
| Người chưa xác thực gọi API | Xác thực hợp lệ tại cửa vào/điểm tin cậy | Kho không cho truy cập trực tiếp, giới hạn lưu lượng, ghi nhận thử truy cập |
| Người đã đăng nhập đọc tài liệu của nhóm khác | Ủy quyền **theo đúng tài liệu và ngữ cảnh** | Lọc tenant ở tầng truy xuất dữ liệu; hạn chế quyền của dịch vụ |
| Gateway cấu hình sai và cho truy cập vào dịch vụ nội bộ | Dịch vụ tự kiểm tra danh tính/quyền cần thiết | Network policy, xác thực giữa dịch vụ, kho riêng tư |
| Một worker bị chiếm quyền | Cô lập tiến trình và quyền dịch vụ tối thiểu | Phân đoạn mạng, giới hạn quyền KMS và đối tượng dữ liệu |
| URL lưu trữ bị lộ | Kho không công khai; quyền truy cập đúng phạm vi/thời hạn | Chính sách tải ở API, hạn quyền/thu hồi URL, cảnh báo tải bất thường |
| Thành phần tạo tệp bị lỗi và bỏ qua bước kiểm tra | Trạng thái cách ly, chỉ phát hành khi đủ điều kiện | Quyền kho tách biệt; người dùng không có đường tải trực tiếp từ khu vực cách ly |
| Tải dữ liệu bất thường khó chặn hoàn toàn | Giới hạn quota/số lượng theo nghiệp vụ | Nhật ký, phát hiện tốc độ/trình tự bất thường, khả năng khóa tài khoản và điều tra |

Đặt nhiều biện pháp trên cùng một đường đi có ích nếu các biện pháp **cùng được thực thi trên các đường truy cập có thể xảy ra**. Một lớp chỉ tồn tại ở “đường chuẩn” nhưng có thể bị bỏ qua qua API nội bộ, tác vụ nền, URL trực tiếp hoặc đường quản trị không phải là bảo vệ đủ cho toàn hệ thống.

## 4. Phân biệt trùng lặp cấu hình với phòng vệ thực sự

Xem bốn phương án cho một dịch vụ quản lý tài liệu:

| Phương án | Nhìn bề ngoài | Khi một lỗi xảy ra | Đánh giá |
|---|---|---|---|
| Hai gateway dùng chung quy tắc `allow authenticated` | “Hai lớp xác thực” | Người dùng hợp lệ nhưng không được phép vẫn qua cả hai | Có thể dự phòng sự cố thực thi ở một gateway; **không** bổ sung kiểm tra quyền theo đối tượng |
| Hai WAF cùng nhập một bộ rule | “Hai tường lửa ứng dụng” | Payload mà bộ rule không nhận ra có thể vượt qua cả hai | Có thể có giá trị vận hành, nhưng chịu lỗi chung do bộ rule/giả định chung |
| Gateway xác thực + API kiểm tra `document.read` + kho riêng tư | Ba quyết định ở ba ranh giới | Token hợp lệ không đủ đọc tài liệu khác; URL lộ chưa chắc truy cập được kho | Có bổ sung chức năng và phạm vi bảo vệ rõ |
| Phân quyền API + điều kiện tenant ở truy vấn + audit truy xuất | Ngăn + giới hạn + phát hiện | Nếu API lọt kiểm tra quyền, truy vấn vẫn có cơ hội chặn truy cập chéo; audit hỗ trợ phát hiện | Có giá trị bổ sung, nhưng phải kiểm chứng quyền DB và chất lượng log |

Điểm tinh tế: **khác tên sản phẩm không bảo đảm độc lập**, và **cùng loại kiểm soát không đồng nghĩa vô ích**. Hai tầng kiểm tra quyền có thể có giá trị khi tầng này xác thực quyền nghiệp vụ, tầng kia thực thi ranh giới tenant bằng truy vấn có ràng buộc, miễn là không cùng chấp nhận sai một tuyên bố quyền do client cung cấp.

Ví dụ lặp cấu hình chưa đủ:

```text
Gateway:
    require(valid_access_token)
Service A:
    require(valid_access_token)
Service B:
    require(valid_access_token)

Missing:
    require(canRead(subject, requested_document))
```

Cả ba nơi chỉ xác nhận token. Nếu A gọi B với token của chính dịch vụ hoặc token được chuyển tiếp không kiểm soát, thiết kế còn có thể tạo thêm lỗ hổng “confused deputy”: một thành phần có quyền cao bị lợi dụng để đọc dữ liệu thay cho người không có quyền. Cần xác định rõ **người khởi tạo thao tác**, **danh tính dịch vụ**, **quyền được ủy nhiệm**, **đối tượng** và **điểm bắt buộc kiểm tra quyền**.

## 5. Lỗi chung giữa các lớp: nguyên nhân khiến “ba lớp” cùng sụp đổ

**Common-mode failure** xảy ra khi một nguyên nhân làm nhiều lớp cùng mất tác dụng. Đây là lý do không thể đánh giá phòng vệ chiều sâu chỉ bằng số lượng lớp.

### 5.1. Các nguồn phụ thuộc chung

| Nguồn phụ thuộc chung | Ví dụ | Hậu quả |
|---|---|---|
| **Cùng nguồn cấu hình/chính sách** | Các gateway cùng tải file `allow-all` bị sửa sai | Toàn bộ gateway cho phép cùng lúc |
| **Cùng danh tính hoặc khóa quản trị** | Mọi dịch vụ dùng một service account có quyền đọc mọi tenant | Chiếm một bí mật có thể vượt nhiều vùng |
| **Cùng giả định về dữ liệu** | Nhiều tầng tin `X-User-Id` do client gửi | Giả mạo một header có thể qua nhiều lớp |
| **Cùng điểm thực thi** | Mọi kiểm soát nằm ở gateway, nhưng worker có thể gọi thẳng API | Đường nội bộ không đi qua bất kỳ kiểm soát nào |
| **Cùng đường cập nhật phần mềm** | Cả hai proxy cùng dùng thư viện dễ bị khai thác và cùng phiên bản lỗi | Một kiểu khai thác có thể ảnh hưởng cả hai |
| **Cùng lỗi vận hành** | Một người/tác vụ triển khai tắt log, firewall và kiểm tra quyền để khắc phục sự cố | Sự cố thao tác làm mất nhiều lớp đồng thời |
| **Cùng phụ thuộc khả dụng** | Nhiều bộ lọc dựa vào một PDP; khi PDP lỗi, tất cả mặc định cho qua | Lỗi phụ thuộc biến thành mở quyền toàn hệ thống |

Không cần tuyệt đối tách mọi dịch vụ, công cụ hay chính sách: làm như vậy có thể tăng chi phí, tạo khác biệt chính sách và làm hệ thống khó kiểm toán. Mục tiêu là **xác định các phụ thuộc chung quan trọng**, quyết định mức tách hợp lý, và thiết kế cách ứng xử an toàn khi chúng lỗi.

### 5.2. Vì sao không được “nhân xác suất” tùy tiện?

Giả sử tỷ lệ một lớp bị vượt qua trong một mô hình thử nghiệm là 10%. Không thể tự kết luận hai lớp giống nhau chỉ còn 1% rủi ro. Muốn tính xác suất cả hai cùng bị vượt qua, phải xét tính phụ thuộc:

\[
P(A \cap B)=P(A)\times P(B\mid A).
\]

Trong đó:

- `A`: lớp thứ nhất bị vượt qua.
- `B`: lớp thứ hai bị vượt qua.
- `P(B | A)`: xác suất lớp thứ hai bị vượt qua **khi lớp thứ nhất đã bị vượt qua**.

Chỉ khi có cơ sở giả định **độc lập**, mới có thể dùng `P(B | A) = P(B)`. Hai kiểm soát dựa cùng bug hoặc cùng chính sách sai có thể có `P(B | A)` rất cao. Trong thực tế bảo mật, các xác suất thường khó ước lượng đáng tin, nên phương pháp hữu ích hơn là **liệt kê kịch bản thất bại và kiểm chứng phản ứng từng lớp**.

## 6. Tình huống thực hành: dịch vụ tải tài liệu đa tenant

Một ứng dụng SaaS lưu tài liệu của nhiều tổ chức. Người thuộc tenant A không được đọc tài liệu của tenant B, kể cả khi biết ID. Ứng dụng có gateway, Document API, cơ sở dữ liệu metadata, object storage và worker tạo bản xem trước.

### 6.1. Thiết kế chưa đủ chiều sâu

Đội phát triển tạo hai lớp:

1. Gateway xác thực token đăng nhập.
2. Document API cũng xác thực token bằng cùng thư viện.

Sau đó API đọc dữ liệu bằng truy vấn:

```sql
-- Minh họa đường truy vấn nguy hiểm: chỉ lọc theo ID do người gọi cung cấp.
SELECT id, tenant_id, object_key
FROM documents
WHERE id = :document_id;
```

Nếu người dùng tenant A gửi `document_id` của tenant B, hai lần xác thực đều có thể thành công. Truy vấn vẫn trả metadata của B. Đây là **lỗ hổng phân quyền theo đối tượng (object-level authorization)**, không thể được xử lý bằng cách bổ sung thêm lần xác thực token thứ ba.

### 6.2. Thiết kế bổ sung các điểm kiểm soát khác chức năng

Giả sử nhóm sửa đường truy cập:

1. **Xác thực ranh giới bên ngoài:** gateway kiểm chứng danh tính và chỉ nhận ngữ cảnh đã xác minh; lọc lưu lượng bất thường.
2. **Ủy quyền nghiệp vụ tại API:** dựa trên người gọi, hành động `document.read`, quyền thành viên, trạng thái tài liệu và tenant liên quan. Không tin `tenant_id` do client tự khai là thẩm quyền.
3. **Ràng buộc tenant tại truy xuất dữ liệu:** truy vấn có điều kiện tenant đáng tin và/hoặc cơ chế row-level security được thiết kế phù hợp; không cho đường truy vấn chung bỏ qua điều kiện.
4. **Quyền lưu trữ tối thiểu:** object storage không công khai. Document API chỉ đọc các vùng cần thiết; worker bản xem trước không có quyền phát hành/chỉnh quyền tùy ý.
5. **Kiểm soát đường tải:** URL ký nếu dùng phải có phạm vi, hạn dùng và hành vi thu hồi được đánh giá; không dùng URL lâu vô hạn để bỏ qua phân quyền.
6. **Phát hiện và ứng cứu:** ghi nhận các lần truy cập bị từ chối, tốc độ tải bất thường, truy cập chéo tenant; có phương án thu hồi credential và cô lập worker bị xâm nhập.

Ví dụ truy vấn có điều kiện bổ sung:

```sql
-- Điều kiện tenant phải đến từ ngữ cảnh đã kiểm chứng phía server.
SELECT id, tenant_id, object_key
FROM documents
WHERE id = :document_id
  AND tenant_id = :verified_tenant_id;
```

Truy vấn này **chưa thay thế toàn bộ phân quyền**: trong cùng tenant, hai thành viên có thể vẫn có quyền khác nhau. Nếu quy tắc quyền phức tạp, cần các kiểm soát tương ứng. Cũng cần kiểm chứng rằng truy vấn thực tế luôn nhận đúng tenant và rằng tài khoản DB không thể tùy tiện bỏ qua các chính sách bảo vệ được dự định.

### 6.3. Kiểm tra khi một lớp bị vượt qua

| Giả định sự cố | Tác động có thể xảy ra | Lớp nào còn giúp ích? | Bằng chứng cần kiểm tra |
|---|---|---|---|
| Gateway bị cấu hình cho phép một yêu cầu chưa xác thực | Yêu cầu đi vào Document API | API tự xác minh bằng chứng danh tính/quyền cần thiết; kho vẫn riêng tư | Gửi request trực tiếp qua đường còn truy cập được, xác nhận không thể trả tài liệu |
| Lỗi API bỏ kiểm tra tenant của một endpoint | Người dùng hỏi ID tài liệu tenant khác | Truy vấn có ràng buộc tenant hoặc RLS; giới hạn quyền DB | Test truy cập chéo tenant qua mọi endpoint/worker tương ứng |
| Object key bị lộ qua log | Người khác biết vị trí tệp | Kho riêng tư, quyền dịch vụ và hạn chế URL | Không thể dùng key để truy cập object khi thiếu credential phù hợp |
| Worker tạo thumbnail bị chiếm quyền | Kẻ tấn công dùng danh tính worker | Quyền chỉ đọc/ghi phạm vi thumbnail, phân đoạn mạng, hạn quyền KMS | Thử thao tác đọc tệp gốc ngoài phạm vi và đổi quyền bucket, phải bị từ chối |
| Dịch vụ phân quyền timeout | Quyết định truy cập chưa rõ | Mặc định không trả dữ liệu; quyền lưu trữ không tự mở | Thử `UNKNOWN`, `ERROR`, timeout và cache quá hạn |
| Đường tải bị lạm dụng hàng loạt | Nguy cơ thu thập dữ liệu quá mức | Quota theo chủ thể và tài nguyên, theo dõi phát hiện, giới hạn quyền | Đánh giá rate limit, cảnh báo và phản ứng thu hồi |

Nếu cùng một danh tính dịch vụ có thể bỏ qua cả cơ chế lọc tenant và quyền kho, thì các lớp vẫn có **điểm thất bại chung**. Vì thế cần xét không chỉ đường đi của yêu cầu hợp lệ mà cả tình huống **một dịch vụ bên trong đã bị chiếm quyền**.

## 7. Bốn nhóm biện pháp bổ sung nhau

Phòng vệ chiều sâu bao gồm nhiều hơn “chặn yêu cầu ở nhiều nơi”. Một cách lập luận hữu ích là chia tác dụng của biện pháp thành bốn nhóm:

| Nhóm | Mục tiêu | Ví dụ | Giới hạn |
|---|---|---|---|
| **Ngăn chặn (prevent)** | Không cho hành động trái phép xảy ra | Xác thực, phân quyền theo đối tượng, kiểm tra đầu vào, private bucket | Luôn có khả năng bug, sai chính sách hoặc đường đi vòng |
| **Giới hạn ảnh hưởng (contain)** | Giảm phạm vi tác hại nếu một lớp đã bị vượt qua | Least privilege, phân đoạn mạng, cô lập worker, hạn chế quyền KMS | Không tự sửa được hành động đã được cho phép sai |
| **Phát hiện (detect)** | Nhận biết hành vi hoặc trạng thái bất thường | Audit có ngữ cảnh, cảnh báo xuất dữ liệu, kiểm tra cấu hình lệch | Phát hiện có độ trễ và false positive/false negative |
| **Phục hồi (recover)** | Giảm thời gian và hậu quả của sự cố | Thu hồi credential, rollback cấu hình, khôi phục dữ liệu và đối soát | Cần quy trình thực thi và bằng chứng khả năng khôi phục |

Các nhóm này có thể phối hợp trên một đường tấn công. Ví dụ, nếu bug phân quyền gây truy cập chéo tenant, bộ lọc ở DB có thể ngăn; nếu dữ liệu vẫn bị truy cập, hạn quyền của dịch vụ giúp giảm phạm vi; audit và giám sát giúp phát hiện; khả năng thu hồi quyền hoặc khóa giúp hạn chế thời gian sự cố.

**Phát hiện không thay thế ngăn chặn** khi tài sản yêu cầu bí mật nghiêm ngặt; nó chỉ là một phần chiến lược xử lý thiệt hại còn lại. Tương tự, một lớp mã hóa dữ liệu lưu trữ không thay cho kiểm tra quyền ứng dụng khi ứng dụng được phép giải mã và trả nội dung.

## 8. Ranh giới tin cậy, giả định và đường đi vòng

Điểm yếu thường gặp của kiến trúc “nhiều lớp” là các lớp chỉ nằm trên một đường request do nhóm thiết kế vẽ, trong khi hệ thống thực tế còn đường khác:

- Endpoint quản trị, tác vụ cron, worker và công cụ bảo trì truy cập thẳng service.
- Một hệ thống tích hợp có credential dịch vụ và được phép gọi API vượt gateway công khai.
- URL tải trực tiếp, CDN, backup bucket hoặc bản sao dữ liệu bỏ qua phân quyền tại API.
- Dịch vụ dùng chung token/role quản trị thay vì quyền tương ứng với nhiệm vụ.
- Quy trình khôi phục sự cố tạm tắt WAF, audit hoặc kiểm tra quyền mà không có kiểm soát ngoại lệ.

Hãy hỏi **“nếu lớp A biến mất trong 10 phút, đối tượng nào có thể đi tới tài sản bằng những đường nào?”**. Câu trả lời thường chỉ ra vị trí cần bảo vệ ở tầng tiếp theo.

```mermaid
flowchart TD
    C["Client"] --> GW["Gateway"]
    GW --> API["Application API"]
    JOB["Internal worker"] --> API
    ADMIN["Công cụ quản trị"] --> DB["Kho dữ liệu"]
    API --> DB
    API --> OBJ["Object storage"]
    CDN["CDN / liên kết tải"] --> OBJ
    GW -. "Không bao phủ mọi đường" .-> JOB
    GW -. "Không bao phủ mọi đường" .-> ADMIN
    DB -. "Cần phân quyền tại kho" .-> DATA["Dữ liệu riêng tư"]
    OBJ -. "Cần chính sách object" .-> DATA
```

Sơ đồ trên chỉ ra vấn đề **coverage**. Không phải mọi hệ thống đều có các đường này; nhóm thiết kế cần kiểm kê các đường thực tế trong hệ thống của mình. Việc đặt gateway trước client không tự động bảo vệ mọi đường từ worker, quản trị viên hoặc CDN tới dữ liệu.

### Kiểm tra các giả định cốt lõi

Với từng lớp, ghi ngắn:

```text
Control: Kiểm tra quyền đọc ở Document API
Assumptions:
  - Mọi đường đọc tài liệu đi qua kiểm tra này; hoặc có lớp khác tương đương.
  - Subject và tenant được lấy từ danh tính đã xác thực.
  - Kết quả ALLOW gắn với đúng hành động và đối tượng.
  - Lỗi/UNKNOWN không bị biến thành ALLOW.
  - Dịch vụ nền và đường quản trị không có ngoại lệ quyền không kiểm soát.

If an assumption fails:
  - Kiểm tra xem lớp dữ liệu/đường tải còn bảo vệ được gì.
  - Ghi rủi ro còn lại và bổ sung biện pháp/tiêu chí kiểm thử phù hợp.
```

Điều này giúp biến phòng vệ chiều sâu từ một sơ đồ đẹp thành những **cam kết kỹ thuật có thể kiểm chứng**.

## 9. Khi nào bổ sung lớp lại làm kiến trúc yếu đi?

Thêm lớp cũng tạo chi phí và rủi ro mới:

1. **Cấu hình mâu thuẫn:** Hai bộ phân quyền có quy tắc khác nhau khiến nhóm vận hành “tạm bỏ” một lớp khi phát sinh lỗi nghiệp vụ.
2. **Phụ thuộc vào một cấu hình sai:** Ba hệ thống sao chép cùng `allow-all` cùng thất bại, đồng thời khiến người review tin sai rằng đã có ba lớp độc lập.
3. **Độ trễ lớn và suy giảm khả dụng:** Quá nhiều lần gọi policy service làm timeout; nhóm triển khai thêm fallback cho phép truy cập khi policy lỗi.
4. **Khó xác định nơi chịu trách nhiệm:** API tin gateway đã kiểm tra, gateway tin API xử lý, cuối cùng không nơi nào chịu trách nhiệm phân quyền theo đối tượng.
5. **Ghi log quá mức:** Nhiều tầng lưu token hoặc nội dung riêng tư trong log; hệ thống quan sát trở thành nơi rò rỉ dữ liệu.
6. **Bề mặt tấn công tăng:** Thêm proxy/sidecar, API quản trị, credential hoặc máy chủ mới nhưng không đánh giá chúng như thành phần có thể bị khai thác.

**Thiết kế đúng** là chọn số lớp phù hợp với rủi ro, đảm bảo điểm kiểm soát rõ và giảm chi phí dư thừa. Ví dụ, thay ba lần truy vấn quyền trùng lặp bằng một quyết định ủy quyền có thẩm quyền ở đúng điểm, cộng với ràng buộc tenant ở tầng dữ liệu, có thể vừa dễ kiểm chứng vừa giảm độ trễ. Dù vậy, không được bỏ lớp kiểm soát có ích chỉ vì nhìn thấy vẻ trùng chức năng; cần kiểm thử đường tấn công trước khi quyết định.

## 10. Quy trình review: một lớp thất bại, điều gì xảy ra?

Một buổi review kiến trúc có thể tiến hành theo các bước:

1. **Xác định tài sản và mối đe dọa:** Ví dụ dữ liệu khách hàng, quyền điều khiển hệ thống và bí mật dịch vụ; mô tả hành động trái phép cần ngăn.
2. **Vẽ tất cả đường truy cập:** User, API, worker, quản trị, tích hợp, CDN, kho dữ liệu và đường khôi phục. Đánh dấu ranh giới tin cậy.
3. **Gắn lớp vào đường tấn công:** Với mỗi lớp, mô tả mục tiêu, điểm thực thi, quyền cấu hình, đầu vào tin cậy và trạng thái khi lỗi.
4. **Phân tích lỗi chung:** Tìm chính sách, thư viện, credential, đường quản trị và điểm triển khai được chia sẻ.
5. **Giả định một lớp bị vượt qua:** Điều gì còn chặn hoặc hạn chế tác hại? Biện pháp còn lại có thực sự được gọi trên đường đó không?
6. **Kiểm tra fail secure:** Khi policy service, network, KMS hoặc hệ thống audit lỗi, bất biến bảo mật còn giữ không?
7. **Đo và lựa chọn:** Đánh giá lợi ích giảm rủi ro so với hiệu năng, tính sẵn sàng, độ phức tạp và gánh nặng vận hành.
8. **Chốt bằng chứng:** Tạo yêu cầu kiểm thử, theo dõi và quyết định rủi ro còn lại trước triển khai.

### Bảng đánh giá cho một kiến trúc cụ thể

| Lớp | Chặn/giới hạn gì? | Phụ thuộc quan trọng | Lỗi cần thử | Bằng chứng |
|---|---|---|---|---|
| Gateway | Yêu cầu không xác thực, lưu lượng bất thường | Khóa/token, rule xác thực, cấu hình mạng | Bypass gateway, token sai, rate limit không hoạt động | Request thử trực tiếp, nhật ký từ chối |
| API authorization | Người hợp lệ nhưng không có quyền trên đối tượng | Identity, PDP, metadata | `UNKNOWN`, quyền bị thu hồi, IDOR/BOLA | Kiểm thử chéo người dùng/tenant |
| Data access | Truy cập sai tenant hoặc đối tượng qua truy vấn | Truy vấn, DB role/RLS, ngữ cảnh tenant | Bỏ điều kiện lọc, service account quá quyền | Kiểm tra quyền DB và hành vi truy vấn |
| Storage isolation | Truy cập trực tiếp hoặc công khai ngoài ý muốn | Bucket policy/ACL/IAM, token tải | Object key lộ, bucket bị đổi quyền | Kiểm tra không thể tải trực tiếp bằng danh tính không đủ quyền |
| Worker isolation | Lạm dụng quyền sau khi worker bị chiếm | Service account, mạng, KMS, runtime | Worker thử đọc ngoài phạm vi hoặc đổi policy | Kiểm thử quyền thực tế; mô phỏng xâm nhập có kiểm soát |
| Audit & response | Thiếu nhận biết và kéo dài thời gian ảnh hưởng | Log pipeline, alert rule, quyền ứng cứu | Log lỗi, cảnh báo bị bỏ qua, khóa không thu hồi | Diễn tập truy vết và phục hồi |

Hàng cuối là lớp **phát hiện/ứng cứu**, không chặn ngay mọi hành vi trái phép. Khi review cần phân biệt tác dụng giữa các hàng, tránh ghi “có monitoring” như bằng chứng ngăn chặn trực tiếp.

### 10.1. Kịch bản kiểm chứng cụ thể

Với một API đọc tài liệu riêng tư, kiểm thử trước phát hành nên bao gồm:

- Token hợp lệ của tenant A yêu cầu tài liệu tenant B → không trả dữ liệu; nếu API bị lỗi, lớp truy vấn/kho có còn ngăn không?
- Gateway chặn bị tắt trong môi trường thử có kiểm soát → các endpoint nhạy cảm còn tự xác minh ngữ cảnh cần thiết?
- Một endpoint nội bộ được gọi trực tiếp → không bỏ qua phân quyền chỉ vì “chỉ chạy trong mạng nội bộ”.
- Worker bị cấp một credential của chính nó và thử đọc ngoài thư mục/nhiệm vụ → bị từ chối bởi quyền dịch vụ/kho.
- PDP timeout hoặc trả thiếu dữ liệu → không có đường `ALLOW` mặc định.
- Đường tải CDN hoặc URL tạm hết hạn / bị thu hồi → không thể dùng để truy cập tài nguyên ngoài phạm vi.
- Hệ thống audit chậm hoặc bị ngắt → hành vi đối với các sự kiện bắt buộc có đúng chính sách, có cảnh báo hay không?

Cần kiểm chứng **kết quả bảo mật đầu cuối**, không chỉ test từng rule riêng lẻ. Ví dụ, việc một SQL query đã có điều kiện `tenant_id` chưa chứng minh người dùng không truy cập chéo nếu còn endpoint khác trả nội dung bằng object key.

## 11. Mẫu ADR: tránh lặp cấu hình vô ích

**Bối cảnh:** Document API đang xác thực token ở gateway và trong ứng dụng. Nhóm muốn thêm một reverse proxy thứ ba với cùng danh sách rule để “tăng phòng vệ chiều sâu”, trong khi hệ thống còn nguy cơ đọc tài liệu chéo tenant.

| Mục | Nội dung |
|---|---|
| **Tài sản** | Tài liệu riêng tư và metadata của nhiều tenant |
| **Rủi ro cần giảm** | Người đã xác thực đọc tài liệu của tenant khác; dịch vụ nội bộ quá quyền |
| **Phương án A** | Thêm proxy thứ ba kiểm tra token theo cùng rule hiện tại |
| **Phương án B** | Rà soát và bắt buộc phân quyền theo đối tượng ở API; ràng buộc tenant ở tầng dữ liệu; giới hạn quyền kho và worker |
| **Quyết định** | Ưu tiên B vì xử lý trực tiếp đường tấn công và các điểm thất bại độc lập hơn |
| **Đánh đổi** | B cần thiết kế ngữ cảnh quyền, cập nhật truy vấn và kiểm thử quyền kỹ hơn; A có thể có giá trị riêng nếu cần dự phòng lỗi thực thi xác thực |
| **Giả định** | Ngữ cảnh tenant được lấy từ nguồn đáng tin; mọi đường đọc dữ liệu được kiểm kê |
| **Bằng chứng** | Thử BOLA/IDOR chéo tenant, gọi trực tiếp endpoint, thử credential worker, kiểm tra policy bucket và lỗi PDP |
| **Rủi ro còn lại** | Sai cấu hình hoặc lỗi chung giữa API/DB vẫn có thể xảy ra; cần phát hiện và xem xét quyền quản trị |
| **Theo dõi** | Truy cập bị từ chối, hoạt động tải bất thường, quyền dịch vụ, thay đổi chính sách kho |

Một ADR tốt giải thích **vì sao biện pháp thứ hai bổ sung biện pháp thứ nhất** và **khi biện pháp thứ nhất thất bại, điều gì vẫn được bảo vệ**. Danh sách “đã bật WAF, IAM, TLS và logging” chỉ liệt kê công cụ; nó chưa mô tả một chiến lược phòng vệ chiều sâu.

## 12. Bài tập tình huống

Một nền tảng quản trị nhân sự đang được đánh giá kiến trúc. Nhà phát triển đề xuất:

- Gateway yêu cầu JWT hợp lệ.
- Service nhân sự xác minh lại JWT theo cùng khóa.
- Một reverse proxy khác xác minh JWT lần thứ ba.
- Cơ sở dữ liệu dùng một tài khoản dịch vụ có quyền đọc tất cả bản ghi.
- API `GET /employees/{id}` đọc theo `id` và không kiểm tra quan hệ giữa người gọi với hồ sơ.
- Tất cả nhật ký chỉ ghi HTTP `200` hoặc `500`, không có thông tin quyết định quyền.

Hãy phân tích:

1. Ba lần xác minh JWT giải quyết được đường tấn công nào, và đường tấn công nào vẫn mở?
2. Cần đặt những lớp bảo vệ khác chức năng tại đâu để chống truy cập hồ sơ của người khác?
3. Nếu service nhân sự bị chiếm quyền, quyền DB và hệ thống log hiện tại giới hạn được tác hại đến mức nào?
4. Nếu gateway bị bỏ qua qua một endpoint nội bộ, lớp nào còn thực thi danh tính và quyền?
5. Đề xuất tối thiểu ba ca kiểm thử chứng minh lớp thứ hai **còn hoạt động khi lớp thứ nhất đã hỏng**.

**Gợi ý đáp án:**

- Ba lần xác minh JWT có thể chặn yêu cầu không mang token hợp lệ trên các đường đều đi qua ba lớp; chúng không chứng minh người dùng được đọc bản ghi nhân sự cụ thể.
- Cần kiểm tra phân quyền theo từng hồ sơ và chính sách nghiệp vụ; ràng buộc phạm vi dữ liệu ở tầng truy vấn; giảm quyền DB theo nhiệm vụ, xét quyền truy cập theo tenant/phòng ban; kiểm tra mọi đường đọc khác.
- Service có quyền đọc tất cả bản ghi khiến hậu quả khi bị chiếm quyền rất lớn. Nhật ký chỉ có mã HTTP khó phát hiện việc người dùng hợp lệ đọc quá phạm vi; cần thiết kế sự kiện truy cập phù hợp mà không ghi dữ liệu nhân sự nhạy cảm.
- Khi gateway bị bỏ qua, service vẫn cần xác thực ngữ cảnh tin cậy và thực thi phân quyền. Nếu chỉ dựa trên header danh tính do client gửi thì lớp đó không đủ an toàn.
- Các ca kiểm thử có thể gồm người dùng hợp lệ đọc hồ sơ ngoài phạm vi; credential service đọc bảng ngoài nhiệm vụ; endpoint nội bộ được gọi trực tiếp; policy service lỗi trả `UNKNOWN`; thay đổi quyền rồi kiểm tra cache và phản hồi.

## 13. Checklist: phòng vệ chiều sâu có thực chất không?

- [ ] Đã xác định tài sản và đường tấn công/đường truy cập cần bảo vệ, kể cả đường nội bộ, quản trị và dự phòng?
- [ ] Mỗi lớp có mục tiêu **ngăn, giới hạn, phát hiện hoặc phục hồi** cụ thể?
- [ ] Đã phân biệt xác thực danh tính với phân quyền theo tài nguyên và hành động?
- [ ] Mỗi ranh giới tin cậy có kiểm soát thích hợp; không mặc định tin mạng nội bộ hay header từ client?
- [ ] Có lớp bổ sung bảo vệ dữ liệu khi một API, worker hoặc gateway đã bị vượt qua?
- [ ] Các lớp có đang chia sẻ chính sách, khóa, account, thư viện hoặc đường cấu hình tạo lỗi chung không?
- [ ] Khi phụ thuộc, chính sách hoặc một lớp bảo vệ lỗi, hệ thống giữ được **mặc định an toàn / fail secure**?
- [ ] Quyền dịch vụ, quyền kho và quyền quản trị đã hạn chế theo nhiệm vụ?
- [ ] Đã loại bỏ giao diện, API, cổng, định dạng đầu vào và quyền không cần thiết để giảm bề mặt tấn công?
- [ ] Lớp phát hiện có ghi dữ liệu phù hợp, cảnh báo có thể hành động và không lộ thông tin nhạy cảm?
- [ ] Đã xác minh tác dụng thực tế bằng thử nghiệm **vô hiệu hóa/bỏ qua một lớp trong môi trường có kiểm soát**?
- [ ] Chi phí độ trễ, vận hành, cấu hình và rủi ro còn lại đã được ghi trong quyết định kiến trúc?

**Điểm cần nhớ:** *Defense in depth* không phải là nhân bản cùng một cấu hình ở nhiều chỗ để tăng “số lớp”. Hãy bắt đầu từ tài sản, đường tấn công và ranh giới tin cậy; chọn các biện pháp có khả năng ngăn, giới hạn, phát hiện hoặc phục hồi ở những điểm khác nhau; tìm lỗi chung và kiểm chứng rằng **khi một lớp thất bại, những lớp còn lại vẫn thực sự bảo vệ được điều đã cam kết**.
