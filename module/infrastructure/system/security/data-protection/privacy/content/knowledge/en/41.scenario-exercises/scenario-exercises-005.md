# Thiết kế hệ thống analytics tôn trọng quyền riêng tư

> **Chương:** Thực hành theo tình huống  
> **Học phần:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, từ xác định mục đích, giảm thu thập, thông báo minh bạch và quyền của chủ thể dữ liệu đến Privacy by Design, quản lý chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân tích một yêu cầu analytics thành **mục đích đo lường cụ thể**, chỉ số cần thiết, nhóm người liên quan và quyết định sản phẩm được hỗ trợ.
2. Thiết kế luồng dữ liệu từ thiết bị đến collector, pipeline, kho phân tích và dashboard, xác định rõ dữ liệu cá nhân tại từng điểm.
3. Chọn mô hình định danh, event schema, mức chi tiết, thời hạn lưu và kỹ thuật tổng hợp phù hợp với mục đích.
4. Thiết kế cơ chế lựa chọn và thông báo phù hợp với cơ sở xử lý, đồng thời thực thi trạng thái đó ở SDK, API, backend, nhà cung cấp và job nền.
5. Giảm nguy cơ tái nhận diện, theo dõi chéo dịch vụ, truy cập quá mức và suy luận thuộc tính từ tập dữ liệu analytics.
6. Lập kế hoạch kiểm thử, DPIA/PIA khi cần, chỉ số chất lượng và bằng chứng để kiểm chứng hệ thống sau triển khai.
7. Xử lý các tình huống khó như người dùng từ chối, rút lại, trẻ em, dữ liệu nhạy cảm, nhiều thiết bị, offline, vendor và yêu cầu xóa.

## 2. Tình huống: sản phẩm muốn hiểu hành vi sử dụng

Một nền tảng học tập muốn xây hệ thống analytics để trả lời:

- Người học có hoàn thành bài học không?
- Bước nào khiến người dùng thường bỏ dở?
- Tính năng tìm kiếm có giúp tìm được nội dung cần thiết?
- Người học quay lại theo tuần với tỷ lệ như thế nào?
- Nhóm thiết bị hoặc phiên bản ứng dụng nào có lỗi trải nghiệm nhiều hơn?

Đề xuất ban đầu của nhóm phát triển là cài một SDK analytics, gắn ID ổn định vào tất cả sự kiện, thu toàn bộ thao tác chuột/chạm, URL, nội dung tìm kiếm, vị trí, thời điểm chính xác, thông tin thiết bị và gửi tới nhà cung cấp bên thứ ba. Dữ liệu được giữ vô thời hạn để “sau này có thể phân tích thêm”.

Cách làm này tạo ra rủi ro lớn hơn nhu cầu đo lường được nêu. Hệ thống có thể ghi nhận thói quen học, chủ đề quan tâm, lịch trình hoạt động và thông tin có thể nhạy cảm; một định danh ổn định còn cho phép liên kết sự kiện trong thời gian dài hoặc giữa nhiều dịch vụ.

**Nhiệm vụ thiết kế:** xây analytics đủ trả lời câu hỏi sản phẩm, đồng thời giới hạn dữ liệu, mục đích, người truy cập, bên nhận và thời gian lưu. Mỗi quyết định phải có lý do và phép thử để chứng minh.

## 3. Bắt đầu bằng câu hỏi sản phẩm, không bắt đầu bằng SDK

Trước khi chọn công cụ, hãy xác định **quyết định nào sẽ được cải thiện nhờ số liệu**.

| Câu hỏi sản phẩm | Chỉ số có thể cần | Không tự động cần |
|---|---|---|
| Người học có hoàn thành bài không? | Số lượt bắt đầu/hoàn thành theo bài, tỷ lệ hoàn thành theo cohort | Nội dung câu trả lời, mọi lần chạm màn hình |
| Bước nào có tỷ lệ bỏ dở cao? | Event bắt đầu và hoàn thành theo bước, thời lượng dạng khoảng | Ghi toàn bộ thao tác bàn phím |
| Tìm kiếm có hiệu quả không? | Có kết quả/không có kết quả, nhóm truy vấn đã phân loại | Lưu nguyên văn mọi truy vấn nếu không cần |
| Phiên bản nào nhiều lỗi hơn? | Phiên bản app, loại lỗi, loại thiết bị tổng quát | Định danh phần cứng ổn định xuyên ứng dụng |
| Mức sử dụng theo tuần thay đổi ra sao? | Số người dùng hoạt động theo tuần hoặc số phiên theo định nghĩa | Lịch sử hành vi chi tiết vô thời hạn |

### 3.1. Viết mục đích dưới dạng có thể kiểm chứng

Một mục đích quá rộng như “cải thiện trải nghiệm và phân tích kinh doanh” khó xác định giới hạn. Một mục đích tốt hơn:

> Đo tỷ lệ bắt đầu và hoàn thành bài học theo tuần, loại nội dung và phiên bản ứng dụng nhằm xác định các bước có tỷ lệ bỏ dở cao để cải thiện luồng học.

Từ mục đích này có thể xác định event cần thiết, mức tổng hợp, thời gian lưu và người được xem báo cáo.

### 3.2. Tách mục đích có bản chất khác nhau

Không gộp những việc sau thành một mục đích duy nhất:

- Phân tích vận hành sản phẩm.
- Theo dõi lỗi và hiệu năng.
- Marketing hoặc quảng cáo cá nhân hóa.
- Phân tích hành vi theo dõi người dùng trên nhiều dịch vụ.
- Nghiên cứu sản phẩm với dữ liệu chi tiết.
- Phát hiện gian lận hoặc bảo mật.

Mỗi mục đích có nhu cầu, cơ sở xử lý, thông báo, lựa chọn, dữ liệu và thời hạn khác nhau. Việc người dùng cho phép một mục đích không tự động cho phép các mục đích còn lại.

## 4. Xây data inventory và event taxonomy

### 4.1. Lập bản đồ luồng

Một hệ thống analytics điển hình có các thành phần:

1. **Ứng dụng web/mobile:** ghi nhận sự kiện phát sinh.
2. **SDK hoặc event adapter:** chuẩn hóa tên, thuộc tính và trạng thái lựa chọn.
3. **Collector/API gateway:** xác thực nguồn, áp chính sách và lọc dữ liệu.
4. **Stream/queue:** chuyển sự kiện bất đồng bộ.
5. **Raw zone:** lưu sự kiện ở mức chi tiết với quyền hạn chế.
6. **Processing layer:** lọc, khử trùng lặp, phân loại và tổng hợp.
7. **Warehouse/mart:** lưu dữ liệu phân tích theo mục đích.
8. **Dashboard/BI:** hiển thị số liệu theo vai trò.
9. **Nhà cung cấp:** có thể nhận một phần sự kiện hoặc xử lý hạ tầng theo hợp đồng.

~~~mermaid
flowchart TD
    A["Web/Mobile"] --> B["Event adapter và privacy gate"]
    B --> C["Collector/API gateway"]
    C --> D["Queue với schema version"]
    D --> E["Raw zone giới hạn quyền"]
    E --> F["Filter, aggregate, deduplicate"]
    F --> G["Analytics warehouse/mart"]
    G --> H["Dashboard theo vai trò"]
    C --> I["Vendor được phê duyệt"]
    J["Purpose và preference service"] --> B
    J --> C
    J --> D
    K["Retention/deletion workflow"] --> E
    K --> G
    K --> I
~~~

Sơ đồ chỉ mô tả kiến trúc tham chiếu. Việc thực thi quyền lựa chọn nên có điểm kiểm soát tại client lẫn server; không dựa vào một cờ giao diện đơn lẻ.

### 4.2. Phân loại trường dữ liệu

| Nhóm | Ví dụ | Cách xử lý gợi ý |
|---|---|---|
| **Event name** | `lesson_started`, `lesson_completed` | Tên giới hạn, không chứa tên người hoặc nội dung tự do |
| **Business context** | `content_type`, `step_id` | Chỉ dùng giá trị danh mục đã kiểm duyệt |
| **Time** | thời gian phát sinh | Làm tròn hoặc gom theo khoảng khi không cần độ chính xác cao |
| **Session reference** | mã phiên ngẫu nhiên | Giới hạn thời hạn và phạm vi; tránh ID ổn định nếu không cần |
| **Account reference** | ID tài khoản | Có thể là dữ liệu cá nhân giả danh; kiểm soát liên kết |
| **Device/network** | loại thiết bị, IP | Không lưu IP đầy đủ nếu không cần; tách log bảo mật khỏi analytics |
| **User-generated content** | câu hỏi, câu trả lời, tìm kiếm | Tránh thu nội dung thô; ưu tiên phân loại hoặc bộ đếm |
| **Sensitive context** | chủ đề sức khỏe, tài chính, trẻ em | Loại khỏi analytics mặc định hoặc đánh giá riêng rất chặt |
| **Derived attributes** | nhóm quan tâm, mức độ tương tác | Vẫn có thể liên quan cá nhân; đánh giá suy luận và tái nhận diện |

### 4.3. Đặt schema allowlist

Không nên cho client gửi tùy ý một object với hàng trăm thuộc tính. Tạo schema có allowlist theo event, kiểu dữ liệu, miền giá trị và mục đích.

Ví dụ:

~~~json
{
  "event_name": "lesson_completed",
  "schema_version": 2,
  "event_time_bucket": "2026-11-30T10:00Z",
  "properties": {
    "content_type": "video",
    "difficulty_band": "intermediate",
    "app_version_major": "4"
  }
}
~~~

Đây là dữ liệu tổng hợp giả. Không có tên, email, nội dung bài làm, IP hay ID thiết bị ổn định. Ngay cả khi không có trường định danh trực tiếp, tổ hợp thời gian, nội dung hiếm và nhóm nhỏ có thể làm một người dễ được nhận diện; cần đánh giá theo bối cảnh.

## 5. Thiết kế event theo nguyên tắc tối thiểu hóa

Một event nên thu **đúng điều cần để trả lời câu hỏi sản phẩm**.

| Event rộng và rủi ro | Event tối thiểu hơn | Lý do |
|---|---|---|
| `every_click` kèm tọa độ và nội dung màn hình | `lesson_step_completed` | Đo bước hoàn thành mà không ghi mọi thao tác |
| `search_query_raw` | `search_result_count_band`, `query_category` | Đánh giá hiệu quả tìm kiếm không cần lưu văn bản thô |
| `full_url_with_params` | `screen_id` đã allowlist | Tránh token, email hoặc dữ liệu cá nhân trong query string |
| `user_profile_snapshot` | Một số thuộc tính phân nhóm đã được đánh giá | Không sao chép toàn bộ hồ sơ vào kho analytics |
| `precise_timestamp_and_location` | Khoảng thời gian hoặc khu vực tổng quát khi thực sự cần | Hạn chế suy luận lịch sinh hoạt |
| `free_text_error_context` | `error_code` và nhóm lỗi | Tránh log nội dung người dùng hoặc bí mật |

### 5.1. Tránh auto-capture mặc định

Các tính năng tự động ghi toàn bộ click, session replay, nội dung form, clipboard hoặc DOM có thể thu thập cả mật khẩu, thông tin thanh toán, hồ sơ cá nhân và dữ liệu nhạy cảm.

Nếu chức năng replay thực sự cần thiết:

- Tắt mặc định đối với trang/form có dữ liệu nhạy cảm.
- Mask trường nhập liệu và vùng nội dung riêng tư.
- Chặn capture clipboard, token, session secret và nội dung không cần.
- Giới hạn nhóm người truy cập, retention và vendor.
- Kiểm thử trên dữ liệu giả để chứng minh mask hoạt động.
- Cân nhắc giải pháp đo sự kiện có cấu trúc thay cho replay.

### 5.2. Giảm độ chính xác có chủ đích

Hãy hỏi mỗi trường có thực sự cần độ chính xác hiện tại không:

- Thời gian theo giây hay theo giờ/ngày?
- Tuổi chính xác hay nhóm tuổi?
- Vị trí GPS hay quốc gia/khu vực rộng?
- ID ổn định hay session reference ngắn hạn?
- Chuỗi tự do hay một enum?
- Mỗi event hay bộ đếm theo ngày?

Giảm độ chính xác có thể làm giảm khả năng nhận diện và suy luận; tuy nhiên, **không tự động biến dữ liệu thành vô danh**.

## 6. Định danh: anonymous, pseudonymous và aggregate

| Cách tiếp cận | Mô tả | Giới hạn |
|---|---|---|
| **Không định danh ở cấp người** | Chỉ lưu bộ đếm hoặc sự kiện tổng hợp | Có thể không hỗ trợ phân tích cohort hoặc journey cá nhân |
| **Session ID ngẫu nhiên** | Liên kết sự kiện trong một phiên | Vẫn có thể nhận diện qua nội dung, thời gian hoặc IP |
| **Pseudonymous ID** | Thay định danh trực tiếp bằng mã tham chiếu | Có thể nối lại bằng bảng ánh xạ/secret hoặc nguồn khác |
| **Stable account ID** | Theo dõi cùng tài khoản lâu dài | Tăng khả năng liên kết lịch sử và xây hồ sơ |
| **Aggregate data** | Số liệu gộp theo nhóm | Nhóm quá nhỏ hoặc truy vấn lặp có thể tiết lộ cá nhân |

### 6.1. Không gọi hash là ẩn danh

Hash của email hoặc số điện thoại có thể bị dò từ không gian giá trị có cấu trúc, nhất là khi không có secret phù hợp. HMAC với khóa bí mật hạn chế một số nguy cơ đối chiếu, nhưng dữ liệu vẫn là giả danh nếu tổ chức có thể liên kết theo khóa hoặc nguồn khác.

### 6.2. Thiết kế session reference

Nếu sản phẩm cần phân tích chuỗi sự kiện trong một phiên, có thể dùng mã ngẫu nhiên chỉ tồn tại trong thời hạn ngắn. Không tái sử dụng session ID cho nhiều mục đích hoặc nhiều dịch vụ; không ghi ID đó vào URL công khai hoặc log bên ngoài nếu không cần.

### 6.3. Tách bảng ánh xạ

Nếu có lý do hợp lệ để nối analytics về tài khoản, lưu bảng ánh xạ trong vùng riêng, với quyền hẹp và thời hạn xác định. Nhóm phân tích chỉ nên nhận mã giả danh hoặc dữ liệu tổng hợp khi có thể. Truy cập bảng ánh xạ phải có owner, audit và mục đích rõ.

## 7. Cơ chế lựa chọn, thông báo và điểm thu thập

Không thể quyết định một mô hình consent chung cho mọi analytics. Cần xác định **cơ sở xử lý theo từng mục đích, khu vực, loại dữ liệu và cách công nghệ được sử dụng**. Khi xử lý cần consent, phải có hành vi lựa chọn hợp lệ và có thể chứng minh; khi dùng căn cứ khác, vẫn có nghĩa vụ minh bạch và quyền tương ứng.

### 7.1. Yêu cầu thiết kế

- Thông báo mô tả loại event, mục đích, bên nhận và thời hạn ở mức dễ hiểu.
- Lựa chọn analytics tách biệt với marketing và các mục đích khác.
- Không tự khởi tạo SDK hoặc gửi event tùy chọn trước khi có điều kiện phù hợp.
- Thay đổi hoặc rút lại được truyền tới client, collector, queue, warehouse và vendor liên quan.
- Không dùng lỗi mạng hoặc thiếu bản ghi preference để suy diễn là đồng ý.
- Có thể truy cập cài đặt quyền riêng tư và xem thông tin đang áp dụng.
- Nội dung và lựa chọn phù hợp nhóm người dùng, bao gồm yêu cầu riêng với trẻ em nếu có.

### 7.2. Luồng lựa chọn

~~~mermaid
flowchart TD
    A["Người dùng mở tính năng"] --> B["Hiển thị thông tin cần thiết"]
    B --> C{"Có điều kiện xử lý hợp lệ?"}
    C -->|Chưa rõ / chưa có lựa chọn cần thiết| D["Không gửi event tùy chọn"]
    C -->|Có| E["Thu event trong đúng mục đích"]
    D --> F["Lưu trạng thái và phiên bản theo thiết kế"]
    E --> F
    F --> G["Người dùng thay đổi/rút lại"]
    G --> H["Cập nhật nguồn trạng thái có thẩm quyền"]
    H --> I["Ngăn event mới và xử lý queue/vendor phù hợp"]
    I --> J["Kiểm chứng bằng request và audit"]
~~~

### 7.3. Kiểm thử thứ tự sự kiện

Ghi network từ trước khi trang tải. Một lỗi phổ biến là SDK chạy trước khi CMP/preference service tải xong. Banner hiển thị sau đó không sửa được event đã gửi trước lựa chọn trong trường hợp cần chờ lựa chọn.

## 8. Kiến trúc đề xuất: privacy gate và collector

### 8.1. Privacy gate phía client

Client có thể lọc event trước khi gửi, nhưng đây chỉ là lớp giảm rủi ro. Client không phải nguồn đáng tin tuyệt đối: có thể bị sửa, lỗi hoặc bị gọi trực tiếp.

~~~ts
type AnalyticsPurpose = "product_analytics";
type Preference = "undecided" | "granted" | "denied" | "withdrawn";

type EventName =
  | "lesson_started"
  | "lesson_completed"
  | "search_performed";

type SafeEvent = {
  eventName: EventName;
  purpose: AnalyticsPurpose;
  occurredAt: string;
  properties: Record<string, string | number | boolean>;
};

function maySendAnalytics(
  preference: Preference,
  purpose: AnalyticsPurpose
): boolean {
  return purpose === "product_analytics" && preference === "granted";
}

function buildLessonCompletedEvent(
  preference: Preference,
  contentType: "video" | "article" | "quiz",
  difficulty: "beginner" | "intermediate" | "advanced",
  now: Date
): SafeEvent | null {
  if (!maySendAnalytics(preference, "product_analytics")) return null;

  return {
    eventName: "lesson_completed",
    purpose: "product_analytics",
    occurredAt: new Date(
      Math.floor(now.getTime() / 3600000) * 3600000
    ).toISOString(),
    properties: {
      content_type: contentType,
      difficulty_band: difficulty
    }
  };
}
~~~

Đây là ví dụ minh họa; trạng thái lựa chọn trong production phải được xác thực và đồng bộ theo thiết kế. Không dùng code client làm bằng chứng duy nhất về cơ sở xử lý.

### 8.2. Collector phía server

Collector cần:

1. Xác thực ứng dụng/token và tenant.
2. Kiểm tra event name và schema version allowlist.
3. Kiểm tra mục đích và trạng thái lựa chọn có thẩm quyền.
4. Loại trường không được phép, secret, nội dung tự do và định danh dư thừa.
5. Giới hạn kích thước, tần suất và loại event.
6. Gắn mốc nhận sự kiện theo server; phân biệt event time và ingestion time.
7. Ghi lỗi bằng mã kỹ thuật, không log toàn bộ payload.
8. Đưa event vào đúng vùng lưu giữ và pipeline đã phê duyệt.

~~~ts
type CollectorDecision =
  | { accepted: true; normalized: SafeEvent }
  | { accepted: false; reason: "unknown_event" | "invalid_schema" | "purpose_not_allowed" };

function validateEvent(
  eventName: string,
  properties: Record<string, unknown>,
  allowedEvents: ReadonlySet<string>,
  allowedKeys: ReadonlySet<string>
): CollectorDecision {
  if (!allowedEvents.has(eventName)) {
    return { accepted: false, reason: "unknown_event" };
  }

  const keys = Object.keys(properties);
  if (keys.some((key) => !allowedKeys.has(key))) {
    return { accepted: false, reason: "invalid_schema" };
  }

  // Collector production còn cần kiểm tra kiểu, miền giá trị,
  // danh tính client, quyền tenant, preference và quota.
  return {
    accepted: true,
    normalized: {
      eventName: eventName as EventName,
      purpose: "product_analytics",
      occurredAt: new Date().toISOString(),
      properties: properties as Record<string, string | number | boolean>
    }
  };
}
~~~

Ví dụ này chỉ minh họa allowlist. Trong triển khai thật, không cast dữ liệu không tin cậy để bỏ qua runtime validation. Cần schema validator, giới hạn độ dài, giá trị enum, quyền client và kiểm soát chống giả mạo.

## 9. Dữ liệu suy luận và nguy cơ tái nhận diện

Ngay cả khi đã loại bỏ tên/email, analytics có thể tạo ra thuộc tính suy luận như:

- Người học quan tâm một chủ đề sức khỏe hoặc tài chính.
- Một người sử dụng ứng dụng vào khung giờ rất đặc thù.
- Người dùng có thể đang ở một trường học hoặc cơ sở nhất định.
- Một nhóm nhỏ có hành vi rất khác biệt.
- Một chuỗi sự kiện hiếm có thể liên kết với bài đăng hoặc dữ liệu công khai khác.

**Dữ liệu suy luận vẫn có thể là dữ liệu cá nhân** nếu liên quan tới một cá nhân có thể nhận diện trực tiếp hoặc gián tiếp theo luật áp dụng.

### 9.1. Kiểm tra rủi ro tổ hợp

Các trường không nhạy cảm riêng lẻ có thể tạo rủi ro khi kết hợp. Ví dụ: loại thiết bị + phút truy cập + bài học hiếm + khu vực nhỏ có thể chỉ tới một người. Cần xem xét:

- Độ hiếm của tổ hợp thuộc tính.
- Nhóm nhỏ nhất trong báo cáo.
- Khả năng đối chiếu với nguồn ngoài.
- Khả năng nối chuỗi sự kiện theo thời gian.
- Số truy vấn liên tiếp mà người xem dashboard có thể tạo.

### 9.2. Kỹ thuật giảm rủi ro

- Tổng hợp theo thời gian/khu vực rộng hơn.
- Loại hoặc gộp nhóm nhỏ.
- Giới hạn chiều phân tích kết hợp.
- Kiểm soát truy vấn tùy ý, xuất dữ liệu và lịch sử query.
- Áp dụng differential privacy cho thống kê khi phù hợp.
- Kiểm tra tấn công differencing qua nhiều báo cáo gần giống nhau.
- Giảm retention của raw event.

Một ngưỡng nhóm tối thiểu như \(k=10\) có thể được dùng làm **quy tắc sàng lọc nội bộ minh họa**, nhưng không phải bảo đảm chống tái nhận diện hoặc tiêu chuẩn pháp lý phổ quát.

## 10. Aggregation, cohort và differential privacy

### 10.1. Aggregate trước khi chia sẻ

Thay vì gửi event cấp người cho nhiều nhóm, pipeline có thể tổng hợp theo ngày, loại nội dung và phiên bản sản phẩm. Chỉ số được công bố phải tránh nhóm quá nhỏ hoặc nhiều chiều khiến một cá nhân dễ lộ.

### 10.2. K-anonymity và giới hạn

K-anonymity kiểm tra xem mỗi tổ hợp thuộc tính quasi-identifier có xuất hiện ít nhất \(k\) lần trong tập dữ liệu hay không. Nhưng nó không ngăn mọi rủi ro:

- Các nhóm có thể đồng nhất về thuộc tính nhạy cảm.
- Có thể liên kết với dữ liệu bên ngoài.
- Thay đổi dữ liệu hoặc truy vấn có thể làm lộ thông tin.
- Giá trị \(k\) không tự quyết định dữ liệu đã vô danh.

### 10.3. Differential privacy cho thống kê analytics

Differential privacy có thể giới hạn mức một cá nhân ảnh hưởng đến đầu ra thống kê, theo cơ chế, adjacency và ngân sách đã xác định. Cần quyết định đơn vị bảo vệ:

- **Event-level:** thay đổi một event.
- **User-level:** thay đổi toàn bộ đóng góp của một người trong khoảng thời gian.
- **Household/group-level:** nếu một đơn vị đại diện có thể chứa nhiều cá nhân và mục tiêu cần bảo vệ nhóm đó.

Với hành vi analytics, **user-level DP** có thể phù hợp hơn event-level nếu một người tạo nhiều sự kiện và mục tiêu là bảo vệ sự tham gia của người đó. Cần giới hạn đóng góp mỗi người, accounting và kiểm tra utility.

Không gắn nhãn “DP” chỉ vì đã cộng nhiễu ngẫu nhiên. Phải có cơ chế, phân tích ngân sách, cách tính composition và tài liệu hóa giả định.

## 11. Lưu giữ, xóa và vòng đời dữ liệu analytics

Mỗi lớp dữ liệu nên có mục đích, owner, thời hạn và quy trình xóa.

| Lớp dữ liệu | Thời hạn tham khảo minh họa | Lý do và điều kiện |
|---|---|---|
| Raw events | 7–30 ngày | Chỉ cho debug/đối soát cần thiết; khoảng thời gian phải được đánh giá thực tế |
| Pseudonymous session data | 30–90 ngày | Phân tích cohort ngắn hạn; cần kiểm soát liên kết |
| Aggregate product metrics | Theo nhu cầu báo cáo | Không phải mọi tập tổng hợp đều vô danh; đánh giá nhóm nhỏ |
| Security logs | Theo chính sách bảo mật riêng | Không gộp mục đích bảo mật với analytics sản phẩm |
| Export/temporary tables | TTL ngắn theo tác vụ | Xóa sau khi hoàn tất, quản lý bản sao |
| Vendor-side events | Theo hợp đồng và mục đích | Có cơ chế truy vấn/xóa và xác minh với nhà cung cấp |

Các khoảng trên chỉ là ví dụ thiết kế, không phải khuyến nghị áp dụng phổ quát. Thời hạn thực tế phải được xác định theo mục đích, mức rủi ro, nghĩa vụ pháp luật và nhu cầu chứng minh.

### 11.1. Quy trình xóa

Khi nhận yêu cầu hợp lệ hoặc dữ liệu đến hạn:

1. Xác định chủ thể, account/session reference và phạm vi mục đích.
2. Tạo manifest các đích: raw store, warehouse, index, cache, export, vendor và backup.
3. Xóa hoặc hạn chế xử lý theo căn cứ và phạm vi.
4. Chặn event mới/queue cũ tái tạo dữ liệu ngoài ý muốn.
5. Kiểm tra replica và vendor; phân biệt nhận yêu cầu với xác minh hoàn tất.
6. Xử lý backup theo chính sách, ngăn dữ liệu hồi sinh khi restore.
7. Ghi kết quả, ngoại lệ giữ hợp lệ, bằng chứng và phản hồi phù hợp.

### 11.2. Rút lại lựa chọn không đồng nghĩa xóa toàn bộ

Tắt analytics tùy chọn phải ngăn hoạt động tương lai thuộc phạm vi lựa chọn đó khi cơ chế áp dụng yêu cầu. Dữ liệu đã thu có thể cần xử lý theo quyền xóa, retention hoặc căn cứ khác; không hứa xóa toàn bộ chỉ vì toggle đổi trạng thái.

## 12. Kiểm soát truy cập và phân tách nhiệm vụ

Analytics có thể trở thành kho dữ liệu rộng và hấp dẫn. Phải phân quyền theo **vai trò, mục đích, mức chi tiết và thời hạn**.

| Vai trò | Quyền phù hợp theo nhu cầu | Không mặc định cấp |
|---|---|---|
| Product manager | Dashboard tổng hợp theo tính năng/cohort đủ lớn | Raw events và mapping tài khoản |
| Data analyst | Dataset giả danh/tổng hợp trong workspace kiểm soát | Bảng ánh xạ, hồ sơ nghiệp vụ gốc |
| Data engineer | Pipeline và schema; dữ liệu cần để vận hành | Quyền truy vấn mọi trường nhạy cảm vô thời hạn |
| Support | Công cụ hỗ trợ theo hồ sơ được phân công | Warehouse analytics toàn bộ người dùng |
| Security | Log phục vụ điều tra theo mục đích | Quyền tùy ý sử dụng log cho marketing |
| Vendor | Đúng dữ liệu và mục đích hợp đồng | Dữ liệu ngoài phạm vi hoặc quyền chia sẻ tiếp không kiểm soát |

### 12.1. Các kiểm soát cần có

- Quyền theo tenant và dataset.
- Hạn chế export, download và truy vấn ad hoc.
- MFA và quyền đặc quyền theo thời hạn.
- Access review định kỳ, thu hồi khi chuyển vai trò/kết thúc hợp đồng.
- Audit truy cập tới raw data và bảng ánh xạ.
- Tách môi trường dev/test/prod, dùng dữ liệu giả ở test.
- Hạn chế truy cập khẩn cấp và ghi nhận đầy đủ.
- Không dùng chung tài khoản hoặc API key.

### 12.2. Chống suy luận từ dashboard

Người dùng dashboard có thể suy ra thông tin qua các truy vấn gần giống nhau, dù không bao giờ xem raw data. Cần giới hạn dimension/filter, group size, export, tốc độ truy vấn và lịch sử truy vấn; với báo cáo nhạy cảm, đánh giá differential privacy hoặc cơ chế kiểm soát truy vấn phù hợp.

## 13. Nhà cung cấp analytics và chia sẻ dữ liệu

Trước khi tích hợp vendor, hãy xác định:

- Dữ liệu nào được gửi và mục đích nào?
- Vendor xử lý theo chỉ dẫn hay có mục đích độc lập?
- Có dùng dữ liệu để cải thiện mô hình/dịch vụ riêng hoặc kết hợp với dữ liệu khách hàng khác không?
- Địa điểm lưu, bên xử lý phụ và chuyển dữ liệu xuyên biên giới như thế nào?
- Có thể cấu hình tắt auto-capture, IP collection, cross-device ID và quảng cáo không?
- Thời hạn lưu, xóa, backup và bằng chứng xóa có ra sao?
- Tổ chức có thể xuất hoặc xóa dữ liệu theo yêu cầu không?
- Ai nhận cảnh báo khi vendor thay đổi SDK, schema hoặc chính sách?

### 13.1. Kiểm tra hợp đồng và kỹ thuật cùng lúc

Một hợp đồng có điều khoản giới hạn mục đích không chứng minh SDK không gửi trường thừa. Một cấu hình SDK tối thiểu cũng không thay hợp đồng, cơ sở xử lý hoặc cơ chế chuyển dữ liệu phù hợp. Cần kiểm tra **hợp đồng, data flow, cấu hình và network request**.

### 13.2. Cẩn trọng với vendor có nhiều sản phẩm

Cùng một nhà cung cấp có thể cung cấp analytics, quảng cáo, crash reporting, session replay và data warehouse. Không dùng một lần thẩm định vendor để phê duyệt tất cả sản phẩm và tính năng của họ. Phạm vi dữ liệu, vai trò và điều kiện phải được xét cụ thể.

## 14. Đánh giá rủi ro và DPIA/PIA

Một hệ thống analytics có thể tạo rủi ro cao tùy loại dữ liệu, quy mô, khả năng theo dõi, nhóm người và mục đích suy luận. Không phải cứ có analytics là bắt buộc DPIA ở mọi nơi, cũng không phải mọi hoạt động analytics đều rủi ro thấp.

### 14.1. Kịch bản rủi ro

| Kịch bản | Tác động có thể xảy ra | Biện pháp xem xét |
|---|---|---|
| ID ổn định nối nhiều ứng dụng | Lập hồ sơ hành vi dài hạn | Session ID ngắn hạn, tách mục đích, giới hạn liên kết |
| Nội dung tìm kiếm thô chứa thông tin nhạy cảm | Lộ chủ đề hoặc tình trạng riêng tư | Phân loại trên client, không lưu raw query, schema allowlist |
| Dashboard nhóm rất nhỏ | Tái nhận diện người cụ thể | Suppression, aggregation, query control |
| SDK gửi trước khi có lựa chọn hợp lệ | Xử lý ngoài điều kiện đã xác định | Privacy gate, kiểm thử thứ tự request |
| Vendor kết hợp dữ liệu | Mở rộng mục đích/định danh | Contract, config, audit, hạn chế ID |
| Data warehouse giữ vô hạn | Tăng hậu quả khi truy cập sai | Retention schedule, deletion, owner |
| Log analytics chứa token/IP | Lạm dụng tài khoản hoặc theo dõi | Redaction, retention, phân tách log |
| Mô hình suy luận thuộc tính | Suy ra dữ liệu nhạy cảm | Purpose limitation, kiểm soát query, đánh giá inference |

### 14.2. Câu hỏi DPIA/PIA

- Có cần theo dõi hành vi ở cấp cá nhân hay chỉ cần tổng hợp?
- Có dùng dữ liệu trẻ em, sức khỏe, tài chính hoặc dữ liệu dễ gây hại không?
- Có theo dõi quy mô lớn hoặc liên kết nhiều nguồn không?
- Có quyết định tự động hoặc profiling ảnh hưởng đáng kể tới cá nhân không?
- Người dùng có kỳ vọng hợp lý về việc phân tích không?
- Có cách đạt mục đích với ít dữ liệu hơn không?
- Quyền lựa chọn, quyền truy cập/xóa và cơ chế phản đối có hoạt động thực tế không?
- Rủi ro còn lại và điều kiện tham vấn/phê duyệt theo luật áp dụng là gì?

## 15. Chỉ số chất lượng analytics và privacy

Không nên tối ưu một phía. Cần đo đồng thời độ hữu ích, tính đầy đủ, chất lượng và hiệu quả bảo vệ dữ liệu.

| Nhóm | Metric | Ý nghĩa |
|---|---|---|
| **Product utility** | Event coverage, completion funnel, metric stability | Analytics trả lời được câu hỏi sản phẩm không? |
| **Data quality** | Invalid schema rate, duplicate rate, late event rate | Dữ liệu có nhất quán và đáng tin? |
| **Minimization** | Số trường theo event, tỷ lệ field bị loại, raw event volume | Có thu nhiều hơn nhu cầu không? |
| **Consent/choice** | Event blocked đúng trạng thái, propagation latency, mismatch rate | Lựa chọn có hiệu lực trên mọi điểm không? |
| **Retention/deletion** | Raw data age, overdue deletion, verified deletion rate | Dữ liệu có được xóa đúng chính sách? |
| **Access** | Privileged access, export count, stale account count | Ai truy cập và có vượt nhu cầu không? |
| **Vendor** | Data fields shared, outstanding deletion requests, config drift | Đối tác có nhận đúng và giữ đúng phạm vi không? |
| **Re-identification risk** | Small-cell suppression, query anomalies | Có thể suy ra cá nhân từ báo cáo không? |

### 15.1. Không biến privacy metric thành công cụ theo dõi người dùng

Để đo consent, có thể cần đếm số event bị chặn hoặc độ trễ đồng bộ. Không nhất thiết lưu chi tiết hành vi từng người hoặc nội dung cá nhân. Metric được thiết kế để quan sát **hệ thống**, không mở ra mục đích theo dõi mới.

### 15.2. Đo hiệu lực, không chỉ có cấu hình

“Đã bật mask” không đủ; test payload để xác minh. “Đã có retention” không đủ; lấy mẫu xác minh raw event hết hạn. “Đã có consent API” không đủ; thử rút lại rồi kiểm tra queue và vendor.

## 16. Kế hoạch triển khai theo giai đoạn

| Giai đoạn | Công việc | Điều kiện chuyển bước |
|---|---|---|
| **1. Discovery** | Câu hỏi sản phẩm, mục đích, data inventory, vendor | Mọi event có owner và lý do |
| **2. Design** | Schema, ID, precision, notice/choice, retention, access | Privacy/security review và DPIA khi cần |
| **3. Build** | Privacy gate, collector, schema validation, aggregation | Unit/integration test đạt |
| **4. Pre-release** | Network inspection, MIA/re-identification review phù hợp, access test, deletion test | Lỗi nghiêm trọng đã xử lý |
| **5. Rollout** | Feature flag, nhóm thử, monitoring và kill switch | Metric ổn định và không vi phạm điều kiện |
| **6. Operations** | Access review, retention, vendor review, audit và cải tiến | Có owner, lịch và evidence |

### 16.1. Cổng phát hành

Không mở analytics production chỉ vì dashboard hiển thị đúng. Trước khi phát hành, cần xác minh:

- Tất cả event có mục đích và schema đã duyệt.
- Không gửi trường ngoài allowlist.
- Trạng thái lựa chọn hoạt động đúng.
- Không có capture nhạy cảm ngoài phạm vi.
- Quyền truy cập và export đúng vai trò.
- Vendor và chuyển dữ liệu được phê duyệt.
- Retention/xóa đã có cách thực thi và kiểm tra.
- Rủi ro còn lại có người phê duyệt đúng thẩm quyền.

### 16.2. Rollout và khả năng dừng

Có thể triển khai theo phần nhỏ với feature flag, giới hạn event và kill switch để ngừng collector/SDK khi phát hiện gửi dữ liệu sai. Kill switch phải được thử trước; không giả định chỉ tắt UI sẽ ngăn mọi nguồn gửi tới server.

## 17. Ma trận kiểm thử tình huống

| Test ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| ANA-01 | Người dùng mới chưa có lựa chọn | Event tùy chọn không gửi trước khi điều kiện phù hợp |
| ANA-02 | Từ chối analytics | SDK/collector/backend không xử lý event thuộc mục đích bị từ chối |
| ANA-03 | Rút lại sau khi đã bật | Event mới bị chặn; queue và vendor xử lý theo trạng thái hiệu lực |
| ANA-04 | Event chứa trường ngoài schema | Collector từ chối hoặc loại theo chính sách; không ghi raw payload vào log |
| ANA-05 | URL có token/email trong query | Không chuyển nguyên URL vào analytics |
| ANA-06 | Search query chứa thông tin sức khỏe | Không lưu raw query; xử lý theo phân loại và mục đích |
| ANA-07 | Session replay trên form nhạy cảm | Mask/chặn capture đã được kiểm chứng |
| ANA-08 | Nhóm dashboard chỉ có một người | Suppress hoặc áp dụng kiểm soát phù hợp |
| ANA-09 | Truy vấn liên tiếp để suy luận | Có giới hạn và phát hiện differencing |
| ANA-10 | Người dùng chuyển tenant | Không nối nhầm event và quyền truy cập giữa tenant |
| ANA-11 | Vendor thay SDK/schema | Phát hiện thay đổi, không tự cho phép trường mới |
| ANA-12 | Đến hạn raw event | Job xóa được xác minh tại nguồn, replica và kho phụ |
| ANA-13 | Restore backup | Deletion tombstone/decision được tái áp dụng trước khi phục vụ |
| ANA-14 | Event gửi lại do retry | Idempotent, không nhân đôi số liệu ngoài định nghĩa |
| ANA-15 | Ứng dụng offline rồi đồng bộ | Preference mới được kiểm tra trước khi gửi event cũ |
| ANA-16 | Dữ liệu tổng hợp có nhóm nhỏ | Báo cáo không phơi lộ cá nhân |
| ANA-17 | Nhân viên phân tích export raw data | Quyền bị từ chối nếu không có phê duyệt phù hợp |
| ANA-18 | Tài khoản vendor hết hợp đồng | Credential/quyền bị thu hồi và xác minh |
| ANA-19 | Thêm mục đích marketing | Không được thừa hưởng lựa chọn analytics |
| ANA-20 | Thay đổi mục đích hoặc loại dữ liệu | Đánh giá privacy/notice/DPIA được mở lại khi cần |

## 18. Tình huống quyết định: nhóm sản phẩm yêu cầu thêm trường

Sau khi analytics vận hành, PM đề nghị thêm:

- Ngày sinh đầy đủ để “phân tích theo tuổi”.
- Vị trí GPS để “hiểu bối cảnh học tập”.
- Nguyên văn từ khóa tìm kiếm để “biết nhu cầu”.
- ID tài khoản ổn định để đo hành trình nhiều tháng.
- Event xem video từng giây để “cải thiện nội dung”.

### 18.1. Cách phản hồi có cấu trúc

Không trả lời có/không dựa trên cảm tính. Với mỗi trường:

1. Xác định câu hỏi sản phẩm cụ thể.
2. Xác định chỉ số cần đo và quyết định tương ứng.
3. Thử phương án ít dữ liệu hơn (nhóm tuổi, khu vực rộng, category, event hoàn thành).
4. Đánh giá dữ liệu có nhạy cảm, có thể nhận diện hoặc suy luận gì.
5. Kiểm tra mục đích/cơ sở xử lý, minh bạch và lựa chọn.
6. Xác định retention, bên nhận, access và deletion.
7. Đánh giá DPIA/PIA và phê duyệt.
8. Chỉ thêm schema sau khi có owner, test và bằng chứng.

### 18.2. Ví dụ quyết định

| Trường yêu cầu | Phương án ít dữ liệu hơn | Quyết định mẫu |
|---|---|---|
| Ngày sinh đầy đủ | Nhóm tuổi đủ rộng, nếu thực sự cần | Không nhận ngày sinh vào analytics mặc định |
| GPS | Khu vực rộng hoặc bỏ | Loại trừ nếu không chứng minh nhu cầu |
| Search text thô | Danh mục chủ đề/bộ đếm | Không lưu raw query |
| ID ổn định dài hạn | Session ID ngắn hạn hoặc tổng hợp | Chỉ dùng ID lâu dài nếu có lý do và đánh giá |
| Video event từng giây | Event bắt đầu/hoàn thành và khoảng thời lượng | Đo ở mức event hữu ích, không capture liên tục |

Đây là quyết định minh họa. Tổ chức phải đánh giá bối cảnh, nghĩa vụ và mục đích cụ thể trước khi kết luận.

## 19. Bài tập thực hành

### Bài tập A — Chọn event cần thiết

PM cần biết người dùng bỏ dở video ở đâu. Nhóm đề xuất ghi mọi click, timestamp chính xác, IP, account ID và nội dung form.

**Yêu cầu:** Thiết kế bộ event tối thiểu, định danh, thời hạn lưu và phép kiểm thử chứng minh.

**Gợi ý:** Dùng event bắt đầu, hoàn thành và có thể là mốc nội dung đã chuẩn hóa; tránh thu nội dung form; làm tròn thời gian, dùng session reference có hạn; kiểm tra schema, request, retention và dashboard.

### Bài tập B — Từ chối nhưng event vẫn đến

Người dùng từ chối analytics, nhưng SDK đã gửi event đầu tiên và backend vẫn nhận event qua queue.

**Yêu cầu:** Chỉ ra các lớp cần kiểm tra và cách xác định thời điểm xử lý hợp lệ.

**Gợi ý:** Network từ trước khi SDK khởi tạo; trạng thái nguồn có thẩm quyền; collector; retry/queue; server-side forwarding và vendor. Không chỉ sửa toggle giao diện.

### Bài tập C — Dashboard lộ một người

Một bộ lọc cho biết đúng một học sinh đã truy cập một bài học đặc biệt vào một khung giờ.

**Yêu cầu:** Tại sao dữ liệu aggregate vẫn có thể tiết lộ cá nhân? Nêu các biện pháp.

**Gợi ý:** Nhóm nhỏ, dữ liệu phụ trợ và truy vấn lặp. Có thể suppress, gộp dimension/thời gian, giới hạn query/export hoặc dùng DP phù hợp.

### Bài tập D — Vendor thêm trường tự động

Phiên bản SDK mới bắt đầu thu thêm device identifier và nội dung màn hình.

**Yêu cầu:** Phải làm gì trước khi rollout?

**Gợi ý:** Chặn schema lạ, kiểm tra release note/config/network, đánh giá mục đích và hợp đồng, test mask, update inventory/DPIA và chỉ mở khi phê duyệt.

### Bài tập E — Xóa dữ liệu nhưng backup còn

Raw event và warehouse đã xóa, snapshot backup vẫn chứa dữ liệu đến kỳ purge sau.

**Yêu cầu:** Báo cáo trạng thái thế nào, cần kiểm soát gì?

**Gợi ý:** Tách active-systems deletion và backup purge; hạn chế truy cập, retention rõ, tái áp dụng quyết định xóa khi restore, không tuyên bố mọi bản sao đã bị xóa.

## 20. Checklist trước khi triển khai analytics

- [ ] Mục đích và quyết định sản phẩm được mô tả cụ thể, có owner.
- [ ] Mỗi event và thuộc tính có data owner, purpose và schema.
- [ ] Đã loại bỏ auto-capture và nội dung tự do không cần thiết.
- [ ] Đã cân nhắc không định danh, session ID ngắn hạn và tổng hợp trước khi dùng ID ổn định.
- [ ] Timestamp, IP, URL, thiết bị và dữ liệu suy luận được giảm tới mức cần.
- [ ] Có thông báo phù hợp; cơ sở xử lý và consent/choice được xác định theo từng mục đích.
- [ ] Preference được kiểm tra trên client, collector, queue, backend và vendor.
- [ ] Lỗi mạng, offline, retry và thay đổi/rút lại đã được kiểm thử.
- [ ] Dashboard có kiểm soát nhóm nhỏ, query differencing, export và quyền theo vai trò.
- [ ] Hợp đồng, vai trò, subprocessors và luồng xuyên biên giới của vendor đã được đánh giá.
- [ ] Retention schedule bao phủ raw, aggregate, log, export, backup và vendor.
- [ ] Quy trình xóa ngăn dữ liệu hồi sinh qua queue, sync và restore.
- [ ] Có DPIA/PIA hoặc đánh giá rủi ro phù hợp khi cần.
- [ ] Có test về re-identification, membership/inference phù hợp threat model khi dữ liệu và mô hình tạo rủi ro.
- [ ] Có kill switch, giám sát schema drift và quy trình ứng cứu.
- [ ] Bằng chứng không chứa PII, token hoặc payload nhạy cảm không cần thiết.
- [ ] Các thay đổi mục đích, trường, vendor và phiên bản SDK tạo trigger review.
- [ ] Đã xác định chỉ số utility, quality, minimization, retention, access và privacy.
- [ ] Rủi ro còn lại, ngoại lệ và người phê duyệt được ghi nhận.

## 21. Ghi nhớ

Một hệ thống analytics tốt bắt đầu từ **câu hỏi sản phẩm**, lựa chọn event tối thiểu và giới hạn phạm vi xử lý. Nó không cần thu mọi thứ chỉ vì SDK có thể thu. Định danh ổn định, nội dung tự do, vị trí chính xác, dữ liệu suy luận, dashboard nhóm nhỏ và bản sao vendor đều có thể làm tăng rủi ro quyền riêng tư.

Hãy thiết kế privacy gate, schema allowlist, collector có kiểm tra, quyền truy cập theo mục đích, tổng hợp phù hợp, retention và deletion có xác minh. Sau triển khai, đo cả giá trị analytics lẫn hiệu lực kiểm soát. Nếu thêm trường, mục đích, vendor hoặc mô hình suy luận mới, hãy mở lại đánh giá trước khi mở rộng xử lý. Đó là cách đưa Privacy by Design vào toàn bộ vòng đời dữ liệu analytics.

### Tài liệu tham khảo định hướng

- **GDPR — Regulation (EU) 2016/679:** Điều 5 (nguyên tắc), Điều 6 (cơ sở xử lý), Điều 12–14 (minh bạch), Điều 17 (xóa), Điều 25 (bảo vệ theo thiết kế), Điều 28 (bên xử lý), Điều 35 (DPIA). https://eur-lex.europa.eu/eli/reg/2016/679/oj
- **NIST Privacy Framework:** phương pháp quản trị rủi ro quyền riêng tư theo vòng đời. https://www.nist.gov/privacy-framework
- **NIST Privacy Risk Assessment Methodology:** tham khảo cách mô tả sự kiện xử lý và tác động đến cá nhân trong đánh giá rủi ro. https://www.nist.gov/privacy-framework
- **W3C — Data Privacy Vocabulary (DPV):** từ vựng mô tả mục đích, dữ liệu và xử lý quyền riêng tư. https://w3c.github.io/dpv/
- **IETF — Privacy Considerations for Internet Protocols (RFC 6973):** nguyên tắc và cân nhắc quyền riêng tư trong thiết kế giao thức. https://www.rfc-editor.org/rfc/rfc6973
- **Dwork & Roth — The Algorithmic Foundations of Differential Privacy:** nền tảng kỹ thuật DP và giới hạn bảo vệ. https://doi.org/10.1561/0400000042
- **OWASP — Logging Cheat Sheet:** định hướng tránh ghi log dữ liệu nhạy cảm và bí mật không cần thiết. https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html

Các ví dụ, thời hạn và ngưỡng trong bài là minh họa thiết kế, không phải nghĩa vụ pháp lý phổ quát. Cơ sở xử lý, thông báo, consent, thời hạn lưu, quyền trẻ em, chuyển dữ liệu và DPIA phải được xác định theo pháp luật và bối cảnh thực tế tại nơi triển khai.
