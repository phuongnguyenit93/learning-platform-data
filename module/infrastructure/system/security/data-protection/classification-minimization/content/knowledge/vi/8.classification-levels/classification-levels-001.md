# Public — mức phân loại dữ liệu công khai

**Public** là mức phân loại dành cho thông tin mà tổ chức **được phép và đã quyết định công bố rộng rãi** cho công chúng, hoặc có chính sách cho phép chia sẻ công khai theo phạm vi và mục đích xác định. Trong một mô hình phân loại dữ liệu nội bộ, Public thường là mức **ít yêu cầu bảo mật thông tin khỏi người đọc nhất**, nhưng không đồng nghĩa với việc nội dung được phép sửa tùy ý, có thể phát tán vô điều kiện, hoặc không còn rủi ro.

Bài thuộc chương **Phân loại mức độ** của module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`. Ở đây, việc gắn nhãn Public gắn trực tiếp với **kiểm kê dữ liệu**, **phân loại nhạy cảm**, **xác định mục đích**, **tối thiểu hóa trường dữ liệu được công bố**, **masking**, **giới hạn chia sẻ**, **retention**, **xóa/gỡ dữ liệu** và kiểm soát các bản sao ở **log, backup, CDN và môi trường kiểm thử**.

> **Quy ước:** Public là một **nhãn ví dụ trong chính sách phân loại của tổ chức**, không phải một trạng thái pháp lý phổ quát. Tên lớp, tiêu chí và quyền phê duyệt phải theo chính sách của tổ chức. Một thông tin nhìn thấy công khai trên Internet chưa chắc tổ chức có quyền thu thập, tái sử dụng hoặc tái công bố.

## 1. Public có nghĩa gì trong mô hình phân loại?

Phân loại dữ liệu thường dựa trên hậu quả nếu thông tin bị tiết lộ, bị thay đổi hoặc không thể truy cập. Với Public, tổ chức chấp nhận rằng **người không được xác thực có thể đọc bản thông tin đã được phê duyệt công bố**.

Ví dụ về tài sản có thể được phân loại Public **sau khi được phê duyệt**:

- Trang giới thiệu sản phẩm đã phát hành, giá niêm yết dành cho công chúng và điều kiện mua công khai.
- Tài liệu API công cộng đã xuất bản, hướng dẫn sử dụng hoặc bài viết kỹ thuật đã được review.
- Thông cáo báo chí đã phát hành, thông tin liên hệ công khai do tổ chức ủy quyền công bố.
- Bộ dữ liệu thống kê tổng hợp đã được đánh giá để tránh tiết lộ dữ liệu cá nhân, bí mật kinh doanh hoặc nhóm quá nhỏ.
- Chính sách bảo mật, điều khoản dịch vụ, lịch bảo trì công khai và hồ sơ phiên bản phần mềm được công bố chính thức.

**Chưa thể gắn Public chỉ vì thông tin trông “vô hại”.** Bản nháp thông cáo chưa phát hành, bảng giá sẽ áp dụng tuần tới, danh sách khách hàng, chi phí nhập hàng, cấu hình hạ tầng, khóa API và log người dùng đều cần đánh giá riêng.

### Public vẫn có ba thuộc tính bảo vệ

| Thuộc tính bảo mật | Nhu cầu đối với nội dung Public | Ví dụ tác động khi thiếu kiểm soát |
| --- | --- | --- |
| **Confidentiality — tính bí mật** | Thường không cần ngăn người đọc đã được phép nhận bản công bố. | Nội dung bị xuất bản quá sớm hoặc kèm trường chưa phê duyệt có thể gây lộ lọt dù trang được gắn Public. |
| **Integrity — tính toàn vẹn** | **Rất quan trọng:** chỉ người có thẩm quyền được sửa, xuất bản, thay thế hoặc rút nội dung. | Kẻ tấn công sửa giá, đường dẫn tải, hướng dẫn cài đặt hoặc thông tin liên hệ trên website. |
| **Availability — tính sẵn sàng** | Phụ thuộc mức độ quan trọng của kênh công bố và cam kết dịch vụ. | Trang hướng dẫn khắc phục sự cố hoặc API công khai ngừng hoạt động khi người dùng đang cần. |

Do đó, “Public” chủ yếu nói về **quyền được đọc bản đã công bố**. Nó không phải nhãn “khỏi cần bảo mật”, và cũng không cho phép mọi nhân viên xuất bản nội dung.

## 2. Phân biệt Public với các mức phân loại khác

Tên và số mức phân loại có thể khác theo tổ chức. Bảng sau sử dụng mô hình **minh họa** gồm Public, Internal, Confidential và Restricted.

| Mức minh họa | Đối tượng được đọc | Ví dụ thường gặp | Điều kiện chia sẻ |
| --- | --- | --- | --- |
| **Public** | Công chúng, theo phạm vi công bố đã duyệt. | Trang sản phẩm, thông cáo đã phát hành. | Đúng phiên bản, mục đích, thời điểm và kênh công bố được phép. |
| **Internal** | Nhân sự hoặc hệ thống trong tổ chức có nhu cầu công việc. | Quy trình xử lý nội bộ, lịch trực chưa công bố. | Giới hạn nội bộ; mở rộng phải được đánh giá. |
| **Confidential** | Nhóm được ủy quyền theo nhiệm vụ. | Hợp đồng chưa công khai, báo giá đối tác, hồ sơ khách hàng. | Phân quyền rõ, kiểm soát chia sẻ, bảo vệ khi lưu/truyền. |
| **Restricted** | Nhóm rất hạn chế theo chính sách. | Khóa bí mật, dữ liệu nhạy cảm có tác động cao, thông tin bảo mật đặc biệt. | Kiểm soát nghiêm ngặt, truy cập tối thiểu và giám sát phù hợp. |

**Không được suy mức từ tên bảng hoặc nơi lưu.** Một cơ sở dữ liệu sản phẩm có thể chứa cả **mô tả sản phẩm Public**, **giá vốn Confidential**, **mã định danh nội bộ** và **bản nháp giá chưa phát hành**. Đánh giá phải xét **trường, bản ghi, trạng thái phát hành và luồng sử dụng**, không mặc nhiên gắn một nhãn cho toàn bộ đối tượng.

Một tài liệu cũng có thể đổi trạng thái theo thời điểm: thông cáo **trước giờ phát hành** chưa phải Public; **sau phê duyệt và công bố** thì bản công bố có thể là Public. Hồ sơ chỉnh sửa, nhận xét nội bộ và tài liệu chứng minh nguồn vẫn có thể giữ mức khác.

## 3. Tiêu chí để một tập thông tin được gắn nhãn Public

Việc chọn Public phải trả lời được những câu hỏi sau:

1. **Quyền công bố:** Tổ chức có quyền xuất bản hoặc chia sẻ thông tin này không? Có ràng buộc bản quyền, hợp đồng, bí mật thương mại hoặc pháp luật nào không?
2. **Thẩm quyền quyết định:** Data owner hoặc bên được ủy quyền đã phê duyệt đúng tập thông tin và phiên bản chưa?
3. **Mục đích rõ ràng:** Người đọc công khai cần biết gì? Có trường nào chỉ phục vụ vận hành nội bộ không?
4. **Không lộ dữ liệu bị giới hạn:** Nội dung, metadata, hình ảnh, tài liệu đính kèm, lịch sử sửa đổi hay thuộc tính ẩn có chứa thông tin cá nhân, bí mật hoặc dữ liệu chưa công bố không?
5. **Rủi ro kết hợp:** Khi kết hợp nội dung với nguồn công khai khác, có thể suy ra danh tính, vị trí nhạy cảm, doanh thu chưa công bố hoặc dữ liệu cần bảo vệ không?
6. **Độ chính xác và ngữ cảnh:** Nội dung có đúng phiên bản, còn hiệu lực và không gây hiểu nhầm khi tách khỏi bối cảnh không?
7. **Phạm vi phân phối:** Website, API, tài liệu tải xuống, CDN hoặc kho dữ liệu công khai nào được phép chứa bản này?
8. **Quản lý sau công bố:** Ai cập nhật, sửa sai, thay thế hoặc gỡ nội dung nếu điều kiện thay đổi?

Nếu một tiêu chí chưa có bằng chứng, **không vội gắn Public**. Giữ mức kiểm soát hiện tại và gửi chủ sở hữu dữ liệu đánh giá, thay vì dùng Public làm nhãn mặc định cho dữ liệu chưa biết.

### Không nhầm các khái niệm dễ giống nhau

| Khái niệm | Có tự đồng nghĩa Public không? | Lý do |
| --- | --- | --- |
| Dữ liệu xuất hiện trên website | **Không** | Có thể bị đưa lên nhầm, rò rỉ, chưa được ủy quyền hoặc chỉ dành cho người đăng nhập. |
| Dữ liệu không có tên người | **Không** | ID, vị trí, tổ hợp thuộc tính và nhóm nhỏ vẫn có thể nhận diện cá nhân. |
| Dữ liệu đã mã hóa | **Không** | Mã hóa là biện pháp bảo vệ, không chứng minh quyền công bố. |
| Dữ liệu đã masking | **Không** | Các trường còn lại, metadata hoặc giá trị bị che có thể vẫn nhạy cảm. |
| Tài liệu có liên kết “unlisted” | **Không** | Khó đoán URL hoặc không hiện trên công cụ tìm kiếm không phải cơ chế phân quyền. |
| Dữ liệu open data được cấp phép sử dụng | **Có thể** | Phải kiểm tra giấy phép, giới hạn tái sử dụng, tính đúng đắn và yêu cầu dữ liệu cá nhân. |
| Nội dung được phê duyệt công bố công khai | **Thường có thể** | Nhãn áp dụng cho đúng phạm vi/phiên bản đã được phê duyệt; không kéo theo bản nháp và dữ liệu liên quan. |

## 4. Public và data minimization có quan hệ ra sao?

Đã xác định mục đích **công bố** thì tiếp tục hỏi: “**Công chúng cần nhận những trường nào để đạt mục đích đó?**”. Đối với dữ liệu Public, minimization là quyết định ngay trước ranh giới xuất bản.

Một trang sản phẩm có thể cần **tên, mô tả, hình ảnh, giá bán, tình trạng còn hàng dạng công khai**. Nó có thể không cần **giá vốn, kho cụ thể, email nhà cung cấp, lịch sử thay đổi giá nội bộ hoặc ID của khách đã mua**.

| Dữ liệu nguồn | Có cần ở giao diện sản phẩm công khai? | Quyết định ví dụ |
| --- | --- | --- |
| `product_code` đã được công bố | Có, để tham chiếu sản phẩm. | Cho phép. |
| `display_name`, `description` đã review | Có, để khách hiểu sản phẩm. | Cho phép. |
| `public_price`, `currency` đang có hiệu lực | Có, để hiển thị giá. | Cho phép theo thời điểm. |
| `stock_available` dạng có/không | Có thể, nếu phục vụ quyết định mua. | Ưu tiên cờ thay vì số lượng chính xác nếu đủ dùng. |
| `supplier_cost` | Không. | Loại khỏi response Public. |
| `supplier_contact_private` | Không. | Loại khỏi payload và tài liệu công khai. |
| `draft_next_price` | Không trước giờ phát hành. | Giữ trong hệ thống nội bộ cho đến khi được duyệt công bố. |
| `last_customer_id`, `last_request_ip` | Không. | Không xuất ra API/tài liệu Public. |
| `internal_moderation_notes` | Không. | Chỉ lưu nơi nội bộ phù hợp. |

**Nguyên tắc thực thi:** cắt dữ liệu tại **server/API/bước tạo artifact**; không gửi hồ sơ đầy đủ rồi chỉ ẩn các trường bằng CSS hoặc giao diện người dùng. Dữ liệu đã gửi xuống trình duyệt có thể bị xem trong response, cache, network log và các công cụ khác.

### “Public” không miễn yêu cầu bảo vệ dữ liệu cá nhân

Thông tin cá nhân đã được công khai ở một nơi **không tự cho phép** tổ chức thu thập, sao chép hoặc xuất bản lại cho mọi mục đích. Khi nội dung định công bố có dữ liệu cá nhân, phải kiểm tra cơ sở/điều kiện xử lý, mục đích, thông báo, quyền của cá nhân, sự cần thiết và quy định áp dụng. Đặc biệt thận trọng với người chưa thành niên, thông tin sức khỏe, vị trí chính xác và dữ liệu có khả năng liên kết về một cá nhân.

Dữ liệu tổng hợp cũng cần xem xét **nguy cơ tái nhận diện**. Ví dụ, báo cáo số lượt giao hàng theo một khu vực rất nhỏ trong một ngày có thể giúp suy ra hành vi của một hộ gia đình, dù không còn tên hay số điện thoại.

## 5. Chu trình từ bản nháp đến thông tin Public

**Không nên gắn Public ngay khi tạo tài liệu hoặc bản ghi.** Trong nhiều quy trình, nội dung trải qua các giai đoạn:

```mermaid
flowchart TD
    A["Dự thảo / dữ liệu nguồn"] --> B["Xác định mục đích và đối tượng công bố"]
    B --> C["Phân loại trường và xét quyền công bố"]
    C --> D["Lọc dữ liệu, metadata và bản đính kèm"]
    D --> E{"Đủ điều kiện và được phê duyệt?"}
    E -- "Chưa" --> F["Giữ trong phạm vi hạn chế; chỉnh sửa hoặc bổ sung bằng chứng"]
    F --> C
    E -- "Có" --> G["Chốt phiên bản Public và kênh phát hành"]
    G --> H["Xuất bản có kiểm soát"]
    H --> I["Giám sát sai lệch, cập nhật và gỡ khi cần"]
```

Các quyết định cần lưu ở những mốc quan trọng:

| Giai đoạn | Kiểm tra | Đầu ra |
| --- | --- | --- |
| **Draft** | Ai tạo; nguồn dữ liệu và các thành phần chưa công bố? | Tài liệu có owner và mức phân loại tạm thời. |
| **Review** | Mục đích, quyền công bố, phân loại và minimization, tính đúng đắn. | Danh sách trường/nội dung được giữ, nội dung phải loại. |
| **Approval** | Ai có quyền phê duyệt, phạm vi, thời điểm, phiên bản. | Quyết định xuất bản có thể truy vết. |
| **Publish** | Đúng nội dung đã duyệt; cấu hình, quyền ghi và cache. | Artifact/endpoint công khai có ID phiên bản. |
| **Maintain** | Phát hiện nội dung lỗi thời, thay đổi pháp lý/nghiệp vụ. | Bản cập nhật hoặc cảnh báo cần review. |
| **Retire / Unpublish** | Có cần gỡ, lưu bản lịch sử, xử lý cache và đối tác? | Ghi nhận đóng phiên bản và các giới hạn thu hồi. |

Quy tắc phân loại cần làm rõ: **“Bản công bố đã phê duyệt có nhãn Public”**, còn bản nháp, lịch sử thảo luận nội bộ hoặc dữ liệu nguồn có thể giữ nhãn khác. Một quyết định công bố không tự động đổi nhãn toàn bộ database liên quan.

## 6. Ví dụ kỹ thuật: Public Product API

Giả sử service sản phẩm có đối tượng nội bộ:

```json
{
  "id": "p-1002",
  "display_name": "Bình giữ nhiệt",
  "description": "Dung tích 500 ml",
  "public_price": 199000,
  "currency": "VND",
  "stock_units": 18,
  "warehouse_zone": "WH-04",
  "supplier_cost": 117000,
  "supplier_email": "private-supplier@example.org",
  "draft_next_price": 179000,
  "internal_review_note": "Chờ phê duyệt chương trình tháng tới"
}
```

Với mục đích hiển thị trang bán hàng, Public API chỉ cần một **response contract** được duyệt:

```http
GET /api/public/products/p-1002
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{
  "product_code": "p-1002",
  "display_name": "Bình giữ nhiệt",
  "description": "Dung tích 500 ml",
  "price": 199000,
  "currency": "VND",
  "availability": "IN_STOCK"
}
```

Giá trị `availability` được suy từ số lượng tồn thay vì xuất số lượng chính xác, **nếu mục đích chỉ cần biết còn hàng**. Nếu doanh nghiệp có nghiệp vụ công bố tồn kho chính xác, cần review riêng quyền công bố và rủi ro.

### Mapping rõ ràng bằng DTO

Trong ứng dụng Java/Spring Boot, có thể dùng response DTO cố định, tạo riêng cho ranh giới công khai:

```java
public record PublicProductDto(
    String productCode,
    String displayName,
    String description,
    long price,
    String currency,
    String availability
) {
    public static PublicProductDto fromApproved(Product product) {
        return new PublicProductDto(
            product.getPublicCode(),
            product.getDisplayName(),
            product.getApprovedDescription(),
            product.getEffectivePublicPrice(),
            product.getCurrency(),
            product.getAvailableUnits() > 0 ? "IN_STOCK" : "OUT_OF_STOCK"
        );
    }
}
```

Đoạn mã chỉ minh họa mapping; trong triển khai thật còn cần kiểm tra **trạng thái đã công bố, quyền phát hành, hiệu lực giá, định dạng tiền tệ, quyền truy vấn và xử lý lỗi**. Hàm mapping không tự bảo đảm rằng mọi bản ghi `Product` đều được phép hiển thị: controller/service phải kiểm tra chính sách xuất bản trước khi dùng DTO.

**Tránh anti-pattern:** trả thẳng JPA entity hoặc `Map<String, Object>` chứa toàn bộ trường rồi hy vọng frontend giấu các trường nhạy cảm. Khi thêm trường mới vào entity, response công khai có thể vô tình mở rộng.

### Kiểm thử contract và dữ liệu không được rò rỉ

Một số assertion về response công khai:

```text
GET /api/public/products/{id}
- Chỉ có product_code, display_name, description, price, currency, availability.
- Không có supplier_cost, supplier_email, stock_units, warehouse_zone.
- Không có draft_next_price hoặc internal_review_note.
- Không hiển thị sản phẩm chưa approved/published.
- Không phát hiện thông tin nhạy cảm trong error response và debug payload.
```

Điều kiện kiểm thử phải bám vào **schema được phê duyệt**, không chỉ vào một danh sách trường nhạy cảm cố định. Khi thay đổi API, test nên thất bại nếu xuất hiện thuộc tính chưa được review.

## 7. Kiểm soát bảo vệ dành cho thông tin Public

Công khai quyền **đọc** không đồng nghĩa công khai quyền **ghi, thay thế hoặc cấu hình**.

| Nhóm kiểm soát | Vì sao cần | Biện pháp minh họa |
| --- | --- | --- |
| **Quyền sửa và phát hành** | Ngăn thay đổi giá, tài liệu, URL tải xuống ngoài ý muốn. | Phân vai người soạn, người duyệt, tài khoản publish; quản lý quyền theo nhiệm vụ. |
| **Toàn vẹn nội dung** | Ngăn sửa trang, phát hành nhầm artifact hoặc bị cài nội dung độc hại. | Review, CI/CD, kiểm tra artifact, chữ ký/hàm băm khi phù hợp. |
| **An toàn đường truyền** | Ngăn giả mạo/chỉnh sửa nội dung đang truy cập. | HTTPS/TLS, cấu hình CDN và chứng chỉ phù hợp. |
| **Tính sẵn sàng** | Nội dung công khai có thể chịu tải lớn hoặc bị tấn công. | Caching, rate limit phù hợp, giám sát, khôi phục nội dung. |
| **Bảo vệ hệ thống cung cấp** | Endpoint đọc công khai vẫn là bề mặt tấn công. | Validation, phân tách quyền DB, chống injection, kiểm soát lỗi. |
| **Giám sát và ghi log** | Phát hiện thay đổi bất thường và lỗi phát hành. | Audit người publish, thay đổi phiên bản; log truy cập tối thiểu. |
| **Quản lý dữ liệu đi kèm** | Metadata hoặc log có thể riêng tư dù nội dung Public. | Loại bỏ EXIF/metadata cần thiết, không ghi token hoặc body nhạy cảm. |
| **Thu hồi/cập nhật** | Phát hiện lỗi nội dung hoặc rò rỉ sau công bố. | Quy trình rút trang, purge cache, thông báo bên nhận nếu khả thi. |

Các biện pháp thực tế phụ thuộc mức độ quan trọng của nội dung. Một trang mô tả sản phẩm cần kiểm soát toàn vẹn giá và trạng thái xuất bản; bản phân phối phần mềm công khai có thể cần kiểm tra chữ ký/tính toàn vẹn artifact nghiêm ngặt hơn.

### Mô hình đe dọa tối giản

Một kẻ tấn công **không cần đánh cắp** dữ liệu Public để gây hại: họ có thể sửa hướng dẫn cài đặt thành lệnh độc hại, thay số tài khoản thanh toán, thêm link giả mạo hoặc xóa tài liệu. Vì vậy Public không thể được dùng làm lý do bỏ xác thực cho API quản trị nội dung, bỏ kiểm tra thay đổi hoặc cấp quyền ghi cho tất cả người dùng.

## 8. Public không đồng nghĩa dữ liệu được phép sử dụng không giới hạn

Có ba khía cạnh cần phân biệt:

- **Có thể đọc:** ai có quyền xem bản phát hành?
- **Có thể tái sử dụng:** bản quyền, giấy phép, điều khoản dữ liệu hoặc các giới hạn pháp luật có cho phép sao chép, sửa đổi, phân phối hoặc kinh doanh không?
- **Có thể xử lý dữ liệu cá nhân:** nếu dữ liệu về cá nhân, hoạt động xử lý mới có cơ sở và điều kiện hợp lệ không?

Một bộ dữ liệu của cơ quan nhà nước được đăng công khai có thể có giấy phép hoặc điều kiện sử dụng cụ thể. Một bức ảnh ở trang công cộng không chứng minh tổ chức được dùng vào quảng cáo. Một email hiển thị trên website cũng không phải giấy phép gửi marketing tùy ý.

**Phân loại nội bộ** trả lời yêu cầu bảo vệ thông tin trong tổ chức; **giấy phép và pháp luật áp dụng** trả lời quyền sử dụng/tái sử dụng. Hai việc cần được ghi và review riêng.

## 9. Gắn nhãn Public trong data inventory và data map

Một bản ghi inventory có nhãn Public nên đủ thông tin để chứng minh **đúng tài sản nào được phép công bố**:

| Trường metadata | Giá trị ví dụ | Ý nghĩa |
| --- | --- | --- |
| `asset_id` | `public_product_catalog_v1` | Tài sản/phiên bản có ID ổn định. |
| `classification` | `PUBLIC` | Nhãn theo chính sách đã được duyệt. |
| `publication_scope` | `website_and_public_api` | Kênh được phép phân phối. |
| `purpose` | `show_product_information` | Mục đích công bố. |
| `approved_fields` | `product_code, display_name, price` | Trường được phép xuất. |
| `source_asset` | `product_catalog_internal` | Nguồn gốc; có thể mang nhãn cao hơn. |
| `data_owner` | `catalog_product_owner` | Người quyết định và phê duyệt. |
| `approval_ref` | `PUB-2026-001` | Tham chiếu đến quyết định phát hành. |
| `effective_from` | Thời điểm phát hành hợp lệ | Phân biệt bản nháp và bản công bố. |
| `review_trigger` | `price_change_or_new_field` | Sự kiện cần đánh giá lại. |
| `retirement_rule` | Theo chính sách nội dung | Hết hiệu lực, thay phiên bản hoặc gỡ. |

Mẫu tài liệu YAML mô tả metadata:

```yaml
asset_id: public_product_catalog_v1
classification: PUBLIC
purpose: "Hiển thị sản phẩm đã phát hành"
source_asset: product_catalog_internal
publication_scope:
  - official_website
  - public_product_api
approved_fields:
  - product_code
  - display_name
  - approved_description
  - effective_public_price
  - currency
  - availability
excluded_fields:
  - supplier_cost
  - supplier_email
  - warehouse_zone
  - draft_next_price
data_owner: catalog_product_owner
approval_ref: PUB-2026-001
publication_state: published
review_trigger:
  - new_public_field
  - pricing_rule_changed
  - personal_data_detected
retirement_rule: "Theo chính sách cập nhật và gỡ nội dung"
```

Đây là mẫu học thuật, không phải schema bắt buộc của mọi tổ chức. Trường `excluded_fields` giúp người review hiểu ranh giới; không nhất thiết lưu danh sách tất cả trường nội bộ trong một artifact Public thực tế.

### Sơ đồ luồng công bố

```mermaid
flowchart LR
    I[("Catalog nội bộ\nnhiều mức phân loại")] --> R["Review mục đích, trường và quyền công bố"]
    R --> P["Projection: chỉ trường đã duyệt"]
    P --> A["Phê duyệt phiên bản"]
    A --> C[("Public Catalog")]
    C --> W["Website / Public API"]
    W --> N["Trình duyệt / CDN cache"]
    I --> L[("Log và backup nội bộ\ncó chính sách riêng")]
```

**Ghi nhớ:** dữ liệu có nhãn Public ở **bản dẫn xuất công bố** không khiến hệ thống nguồn, log, backup hoặc hồ sơ người dùng đi kèm trở thành Public. Ngay cả access log của trang công khai cũng có thể chứa IP và định danh, cần phân loại và lưu giữ riêng.

## 10. Vòng đời của thông tin Public, retention và việc gỡ dữ liệu

Vì Public có thể được sao chép tự do, việc **gỡ khỏi website không bảo đảm xóa mọi bản sao ngoài tổ chức**. Thiết kế vòng đời cần làm rõ phạm vi thực sự kiểm soát.

| Trường hợp | Hành động | Giới hạn cần hiểu |
| --- | --- | --- |
| Cập nhật giá hoặc mô tả | Xuất phiên bản chính xác, cập nhật API/CDN/cache theo thiết kế. | Client có thể dùng bản cũ trong thời gian cache. |
| Nội dung hết hiệu lực | Gỡ khỏi kênh đang hoạt động, lưu hồ sơ nội bộ nếu còn căn cứ. | Bản lưu lịch sử/public archive có thể có chính sách riêng. |
| Xuất bản nhầm dữ liệu nhạy cảm | Ngừng phát, thu hồi quyền public, purge cache và khởi động quy trình ứng phó sự cố. | Có thể tồn tại bản sao do người dùng/công cụ lưu; không bảo đảm thu hồi hoàn toàn. |
| Người dùng yêu cầu xử lý dữ liệu cá nhân | Xác minh quyền và phạm vi, đánh giá nghĩa vụ, xử lý tại nguồn và nơi nhận thuộc phạm vi kiểm soát. | Có giới hạn pháp lý/kỹ thuật với các bản sao bên ngoài và backup bất biến. |
| Thay đổi giấy phép hoặc quyền công bố | Xác định phiên bản bị ảnh hưởng, thông báo và cập nhật phân phối. | Quyền đối với bản đã phân phối có thể phụ thuộc điều khoản áp dụng. |
| Backup có bản công bố cũ | Thực thi retention và quy trình restore. | Sau restore phải bảo đảm trạng thái công bố hiện hành được áp dụng lại. |

**Retention của nội dung Public không mặc nhiên bằng “giữ vĩnh viễn”.** Có nội dung cần lưu trữ lịch sử để đối chiếu, có nội dung phải thay thế hoặc gỡ. Phải xác định mục đích, chính sách, chủ sở hữu và thời hạn cụ thể theo từng loại.

**Public không đồng nghĩa quyền xóa vô hạn:** khi một bản công bố đã được bên khác tải về, việc xóa ở máy chủ không thể thu hồi mọi bản sao; vì vậy ngăn công bố sai **trước khi xuất bản** quan trọng hơn chỉ dựa vào cơ chế gỡ sau đó.

## 11. Ví dụ khác: công bố báo cáo tổng hợp

Một ứng dụng muốn công bố “số lượt giao hàng hoàn thành mỗi ngày theo khu vực” để khách hàng theo dõi hiệu suất.

Nguồn có thể chứa `order_id`, `customer_id`, `delivery_address`, `completed_at`, `delivery_region` và `courier_id`. Dữ liệu công khai **không cần** tên, ID, địa chỉ hoặc từng đơn hàng.

Ví dụ một bảng dẫn xuất:

```sql
SELECT
    CAST(completed_at AS DATE) AS completed_date,
    delivery_region,
    COUNT(*) AS delivered_count
FROM orders
WHERE order_status = 'COMPLETED'
GROUP BY CAST(completed_at AS DATE), delivery_region;
```

Truy vấn này **chỉ tạo kết quả tổng hợp**, chưa đủ để chứng minh dataset là an toàn để công bố. Phải đánh giá:

1. Khu vực/ngày có quá ít đơn khiến một người hoặc hộ dễ bị suy ra không?
2. Có thể kết hợp bảng theo ngày với những báo cáo khác để suy luận lịch sử giao hàng của cá nhân không?
3. Có nên gộp vùng, mở rộng khoảng thời gian, đặt ngưỡng công bố tối thiểu hoặc dùng kỹ thuật bảo vệ khác theo yêu cầu?
4. Kết quả có được xác minh độ chính xác và được chủ sở hữu phê duyệt không?
5. Có giới hạn gì về giấy phép, mục đích sử dụng hoặc thời hạn công bố không?

**Đây là ví dụ minh họa**, không phải cách ẩn danh bảo đảm. Bản SQL tổng hợp không tự động biến dữ liệu dẫn xuất thành Public. Chỉ khi đáp ứng điều kiện công bố được đánh giá, phiên bản mới được gắn nhãn Public.

## 12. Những lỗi thường gặp khi vận hành nội dung Public

| Sai lầm | Vì sao nguy hiểm | Cách khắc phục |
| --- | --- | --- |
| Gắn nhãn Public mặc định cho mọi nội dung do hệ thống tạo. | Có thể lộ bản nháp, thông tin cá nhân và cấu hình. | Quy trình review và phê duyệt theo nguồn/mục đích. |
| Dùng CSS để che trường nội bộ khỏi frontend. | Dữ liệu vẫn nằm trong API response và công cụ mạng. | Dùng response DTO và projection tại server. |
| Gắn Public cho database vì một vài trường trong đó đã công bố. | Các trường khác có thể nhạy cảm. | Gắn nhãn ở mức asset/field/phiên bản phù hợp, tách bản dẫn xuất. |
| Coi file “không được index” là riêng tư. | Ai có link vẫn có thể đọc, cache hoặc chia sẻ. | Dùng cơ chế xác thực/phân quyền nếu không công khai. |
| Bỏ kiểm soát quyền ghi vì dữ liệu cho mọi người đọc. | Dễ bị thay nội dung, đường dẫn tải và giá. | Phân quyền publish, kiểm toán và kiểm soát tính toàn vẹn. |
| Công bố dữ liệu tổng hợp mà không kiểm tra nhóm nhỏ. | Có thể tái nhận diện hoặc suy luận dữ liệu gốc. | Đánh giá rủi ro liên kết, gộp nhóm và duyệt phạm vi xuất. |
| Gỡ trang nhưng không xử lý CDN/cache/archive trong phạm vi quản lý. | Nội dung cũ tiếp tục được phục vụ. | Quy trình unpublish/purge, kiểm tra kết quả và ghi giới hạn. |
| Coi ảnh và metadata là cùng một nội dung đã được duyệt. | EXIF, vị trí, tác giả, chú thích hoặc comment ẩn có thể lộ. | Rà soát tài liệu đính kèm, thuộc tính ẩn và metadata trước phát hành. |
| Ghi request body hoặc token vào log của public endpoint. | Log trở thành tài sản chứa dữ liệu nhạy cảm. | Redact, log cấu trúc và retention riêng. |

## 13. Quy trình review trước khi gắn nhãn Public

Có thể dùng trình tự ngắn sau trong một lần review sản phẩm:

1. **Khoanh vùng asset:** chính xác bản ghi, file, field, endpoint hay bản phát hành nào sẽ được công bố?
2. **Mô tả mục đích:** người đọc công khai cần thông tin gì để đạt mục đích?
3. **Phân tích nguồn và quyền:** chủ sở hữu có quyền công bố; có ràng buộc từ hợp đồng, pháp luật, giấy phép hay dữ liệu cá nhân không?
4. **Tối thiểu hóa:** loại trường dư, bản nháp, metadata ẩn, định danh/thuộc tính nhạy cảm, giới hạn độ chi tiết và thời điểm công bố.
5. **Đánh giá kết hợp/tái nhận diện:** tài sản Public có suy ra thông tin cần bảo vệ khi ghép với dữ liệu khác không?
6. **Phê duyệt có thể truy vết:** xác nhận đúng nội dung, phiên bản, kênh, người phê duyệt và hiệu lực.
7. **Kiểm soát xuất bản:** quyền ghi, TLS, tính toàn vẹn, cache, sơ đồ luồng và cơ chế gỡ.
8. **Xác minh sau phát hành:** response/file thực tế chỉ chứa nội dung đã duyệt; log, backup và bản nháp giữ phân loại riêng.
9. **Lập điều kiện review lại:** thay đổi field, giá, tài liệu, luật, nhà cung cấp, lỗi công bố hoặc hết hiệu lực.

Một quyết định review nên trả lời được: **“Ai duyệt phiên bản nào để công bố ở kênh nào, trên cơ sở gì và dữ liệu nào đã được loại bỏ?”**

## 14. Checklist nghiệm thu

- [ ] Mục đích và nhóm người được phép xem Public đã được xác định rõ.
- [ ] Đã phân biệt bản phát hành Public với bản nháp/tài sản nguồn.
- [ ] Quyền xuất bản, bản quyền, điều khoản và điều kiện pháp luật đã được kiểm tra.
- [ ] Không có dữ liệu cá nhân/bí mật chưa được đánh giá, kể cả metadata và file đính kèm.
- [ ] Tập trường công khai là tối thiểu, không xuất nguyên object nội bộ.
- [ ] Những trường nhạy cảm ở API, error response, log và trace được lọc phù hợp.
- [ ] Dữ liệu tổng hợp đã được kiểm tra khả năng nhận diện qua nhóm nhỏ/liên kết.
- [ ] Có owner, người phê duyệt, ID phiên bản và phạm vi kênh xuất bản.
- [ ] Quyền sửa và publish bị giới hạn; có biện pháp bảo vệ tính toàn vẹn.
- [ ] Có kế hoạch về cache/CDN, availability, update, rollback và unpublish.
- [ ] Data inventory và data map phản ánh các bản sao Public và các luồng nội bộ có nhãn khác.
- [ ] Retention và xử lý khi hết hiệu lực hoặc có sai sót được xác định theo từng loại dữ liệu.
- [ ] Có kiểm tra response/file thực tế sau xuất bản và khi schema thay đổi.

## 15. Bài tập thực hành: phân loại dữ liệu khi mở trang sản phẩm

**Bối cảnh:** một nền tảng bán hàng muốn đưa catalog lên website và Public API. Bảng nguồn có:

```text
product_id
name
description
current_public_price
next_month_price_draft
supplier_cost
warehouse_address
available_units
product_image
image_exif_location
internal_quality_review
customer_review_public_text
customer_email
```

Nhóm sản phẩm cho rằng “đây là bảng sản phẩm nên gắn toàn bảng Public”, và định trả nguyên JSON entity ra trình duyệt.

**Yêu cầu:** (a) Chỉ ra trường có thể đưa vào bản công khai và điều kiện; (b) trường phải loại hoặc biến đổi; (c) mô tả một API response tối giản; (d) xác định ai và bước nào phê duyệt; (e) nêu các kiểm soát sau khi xuất bản.

**Gợi ý lời giải:**

- `product_id` (nếu mã được phép công bố), `name`, `description`, `current_public_price`, ảnh đã review là ứng viên Public.
- `available_units` có thể chuyển thành cờ `IN_STOCK` nếu khách chỉ cần biết còn hàng.
- `next_month_price_draft`, `supplier_cost`, `warehouse_address`, `internal_quality_review` không cần xuất bản; phải ở phạm vi được bảo vệ.
- Xem xét loại hoặc làm sạch `image_exif_location`. `customer_review_public_text` chỉ được phát hành sau khi có quyền/mục đích phù hợp và review dữ liệu cá nhân trong nội dung; **không xuất `customer_email`** vì không phục vụ trang sản phẩm.
- Tạo DTO công khai theo trường đã duyệt, có owner/phê duyệt và kiểm thử contract. Kiểm tra log, CDN và tài liệu đính kèm. Khi sửa giá, publish phiên bản đúng thời điểm và có cách rollback.

**Câu hỏi nâng cao:** Nếu cùng một ảnh sản phẩm được dùng trong môi trường thử nghiệm nhưng metadata chứa vị trí chụp ở kho hàng, bản ảnh đã phát hành và file nguồn nên gắn nhãn như nhau không? Giải thích vì sao nên đánh giá **từng phiên bản/bản dẫn xuất**.

Public là một mức phân loại hỗ trợ **chia sẻ thông tin đã được kiểm soát có chủ đích**. Quyết định đúng bắt đầu từ quyền công bố, mục đích và dữ liệu tối thiểu, sau đó bảo vệ toàn vẹn, tính sẵn sàng và vòng đời của bản phát hành. Phân loại Public chỉ áp dụng cho **phạm vi nội dung được phê duyệt**, không lan sang mọi bản sao, log, bản nháp hoặc dữ liệu nguồn liên quan.

