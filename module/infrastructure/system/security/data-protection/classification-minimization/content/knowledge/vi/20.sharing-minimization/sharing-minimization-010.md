# Review link và export: rà soát và giới hạn chia sẻ dữ liệu theo đúng mục đích

**Review link và export** là quy trình **kiểm tra, phê duyệt khi cần, thực thi và theo dõi việc tạo đường dẫn chia sẻ hoặc xuất dữ liệu** sao cho chỉ **đúng người nhận, đúng bản dữ liệu, đúng phạm vi trường/bản ghi, đúng mục đích và đúng thời hạn** có thể sử dụng. Một file được gửi bằng link “chỉ hiệu lực 24 giờ” **không tự trở nên an toàn**: đường dẫn có thể bị chuyển tiếp, nội dung có thể chứa thông tin thừa, người nhận có thể tải và tạo bản sao độc lập, còn log hoặc hệ thống preview có thể lưu lại URL.

Bài thuộc chương **Minimization chia sẻ** trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`. Trong phạm vi module, người học thiết kế phân loại và tối thiểu hóa dữ liệu từ **kiểm kê, nhãn nhạy cảm, mục đích sử dụng, phạm vi chia sẻ** đến **masking, giới hạn thu thập, retention, xóa dữ liệu, bảo vệ log, bản sao và dữ liệu kiểm thử**. Vì vậy việc review link/export là **điểm kiểm soát cuối trước khi dữ liệu rời ranh giới tin cậy**, nhưng phải bắt đầu từ thiết kế trường dữ liệu và quyền truy cập, không chỉ từ một nút Share hoặc Export.

> **Nguyên tắc cốt lõi:** **Không xuất nếu không cần; chỉ xuất phần cần nếu có mục đích hợp lệ; chỉ cấp link cho đúng đối tượng với quyền và thời hạn phù hợp; sau đó quản lý cả file, bản sao và quyền thu hồi.** Nhãn `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED` được dùng dưới đây như một taxonomy minh họa; yêu cầu pháp lý, hợp đồng và chính sách thực tế phải được đánh giá riêng, không suy ra từ nhãn.

**Kết quả học tập:** Sau bài này, người học có thể phân biệt link truy cập với export và chia sẻ thực tế, xác lập checklist review theo đối tượng/người nhận/nội dung, thiết kế luồng phê duyệt và download gateway, áp dụng row/field minimization, bảo vệ signed URL, xử lý revoke/expire, kiểm soát file CSV/PDF/Excel và kiểm thử việc rò rỉ qua cache, log, queue, backup hoặc đối tác.

## 1. Định nghĩa ba hành động: xem, chia sẻ link và export

Ba hành động liên quan nhưng không tương đương.

| Hành động | Điều người nhận có được | Ví dụ | Rủi ro riêng |
| --- | --- | --- | --- |
| **View/read** | Xem dữ liệu trong ứng dụng dưới quyền hiện tại. | Support xem trạng thái của đơn được phân công. | Giao diện/API có thể lộ trường không cần. |
| **Share link** | Một cách truy cập tài sản hoặc một bản dẫn xuất, thường được cấp cho người nhận hoặc ai giữ URL. | Link xem báo cáo đã duyệt. | Chuyển tiếp URL, token rò qua log/referrer, quyền không còn hợp lệ. |
| **Export/download** | Một bản dữ liệu có thể được lưu và sử dụng độc lập ở bên nhận. | Tải CSV đối soát, bản PDF hợp đồng đã redaction. | File tồn tại ngoài gateway, có thể tiếp tục được nhân bản sau khi link hết hạn. |

Một link có thể **chỉ cho xem** nhưng trình duyệt vẫn tải nội dung để hiển thị hoặc người dùng có thể chụp màn hình; không thể coi `view_only` là biện pháp ngăn mọi sao chép. Ngược lại, một export có thể được tải trực tiếp qua API mà **không có link chia sẻ tồn tại dài hạn**.

**Phân biệt hai loại tài sản:**

- **Source asset:** record, bảng, hợp đồng, hồ sơ hoặc file gốc trong hệ thống.
- **Derived/shared artifact:** bản export, projection, snapshot báo cáo, PDF đã redaction hay file tổng hợp tạo để chia sẻ.

Mọi approval phải nêu rõ **đối tượng nào** được xuất/chia sẻ. Việc phê duyệt một bản dẫn xuất không tự hạ nhãn hoặc mở quyền cho source asset.

## 2. Vì sao link và export là điểm rủi ro cao?

Một request `GET /orders/{id}` có thể nằm sau authentication, RBAC/ABAC và audit. Nhưng khi một thành viên tạo `orders-export.csv` và gửi link cho đối tác, dữ liệu có thể:

1. Chuyển từ **quyền đọc từng record** sang quyền đọc **cả tập dữ liệu**.
2. Chuyển từ **trong tenant** sang một người nhận ở tổ chức khác.
3. Đi từ **backend có masking** sang file tĩnh **không còn policy tại từng field**.
4. Được lưu tại **object store, CDN, email, chat, máy cá nhân** và những bản copy khác.
5. Tồn tại **sau khi role, mục đích, consent, nhãn hoặc nội dung thay đổi**.
6. Chứa **metadata/ẩn nội dung** trong PDF/Office dù màn hình xem trước có vẻ an toàn.

**Việc người dùng có thể xem một record không mặc nhiên cấp quyền tải, export hàng loạt hoặc chia sẻ record đó cho người khác.** Quyền phải phân biệt **subject, object, action, purpose, destination và lifecycle**.

## 3. Bốn hướng giảm chia sẻ: không xuất, xuất tập tối thiểu, tạo bản dẫn xuất, quản lý link

Trước khi review cách bảo vệ link, hãy hỏi liệu link/export có thực sự cần.

| Nhu cầu | Phương án nên cân nhắc trước | Khi nào mới cần file/link? |
| --- | --- | --- |
| Xem trạng thái giao hàng | API trả trạng thái cho người được phép. | Khi bên nhận cần bản xác nhận có định dạng và có quyền. |
| Xem tổng doanh thu | Dashboard/aggregate có kiểm soát. | Khi cần lưu báo cáo tổng hợp theo mục đích. |
| Đối soát với đơn vị thanh toán | API hoặc tập tối thiểu `invoice_ref`, số tiền, trạng thái. | Khi hợp đồng/quy trình cần file và đã duyệt recipient. |
| Chia sẻ hợp đồng mẫu | Tạo bản đã loại dữ liệu của khách và metadata nhạy cảm. | Sau review bản đầu ra cùng quyền công bố. |
| Hỗ trợ xử lý lỗi | Log metadata/ticket ref, synthetic reproduction. | Chỉ khi thực sự cần bằng chứng, dùng kênh bảo vệ và subset. |
| Giao dữ liệu cho nhà vận chuyển | Projection chỉ có trường cần giao hàng. | Khi là dòng xử lý nghiệp vụ được duyệt, không dùng full order dump. |

**Thứ tự ưu tiên:**

1. **Không xuất** nếu có thể hoàn thành nhiệm vụ qua truy cập có kiểm soát tại nguồn.
2. **Giảm row và field** theo đúng mục đích, không export nguyên bảng.
3. **Tạo derived artifact** đã được kiểm tra, không đưa source asset ra ngoài.
4. **Giới hạn người nhận/action/time** bằng link hoặc gateway đã được review.
5. **Theo dõi bản sao, thu hồi và retention** sau khi chia sẻ.

Đừng tạo export trước rồi “chọn cột hiển thị” bằng CSS hoặc spreadsheet Hide Column. File tải xuống có thể vẫn chứa mọi field.

## 4. Data inventory và data map cho một hành động chia sẻ

Để review đáng tin, cần biết **dữ liệu nào đi từ đâu đến đâu và biến đổi thế nào**.

| Thuộc tính | Ví dụ minh họa | Vì sao cần? |
| --- | --- | --- |
| `source_asset_ref` | `orders_primary` | Xác định nguồn/owner. |
| `source_content_version` | `record_version=52` | Không áp approval cũ lên nội dung mới. |
| `source_classification` | `CONFIDENTIAL` | Áp dụng mức review/bảo vệ tương ứng. |
| `data_categories` | `PERSONAL`, `FINANCIAL` | Kích hoạt rule theo loại dữ liệu. |
| `purpose` | `PAYMENT_RECONCILIATION` | Quy định điều gì thật sự cần gửi. |
| `requested_action` | `EXPORT_SUMMARY` | Tách xem, chia sẻ, xuất raw, tải một lần. |
| `field/row_scope` | Danh sách trường và điều kiện chọn bản ghi. | Chặn export vượt nhu cầu. |
| `derived_artifact_ref` | `export_18_v2` | Theo dõi đúng file được tạo. |
| `recipient/destination` | Partner/account/kênh đã duyệt | Ngăn link chuyển sai nơi. |
| `approval_ref` | `share_review_103` | Chứng minh thẩm quyền và điều kiện. |
| `link_scope` | `VIEW`, `DOWNLOAD`, một file cụ thể | Định nghĩa quyền thực sự. |
| `expires_at` | Mốc thời gian được duyệt | Giới hạn thời gian mở link. |
| `artifact_retention` | Chính sách xóa file đã xuất | Không lưu file lâu hơn nhu cầu. |
| `lineage/deletion_state` | Bản nguồn, dẫn xuất, bản copy | Đối soát xóa và thu hồi. |

Nhãn và metadata **không phải nơi lưu bản sao payload**. Ghi tham chiếu, kết quả kiểm tra và bằng chứng tối thiểu; không chép số tài khoản, địa chỉ hoặc token link vào bảng audit.

## 5. Mô hình cấp quyền: classification là một đầu vào, không phải kết luận

Một decision cho việc chia sẻ cần xét nhiều chiều.

| Nhóm điều kiện | Câu hỏi reviewer/policy engine phải trả lời |
| --- | --- |
| **Subject** | Ai yêu cầu? Người đó có được cấp quyền export/share cụ thể không? |
| **Object** | Đúng tài sản nào, thuộc tenant nào, nhãn/category và version nào? |
| **Action** | Xem bản tổng hợp, tạo link, tải CSV, công bố hay chia sẻ cho vendor? |
| **Purpose** | Mục đích cụ thể đã được đánh giá và còn hiệu lực không? |
| **Recipient** | Ai nhận, xác thực thế nào, có thể chuyển tiếp hay tải lại không? |
| **Destination** | Website public, portal đối tác, email, storage, vùng địa lý nào? |
| **Minimization** | Tập field/row có đáp ứng mục đích mà không dư thừa không? |
| **Legal/contractual conditions** | Quyền xử lý/chia sẻ và trách nhiệm bên nhận đã được xem xét chưa? |
| **Lifecycle** | Nội dung có bị hạn chế, xóa, đang chờ review hay đã hết thời hạn không? |
| **Controls** | Mã hóa truyền/lưu, expiry, audit, revocation, watermark (nếu dùng), cleanup? |

Không nên triển khai:

```text
if asset.classification <= caller.clearance:
    allowExportAllColumns()
```

Vì phép so nhãn **bỏ qua purpose, tenant, action, recipient và điều kiện chia sẻ**. Một nhân viên đủ quyền xem hợp đồng không nhất thiết được đăng lên Internet hoặc gửi toàn bộ cho nhà cung cấp.

## 6. Phân loại các loại link theo cơ chế bảo vệ

| Loại đường dẫn | Cách hoạt động | Kiểm soát thích hợp |
| --- | --- | --- |
| **Public URL** | Ai có URL thường có thể xem, và nội dung có thể được lập chỉ mục/tải lại. | Chỉ dùng cho bản **được duyệt công bố**, kiểm tra bản đầu ra/metadata và quyền sửa. |
| **Authenticated share page** | Người nhận đăng nhập, server kiểm tra quyền mỗi lần truy cập. | Nên ưu tiên cho tài liệu nhạy cảm cần thu hồi/giới hạn theo danh tính. |
| **Capability/bearer link** | Ai sở hữu token đủ hợp lệ có thể dùng quyền được biểu diễn bằng token. | Token khó đoán, scope hẹp, ngắn hạn, chống log/leak; thừa nhận rủi ro chuyển tiếp. |
| **Presigned object URL** | Quyền truy cập một object theo chữ ký/thời hạn của nền tảng lưu trữ. | Giới hạn object, hành động, TTL; không coi hết hạn là xóa file hoặc thu hồi mọi bản copy. |
| **One-time download link** | Hệ thống dự kiến cho phép một lượt nhận. | Cần semantics rõ với preview bot, redirect, range/resume và race; không chỉ một bộ đếm. |
| **Shared-folder link** | Một URL dẫn tới nhiều tài liệu, có thể thay đổi theo thời gian. | Rủi ro scope mở rộng; cần policy theo file, version và review khi folder thay đổi. |
| **Embedded link trong email/ticket** | URL đi qua hệ thống giao tiếp khác. | Người có quyền xem email/ticket hoặc công cụ quét link có thể nhìn thấy URL. |

**Bearer link là một credential** trong phạm vi quyền của nó. Không nên truyền nó vào log, analytics, ảnh chụp màn hình hoặc ticket hỗ trợ. Mặc định nên ưu tiên **đường dẫn xác thực với kiểm tra danh tính/authorization tại mỗi lần tải** cho dữ liệu nhạy cảm; bearer link chỉ là lựa chọn có điều kiện.

### “Có URL” không phải lúc nào cũng là “được phép xem”

Với authenticated share page, một URL được forward tới người khác **không cấp quyền** nếu người nhận mới không có authorization. Với capability link, chính URL có thể mang quyền; khi chuyển tiếp có thể trao quyền cho người khác trong thời hạn hiệu lực. Hai cơ chế này khác nhau về mô hình tin cậy; chính sách review phải ghi rõ loại link được chọn.

## 7. Checklist review link trước khi cấp

Một review link cần kiểm tra theo thứ tự:

1. **Tài sản:** link dẫn tới đúng asset/derived artifact đã được xác minh? Có khóa version không?
2. **Mức chia sẻ:** thật sự cần link hay chỉ cần API/view có xác thực?
3. **Người nhận:** một tài khoản, nhóm, đối tác hay “anyone with link”? Trường hợp cuối có được phép không?
4. **Quyền:** `VIEW`, `DOWNLOAD`, `SHARE_FORWARD`, `EDIT`, `PUBLIC_PUBLISH` khác nhau.
5. **Nội dung:** bản xuất có field/row/attachment/metadata vượt phạm vi không?
6. **Mục đích:** đúng task và thời hạn, không dùng lại cho mục đích mới.
7. **TTL:** thời hạn link có tương xứng với tác vụ không? Có review trigger?
8. **Revoke:** ai có quyền thu hồi, thao tác có hiệu lực ở gateway/CDN/token nào?
9. **Destination:** host, storage key, region, tenant, quyền truy cập object có đúng không?
10. **Audit:** có ghi người tạo, approver khi cần, artifact ID, outcome nhưng không log raw token không?
11. **Cleanup:** hết hạn link thì file export, preview, cache và bản sao server xử lý thế nào?
12. **Thông báo:** người nhận hiểu phạm vi dùng/chia sẻ và kênh báo nhầm người nhận không?

**“Link sẽ hết hạn sau 24 giờ” chỉ trả lời câu hỏi số 7**, không thay 11 câu còn lại. Với dữ liệu cần hạn chế cao, expiry ngắn không bù được việc chia sẻ nhầm cho người nhận không có quyền.

## 8. Rủi ro URL leakage: nơi token có thể bị lộ

Đặc biệt với signed URL hoặc bearer link, token có thể xuất hiện trong:

- Trình duyệt: history, clipboard, plugin, đồng bộ profile.
- **URL query string** được ghi bởi reverse proxy, access log, APM hoặc analytics.
- Header **Referer** khi trang chứa URL dẫn sang website khác, tùy chính sách trình duyệt/referrer.
- Hệ thống email, chat, ticket, link preview, malware scanner và chống phishing.
- Screenshot, video quay màn hình và nhật ký làm việc.
- Notification, tracing, error message hoặc các dòng debug.
- Log từ CDN/storage nếu cấu hình ghi nguyên URL.
- Tài liệu hoặc bảng tính vô tình chứa lại đường dẫn tải.

Biện pháp nên xem xét:

- Ưu tiên **authenticated portal**; không đưa bearer token vào các URL công khai dài hạn.
- Dùng **HTTPS**; không gửi link qua kênh không phù hợp với mức nhạy cảm.
- Cấu hình web/referrer phù hợp, ví dụ chính sách hạn chế truyền referrer và không nhúng resource bên thứ ba trong trang nhạy cảm.
- **Redact query parameter chứa token** ở CDN, gateway, log và APM; không cần token gốc để audit.
- Link token được **tạo bằng bộ sinh ngẫu nhiên mật mã**, đủ entropy, không tự ghép từ `user_id + timestamp`.
- Ràng buộc token với **asset/version/action/recipient/expiry** qua dữ liệu phía server hoặc chữ ký có kiểm chứng, không tin các trường trong request tùy ý.
- Cơ chế **rotate/revoke** và phản ứng khi nghi rò link.
- Hạn chế khả năng liệt kê link, rate limit và phát hiện tải hàng loạt; **không dùng bảo vệ bằng URL khó đoán thay cho authorization** nếu chính sách yêu cầu danh tính.

Không nên giả định việc đặt token vào **fragment** hoặc cookie tự động giải quyết mọi rủi ro: web app vẫn phải xử lý token, có thể bị lấy bởi script độc hại/XSS hoặc đường lưu khác. Chọn cơ chế theo threat model.

## 9. TTL, thu hồi và xóa: ba khái niệm khác nhau

| Khái niệm | Ý nghĩa | Không bảo đảm |
| --- | --- | --- |
| **Link expiry** | Link mới không còn hợp lệ sau mốc thời gian. | File đã tải hoặc object server đã bị xóa. |
| **Revocation** | Chủ sở hữu/policy hủy quyền truy cập link trước khi hết hạn. | Tự thu hồi mọi bản đã xuất sang thiết bị/bên nhận. |
| **Artifact deletion** | Xóa bản export/derived object tại nơi quản lý. | Những bản copy khác, backup hoặc file đã tải cũng biến mất. |
| **Authorization revocation** | Người nhận mất quyền đọc/tải, có thể phải vô hiệu hóa session/token. | Một file đã tải trước đó không còn đọc được. |
| **Retention expiry** | Hết thời hạn giữ file theo purpose/obligation. | Job cleanup đã hoàn thành ở tất cả các bản sao. |

Một **presigned URL** được xác minh trực tiếp bởi object storage có thể **không hỗ trợ thu hồi riêng một URL tức thời** trong mọi cấu hình; cơ chế cụ thể tùy nền tảng, key, object version, credential và cache. Nếu cần **revoke per-link có hiệu lực nhanh**, thiết kế tải qua **gateway kiểm tra trạng thái phía server mỗi lần** hoặc mô hình tương đương thay vì chỉ dựa vào URL đã ký với TTL dài.

**Không khẳng định đã “thu hồi dữ liệu” chỉ vì bấm Revoke Link.** Báo cáo nên nói rõ **quyền tải mới đã bị chặn ở đâu**, những bản xuất đã gửi/tải nào còn ngoài phạm vi kiểm soát trực tiếp và quy trình thông báo/xử lý bên nhận khi cần.

## 10. One-time link không đơn giản là “lượt tải = 1”

Một link được quảng cáo “chỉ tải một lần” có thể bị dùng bởi:

- Email/chat link preview hoặc bộ quét URL tự động trước khi người nhận mở.
- Browser gửi `HEAD` trước `GET`.
- Download manager yêu cầu `Range` để tiếp tục file lớn.
- Retry do mạng lỗi giữa chừng.
- Hai client gửi yêu cầu đồng thời.

Nếu hệ thống **đếm mọi HTTP request như một lần tải**, người nhận hợp lệ có thể bị khóa trước khi nhận file. Nếu chỉ đánh dấu sử dụng sau khi tải xong, nhiều request đồng thời có thể cùng đi qua.

**Thiết kế nên nêu rõ semantics**, chẳng hạn:

1. Link mở **trang xác thực và xác nhận hành động** trước khi tạo phiên tải.
2. Server kiểm tra người nhận, asset, version, policy và hạn tại thời điểm bắt đầu.
3. Đổi token mời sang một **download session** được kiểm soát trong transaction/atomic state transition.
4. Có quy tắc rõ cho retry/resume/range trên **cùng session**, thời hạn ngắn và scope hẹp.
5. Không ghi raw token, bảo vệ khỏi reuse ngoài session đã cấp.
6. Báo cáo **download started/completed/partial** theo khả năng quan sát, không mặc định kết luận bên nhận đã đọc/tiếp nhận đầy đủ.

Ngay cả one-time link cũng **không ngăn người nhận lưu và chuyển tiếp file đã tải**. Nếu nội dung cần bảo vệ cao, một viewer xác thực có kiểm soát có thể phù hợp hơn; vẫn không thể bảo đảm chống mọi cách chụp/sao chép.

## 11. Export review bắt đầu từ bản dữ liệu tối thiểu

Trước khi tạo CSV/PDF/XLSX/JSON, reviewer cần xác định:

| Chiều giảm dữ liệu | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Rows** | Bao nhiêu record, của tenant/đơn vị và khoảng thời gian nào? | Chỉ chứng từ phát sinh trong kỳ đối soát. |
| **Fields** | Cột nào bên nhận thật sự cần? | `invoice_ref`, `amount_minor`, `currency`, `status`. |
| **Granularity** | Có thể tổng hợp theo ngày/nhóm thay vì từng người không? | Số đơn và doanh thu tổng theo ngày. |
| **Format** | Có cần toàn bộ workbook/PDF nguồn hay bản dẫn xuất? | File CSV có schema cố định từ projection. |
| **Transform** | Cần loại PII, mask, generalize, redact hoặc pseudonymize? | Omit số điện thoại và địa chỉ. |
| **Recipients** | Một đối tác nào? Có quyền tải và retention được duyệt không? | Partner kế toán đã xác minh. |
| **Time** | Export một lần hay tự động định kỳ? | Báo cáo mỗi tháng, không full dump tùy ý. |
| **Version** | Query/schema/source snapshot nào đã được review? | Policy v8, export job 27. |
| **Destination** | Download portal, managed transfer hay API? | Cổng xác thực của đối tác thay vì public bucket. |

Thứ tự tốt là **chỉ truy vấn trường/record cần thiết**, không phải `SELECT *` rồi mới cố xóa trường nhạy cảm khi xuất. Mask một phần **không phải giải pháp mặc định** nếu bên nhận không cần trường đó.

### Ví dụ projection

Nguồn `orders` có thể chứa `customer_name`, `delivery_phone`, `address`, `payment_ref`, `amount_minor`, `status`. Báo cáo đối soát chỉ cần:

```sql
-- :verified_tenant và khoảng thời gian là context được server xác minh.
-- Quyền EXPORT_RECONCILIATION phải được kiểm tra trước khi query.
SELECT
    invoice_ref,
    amount_minor,
    currency,
    payment_status
FROM invoice_records
WHERE tenant_id = :verified_tenant
  AND occurred_at >= :from_time
  AND occurred_at < :to_time
  AND export_eligible = TRUE
ORDER BY occurred_at, invoice_ref;
```

Đây là **query minh họa**; chỉ điều kiện `tenant_id` chưa đủ cấp quyền export. Cần kiểm tra **user/recipient/purpose**, giới hạn row count, schema và các yêu cầu nghiệp vụ. Tham số hóa giá trị, không ghép SQL tùy ý từ tên cột người dùng gửi.

## 12. Kiểm soát export ở nhiều lớp

Một kiến trúc export an toàn cần đặt **PEP** tại cả request và công đoạn phục vụ file.

```mermaid
flowchart LR
    U["Requester / Recipient"] --> API["Export Request API PEP"]
    API --> PDP["PDP: policy + purpose + scope"]
    META[("Trusted labels + consent/restriction metadata")] --> PDP
    REG[("Approval + recipient registry")] --> PDP
    PDP --> API
    API -->|"PERMIT / REVIEW"| JOB["Async export worker"]
    JOB --> Q["Scoped query + field projection"]
    Q --> SRC[("Source records")]
    Q --> VAL["Validate content, schema, metadata"]
    VAL --> ART[("Private export artifact + TTL")]
    ART --> GW["Authenticated download gateway PEP"]
    GW --> U
    JOB --> AUD[("Minimal audit + lineage")]
    GW --> AUD
    ART --> CLEAN["Expiry, revoke, delete, reconcile"]
```

**Hai thời điểm ra quyết định:**

- **Export request time:** người gọi có được tạo job với field/row/recipient và purpose đã xác minh không?
- **Download/share time:** người nhận có còn quyền với đúng artifact/version, link còn hiệu lực và policy còn cho phép không?

Nếu job chạy hàng giờ, approval/quyền hoặc dữ liệu có thể thay đổi giữa hai thời điểm. Không nên “approve một lần rồi cho tải bất kỳ kết quả nào” mà thiếu kiểm tra **source/content version hoặc snapshot scope**.

### Trường hợp job bất đồng bộ

1. Tiếp nhận request **không gồm raw dataset**.
2. Kiểm tra identity/tenant, action, purpose, field/row scope, quota và approval nếu có.
3. Worker chạy với **service identity tối thiểu**, không phải account quản trị có thể SELECT mọi tenant.
4. Query theo allowlist, có cơ chế đảm bảo tập dữ liệu nhất quán phù hợp.
5. Kiểm tra schema và nội dung bản xuất, gồm metadata và nguy cơ formula injection.
6. Ghi output vào **private storage** có quyền, mã hóa và retention đã duyệt.
7. Chỉ tạo share/download link sau khi artifact đạt điều kiện.
8. Kiểm tra lại quyền tại download; không phục vụ file nếu đã revoke/expire/stale.
9. Xóa file tạm, retry artifact và object hết hạn; ghi lineage và trạng thái xác minh.

**Không cho phép worker ghi thẳng vào public bucket rồi mới định đổi ACL thành private.** Nên tạo private từ đầu.

## 13. Pseudocode kiểm tra share và export

Mẫu dưới đây là **mô hình logic**, không phải code production hoàn chỉnh:

```text
function requestExport(actor, input):
    verifiedActor = identityService.requireAuthenticated(actor)
    source = catalog.loadTrustedAsset(input.assetRef)
    recipient = recipientRegistry.resolveVerified(input.recipientRef)

    policyRequest = {
        subject: verifiedActor,
        action: EXPORT_DATA,
        source: source.idAndVersion,
        tenant: source.tenantId,
        purpose: verifyBusinessPurpose(input.purposeRef),
        requestedRows: validateRowFilter(input.rowScope),
        requestedFields: validateFieldAllowlist(input.fieldScope),
        destination: recipient.idAndApprovedChannel
    }

    decision = pdp.evaluate(policyRequest)
    if decision.effect == DENY or decision.effect == INDETERMINATE:
        return DENIED
    if decision.effect == REQUIRE_REVIEW:
        return REVIEW_REQUEST_CREATED

    assert decision.mandatoryObligationsAreSupported
    job = persistExportJob(
        actorRef=verifiedActor.ref,
        sourceVersion=source.contentVersion,
        policyVersion=decision.policyVersion,
        scope=decision.approvedScope,
        recipientRef=recipient.ref,
        expiry=decision.artifactExpiry
    )
    enqueue(job.id)
    return JOB_ACCEPTED
```

Ở download:

```text
function downloadExport(request, actor):
    share = loadShareWithAtomicStateCheck(request.shareId)
    artifact = loadPrivateArtifact(share.artifactRef)

    require share.status == ACTIVE
    require now < share.expiresAt
    require share.artifactVersion == artifact.version
    require recipientIsAuthorized(actor, share.recipientPolicy)
    require artifact.status == AVAILABLE
    require currentLifecycleAndRestrictionsPermit(artifact, share.action)
    require approvedDestinationAndPurposeStillValid(share)
    require policyAndLabelVersionAreCompatible(share, artifact)
    auditMinimal(share.id, actor.ref, DOWNLOAD_ATTEMPT)

    return streamThroughControlledGateway(artifact)
```

Trong hệ thống thật, cần làm rõ **race condition** giữa revoke và bắt đầu/đang truyền file. Quy tắc có thể là chặn **request mới** ngay, đóng session đang hoạt động nếu kiến trúc cho phép và xác định giới hạn thu hồi với byte đã truyền. Không tuyên bố thu hồi tức thời tuyệt đối khi dữ liệu đã bắt đầu rời server.

## 14. Ví dụ kiến trúc Java/Spring Boot cho download gateway

Thiết kế ví dụ dưới đây tách **metadata policy** khỏi storage object. Đây là **pseudocode theo phong cách Java**, không phải API Spring Security đã cấu hình hoàn chỉnh:

```java
DownloadResource authorizeDownload(
        AuthenticatedPrincipal caller, String shareId) {

    ShareGrant grant = shareService.loadVerifiedGrant(shareId);

    if (!grant.isActive() || grant.isExpired()) {
        throw new AccessDeniedException("Share unavailable");
    }

    ExportArtifact artifact = exportRepository.loadMetadata(grant.artifactRef());

    PolicyDecision decision = policyDecisionPoint.evaluate(
        PolicyRequest.forDownload(
            caller.verifiedIdentity(),
            caller.verifiedTenant(),
            grant.recipientPolicy(),
            artifact.classification(),
            artifact.contentVersion(),
            grant.approvedPurpose(),
            grant.allowedAction()
        )
    );

    if (!decision.permitsDownload() ||
        !decision.mandatoryObligationsSupported()) {
        throw new AccessDeniedException("Download denied");
    }

    // Only storage key from trusted metadata, never arbitrary request path.
    // Private storage access must use a scoped service identity.
    return privateStorage.openArtifact(artifact.storageKey());
}
```

Không được lấy `object_key`, `bucket` hoặc `tenant_id` trực tiếp từ query parameter rồi mở object theo yêu cầu. `shareId` chỉ là khóa tra cứu; muốn bảo vệ link dạng bearer cần xác minh thêm token có đủ entropy và ràng buộc theo chính sách.

Một số obligation phải được thực hiện **trước khi mở stream**, như recipient authentication, record/field scope, watermark của artifact nếu có và chính sách content-type. Nếu cần **mask nội dung** thì nên thực hiện ngay khi sinh artifact đã kiểm tra; không giả định có thể che raw CSV sau khi đã stream một phần.

## 15. Schema cho share grant và export artifact

Để phân biệt quyền chia sẻ với nội dung file, có thể dùng hai thực thể:

```yaml
export_artifact:
  artifact_id: export_reconcile_027
  source_asset_ref: invoice_records
  source_version_ref: source_snapshot_58
  classification: CONFIDENTIAL
  categories: [FINANCIAL, TRANSACTIONAL]
  tenant_ref: tenant_shop
  purpose: PAYMENT_RECONCILIATION
  row_scope_ref: approved_period_filter_01
  field_allowlist:
    - invoice_ref
    - amount_minor
    - currency
    - payment_status
  format: CSV
  storage_state: PRIVATE
  version: 2
  validation_state: PASSED
  retention_policy_ref: export_short_lived_v2

share_grant:
  grant_id: share_27
  artifact_ref: export_reconcile_027
  artifact_version: 2
  action: DOWNLOAD
  recipient_ref: approved_accounting_partner
  link_type: AUTHENTICATED_GATEWAY
  purpose: PAYMENT_RECONCILIATION
  approval_ref: approval_108
  policy_version: 8
  status: ACTIVE
  expires_at: "Theo thời hạn được phê duyệt"
  revoke_on_permission_change: true
```

Đây là **mô hình metadata minh họa**, không phải file policy có thể dùng ngay. `expires_at` thực tế cần là mốc thời gian xác định và so theo cùng chuẩn thời gian; lời mô tả trên không đủ cho mã kiểm tra production. **Không đặt raw token/share URL** vào YAML audit hoặc config có quyền đọc rộng.

### SQL minh họa trạng thái share grant

```sql
CREATE TABLE share_grants (
    grant_id UUID PRIMARY KEY,
    artifact_id UUID NOT NULL,
    artifact_version BIGINT NOT NULL,
    tenant_id UUID NOT NULL,
    recipient_id UUID,
    action TEXT NOT NULL CHECK (action IN ('VIEW', 'DOWNLOAD')),
    status TEXT NOT NULL CHECK (
        status IN ('PENDING_REVIEW', 'ACTIVE', 'REVOKED', 'EXPIRED')
    ),
    purpose_code TEXT NOT NULL,
    approval_ref TEXT,
    created_by UUID NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    revoked_at TIMESTAMPTZ
);

CREATE INDEX share_grants_lookup_idx
    ON share_grants (tenant_id, artifact_id, status, expires_at);
```

Schema trên **chưa có tất cả ràng buộc** của hệ thống thực tế: quyền theo recipient, token hash (nếu dùng bearer), trạng thái artifact, dữ liệu approval version, audit/outbox và uniqueness phải được thiết kế thêm. Không suy `recipient_id IS NULL` nghĩa là public được phép; ngữ nghĩa phải do loại grant/policy xác định.

## 16. Token, chữ ký và ràng buộc với object version

Nếu tổ chức buộc dùng link capability, cần tối thiểu:

- Token sinh từ **cryptographic random generator**, không thể đoán/lấy lại từ ID hoặc timestamp.
- Token được đối chiếu an toàn; ví dụ server lưu **hash/HMAC của token đủ entropy**, không lưu bản rõ trong database/log.
- Grant map đến **một artifact/version**, một action và phạm vi người nhận (nếu có).
- Expiry được xác minh tại backend, không dựa vào đồng hồ client.
- Revoke state được tra tại điểm phục vụ nếu cần thu hồi linh hoạt.
- Rate limit/throttling và kiểm tra bất thường tải.
- Storage object không có ACL public ngoài ý muốn; key/path không lấy từ input tự do.
- HTTPS, audit tối thiểu, xử lý link lộ/rotate.
- Bản export có checksum hoặc content digest để phát hiện nội dung thay đổi sau approval.

**Ví dụ thiết kế:** `shareId` công khai chỉ dùng để định tuyến; một chuỗi bí mật riêng là **bearer credential**. Server dùng token hash để tìm grant và kiểm tra `artifact_id`, `artifact_version`, `status`, `expires_at` và quyền người nhận. Nếu grant được tạo cho **một người cụ thể**, yêu cầu login và kiểm tra đúng danh tính thay vì chỉ token.

**Không tự chế cơ chế mã hóa/chữ ký** nếu nền tảng đã có primitive đã kiểm chứng. Với presigned URL của object storage, phải xem xét những giới hạn về revocation, caching, response headers và thời hạn của hệ thống thực tế; đừng khẳng định “có chữ ký thì không bị chuyển tiếp”.

## 17. Đảm bảo review đúng bản file: version, digest và TOCTOU

Một rủi ro nguy hiểm là **time-of-check to time-of-use (TOCTOU)**:

1. Data owner xem `report_v3.pdf` và phê duyệt chia sẻ.
2. Trước khi link hoạt động, job export ghi đè cùng object key bằng `report_v4.pdf` có thêm PII.
3. Link cũ trỏ tới key không đổi nhưng thực tế phục vụ bản mới **chưa review**.

Cách thiết kế an toàn:

- Export artifact là **bản bất biến hoặc versioned** cho từng quyết định.
- Approval ràng buộc **artifact ID + content version + digest** khi phù hợp.
- Không sử dụng tên file có thể ghi đè làm bằng chứng định danh duy nhất.
- Khi source/schema thay đổi, job kiểm tra lại scope và policy trước khi tạo/deliver bản xuất mới.
- Nếu artifact bị thay đổi hoặc validation không còn phù hợp, chuyển `STALE/REVIEW_REQUIRED`, không tự cấp quyền cho bản mới.
- Download gateway xác minh **object version thực tế** khớp grant đã duyệt.
- Quy trình re-export sinh artifact mới với ID/version mới và review tương xứng.

**Checksum không phải thẩm quyền chia sẻ.** Nó giúp nhận ra byte đã thay đổi; việc file có được phép gửi cho người nhận vẫn cần policy và approval.

## 18. Review nội dung export: CSV, XLSX, PDF, DOCX, ảnh và archive

File export có thể chứa **dữ liệu không hiển thị trên màn hình preview**.

| Định dạng | Nguy cơ phổ biến | Kiểm tra cần thực hiện |
| --- | --- | --- |
| **CSV** | Trường vượt allowlist, lỗi escape, cell bắt đầu như công thức. | Schema, row/field scope, encoding, delimiter/quote, **CSV formula injection** khi mở bằng spreadsheet. |
| **XLSX** | Hidden/very hidden sheet, pivot cache, external links, comments, named range, metadata. | Xuất workbook mới đúng sheet/field, kiểm tra đối tượng ẩn và connection. |
| **PDF** | Text layer sau vùng che, annotations, form fields, attachment, metadata, OCR. | Redaction thực và kiểm tra bản cuối có thể trích nội dung không được phép hay không. |
| **DOCX** | Track Changes, comments, hidden text, embedded objects, custom properties. | Tạo bản chia sẻ riêng, loại revision/metadata ngoài phạm vi. |
| **PPTX** | Notes, hidden slides, biểu đồ có data nhúng, alt text. | Kiểm tra slide/notes/media/metadata. |
| **Ảnh** | PII trong pixel, EXIF, location và QR code. | Review ảnh, loại metadata không cần, kiểm tra nội dung hiển thị. |
| **ZIP/archive** | Chứa file bất ngờ, cấu trúc thư mục, filename nhạy cảm, manifest. | Allowlist file, kiểm tra thành viên/metadata, giới hạn kích thước và extraction. |
| **JSON** | Nested field, null/hidden property, serialized object nguyên vẹn. | DTO schema allowlist, deep inspection và contract tests. |

### CSV formula injection là vấn đề khác với masking

Một giá trị do người dùng kiểm soát bắt đầu bằng `=`, `+`, `-`, `@` (hoặc các chuỗi điều khiển theo ứng dụng spreadsheet) có thể được **diễn giải như công thức** khi mở CSV trong một số công cụ. **Đặt trường trong dấu ngoặc kép theo CSV chưa chắc ngăn thực thi công thức ở ứng dụng nhận.** Exporter cần xử lý theo định dạng và hành vi ứng dụng đích, dùng thư viện phù hợp và **kiểm thử trên các client spreadsheet thực tế**. Không tự khẳng định một mẹo prefix bất kỳ bảo vệ mọi trình đọc.

Việc giảm số field/row **không thay kiểm tra định dạng**; ngược lại, file an toàn về mặt CSV escaping vẫn có thể vi phạm minimization nếu chứa số điện thoại không cần thiết.

### PDF redaction phải là loại bỏ dữ liệu thật

Đặt hình chữ nhật đen đè lên tên khách **không loại văn bản bên dưới** khỏi file. Đối với bản phát hành, cần kiểm tra text layer, OCR, metadata, embedded files, annotation/revision và output cuối. **Giữ nhãn của bản gốc**, phân loại bản dẫn xuất sau kiểm chứng.

## 19. Review người nhận và điều kiện chia sẻ bên ngoài

Một quyết định “gửi cho đối tác” phải xác định đối tác nào, mục đích nào và **đối tác có thể làm gì với file**.

Các câu hỏi trọng tâm:

1. Người nhận là danh tính cá nhân, nhóm hay một tổ chức? Làm sao xác thực đúng?
2. Có thuộc phạm vi thỏa thuận và điều kiện xử lý/chia sẻ được đánh giá không?
3. Có cần xử lý ở vùng địa lý/hệ thống đặc biệt không?
4. Đối tác thật sự cần **raw file**, **projection**, **thống kê tổng hợp** hay API giới hạn trường?
5. Có cơ chế cập nhật/xóa/thu hồi theo hợp đồng và khả năng kỹ thuật thực tế không?
6. Dữ liệu có được phép tái chia sẻ sang nhà thầu phụ hoặc hệ thống khác không?
7. Mức độ bảo vệ của kênh nhận, quyền nội bộ bên nhận và retention đã được thống nhất không?
8. Có kênh báo nhận nhầm, lộ link hoặc gửi sai dữ liệu không?

**Nhãn Confidential không tự động cấm mọi chia sẻ hợp lệ**, nhưng quyền xem nguồn không tự cấp quyền export sang bất kỳ vendor nào. Một **policy/access exception** có thể cho phép một recipient nhận một dataset tối thiểu mà **không hạ nhãn nguồn thành Public**.

## 20. Review theo rủi ro và phê duyệt thay vì click xác nhận hình thức

Không phải mọi export phải đi qua cùng số bước duyệt. Có thể tự động chấp thuận **đầu ra đã thiết kế sẵn**, chẳng hạn báo cáo không chứa dữ liệu cá nhân và người nhận trong danh sách đã duyệt. Nhưng hạ mức bảo vệ hoặc export raw số lượng lớn cần mức kiểm soát tương xứng.

| Trường hợp | Gợi ý kiểm soát | Lưu ý |
| --- | --- | --- |
| Báo cáo tổng hợp đã duyệt | Rule kiểm tra schema, số liệu và recipient. | Cần kiểm tra nhóm nhỏ/tái nhận diện nếu có. |
| Download tài liệu của chính khách | Authn/Authz theo record, chính sách tải. | Không cho suy quyền từ ID có thể đoán. |
| Export đối soát theo contract | Field/row allowlist, recipient registry, audit, TTL. | Không gửi full Orders/Customers. |
| Share tài liệu Internal sang bên ngoài | Review scope, owner, mục đích và kênh. | Internal không có nghĩa tự được chia sẻ. |
| Tài liệu có PII/secret | Minimization, redaction, phân loại bản xuất, review theo rủi ro. | Không hạ nhãn chỉ vì scanner trả negative. |
| Public release | Review **đúng artifact**, quyền công bố và nội dung ẩn. | Công bố có thể khó thu hồi hoàn toàn. |
| Bulk export hàng nghìn record | Hạn mức, risk review, dry-run, kiểm tra recipient/destination. | Cẩn trọng khi lựa chọn hàng loạt. |

### Separation of duties

- **Requester** nêu nhu cầu và field/row scope.
- **Data owner** xác nhận dữ liệu, mục đích và độ cần thiết.
- **Security/Privacy/Compliance reviewer** tham gia theo rủi ro và nghĩa vụ áp dụng.
- **Approver được ủy quyền** quyết định cho đúng action/recipient/version.
- **Export service** chỉ thực thi decision hợp lệ.
- **Auditor/operator** kiểm tra kết quả, expired share, revocation và bản copy.

Với thay đổi làm **mở rộng quyền chia sẻ dữ liệu nhạy cảm**, người đề xuất không nên tự duyệt nếu policy yêu cầu separation of duties. **Quản trị viên lưu trữ** có khả năng kỹ thuật đọc file cũng không mặc nhiên có thẩm quyền công bố file đó.

## 21. Workflow review link và export hoàn chỉnh

```mermaid
flowchart TD
    A["Request: cần view/share/export"] --> B["Xác minh requester, purpose, recipient"]
    B --> C["Kiểm tra asset, label, version, scope và lifecycle"]
    C --> D{"Có phương án không export/ít dữ liệu hơn?"}
    D -- "Có" --> E["View/aggregate/projection phù hợp"]
    D -- "Không" --> F["Phân tầng rủi ro và kiểm tra điều kiện chia sẻ"]
    E --> F
    F --> G{"Policy decision"}
    G -- "DENY" --> H["Từ chối + reason code"]
    G -- "REQUIRE_REVIEW" --> I["Owner/approver xét bằng chứng, scope, expiry"]
    I --> J{"Approved đúng phạm vi?"}
    J -- "Không" --> H
    J -- "Có" --> K["Sinh derived artifact private có version"]
    G -- "PERMIT_WITH_OBLIGATIONS" --> K
    K --> L["Validate field/row, metadata, format, content"]
    L --> M{"Đạt điều kiện xuất?"}
    M -- "Không" --> H
    M -- "Có" --> N["Tạo grant/link recipient-scoped"]
    N --> O["Gateway kiểm tra quyền mỗi lần tải"]
    O --> P["Audit tối thiểu, monitor, revoke/expire"]
    P --> Q["Xóa artifact/bản tạm, reconcile lineage"]
```

Điểm cần ghi nhớ là **APPROVED không đồng nghĩa AVAILABLE**. Một export có thể được phê duyệt nhưng job sinh file thất bại, validation không đạt hoặc object storage chưa an toàn. Chỉ mở link sau khi artifact đã đạt kiểm tra và người nhận còn quyền.

## 22. State machine: export job, artifact và share grant không trộn thành một

Nên quản lý ba trạng thái riêng:

| Đối tượng | Trạng thái minh họa | Mục đích |
| --- | --- | --- |
| **Export request/job** | `REQUESTED`, `IN_REVIEW`, `APPROVED`, `GENERATING`, `FAILED`, `COMPLETED`. | Quy trình xét và sinh file. |
| **Export artifact** | `VALIDATING`, `AVAILABLE_PRIVATE`, `QUARANTINED`, `DELETE_PENDING`, `DELETED_VERIFIED`. | File vật lý/logic có dùng được và còn tồn tại không? |
| **Share grant** | `PENDING`, `ACTIVE`, `EXPIRED`, `REVOKED`, `STALE`. | Quyền người nhận đối với **đúng artifact/version**. |

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> ACTIVE: review + validation passed
    PENDING --> REJECTED: not allowed
    ACTIVE --> REVOKED: owner/policy revoke
    ACTIVE --> EXPIRED: expires_at reached
    ACTIVE --> STALE: artifact/recipient/policy changed
    STALE --> PENDING: new review
    REJECTED --> [*]
    REVOKED --> [*]
    EXPIRED --> [*]
```

Đây là state machine **share grant** minh họa; các chuyển trạng thái phải được kiểm tra ở backend, không chấp nhận `status=ACTIVE` từ payload do client tự ghi. Dù grant đã `EXPIRED`, file export **có thể vẫn đang tồn tại** cho mục đích được phép khác hoặc chưa được dọn; phải đối chiếu retention riêng.

## 23. Async export, giới hạn khối lượng và tính nhất quán

Một export hàng triệu dòng cần kiểm tra nhiều hơn quyền ở nút tải:

- **Row cap và scope:** người dùng không được chuyển `limit=100` thành `limit=all` nếu chưa có quyền.
- **Field allowlist:** dùng enum/schema đã duyệt, không ghép trực tiếp SQL từ `fields` client gửi.
- **Pagination/chunking:** đảm bảo không bỏ sót hoặc trùng record khi dữ liệu đổi giữa các batch; cân nhắc snapshot isolation/cursor ổn định phù hợp.
- **Time window:** mốc `from/to` và timezone phải được định nghĩa rõ.
- **Tenant boundary:** filter tenant/ownership phải thực thi ở mỗi query và worker, không chỉ trong giao diện.
- **Resource quotas:** giới hạn thời gian, số hàng, dung lượng file và số job đồng thời để tránh lạm dụng.
- **Staleness:** nguồn hoặc policy đổi trong khi đang sinh artifact phải có quy tắc rõ về tiếp tục, hủy hoặc review lại.
- **Integrity:** kiểm tra số dòng, schema, checksum và lỗi encode.
- **Retry/idempotency:** một job retry không được tạo hàng loạt file không kiểm soát.
- **Temporary storage:** file trung gian và chunk phải có phân loại, quyền và cleanup.

**Đối soát artifact với phạm vi đã phê duyệt**, không chỉ kiểm tra worker trả trạng thái `SUCCESS`. Một file 2 GB có thể sinh thành công nhưng chứa nhiều trường ngoài mục đích.

### Tập dữ liệu nguồn thay đổi khi export

Hai chính sách hợp lệ có thể tồn tại tùy mục đích:

1. **Xuất snapshot tại một mốc:** ghi rõ snapshot/transaction version và kiểm tra tính nhất quán.
2. **Xuất dữ liệu mới nhất tại download:** cần sinh hoặc đánh giá lại để không cấp link cũ cho nội dung đã thay đổi.

Không có lựa chọn nào tự đúng cho mọi mục đích. Bản phục vụ phải có **version và policy scope** được mô tả tường minh cho reviewer lẫn người nhận.

## 24. Link preview, bot và hành vi tải ngoài ý muốn

Khi một link được gửi qua email/chat, hệ thống chống phishing hoặc preview có thể truy cập URL tự động. Hệ quả:

- Link một lần có thể bị “dùng” trước người nhận.
- Log có thể ghi truy cập từ bot, gây hiểu nhầm đã download.
- Dữ liệu trong preview có thể được giữ ở bên thứ ba.
- Nếu link trực tiếp tải file, bot có thể nhận file ngay khi nhận tin.
- Metadata như tên file, tiêu đề và thumbnail có thể tiết lộ thông tin dù chưa mở nội dung.

**Biện pháp thiết kế:**

- Với dữ liệu nhạy cảm, link nên mở **landing page xác thực** chứ không truyền bearer credential để tải file ngay qua preview.
- Dùng **hành động xác nhận rõ** trước khi cấp phiên tải, không coi `HEAD/GET` bất kỳ là chấp thuận của người dùng.
- Không đặt tên khách, số định danh hoặc nội dung bí mật trong title/path/preview.
- Tách **link invitation** khỏi **download capability** ngắn hạn được cấp sau khi xác minh.
- Phân biệt `link_visited`, `download_authorized`, `download_started` và `download_completed` trong audit, với giới hạn quan sát phù hợp.

Không thể kiểm soát mọi hành vi preview ở bên nhận; mục tiêu là **không lộ payload cho truy cập chưa được xác thực/ủy quyền**.

## 25. Storage, cache và CDN: nơi link hết hạn vẫn có thể để lại dữ liệu

Một file có thể đi qua:

```mermaid
flowchart LR
    SRC[("Nguồn có nhãn")] --> EXP["Export worker"]
    EXP --> OBJ[("Private object storage")]
    OBJ --> GW["Share/download gateway"]
    GW --> REC["Recipient"]
    GW --> CDN[("CDN / reverse proxy cache")]
    OBJ --> BK[("Backup / object versions")]
    REC --> COPY[("Recipient-side copy")]
    GW --> AUD[("Minimal audit")]
    OBJ --> DEL["Retention / deletion workflow"]
    DEL --> BK
```

Cần xác định rõ **những nhánh thật sự có trong hệ thống**; sơ đồ này chỉ minh họa các điểm có thể tạo bản sao.

### Bảo vệ theo nơi lưu

| Điểm lưu | Kiểm soát |
| --- | --- |
| Object storage | Private từ đầu, IAM tối thiểu, mã hóa, key, ACL/bucket policy và object version. |
| Download gateway | Authn/Authz, link status, token validation, content version, rate limit và audit. |
| CDN/reverse proxy | Không cache nội dung nhạy cảm ngoài scope; cấu hình cache header, key, invalidation phù hợp. |
| Browser/client | Không tuyên bố file đã tải là có thể thu hồi; hướng dẫn xử lý và thời hạn phù hợp. |
| Temporary files | Dọn file staging/chunk và job retry; không để trong public temp directory. |
| Object versions | Xử lý version cũ, delete marker, retention lock theo cơ chế sản phẩm. |
| Backups | Thời hạn giữ, quyền restore và reconciliation sau restore. |
| Vendor/recipient | Điều kiện dùng tiếp, xóa, tái chia sẻ, thông báo sự cố theo thỏa thuận. |

Đối với nội dung nhạy cảm, cân nhắc `Cache-Control: no-store` và chính sách cache tương ứng, nhưng **header HTTP không thể xóa bản đã tải hoặc bảo đảm mọi trung gian tuân thủ**. Nếu cache/CDN đã chứa file, thu hồi cần xử lý cả cơ chế invalidation/purge và xác minh các điểm phục vụ.

## 26. Tải nhầm và thu hồi: quy trình ứng phó theo thực tế

Khi phát hiện link gửi sai người nhận hoặc export sai trường:

1. **Dừng nguồn phát:** revoke grant, đóng endpoint share, ngừng job/export mới.
2. **Hạn chế truy cập:** cập nhật quyền object/gateway/CDN, khóa download session nếu khả thi.
3. **Xác định phạm vi:** artifact version, rows/fields, classification, recipients và thời điểm có thể truy cập.
4. **Kiểm tra đã tải chưa:** dựa trên log/receipt có giới hạn; không khẳng định chắc chắn bên nhận không có file khi thiếu bằng chứng.
5. **Liên hệ đúng quy trình:** security/privacy/data owner và bên nhận theo trách nhiệm/nghĩa vụ áp dụng.
6. **Dọn bản điều khiển được:** artifact server, temp, cache, preview, link token, bản sao trong phạm vi quản lý.
7. **Xử lý bản không kiểm soát trực tiếp:** ghi rõ giới hạn, yêu cầu xử lý từ bên nhận nếu có căn cứ và kênh phù hợp.
8. **Khắc phục nguyên nhân:** field allowlist, recipient lookup, policy, UI, approval, signed URL, TTL và negative tests.
9. **Theo dõi tái diễn:** so sánh trạng thái xóa/revoke và báo cáo outcome trung thực.

**Không đưa link nhạy cảm hoặc raw export vào ticket điều tra** chỉ để tiện trao đổi. Sử dụng ID artifact, decision, metadata và kho bằng chứng có quyền.

## 27. Data deletion, retention và xử lý bản xuất tồn lưu

Link có thể hết hạn sau vài phút nhưng **file export có thể vẫn tồn tại** hàng tuần hoặc đi vào backup. Do đó phải quản lý retention riêng cho:

- **Source data:** theo mục đích, nghĩa vụ và vòng đời nguồn.
- **Derived/export artifact:** theo nhu cầu chia sẻ và thời hạn được duyệt.
- **Share grant/token metadata:** vừa đủ để xác minh, chặn và giải trình.
- **Audit logs:** metadata tối thiểu theo mục đích kiểm toán/điều tra.
- **Preview/cache/index:** đồng bộ xóa/thu hồi theo nguồn và artifact.
- **Object versions/backups:** giữ theo cơ chế và nghĩa vụ thực tế, quản lý restore.
- **Recipient-side copy:** theo điều kiện tiếp nhận, không thể tự xóa chỉ bằng API nguồn.

### Khi người dùng yêu cầu xóa dữ liệu

1. Kiểm tra phạm vi và nghĩa vụ giữ hợp lệ tại nguồn.
2. Tìm các **export artifact và grant** có lineage liên quan.
3. Revoke quyền mới phù hợp, xử lý artifact/copy server trong phạm vi.
4. Cập nhật cache/index, export scheduled, event, preview và nơi nhận có liên quan.
5. Đối soát bản backup/restore: không phục vụ lại thông tin đã xóa/hạn chế từ snapshot cũ.
6. Ghi trạng thái **đã xử lý, đang chờ, còn giữ có căn cứ** mà không lưu payload vào audit.

**Xóa file export không đồng nghĩa xóa source record**, và xóa source không tự xóa mọi file xuất trước đó. Data map phải cho phép tìm cả hai chiều.

## 28. Logging và audit của thao tác share/export

**Nên ghi:**

- Event type: `SHARE_REQUESTED`, `SHARE_APPROVED`, `EXPORT_CREATED`, `DOWNLOAD_DENIED`, `GRANT_REVOKED`, `CLEANUP_VERIFIED`.
- Actor/recipient reference ở mức tối thiểu cần thiết.
- Source/derived asset reference, version, classification hoặc risk tier nếu phù hợp.
- Policy version, decision ID, purpose code và reason code.
- Thời điểm, trạng thái và số hàng/field được duyệt (không chứa giá trị).
- Outcome và lỗi kỹ thuật không mang raw nội dung.

```json
{
  "event": "export_download_denied",
  "grant_ref": "share_27",
  "artifact_ref": "export_reconcile_027",
  "actor_ref": "partner_user_ref_8",
  "reason_code": "EXPIRED_GRANT",
  "policy_version": 8,
  "outcome": "DENIED",
  "occurred_at": "2026-11-30T09:30:00Z"
}
```

**Không nên ghi:** nguyên signed URL, bearer token, raw query parameter chứa bí mật, CSV content, file đính kèm, số điện thoại hoặc thông tin thanh toán. Tên file/path cũng có thể chứa PII; dùng opaque asset ID là tốt hơn.

Audit log cũng có thể chứa dữ liệu liên kết tới người dùng; phải áp **classification, phân quyền, retention và quy trình xóa riêng**. Không tăng dữ liệu thu thập chỉ để chứng minh đã chia sẻ đúng.

## 29. Vận hành theo KPI: không chỉ đếm số link được tạo

| KPI | Điều cần đo | Tác dụng |
| --- | --- | --- |
| **Export volume by category/purpose** | Số lượng và dung lượng export theo loại dữ liệu và mục đích. | Phát hiện copy thừa/bulk export bất thường. |
| **Field/row minimization compliance** | Tỷ lệ artifact đúng schema và phạm vi đã duyệt. | Kiểm tra minimization thực tế. |
| **Public-link exposure** | Số grant kiểu anyone-with-link trên dữ liệu không công khai. | Đưa rủi ro tới review và dọn. |
| **Recipient validation failures** | Số lần recipient không được xác minh/không khớp. | Phát hiện chia sẻ nhầm. |
| **Expired link still usable** | Link hết hạn nhưng vẫn tải được ở bất kỳ điểm phục vụ nào. | Chỉ tiêu kiểm soát nghiêm trọng. |
| **Revocation propagation lag** | Từ revoke đến gateway/CDN phản ánh quyền mới. | Đánh giá giới hạn thu hồi. |
| **Export validation failures** | File có cột thừa, metadata ẩn, format không đạt. | Ngăn phát hành artifact lỗi. |
| **Stale approval attempts** | Dùng approval cũ cho source/artifact version mới. | Phát hiện TOCTOU và kiểm soát phiên bản. |
| **Export cleanup verified rate** | Tỷ lệ file hết hạn đã xác minh xóa theo chính sách. | Tránh chỉ đổi trạng thái mà giữ file. |
| **Shared-copy lineage coverage** | Bao nhiêu file xuất có source, owner, purpose, recipient và TTL. | Tìm bản copy không quản trị. |
| **Download error/partial rate** | Phát sinh lỗi và tải dở do thiết kế link. | Tránh gây gián đoạn nghiệp vụ không cần. |
| **External sharing incidents** | Sai người nhận, sai nội dung, link rò hay export vượt scope. | Dẫn tới điều tra và cải tiến policy. |

Đặt **ngưỡng và SLA theo rủi ro và nhu cầu thực tế**, không gán một thời hạn 24 giờ cho mọi trường hợp. Tỷ lệ tạo link nhanh **không phải thước đo chất lượng** nếu hệ thống phát tán dữ liệu quá mức.

## 30. Kiểm thử bảo mật và chức năng link/export

Kiểm thử phải quan sát **HTTP response, payload thực tế, object permissions, cache, log, recipient và lifecycle**, không chỉ kiểm tra giao diện hiển thị “link expired”.

| Test case | Điều kiện | Kỳ vọng |
| --- | --- | --- |
| **Cross-tenant share** | Tenant A tạo link tới artifact tenant B. | Từ chối ở server, không lộ file/metadata không được phép. |
| **Forward authenticated link** | Link cho recipient X gửi sang Y. | Y không có quyền nếu policy yêu cầu X. |
| **Forward bearer link** | Token bị chuyển tiếp. | Hệ thống nhận biết giới hạn mô hình; không tuyên bố identity binding nếu không có. |
| **Token đoán được** | Thử ID tuần tự, token ngắn. | Token được tạo bằng nguồn mật mã và không suy ra từ ID. |
| **Expired link** | Sau mốc expiry, thử gateway/CDN. | Không cấp download mới qua các điểm phục vụ có kiểm soát. |
| **Revoked grant** | Thu hồi trước TTL. | Gateway chặn request mới, cache/URL theo chiến lược thu hồi. |
| **Wrong artifact version** | File bị thay sau review. | `STALE`, không phục vụ bản mới. |
| **Share source instead of derivative** | Approval dành cho bản PDF đã redact, URL trỏ file gốc. | Từ chối; version/content identity không khớp. |
| **Omitted field test** | Export Finance chứa `delivery_phone` giả. | Schema validation fail, không cấp link. |
| **Hidden content** | XLSX có hidden sheet hoặc PDF text layer. | Review/validation phát hiện nội dung vượt scope. |
| **CSV formula injection** | Dữ liệu nhập bắt đầu như công thức. | File xuất được xử lý/kiểm tra theo ứng dụng nhận, không thực thi ngoài ý muốn. |
| **Unauthorized bulk export** | Người chỉ được xem từng record yêu cầu full table. | Deny/review theo policy, không tạo file. |
| **Row scope escalation** | Client thay `tenant_id` hoặc `limit`. | Server dùng scope đã duyệt, không tin client. |
| **Job retry** | Worker lỗi và chạy lại. | Không có nhiều public artifact không kiểm soát, idempotent. |
| **Share link in logs** | Gateway nhận token URL. | Token không xuất hiện trong log/APM/analytics. |
| **Link preview crawler** | Bot kiểm tra HEAD/GET trước người nhận. | Không cấp raw content trước xác thực; one-time semantics không bị phá bất ngờ. |
| **CDN cache after revoke** | URL từng được cache. | Không còn phục vụ trái policy hoặc ghi nhận giới hạn nếu không kiểm soát được. |
| **PDP unavailable** | Policy service timeout. | Không fallback cho tải dữ liệu nhạy cảm. |
| **Invalid recipient** | Partner/role bị thu hồi quyền. | Không tạo/tải grant mới. |
| **Object path injection** | Client gửi key hoặc path lạ. | Chỉ truy vấn storage key từ metadata đáng tin. |
| **Backup restore** | Snapshot chứa export đã bị xóa. | Restore áp lại trạng thái xóa/quyền, không phát link trái policy. |
| **Cleanup failure** | Job đánh dấu xóa nhưng object còn. | Trạng thái chưa verified, cảnh báo đối soát. |

### Bất biến quan trọng

```text
A. A share grant cannot expand the approved row/field/recipient scope.
B. An approved version cannot be silently replaced by different content.
C. An expired or revoked grant cannot authorize a new download.
D. A requester authorized to VIEW cannot automatically EXPORT_RAW.
E. Sensitive export files are private before and after link creation.
F. Required redaction/masking obligations cannot be skipped by a failing worker.
G. Audit, logs and preview do not expose bearer link secrets.
H. Deletion and policy revocation propagate to controllable derived copies.
```

Dùng synthetic marker để test leak; không đưa PII khách thật vào bộ kiểm thử, log hoặc báo cáo lỗi.

## 31. Case study: chia sẻ chứng từ đối soát và công bố tài liệu mẫu

**Bối cảnh:** Một nền tảng bán hàng có:

- **Orders DB**: đơn, người nhận, địa chỉ, điện thoại, mã thanh toán, trạng thái.
- **Invoices DB**: tham chiếu hóa đơn, tổng tiền và trạng thái đối soát.
- **Contracts**: hợp đồng PDF có thông tin cá nhân và comment nội bộ.
- **Analytics**: báo cáo tổng hợp từ đơn/hóa đơn.
- **Export service**: tạo CSV và PDF lưu ở object storage.
- **Sharing service**: hỗ trợ anyone-with-link, mặc định giữ link 30 ngày, chưa có approval theo field.
- **Support tickets**: thường đính kèm URL tải và screenshot.

Một nhóm kinh doanh muốn **gửi toàn bộ Orders CSV** cho đối tác kế toán “để tiện đối soát” và đồng thời **đưa một bản hợp đồng mẫu lên website**. Đội kỹ thuật đề xuất xuất file nguyên bản, tạo presigned URL hiệu lực 30 ngày, gửi qua email và xóa link khi hợp đồng kết thúc.

### Nhiệm vụ

1. Phân biệt nhu cầu **đối soát** với **công bố mẫu hợp đồng**; xác định source và derived artifact.
2. Đề xuất tập **field/row tối thiểu** cho đối tác kế toán; lý giải vì sao không cần điện thoại, địa chỉ.
3. Mô tả cách tạo **bản hợp đồng công khai** mà không hạ nhãn file nguồn.
4. Chọn hình thức **link xác thực/capability/presigned URL**, giải thích trade-off recipient binding, chuyển tiếp và revoke.
5. Thiết kế metadata **approval, purpose, version, recipient, action, expiry, retention, lineage**.
6. Nêu các điểm có thể lưu URL/file: email, chat, CDN, object storage, cache, logs, bản tải và backup.
7. Xác định vì sao **xóa link** không đồng nghĩa **xóa export/bản copy**.
8. Viết ít nhất **sáu negative tests** cho cross-tenant, stale version, forwarded link, CSV/PDF metadata, revoked link và log token.
9. Đặt bốn KPI và một quy trình xử lý khi link bị gửi nhầm.
10. Tình huống mở rộng: khách có yêu cầu xóa dữ liệu hợp lệ sau khi export, hệ thống phải đối soát những bản nào?

### Gợi ý đáp án

| Hạng mục | Thiết kế phù hợp | Giải thích |
| --- | --- | --- |
| **Reconciliation export** | Tập `invoice_ref`, `amount_minor`, `currency`, `payment_status`, khoảng thời gian/tenant đã duyệt. | Không cần full Orders, PII giao nhận hoặc dữ liệu ngoài kỳ. |
| **Recipient** | Tài khoản đối tác được xác thực ở portal hoặc kênh managed transfer. | Tránh link bearer có thể bị forward khi có thể dùng danh tính. |
| **Share grant** | Gắn artifact ID/version, `DOWNLOAD`, recipient, mục đích, TTL và trạng thái revoke. | Quyền chia sẻ độc lập với quyền xem nguồn. |
| **Object** | Private, mã hóa, TTL file riêng, không public ACL. | Hết hạn link không tự xóa file. |
| **Contract source** | Giữ nhãn theo nội dung gốc. | Bản gốc có dữ liệu riêng cần giữ/quản lý. |
| **Public contract template** | Tạo bản dẫn xuất, redaction thật, review text/metadata/attachment và quyền công bố. | Chỉ bản được duyệt có thể phát hành. |
| **Audit** | Ref, decision, outcome, version, không raw token/file. | Giải trình mà không nhân thêm dữ liệu nhạy cảm. |
| **Deletion** | Quản lý file export, cache, object versions, logs, recipient và restore. | Đảm bảo xử lý đúng phạm vi và ghi giới hạn thực tế. |

**Đối với signed URL:** Có thể dùng cho một artifact cụ thể với TTL hợp lý, nhưng nếu yêu cầu thu hồi ngay theo từng người nhận, nên ưu tiên gateway kiểm tra grant; không dựa vào việc đổi UI sang `REVOKED` khi URL đã ký còn được storage chấp nhận.

**Negative tests mẫu:** tenant B không tải file tenant A; recipient khác không tải authenticated grant; artifact version đổi gây stale; PDF đen chữ nhưng text layer còn làm validation fail; XLSX có hidden sheet bị loại; CSV cell dạng công thức được xử lý; token không xuất hiện trong APM; revoke chặn gateway; job cleanup lỗi tạo alert.

**Bài học của tình huống:** Chính sách tốt không chỉ làm **URL khó đoán/hết hạn**, mà **giảm dữ liệu được đưa vào file**, xét đúng người nhận và kiểm soát bản sao ở mọi điểm.

## 32. Những anti-pattern thường gặp

**“Tôi có quyền xem nên có quyền export toàn bảng.”** Sai; cần quyền hành động, phạm vi và purpose riêng.

**“Chỉ người có link mới tải được nên cứ coi là private.”** Nếu link là bearer credential, mọi người có được URL có thể dùng trong phạm vi hiệu lực; rủi ro forward/log vẫn tồn tại.

**“Link hết hạn nghĩa là file đã xóa.”** Hết quyền tải mới khác với xóa object, cache, backup và file bên nhận đã lưu.

**“Đổi trạng thái REVOKED trong DB là thu hồi presigned URL tức thì.”** Nếu storage xác minh chữ ký trực tiếp mà không tra DB, URL có thể còn hiệu lực theo cơ chế của nền tảng.

**“File chỉ có vài cột đang hiện trên Excel.”** Sheet ẩn, pivot cache, metadata và cột ẩn vẫn có thể chứa dữ liệu gốc.

**“PDF tô đen đã loại dữ liệu.”** Text layer và file nhúng vẫn có thể trích xuất, cần redaction thật.

**“Một time-limited link đủ cho dữ liệu Restricted.”** Độ nhạy cảm cao có thể cần xác thực người nhận, giới hạn scope, approval và kiểm soát nội dung mạnh hơn.

**“Đã approve file v1 thì file v2 dùng cùng link được.”** Nội dung mới chưa được review; cần version binding và review lại.

**“Mã đơn không phải PII vì không có tên.”** Mã có thể liên kết với cá nhân qua dữ liệu khác; phải xét ngữ cảnh.

**“Chỉ cần mask sau khi tạo export.”** Raw artifact/tạm đã được tạo ở storage hoặc log; nên projection tối thiểu từ query và kiểm tra trước phát hành.

**“Bỏ cache-control là đủ.”** Cache, CDN, preview, browser và recipient có cách lưu riêng; cần kiến trúc xử lý bản sao và giới hạn thực tế.

**“Chỉ xóa các link trong database để tuân retention.”** File export và bản dẫn xuất phải có vòng đời riêng.

**“One-time link luôn là một GET duy nhất.”** Preview bot, HEAD, retry và tải dở có thể phá semantics nếu không thiết kế phiên tải.

**“Watermark khiến file không thể bị chia sẻ tiếp.”** Watermark có thể hỗ trợ truy vết/nhắc trách nhiệm, không chặn sao chép.

**“Nếu có audit thì nên ghi cả URL và nội dung.”** Audit chứa token/payload sẽ tạo thêm đường rò; ghi metadata tối thiểu.

## 33. Checklist thực thi review link và export

- [ ] Đã xác định **purpose** và xét phương án **không export** trước khi tạo file/link.
- [ ] Có phân biệt **view, share link, download/export, public publish và vendor transfer**.
- [ ] Source và derived artifact được định danh, gắn classification/category, tenant, owner, content version và lineage.
- [ ] Đã kiểm tra quyền **của người yêu cầu lẫn người nhận**, không chỉ quyền xem nguồn.
- [ ] Quyết định chia sẻ xét subject, object, action, purpose, recipient, destination, lifecycle và nghĩa vụ áp dụng.
- [ ] Export được giảm **row, field, khoảng thời gian và mức chi tiết**, ưu tiên aggregate/projection.
- [ ] Không tạo file bằng `SELECT *`/serialize nguyên entity rồi chỉ ẩn cột ở UI.
- [ ] PDF/Office/CSV/JSON/ảnh/archive được review **nội dung ẩn và metadata** của bản đầu ra.
- [ ] CSV được kiểm thử nguy cơ **formula injection** ở ứng dụng đích.
- [ ] Public release chỉ áp cho **artifact đã duyệt** chứ không tự hạ nhãn nguồn.
- [ ] Có chính sách chọn **authenticated share** hay capability/signed URL dựa trên nguy cơ chuyển tiếp và nhu cầu revoke.
- [ ] Link có scope hẹp, TTL phù hợp, token khó đoán; không log bearer token/presigned URL.
- [ ] Nếu cần revoke per-link nhanh, điểm phục vụ kiểm tra **trạng thái hiện hành** thay vì tin mỗi chữ ký lưu trữ.
- [ ] Grant/approval được ràng buộc **artifact ID/version/digest khi phù hợp**, action và recipient.
- [ ] Export artifact được lưu **private từ đầu**, có kiểm tra schema/content trước khi cấp link.
- [ ] API export và download gateway đều là PEP; PDP lỗi/nhãn thiếu/obligation không thực hiện được phải xử lý an toàn.
- [ ] Có xác thực tenant, object ownership, row-level permission và hạn mức bulk export.
- [ ] Job async có version/scope, resource quota, retry/idempotency, xử lý dữ liệu tạm và dữ liệu lỗi.
- [ ] Đã cân nhắc bot preview, HEAD, range/resume và retry khi thiết kế link một lần.
- [ ] Cache/CDN/storage/object versions có quyền, invalidation và kế hoạch revoke/cleanup.
- [ ] Link expiry, revocation, artifact deletion và recipient-side copy được báo cáo **tách biệt**.
- [ ] Có retention và xóa cho source, artifact, cache, logs, backup và bản đã chia sẻ trong phạm vi thực tế.
- [ ] Restore từ snapshot cũ không tái công bố file hoặc dữ liệu đã phải xóa/hạn chế.
- [ ] Audit ghi decision, action, ref, outcome; không lưu raw URL/token/file.
- [ ] Có negative tests cho forwarded/wrong-tenant link, revoked/expired grant, stale artifact, PII/hidden data trong export và token log.
- [ ] KPI đo mức tối thiểu hóa, quyền người nhận, link còn sử dụng sau revoke và mức hoàn thành cleanup.
- [ ] Có quy trình phát hiện **gửi nhầm người nhận**, hạn chế truy cập, đánh giá sự cố và xử lý bản copy ngoài hệ thống.
- [ ] Có review trigger khi schema, label, content, người nhận, purpose, policy, hợp đồng hoặc retention thay đổi.

## 34. Tổng kết

**Review link và export** là một kiểm soát toàn vòng đời của **minimization chia sẻ**. Việc tạo một URL hay file là hành động thay đổi phạm vi dữ liệu có thể được đọc và sao chép; vì thế cần quyết định **có phải chia sẻ không, nội dung nào thực sự cần, ai là người nhận, quyền nào được cấp và trong bao lâu**.

Một hệ thống có trách nhiệm sẽ **giảm dữ liệu trước khi xuất**, tạo bản dẫn xuất đúng mục đích, xét quyền của requester lẫn recipient, kiểm tra **nội dung ẩn và version**, bảo vệ token/link, rồi tiếp tục kiểm tra quyền tại điểm tải và quản lý **expire, revoke, retention, deletion, cache, backup và bản sao bên nhận**.

**Mức độ an toàn không được đo bằng số link có password hoặc TTL ngắn**, mà bằng khả năng chứng minh rằng **chỉ dữ liệu cần thiết đến đúng người nhận qua kênh được phê duyệt, không thể dùng link/approval lỗi thời để vượt phạm vi và mọi bản sao kiểm soát được đều có vòng đời rõ ràng**.

