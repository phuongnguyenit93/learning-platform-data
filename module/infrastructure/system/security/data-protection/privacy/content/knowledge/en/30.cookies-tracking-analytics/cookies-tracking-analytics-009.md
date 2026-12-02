# Tắt tracking khi người dùng phản đối

## 1. Bài toán: một lựa chọn quyền riêng tư phải thay đổi hành vi hệ thống

Một website bán hàng sử dụng cookie phân tích, pixel đo lường quảng cáo, hệ thống cá nhân hóa gợi ý sản phẩm và SDK đo lường trên ứng dụng di động. Người dùng chọn **“Phản đối theo dõi để tiếp thị”**, nhưng sau đó trình duyệt vẫn gửi sự kiện xem sản phẩm tới mạng quảng cáo. Giao diện đã hiện “Đã lưu lựa chọn”, trong khi quyền riêng tư thực tế chưa được thực thi.

**Tắt tracking khi người dùng phản đối** là việc chuyển lựa chọn hợp lệ của họ thành chính sách kỹ thuật được áp dụng trên mọi điểm thu thập, xử lý và chia sẻ dữ liệu theo dõi có liên quan. Đây là chủ đề của chương **Cookie, tracking và analytics** thuộc module **SECURITY_DATA_PROTECTION_PRIVACY**. Nó gắn trực tiếp với cách tiếp cận **Privacy by Design**: xác định mục đích trước khi thu thập, giảm lượng dữ liệu lấy vào hệ thống, giải thích minh bạch, kiểm soát bên nhận, giới hạn lưu giữ và hỗ trợ quyền của chủ thể dữ liệu.

Bài học giúp người học:

1. Phân biệt **phản đối xử lý**, **rút lại đồng ý** và **tắt tùy chọn theo dõi** trên giao diện.
2. Xác định hoạt động nào phải dừng theo **mục đích, cơ sở xử lý và quy định áp dụng**.
3. Thiết kế cơ chế chặn tracking **trước khi SDK, pixel, cookie hoặc sự kiện máy chủ hoạt động**, đồng thời xử lý tracker đã khởi chạy.
4. Đồng bộ lựa chọn trên website, ứng dụng, API, máy chủ, tag manager và đối tác được tích hợp.
5. Chứng minh hiệu lực của lựa chọn bằng kiểm thử lưu lượng mạng, cookie, sự kiện backend và nhật ký kiểm toán được giảm dữ liệu.

## 2. Tracking là gì và vì sao việc “tắt” có nhiều lớp?

Trong phạm vi bài này, **tracking** là hoạt động thu thập, lưu hoặc liên kết tín hiệu về người dùng/thiết bị/phiên để nhận biết hành vi theo thời gian, đo lường, phân tích hoặc cá nhân hóa. Công nghệ có thể gồm cookie, local storage, mobile advertising ID, pixel ảnh, JavaScript SDK, API đo lường từ máy chủ, dấu vân tay trình duyệt, session replay hoặc những định danh liên kết hồ sơ.

| Cơ chế | Dữ liệu có thể liên quan | Khi người dùng phản đối cần kiểm tra |
|---|---|---|
| Cookie phân tích | Mã phiên, mã khách truy cập, sự kiện tương tác | Cookie có còn được ghi/đọc? Có tiếp tục gửi analytics event? |
| Pixel quảng cáo | Sự kiện xem trang, chuyển đổi, mã nhận dạng | Request mạng và sự kiện gửi từ máy chủ có được chặn? |
| Tag manager | Điều kiện kích hoạt nhiều nhà cung cấp | Có tag nào tải trước khi hệ thống biết lựa chọn? |
| SDK ứng dụng | Sự kiện mở màn hình, advertising ID, thiết bị | SDK đã khởi tạo có dừng thu thập? Có hàng đợi offline? |
| API tracking phía máy chủ | Chuyển đổi, lịch sử đơn hàng gửi đối tác | Backend có áp dụng lựa chọn trước khi gửi sự kiện? |
| Session replay/heatmap | Thao tác, cuộn trang, nhập liệu và vùng giao diện | Có dừng thu/ghi phiên và xóa dữ liệu tạm theo chính sách? |
| Fingerprinting | Tập thuộc tính trình duyệt/thiết bị dùng để liên kết | Có dừng lấy và kết hợp tín hiệu nhận dạng khi thuộc phạm vi phản đối? |

**Không gửi cookie** không đồng nghĩa **không tracking**: hệ thống vẫn có thể ghi lại IP, user ID hoặc chuyển sự kiện máy chủ tới đối tác. Ngược lại, một cookie thuần túy giữ lựa chọn quyền riêng tư có thể cần thiết để ghi nhớ “đã phản đối”, miễn được giới hạn đúng mục đích và không bị tận dụng để theo dõi hành vi.

## 3. Phân biệt phản đối, rút lại đồng ý và các mục đích thiết yếu

Để thực thi chính xác, hệ thống phải lưu ít nhất **mục đích** và **loại lựa chọn**. Các quyền và hậu quả pháp lý khác nhau tùy khuôn khổ, bối cảnh và cơ sở xử lý; không mặc định mọi dữ liệu hoặc mọi hình thức tracking đều dựa trên cùng một cơ sở.

| Tình huống | Ý nghĩa cần nhận biết | Hành vi hệ thống cần thiết kế |
|---|---|---|
| Người dùng **từ chối đồng ý** ngay từ đầu | Không cấp quyền cho hoạt động cần sự đồng ý | Không kích hoạt các tag/SDK/luồng xử lý thuộc mục đích cần đồng ý |
| Người dùng **rút lại đồng ý** đã cấp | Thay đổi lựa chọn cho hoạt động dựa trên đồng ý | Ngừng xử lý liên quan cho tương lai; xử lý dữ liệu đã thu theo quy định/chính sách áp dụng |
| Người dùng **phản đối** xử lý dựa trên lợi ích hợp pháp hoặc căn cứ khác có quyền phản đối tương ứng | Yêu cầu tổ chức đánh giá hoặc ngừng mục đích xử lý cụ thể theo luật áp dụng | Ghi nhận yêu cầu, áp dụng hạn chế tức thời khi thích hợp và xử lý theo quy trình quyền của chủ thể |
| Phản đối **tiếp thị trực tiếp** theo khuôn khổ có quy định tương ứng, ví dụ GDPR | Có quy tắc riêng nghiêm ngặt với mục đích tiếp thị trực tiếp, gồm profiling có liên quan | Ngừng xử lý dữ liệu cho mục đích tiếp thị trực tiếp trong phạm vi luật áp dụng |
| Tắt **analytics tùy chọn** trong cài đặt sản phẩm | Chính sách sản phẩm hoặc căn cứ xử lý quyết định hiệu lực | Chặn thu thập phân tích tùy chọn đã mô tả; không lén thay bằng kênh server-side |
| Xử lý **thiết yếu** cho đăng nhập, bảo mật hoặc giỏ hàng | Có thể có mục đích/cơ sở khác với tracking tiếp thị | Đánh giá riêng; không gộp bừa mọi cookie kỹ thuật vào mục đích tiếp thị |

Ví dụ, theo **GDPR, Điều 21**, phản đối xử lý cho **tiếp thị trực tiếp** có hệ quả khác so với phản đối xử lý theo lợi ích hợp pháp vì mục đích khác. Trong các trường hợp khác, tổ chức có thể cần đánh giá căn cứ tiếp tục xử lý theo yêu cầu pháp lý. Khi xây dựng sản phẩm tại Việt Nam hoặc đa quốc gia, cần đối chiếu **quy định hiện hành áp dụng và chính sách đã công bố**, thay vì coi một hành vi “opt-out” đơn giản là đáp án pháp lý cho mọi trường hợp.

Đồng thời, **phản đối hoặc rút lại đồng ý không mặc nhiên xóa mọi dữ liệu trong quá khứ**. Nghĩa vụ xóa, giới hạn xử lý, lưu giữ bằng chứng hoặc xử lý yêu cầu quyền của chủ thể được đánh giá riêng, có thời hạn và trách nhiệm cụ thể.

### 3.1. Định nghĩa “đã tắt tracking” có thể kiểm chứng

Với một mục đích đã bị từ chối/phản đối hợp lệ, hệ thống cần đạt các kết quả phù hợp phạm vi:

- Không bắt đầu tracker, tag hoặc SDK tùy chọn thuộc mục đích đã chặn trên lượt tải trang hoặc phiên tiếp theo.
- Không phát sinh **sự kiện mới** từ website/ứng dụng hoặc backend cho hoạt động theo dõi bị chặn.
- Không đọc/ghi tiếp định danh phục vụ mục đích đó; xử lý cookie và lưu trữ đã tạo khi có khả năng kỹ thuật và nghĩa vụ áp dụng.
- Không gửi lại sự kiện offline/hàng đợi tồn đọng sau khi người dùng đã phản đối mà chưa kiểm tra lại chính sách.
- Cập nhật trạng thái/nhà cung cấp liên quan và ghi nhận kết quả gửi yêu cầu khi tích hợp hỗ trợ.
- Lựa chọn được duy trì đúng phạm vi người dùng/thiết bị, không bị tự đặt lại thành “đồng ý” do phiên hết hạn hay lỗi mạng.

Chỉ đổi màu nút thành “Off”, thay đổi thông báo banner hoặc ngừng hiển thị quảng cáo cá nhân hóa **không đủ** để kết luận dữ liệu đã ngừng được thu thập cho mục đích đó.

## 4. Lập bản đồ mục đích, công nghệ và bên nhận

Trước khi lập trình, nhóm sản phẩm và quyền riêng tư cần lập **inventory** cho các tracker đang dùng, phân nhóm theo mục đích. Một tracker có thể phục vụ nhiều mục đích: ví dụ cùng một SDK vừa đo lường hiệu năng ứng dụng vừa gửi sự kiện phục vụ tiếp thị. Cần cấu hình tách luồng hoặc chọn công nghệ thay thế nếu nhà cung cấp không hỗ trợ phân tách.

| Mục đích | Ví dụ xử lý | Phân tích cần thực hiện khi có phản đối |
|---|---|---|
| Vận hành thiết yếu | Giữ phiên đăng nhập, bảo vệ chống gian lận, lưu lựa chọn quyền riêng tư | Xác định đúng chức năng thiết yếu; ngăn dùng chung định danh cho tiếp thị |
| Analytics sản phẩm | Page view, clickstream, funnel, phép đo tính năng | Xác định cơ sở xử lý; dừng các luồng thuộc lựa chọn/nghĩa vụ cần áp dụng |
| Cá nhân hóa | Hồ sơ sở thích, đề xuất dựa trên lịch sử hành vi | Dừng xây dựng/cập nhật hồ sơ thuộc phạm vi phản đối |
| Tiếp thị / đo chuyển đổi | Retargeting, pixel quảng cáo, server-side conversions | Dừng gửi/nhận dữ liệu mục đích quảng cáo theo lựa chọn và luật áp dụng |
| A/B testing và experimentation | Liên kết định danh với biến thể, phân tích hành vi | Xác định có thuộc tracking tùy chọn và chính sách nào quản lý |
| Session replay | Quay lại thao tác của người dùng | Đánh giá độ nhạy cảm cao, tránh ghi trường nhập liệu; dừng khi thuộc phạm vi |

Inventory tối thiểu cần có: **tên công cụ, owner, mục đích, cơ sở xử lý, danh mục dữ liệu, cách khởi tạo, cookie/local storage, endpoint mạng, sự kiện phía máy chủ, bên nhận, thời hạn lưu và cách tắt**, cùng bằng chứng kiểm thử. Không giữ một “danh sách cookie” tĩnh rồi bỏ qua tag mới được triển khai.

### 4.1. Mô hình quyết định theo mục đích

Trạng thái riêng cho từng mục đích thường rõ hơn một biến duy nhất `trackingEnabled`.

| Trạng thái | Diễn giải | Hệ quả kỹ thuật |
|---|---|---|
| `unknown` | Chưa xác định được lựa chọn/căn cứ cho xử lý tùy chọn | **Không khởi chạy** tracking cần quyền trước đó |
| `allowed` | Đã có điều kiện xử lý hợp lệ cho mục đích này | Cho phép trong phạm vi đã công bố và chính sách hiện hành |
| `blocked` | Bị từ chối/rút đồng ý/phản đối có hiệu lực | Chặn thu thập, xử lý và chuyển tiếp thuộc phạm vi |
| `pending_review` | Yêu cầu phản đối cần đánh giá theo căn cứ và luật áp dụng | Áp dụng biện pháp hạn chế/tạm ngừng phù hợp trong lúc xử lý; không tự đánh dấu chấp thuận |

Một quyết định phải gắn với **mục đích**, không chỉ tên vendor; nếu SDK không tắt được từng chức năng, nên coi việc khởi tạo SDK đó là hành vi có rủi ro và thay thế hoặc chỉ khởi chạy khi tất cả điều kiện liên quan đều đạt.

## 5. Thiết kế luồng thực thi Privacy by Design

```mermaid
flowchart TD
    A[Người dùng mở trang hoặc ứng dụng] --> B[Khởi tạo mặc định: tracker tùy chọn bị chặn]
    B --> C[Đọc lựa chọn hợp lệ từ thiết bị / máy chủ]
    C --> D{Kiểm tra chính sách theo từng mục đích}
    D -->|Cho phép| E[Khởi tạo tag/SDK đúng mục đích]
    D -->|Từ chối, phản đối hoặc chưa rõ| F[Không nạp tag/SDK hoặc gửi event]
    G[Người dùng thay đổi lựa chọn] --> H[Ghi lựa chọn và cập nhật trạng thái chặn ngay]
    H --> I[Hủy tác vụ đang chờ và ngăn sự kiện mới]
    I --> J[Tắt SDK / dọn cookie, storage phù hợp]
    J --> K[Đồng bộ backend, tag manager và bên nhận]
    K --> L[Kiểm thử, kiểm toán tối thiểu, phản hồi trạng thái]
    E --> G
    F --> G
```

**Điểm quyết định quan trọng:** chính sách phải được thực thi ở **nơi phát sinh dữ liệu**, không chỉ ở banner. Backend, ứng dụng di động, tag manager, hệ thống gửi sự kiện đến đối tác và queue xử lý có thể vẫn hoạt động dù JavaScript giao diện đã dừng.

### 5.1. Khi khởi động trang hoặc ứng dụng

1. Thiết lập **mặc định chặn** các tracker tùy chọn chưa có điều kiện kích hoạt hợp lệ.
2. Đọc trạng thái đã lưu (cookie cấu hình, local storage, dịch vụ quản lý lựa chọn/CMP hoặc hồ sơ người dùng) theo quy tắc ưu tiên rõ ràng.
3. Kiểm tra phiên bản chính sách và phạm vi mục đích; nếu dữ liệu lựa chọn không hợp lệ hoặc chưa thể đọc được, không tự suy thành chấp thuận.
4. Chỉ nạp tag/SDK và cho phép sự kiện sau khi **điều kiện cho từng mục đích** đã được xác nhận.
5. Kiểm tra lại trạng thái ngay trước khi gửi event; không coi kiểm tra khi khởi tạo là đủ cho toàn bộ vòng đời phiên.

Ví dụ sai: đặt script pixel bên trong `<head>` chạy tự động, rồi chỉ đọc lựa chọn sau khi trang đã tải. Dù người dùng từ chối, request đầu tiên đã xảy ra.

### 5.2. Khi người dùng phản đối trong một phiên đang hoạt động

1. Ghi trạng thái **blocked** vào bộ nhớ thực thi ngay khi nhận thao tác; mọi luồng gửi mới phải kiểm tra trạng thái này.
2. Hủy tác vụ chờ phát, ngừng các lịch gửi theo lô hoặc hàng đợi client; xử lý các request đã gửi trên cơ sở dữ liệu và năng lực hệ thống.
3. Gọi chức năng tắt tracking của SDK/vendor nếu có; không giả định dừng gọi API là đủ khi SDK còn tự gửi sự kiện.
4. Xóa hoặc vô hiệu các định danh tracking liên quan có thể kiểm soát; xem xét cả cookie first-party, local/session storage và bộ nhớ cache do tracker dùng.
5. Đồng bộ quyết định tới backend và các đối tác liên quan; hàng đợi server-side phải **kiểm tra trạng thái mới trước khi phát**.
6. Nếu tracker đã nạp và không có khả năng tắt đầy đủ, có thể cần **tải lại trang an toàn** sau khi lưu lựa chọn để loại bỏ mã đang hoạt động; lần tải lại phải chặn tracker ngay từ đầu.
7. Cho người dùng thấy trạng thái đã ghi nhận, phạm vi tắt và cách thay đổi; nếu đồng bộ bên nhận thất bại, xử lý theo cơ chế retry và công khai trạng thái phù hợp thay vì báo hoàn tất sai.

JavaScript không thể xóa mọi cookie của bên thứ ba hoặc “unload” mọi SDK đã chạy. Cookie có cờ `HttpOnly` cần phía máy chủ xóa qua phản hồi phù hợp; cookie khác domain thuộc quyền kiểm soát của domain tương ứng. Xóa cookie cũng không ngăn tracker tạo lại định danh nếu cấu hình vẫn tiếp tục chạy.

## 6. Ví dụ mã điều khiển tracker tùy chọn

Đoạn mã minh họa một **lớp chặn theo mục đích**. Các hàm `readPrivacyChoice`, `savePrivacyChoice`, `activateApprovedTracker` và `stopAndPurgeTracker` là giao diện cần được triển khai theo công cụ thực tế. Mọi module tracker phải được bảo đảm **không tự phát dữ liệu khi được import hoặc nạp**, nếu không việc kiểm tra trước khi nạp sẽ không đủ.

```javascript
const purposes = ["analytics", "personalization", "marketing"];
const choices = Object.fromEntries(purposes.map(p => [p, "blocked"]));

// Mặc định chặn: đoạn này phải được thiết lập trước mọi tag tùy chọn.
function allowed(purpose) {
  return choices[purpose] === "allowed";
}

async function startOptionalTracking() {
  const saved = await readPrivacyChoice(); // Có kiểm tra tính hợp lệ
  for (const purpose of purposes) {
    choices[purpose] = saved[purpose] === "allowed" ? "allowed" : "blocked";
  }
  for (const purpose of purposes) {
    if (allowed(purpose)) {
      // Tracker chỉ được nạp sau khi kiểm tra, và không có side effect khi nạp.
      await activateApprovedTracker(purpose, () => allowed(purpose));
    }
  }
}

async function onUserObjection(purpose) {
  if (!purposes.includes(purpose)) throw new Error("Unknown purpose");

  choices[purpose] = "blocked"; // Chặn ngay cả khi lưu từ xa chưa xong.
  await stopAndPurgeTracker(purpose); // Tắt SDK, queue, định danh có thể xóa.
  await savePrivacyChoice({ purpose, state: "blocked", reason: "objection" });
  // Phía máy chủ cũng phải kiểm tra lựa chọn trước khi xử lý/gửi tiếp.
}

function sendOptionalEvent(purpose, eventName, safePayload) {
  if (!allowed(purpose)) return;
  sendViaApprovedAdapter(purpose, eventName, safePayload);
}
```

**Giới hạn cần xử lý khi triển khai thật:**

- `startOptionalTracking()` có thể bất đồng bộ. Nếu người dùng phản đối đúng lúc SDK đang khởi tạo, phải dùng cơ chế **hủy/đóng vòng đời**, kiểm tra lại trạng thái trước và trong mọi lệnh gửi, và không cho mã tải xong tự bật tracker.
- `sendViaApprovedAdapter` phải kiểm tra lại quyền bên trong adapter, kể cả trước khi flush hàng đợi; không dựa vào mỗi kiểm tra của caller.
- Nếu `savePrivacyChoice` thất bại, vẫn **giữ chặn ở phiên hiện tại**, thông báo lỗi lưu phù hợp, retry theo chính sách và không tự bật tracking trở lại.
- Nếu dữ liệu cần đồng bộ giữa các tab, dùng cơ chế đồng bộ được sản phẩm hỗ trợ; sự kiện `storage` hoặc `BroadcastChannel` có thể giúp đồng bộ local nhưng không thay thế xác minh backend.
- Code minh họa chỉ điều khiển client. Cần triển khai kiểm soát ở **API, event pipeline, queue và hệ thống bên thứ ba**.

Ví dụ một lớp kiểm soát backend ở mức pseudocode:

```text
on event_received(event):
    identity = resolve_identity_and_purpose(event)
    state = latest_applicable_privacy_choice(identity, event.purpose)
    if state is not ALLOWED:
        stop_processing_and_forwarding(event)
        record_minimal_suppression_audit(event.purpose, reason=state)
        return
    forward_only_to_approved_destinations(event)

before queue_worker_sends(batch):
    recheck_current_privacy_choice_for_each_subject_and_purpose(batch)
    discard_or_hold_events_no_longer_permitted()
    send_only_still_authorized_events()
```

Lựa chọn `ALLOWED` ở đây là kết quả **đánh giá chính sách theo mục đích**, không mặc định đồng nghĩa “đã nhấn đồng ý”. Việc xử lý dữ liệu theo quyền phản đối có thể có trạng thái và quy trình khác; cách ánh xạ trạng thái cần được phê duyệt cho từng phạm vi pháp lý.

## 7. Quản lý lựa chọn và đồng bộ đa kênh

Một hệ thống thường có nhiều nguồn quyết định: banner/CMP trên web, cài đặt trong ứng dụng, tài khoản đã đăng nhập, trang quản lý quyền riêng tư và yêu cầu gửi tới bộ phận hỗ trợ. Cần chính sách xác định **nguồn có thẩm quyền**, trạng thái ưu tiên và thời gian áp dụng.

| Trường hợp | Nguyên tắc thiết kế |
|---|---|
| Khách ẩn danh trên một trình duyệt | Lưu lựa chọn tối thiểu trên thiết bị để áp dụng ở các lượt truy cập tiếp theo |
| Người dùng đăng nhập ở nhiều thiết bị | Đồng bộ theo tài khoản trong phạm vi đã công bố; không tự ý liên kết các thiết bị ẩn danh |
| Hai tab hoạt động cùng lúc | Đồng bộ tín hiệu thay đổi và kiểm tra trạng thái trước khi gửi sự kiện |
| Ứng dụng offline | Áp dụng trạng thái chặn cục bộ; khi kết nối lại, xác minh trước khi gửi sự kiện chờ |
| Người dùng phản đối qua kênh hỗ trợ | Xác thực yêu cầu, ghi nhận phạm vi và chuyển đến các hệ thống xử lý có liên quan |
| Dữ liệu nhập từ hệ thống cũ | Không tự chuyển trạng thái thiếu/mâu thuẫn thành đồng ý; xử lý migration theo chính sách |
| Có nhiều mục đích | Lưu lựa chọn riêng theo từng mục đích, không “bật tất cả” khi người dùng chỉ cho phép một mục đích |

Một bản ghi tối thiểu có thể gồm:

```json
{
  "subject_ref": "account_482",
  "purpose": "marketing",
  "choice_type": "objection",
  "effective_state": "blocked",
  "recorded_at": "2026-11-30T04:00:00Z",
  "source": "privacy_settings",
  "notice_version": "privacy_v3",
  "request_ref": "privacy_request_19"
}
```

Đây là dữ liệu **minh họa**; không cần lưu dấu vết nhấp chuột chi tiết, nội dung hành vi lướt web hoặc định danh quảng cáo chỉ để chứng minh đã tắt. Nếu phải ghi lại bằng chứng lựa chọn, giới hạn dữ liệu và thời hạn giữ theo mục đích, nghĩa vụ áp dụng và chính sách nội bộ.

### 7.1. Mức độ ưu tiên khi lựa chọn xung đột

Không có quy tắc kỹ thuật chung tự động giải quyết mọi xung đột quyền. Một cơ chế hợp lý cần:

1. Xác định lựa chọn áp dụng cho **người nào/thiết bị nào, mục đích nào, phiên bản chính sách nào**.
2. Ghi thời điểm **có hiệu lực** và nguồn dữ liệu, thay vì chỉ lấy bản ghi cập nhật sau cùng khi các nguồn có khác biệt về thẩm quyền.
3. Với tác vụ tùy chọn chưa đủ căn cứ, ưu tiên **ngừng gửi** trong lúc chờ xác minh.
4. Không khôi phục `allowed` chỉ vì đăng xuất, cookie hết hạn, API lỗi hoặc máy chủ không trả trạng thái.
5. Có cơ chế xử lý yêu cầu quyền từ con người khi chưa thể giải quyết xung đột một cách an toàn.

## 8. Tag manager, đối tác và các công nghệ chuyên biệt

### 8.1. Tag manager và cookie banner

Việc người dùng chọn “Từ chối” trong banner phải dẫn tới điều kiện chạy tag **tại thời điểm khởi tạo**. Định cấu hình mỗi tag theo mục đích, bảo đảm tag không tự chạy trước CMP và không có lối đi vòng qua script hardcoded bên ngoài tag manager. Khi có chức năng “Chấp nhận” hoặc “Từ chối”, thiết kế giao diện dễ hiểu, tránh lựa chọn gây nhầm lẫn hoặc khiến thao tác từ chối khó hơn không cần thiết.

Tín hiệu **Do Not Track (DNT)** và **Global Privacy Control (GPC)** là những cơ chế/trình duyệt có thể truyền ý định hoặc lựa chọn của người dùng. Mức độ hỗ trợ và hệ quả pháp lý phụ thuộc khu vực, công nghệ và quy định áp dụng; không mặc định mọi trình duyệt, vendor hoặc quốc gia xử lý chúng giống nhau. Cần xác định trách nhiệm đọc, áp dụng và kiểm thử từng tín hiệu trong phạm vi sản phẩm.

### 8.2. SDK đã khởi chạy

SDK có thể tạo định danh hoặc tự gửi request ngay khi được nạp. Một nút “Off” tại giao diện không chắc dừng SDK. Phải xem tài liệu kỹ thuật hoặc khả năng thực tế của SDK để phân biệt:

- **Không khởi tạo** SDK khi chưa đủ điều kiện.
- **Disable/opt-out** chức năng gửi sự kiện trong lúc chạy.
- **Reset identifiers** và xóa cache/queue được phép quản lý.
- **Reload/restart an toàn** để dừng mã đã nạp nếu không có cách vô hiệu hoàn toàn.
- **Chuyển sang công cụ khác** khi nhà cung cấp không đáp ứng yêu cầu chặn theo mục đích.

Đặc biệt lưu ý SDK mobile có thể giữ hàng đợi và gửi lại khi thiết bị trực tuyến. Không nên xóa bừa bộ nhớ ứng dụng phục vụ chức năng thiết yếu; hãy xóa đúng vùng lưu của tracker và bảo đảm adapter không tiếp tục phát dữ liệu bị chặn.

### 8.3. Server-side tracking và bên thứ ba

Sự kiện mua hàng có thể đi từ hệ thống đơn hàng sang dịch vụ marketing qua webhook, ETL hoặc API server-side dù trình duyệt không có cookie quảng cáo. Trước mỗi lần truyền, backend cần đối chiếu **mục đích, lựa chọn hiện hành, đối tượng dữ liệu và đối tác**. Khi có lựa chọn mới, phải cập nhật các hệ thống liên quan, dừng luồng chuyển tiếp thuộc phạm vi và thực hiện yêu cầu hạn chế/xóa dữ liệu đã chia sẻ nếu cần theo hợp đồng, luật và khả năng kỹ thuật.

Đối với dữ liệu đã gửi cho bên nhận, không nên khẳng định “đã thu hồi dữ liệu” chỉ vì hệ thống nguồn tắt API. Cần phân biệt:

- **Đã ngừng gửi mới**.
- **Đã gửi thông báo thay đổi lựa chọn** tới nhà cung cấp.
- **Nhà cung cấp xác nhận áp dụng** hoặc có bằng chứng đáp ứng.
- **Dữ liệu đã xử lý trước đó** được xử lý tiếp theo theo quy định và cam kết tương ứng.

Các trạng thái này cần có owner, thời hạn xử lý và cơ chế giải quyết nếu đồng bộ thất bại.

## 9. Cookie, local storage và cách ghi nhớ lựa chọn

Khi người dùng phản đối, một số tracker có thể đã lưu định danh. Cần rà soát đầy đủ các nơi lưu và tính khả thi khi xóa:

| Nơi lưu | Có thể làm gì? | Lưu ý |
|---|---|---|
| Cookie first-party không HttpOnly | Xóa với cấu hình `name`, `path`, `domain` phù hợp | Nếu cấu hình xóa sai, cookie cũ vẫn tồn tại |
| Cookie HttpOnly của domain thuộc quyền kiểm soát | Máy chủ gửi `Set-Cookie` để hết hạn theo path/domain liên quan | JavaScript phía trình duyệt không thể trực tiếp đọc/xóa |
| Cookie third-party | Tắt tracker và dùng cơ chế nhà cung cấp nếu được hỗ trợ | Website không có quyền tùy ý xóa cookie ở domain khác |
| Local/session storage | Xóa khóa thuộc tracking tương ứng | Tránh xóa nhầm dữ liệu phục vụ phiên hoặc lựa chọn quyền riêng tư |
| IndexedDB hoặc cache của SDK | Dùng API reset/erase được nhà cung cấp hỗ trợ | Phải xem SDK có queue offline hoặc định danh lưu riêng không |
| Mobile advertising ID | Dừng sử dụng/truyền theo phạm vi lựa chọn | Ứng dụng không mặc nhiên được thay đổi ID ở cấp hệ điều hành |
| Máy chủ và kho dữ liệu phân tích | Chặn sự kiện mới, kiểm tra dữ liệu đã lưu và yêu cầu xử lý tiếp | Ngừng thu thập khác với việc xóa dữ liệu đã có |

**Cookie lưu lựa chọn phản đối** có thể được giữ để ngăn tracking bật lại ở lượt truy cập sau. Nó cần có mục đích hẹp, thời hạn phù hợp, không được chia sẻ để quảng cáo và không trở thành ID theo dõi thay thế. Nếu không lưu được lựa chọn trên một trình duyệt ẩn danh (ví dụ người dùng xóa dữ liệu trình duyệt), thiết kế cần giải thích giới hạn và duy trì cơ chế hỏi/lấy lại trạng thái một cách phù hợp.

## 10. Thiết kế giao diện cho quyền phản đối

Người dùng cần có nơi rõ ràng để xem và thay đổi lựa chọn, chẳng hạn **“Cài đặt quyền riêng tư”** hoặc trang **“Quản lý theo dõi”**. Nội dung thông báo không nên dùng thuật ngữ kỹ thuật mơ hồ thay cho mục đích thực tế.

Một luồng giao diện tốt:

1. **Giải thích mục đích ngắn gọn:** ví dụ “Phân tích cách sử dụng để cải thiện tính năng”, “Đo lường quảng cáo”, “Cá nhân hóa nội dung”, và bên nhận chính khi phù hợp.
2. **Nêu cách chọn rõ ràng:** cho phép, từ chối, thay đổi về sau; tránh công tắc có nhãn nước đôi hoặc được bật sẵn trái chính sách áp dụng.
3. **Cho phép rút lại hoặc phản đối dễ tìm:** có lối truy cập từ footer, cài đặt tài khoản hay mục quyền riêng tư phù hợp; thiết kế truy cập được bằng bàn phím và công nghệ hỗ trợ.
4. **Thông báo hiệu lực chính xác:** “Đã dừng gửi dữ liệu cho tiếp thị từ thời điểm này” chỉ được hiển thị khi luồng đó thực sự đã bị chặn. Nếu cần xử lý yêu cầu bởi con người hoặc chờ bên nhận, nêu trạng thái đang xử lý.
5. **Tách mục đích:** người dùng phản đối tiếp thị không nhất thiết muốn ngừng mọi hoạt động thiết yếu, và ngược lại hệ thống không được tự coi việc cần cookie thiết yếu là lý do bật lại quảng cáo.
6. **Giữ dấu vết tối thiểu:** lưu trạng thái và nguồn của lựa chọn vừa đủ để hỗ trợ kiểm toán và giải quyết yêu cầu.

Nếu tổ chức còn cơ sở xử lý khác và định tiếp tục một hoạt động bị phản đối trong trường hợp pháp luật cho phép, vấn đề cần được giải quyết bằng **quy trình quyền của chủ thể, giải thích và đánh giá thích hợp**; không nên ẩn lựa chọn hay dùng lỗi giao diện để duy trì tracking.

## 11. Kiểm thử: chứng minh đã tắt ở cả frontend và backend

Kiểm thử nên quan sát **hành vi thực tế**, không chỉ trạng thái công tắc hay cờ trong local storage. Chuẩn bị môi trường kiểm thử có công cụ xem request mạng, cookie/storage, event pipeline, tag manager, API log và cấu hình nhà cung cấp.

| Kịch bản | Hành động | Kết quả mong đợi |
|---|---|---|
| Truy cập lần đầu, chưa chọn | Mở trang ở hồ sơ mới | Tracker cần quyền trước đó không phát request hoặc ghi định danh trước quyết định |
| Từ chối từ banner | Chọn từ chối analytics/marketing theo mục đích | Không có sự kiện tùy chọn mới; lựa chọn được lưu và dùng ở lần tải tiếp |
| Rút lại khi SDK đang chạy | Bật tracking hợp lệ rồi phản đối trong phiên | Ngừng sự kiện mới, queue được xử lý an toàn, định danh liên quan được dọn khi có thể |
| Tải lại hoặc mở tab mới | Phản đối rồi reload/mở tab khác | Trạng thái blocked có hiệu lực trước khi tracker khởi chạy |
| Mất kết nối khi lưu lựa chọn | Chặn mạng tới API lưu preferences | Phiên hiện tại vẫn chặn; hiển thị lỗi đồng bộ đúng và retry theo chính sách |
| Phiên mobile offline | Phản đối trước khi có mạng, sau đó reconnect | Hàng đợi không gửi lại event thuộc mục đích bị chặn |
| Chuyển đổi phía máy chủ | Tạo đơn hàng sau khi phản đối marketing | Không có event quảng cáo/conversion server-side vượt qua chính sách |
| Người dùng nhiều thiết bị | Đổi lựa chọn trên thiết bị A rồi truy cập B có đăng nhập | Đồng bộ theo phạm vi tài khoản được công bố; B không khởi tạo tag trái lựa chọn |
| Có vendor mới | Thêm tag hoặc cập nhật SDK trong bản phát hành | Tag/SDK mới không chạy ngoài mục đích và quy tắc kiểm soát |
| Có dữ liệu cũ | Người dùng phản đối sau một thời gian tracking | Thu thập mới dừng; dữ liệu cũ được xử lý theo quy trình quyền và lưu giữ áp dụng |

### 11.1. Kiểm chứng trên trình duyệt

Trong môi trường thử nghiệm, có thể:

- Mở **Network** và lọc request tới endpoint analytics, pixel, replay và các domain nhà cung cấp; so sánh trạng thái trước và sau khi phản đối.
- Kiểm tra **Cookies / Local Storage / IndexedDB** để xác định các định danh tracking không được tạo lại sau khi bị chặn.
- Quan sát **tag manager debug mode** để biết tag nào đã chạy, điều kiện nào kích hoạt và thay đổi lựa chọn có được phản ánh không.
- Tạo sự kiện giả lập (xem trang, thêm vào giỏ, mua hàng) rồi kiểm tra **event queue, API gửi marketing và bảng tiếp nhận phía server**, thay vì chỉ tìm trong request của trình duyệt.
- Thử race condition: click phản đối ngay khi trang khởi chạy, đổi nhanh nhiều lần, refresh, vào qua deep link và giữ nhiều tab mở.

Khi test có request còn xuất hiện, cần phân biệt **request kỹ thuật thực sự cần thiết** với **request gửi dữ liệu theo dõi**. Việc còn tải một thư viện không tự chứng minh đang tracking, nhưng nếu thư viện có side effect hoặc gửi identifier thì phải sửa luồng khởi tạo.

### 11.2. Kiểm thử tích hợp và hồi quy

Nên đưa các trường hợp cốt lõi vào kiểm thử tự động: chế độ chưa đồng ý không phát sự kiện không thiết yếu, lựa chọn blocked tồn tại sau reload, các endpoint server-side không forward dữ liệu bị chặn, và những thay đổi tag mới không bỏ qua policy. Đặt kiểm thử theo **mục đích và đầu ra quan sát được**, tránh chỉ assert giá trị biến `trackingEnabled`.

Khi thay đổi SDK, tag manager, biểu mẫu marketing hay đối tác, cần cập nhật inventory và chạy hồi quy. Nhà cung cấp có thể thay endpoint hoặc cách lưu định danh theo phiên bản, vì vậy bài test không nên phụ thuộc duy nhất vào một hostname cố định.

## 12. Kiểm toán lựa chọn mà không tạo thêm tracking

Hệ thống có thể cần bằng chứng rằng phản đối đã được nhận và xử lý. Tuy nhiên, nhật ký kiểm toán quyền riêng tư cũng chứa dữ liệu cá nhân và có thể bị lạm dụng.

| Sự kiện | Thông tin tối thiểu gợi ý | Tránh ghi |
|---|---|---|
| `PRIVACY_CHOICE_RECORDED` | Mã tham chiếu chủ thể/thiết bị phù hợp, mục đích, trạng thái, nguồn, thời gian, phiên bản thông báo | Toàn bộ lịch sử lướt web, ID quảng cáo không cần thiết |
| `TRACKER_DISABLED` | Mục đích, ứng dụng/phiên bản, kết quả, mã lỗi nếu có | Payload event, số điện thoại, email thô |
| `DOWNSTREAM_SYNC_REQUESTED` | Tên đối tác, purpose, request_ref, thời điểm | API key, access token hoặc đường dẫn có chữ ký |
| `DOWNSTREAM_SYNC_CONFIRMED` | Tham chiếu xác nhận, trạng thái, thời điểm | Phản hồi chứa dữ liệu cá nhân không cần thiết |
| `PRIVACY_REQUEST_REVIEWED` | Mã yêu cầu, loại quyền, trạng thái, người được ủy nhiệm xử lý | Hồ sơ nhạy cảm đính kèm trong log mở rộng |

Phải phân quyền xem log, mã hóa khi truyền/lưu, có chính sách giữ và xóa, giám sát thay đổi trái phép và bảo vệ khả năng giải trình. Không dùng log lựa chọn quyền riêng tư như một định danh chéo website hoặc nguyên liệu mới cho profiling. Việc dùng mã tham chiếu hoặc pseudonym chỉ giảm rủi ro; nếu còn liên kết về người dùng thì vẫn cần quản trị như dữ liệu cá nhân.

## 13. Tình huống thực hành: nền tảng thương mại điện tử

Một hệ thống thương mại điện tử sử dụng:

- Cookie **thiết yếu** để duy trì giỏ hàng và đăng nhập.
- Analytics tùy chọn để xem funnel thanh toán.
- Pixel quảng cáo trên website và conversion API phía máy chủ.
- Công cụ cá nhân hóa đề xuất sản phẩm từ hành vi duyệt.

Người dùng chọn **phản đối việc dùng hành vi để quảng cáo cá nhân hóa và tiếp thị trực tiếp** tại trang cài đặt quyền riêng tư.

### 13.1. Cách xử lý cần có

**Ngay khi bấm phản đối:** cập nhật trạng thái marketing blocked; ngăn mọi sự kiện marketing mới từ trình duyệt, đồng thời backend ngừng đưa sự kiện conversion của người này vào hàng đợi quảng cáo. Tag manager không được kích hoạt pixel sau thay đổi. Quy trình cần bảo đảm không có sự kiện queued còn hợp lệ trước đó bị gửi lại trái chính sách khi refresh hoặc reconnect.

**Với SDK đang chạy:** gọi cơ chế tắt của nhà cung cấp, vô hiệu bộ lập lịch gửi, dọn định danh quảng cáo thuộc quyền kiểm soát và tải lại an toàn nếu SDK không thể dừng hoàn toàn. Cookie giỏ hàng dùng đúng mục đích vận hành có thể tiếp tục tồn tại theo cơ sở và chính sách riêng.

**Với analytics:** nếu người dùng chỉ phản đối **marketing**, không tự kết luận mọi analytics đều phải dừng; cần xem mục đích, cơ sở xử lý, thông báo và cách lựa chọn được thiết kế. Nếu analytics dùng chung tracking ID và chuyển dữ liệu sang mạng quảng cáo, phải tách dữ liệu, bỏ tích hợp hoặc ngừng luồng có rủi ro.

**Với dữ liệu cũ:** ghi nhận quyền phản đối, xem xét việc chấm dứt sử dụng hồ sơ cho tiếp thị; đánh giá yêu cầu xóa/giới hạn xử lý theo chính sách và luật áp dụng. Đồng bộ tới bên nhận có liên quan, theo dõi xác nhận; không tự tuyên bố xóa hoàn toàn dữ liệu bên thứ ba khi chưa có bằng chứng.

**Với giao diện:** thể hiện rõ “Đã tắt hoạt động theo dõi cho quảng cáo và tiếp thị trực tiếp” khi các điểm thu thập nội bộ đã thực sự bị chặn, kèm trạng thái xử lý yêu cầu liên quan đến bên nhận nếu còn tiếp diễn. Cung cấp nơi xem/chỉnh sửa lựa chọn.

### 13.2. Một số lỗi cần tránh

| Thiết kế sai | Vì sao nguy hiểm | Hướng khắc phục |
|---|---|---|
| Chỉ ẩn banner sau khi chọn “Từ chối” | Pixel vẫn tải trước hoặc sau thao tác | Chặn tag ở thời điểm khởi tạo và đường gửi thực tế |
| Chỉ xóa cookie | Server-side API vẫn gửi conversion | Kiểm tra policy ở backend và điểm chuyển tiếp |
| Chỉ tắt SDK mới khởi tạo | SDK cũ và queue offline tiếp tục hoạt động | Dừng, hủy queue và reload nếu cần |
| Xem mất cookie như “đồng ý” | Tracking có thể tự bật lại | Trạng thái không rõ phải theo chính sách mặc định an toàn |
| Gộp mục đích analytics và marketing | Khó thực thi lựa chọn đúng phạm vi | Tách mục đích, quyền, SDK và nhà cung cấp |
| Lưu full IP/clickstream để chứng minh opt-out | Tạo một hình thức tracking mới | Lưu bằng chứng lựa chọn tối thiểu, truy cập hạn chế |
| Bật lại tracking khi API lưu lỗi | Vi phạm kỳ vọng về trạng thái bị chặn | Chặn ngay cục bộ, báo lỗi đồng bộ và retry |
| Chỉ dựa vào cam kết vendor | Không chứng minh hành vi thực tế của sản phẩm | Kiểm thử request, event và kết quả đồng bộ |

## 14. Checklist triển khai

- [ ] Đã mô tả rõ mục đích tracking, căn cứ xử lý, lựa chọn của người dùng và phạm vi quyền phản đối/thu hồi áp dụng.
- [ ] Có inventory cookie, SDK, pixel, tag, server-side event, hàng đợi và bên nhận, kèm chủ sở hữu.
- [ ] Tracker tùy chọn mặc định bị chặn đến khi có điều kiện xử lý phù hợp; không chạy trước khi đọc lựa chọn.
- [ ] Trạng thái được quản lý theo mục đích: `unknown`, `allowed`, `blocked`, `pending_review` khi cần.
- [ ] Người dùng có thể phản đối hoặc rút lại đồng ý bằng giao diện dễ tìm, dễ dùng; thông báo đúng trạng thái thực thi.
- [ ] Thao tác phản đối chặn gửi mới **ngay lập tức ở nơi thu thập**, xử lý SDK đã chạy và hàng đợi còn tồn.
- [ ] Backend và đối tác không tiếp tục gửi dữ liệu cho mục đích bị chặn; trạng thái đồng bộ có bằng chứng, retry và xử lý lỗi.
- [ ] Cookie và storage phục vụ tracker được dọn trong phạm vi kiểm soát; cookie ghi nhớ lựa chọn được giữ đúng mục đích.
- [ ] Lựa chọn được duy trì đúng phạm vi qua reload, tab, đăng nhập, thiết bị và offline theo quy tắc minh bạch.
- [ ] Có quy trình riêng cho dữ liệu đã thu trong quá khứ, yêu cầu xóa, hạn chế xử lý và quyền chủ thể dữ liệu.
- [ ] Audit chứa metadata tối thiểu, bảo mật và lưu giữ có hạn; không tạo luồng tracking mới để giám sát opt-out.
- [ ] Đã kiểm thử mạng, cookie/storage, SDK, API backend, server-side conversions và tích hợp đối tác sau mỗi thay đổi lớn.
- [ ] Rủi ro còn lại và khả năng kiểm soát bên nhận đã được đưa vào đánh giá tác động quyền riêng tư khi cần.

## 15. Câu hỏi tự kiểm tra

**1. Nếu người dùng phản đối quảng cáo, vì sao xóa cookie quảng cáo chưa chắc là đủ?**

Vì các sự kiện có thể vẫn được gửi bằng JavaScript SDK, fingerprinting, API server-side hoặc queue đã tồn tại. Phải chặn việc thu thập/xử lý/chuyển tiếp theo mục đích, kể cả kênh không dùng cookie.

**2. Có nên vô hiệu hóa cookie đăng nhập khi người dùng phản đối marketing?**

Không tự động. Cần phân biệt mục đích và cơ sở của cookie vận hành thiết yếu với tracking phục vụ tiếp thị. Không được tận dụng cookie đăng nhập làm định danh marketing sau khi người dùng phản đối.

**3. Nếu người dùng bấm từ chối nhưng server lưu tùy chọn đang lỗi mạng, hệ thống nên làm gì?**

Chặn tracking liên quan ngay trong phiên hiện tại, phản hồi trung thực trạng thái lưu/đồng bộ và retry hợp lệ. Không tự bật lại tracker tùy chọn do lỗi lưu.

**4. Nếu analytics SDK chỉ có một công tắc cho cả analytics và marketing, có thể cứ khởi tạo rồi bỏ một số event không?**

Chỉ khi đã chứng minh SDK không tự phát dữ liệu trái chính sách và công tắc đủ khả năng tách mục đích. Nếu không, cần đổi cấu hình/kiến trúc hoặc công cụ.

**5. Vì sao cần kiểm thử request mạng và sự kiện backend thay vì chỉ kiểm tra nút “Off”?**

Nút có thể thay đổi mà tag đã nạp, sự kiện queued, đối tác hoặc API server-side vẫn chạy. Chỉ hành vi thực tế mới chứng minh lựa chọn được thực thi.

## 16. Ghi nhớ

**Tắt tracking khi người dùng phản đối là một nghĩa vụ hành vi, không chỉ là trạng thái giao diện.** Thiết kế cần hiểu rõ mục đích và cơ sở xử lý; chặn trước khi tracker tùy chọn khởi động, dừng các luồng đang chạy, đồng bộ lựa chọn xuống backend và bên nhận, kiểm soát vòng đời cookie/dữ liệu, rồi chứng minh bằng kiểm thử và kiểm toán tối thiểu. Khi được thiết kế theo **Privacy by Design**, lựa chọn của người dùng trở thành quy tắc thực thi nhất quán trong toàn bộ vòng đời dữ liệu cá nhân.
