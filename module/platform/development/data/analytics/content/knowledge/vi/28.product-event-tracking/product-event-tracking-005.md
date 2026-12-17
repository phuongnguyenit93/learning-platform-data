# Nối hành vi trước và sau đăng nhập mà không gộp nhầm người dùng chung máy

> **Chương:** Theo dõi sự kiện sản phẩm  
> **Học phần:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.  
> **Mục tiêu:** phân biệt ID sự kiện, phiên, trình duyệt/thiết bị và tài khoản xác thực; thiết kế quy tắc nối hành vi trước–sau đăng nhập có chứng cứ và giới hạn; không đồng nhất một cookie hoặc thiết bị với một người; xử lý đăng xuất, đổi tài khoản, log trễ, ID trùng và liên kết hồi tố; đánh giá độ bao phủ, nguy cơ gộp sai và tác động tới funnel/cohort bằng Python hoặc R.

## 1. Câu hỏi kinh doanh và rủi ro sai người

Nhóm sản phẩm muốn biết: **“Người dùng thường xem gì trước khi đăng nhập, và hành vi nào tiếp tục sau đăng nhập dẫn tới mua hàng?”** Trước đăng nhập, ứng dụng có thể chỉ thấy một mã trình duyệt ẩn danh; sau đăng nhập, hệ thống có một mã tài khoản đã xác thực. Nếu nối được hai phần hành trình đúng cách, nhà phân tích có thể khám phá các bước rơi rụng và cải thiện trải nghiệm.

Nhưng một **máy tính quầy dịch vụ, máy tính gia đình hoặc máy tính thư viện** có thể lần lượt được nhiều người sử dụng. Nếu toàn bộ sự kiện cùng `device_id` hoặc `anonymous_id` được gán cho **tài khoản đăng nhập gần nhất**, dữ liệu có thể tạo ra **một hành trình giả**:

- Sản phẩm do người A xem trước đăng nhập lại được gán cho người B.
- Giỏ hàng của tài khoản này bị nối vào đơn mua của tài khoản khác.
- Số người dùng duy nhất bị đếm thiếu hoặc đếm thừa.
- Phân tích chuyển đổi và cá nhân hóa dùng lịch sử của người khác, gây cả **sai quyết định** lẫn **rủi ro quyền riêng tư**.

Mục tiêu kỹ thuật của bài là xây **liên kết định danh có mức độ tin cậy, phạm vi và thời điểm rõ ràng**. Không bắt buộc phải nối mọi sự kiện: **để một sự kiện ở trạng thái chưa xác định tốt hơn gán nhầm sang người khác**.

### 1.1. Hai câu hỏi cần tách biệt

1. **Định danh:** sự kiện này có bằng chứng thuộc **tài khoản nào** tại thời điểm nào?
2. **Phân tích hành vi:** sau khi gắn nhãn nguồn gốc định danh, có thể so các bước `page_view` → `product_view` → `login_success` → `purchase` theo **đơn vị nào**?

Một thuật toán nối ID có thể cho nhiều bản ghi được gắn tài khoản hơn mà vẫn **làm chất lượng phân tích tệ đi** nếu tăng số liên kết sai. Vì vậy **coverage cao không tự đồng nghĩa accuracy cao**.

## 2. Phân biệt các loại khóa trong product event tracking

| Trường | Đại diện cho | Khi nào có? | Có được coi là một người không? |
|:--|:--|:--|:--|
| `event_id` | Một sự kiện logic duy nhất | Mỗi lần ghi sự kiện; dùng chống gửi lại/dedup | **Không.** Một người có nhiều sự kiện. |
| `event_name` | Loại hành vi, ví dụ `page_view`, `login_success` | Mỗi sự kiện | **Không.** Đây là loại hoạt động. |
| `occurred_at` | Thời điểm hành vi thực xảy ra | Mỗi sự kiện | **Không.** Dùng để xếp thứ tự. |
| `ingested_at` | Thời điểm pipeline nhận sự kiện | Khi nạp dữ liệu | **Không.** Có thể đến muộn và đảo thứ tự. |
| `anonymous_id` | ID cookie/ứng dụng ẩn danh | Thường trước và sau đăng nhập khi cookie còn | **Không.** Có thể xoay, xóa hoặc dùng chung. |
| `device_id` | Thiết bị hoặc cài đặt ứng dụng | Khi hệ thống có quyền thu thập | **Không.** Thiết bị có thể chia sẻ và ID không chắc bền vững. |
| `session_id` | Một phiên tương tác đã định nghĩa | Trong một khoảng phiên | **Không.** Phiên có thể chia sẻ, lỗi hoặc bị tái sử dụng. |
| `authenticated_user_id` | Tài khoản đã xác thực tại **sự kiện** | Sau xác thực hợp lệ hoặc ở event login/logout | **Bằng chứng mạnh về tài khoản**, không tự chứng minh một con người duy nhất. |
| `resolved_user_id` | Tài khoản được gán trong **bảng phân tích** | Sau quy trình resolution | Có thể là **trực tiếp**, **suy luận có điều kiện** hoặc rỗng. |
| `resolution_method` | Phương pháp gán tài khoản | Khi dựng dữ liệu phân tích | Phân biệt trực tiếp với suy luận và chưa xác định. |
| `resolved_at` | Thời điểm đủ bằng chứng để tạo liên kết | Sau login hoặc xác thực tương ứng | Dùng để tránh sử dụng “thông tin tương lai” khi phân tích tại thời điểm cũ. |

**Ba nguyên tắc:**

- **Một `anonymous_id` không phải `user_id`.** Mã cookie có thể được hai tài khoản khác nhau sử dụng trên một máy.
- **Một `session_id` cũng không phải tài khoản.** Phiên là một ranh giới hành vi hữu ích, nhưng không thay thế xác thực.
- **Chỉ `authenticated_user_id` lấy từ hệ thống xác thực đáng tin** mới là liên kết **trực tiếp** từ sự kiện sang tài khoản. Giá trị `user_id` do client tự gửi có thể sai, giả mạo hoặc được giữ sau logout; cần đối soát với ngữ cảnh xác thực phía server.

### 2.1. Không tạo một “universal ID” bằng phép nối tùy tiện

Một cách làm sai thường gặp:

```text
universal_id = COALESCE(authenticated_user_id, anonymous_id, device_id)
```

Hậu quả: các giá trị trong một cột mới **không có cùng ngữ nghĩa**. Hôm nay `"K01"` là cookie máy dùng chung; ngày mai `"U202"` là tài khoản. Đếm `COUNT(DISTINCT universal_id)` không thể tự được diễn giải là số **người thật**.

Nếu vẫn cần một khóa để thao tác kỹ thuật trên các loại thực thể khác nhau, hãy dùng **namespace** như `auth:U202`, `anon:K01`, `session:k_s01` và giữ **loại thực thể** riêng. Việc đặt tiền tố chỉ tránh **va chạm chuỗi**, không chứng minh hai khóa thuộc một người.

## 3. Nhận diện có chứng cứ khác việc suy đoán người dùng

Có thể phân loại sự kiện thành ba lớp:

1. **`AUTHENTICATED_EVENT` — gắn trực tiếp:** sự kiện được ghi với tài khoản đã xác thực hợp lệ trong ngữ cảnh phiên. Ví dụ `purchase` có `authenticated_user_id=U202` do backend xác thực.
2. **`INFERRED_SESSION_PRELOGIN` — gắn hồi tố có điều kiện:** một số sự kiện ẩn danh **trước một lần login đáng tin trong cùng phiên** được liên kết để phục vụ hành trình phân tích, khi các điều kiện an toàn đã chốt đều đúng. Đây là **giả định phân tích**, không phải định danh được quan sát tại thời điểm ban đầu.
3. **`UNRESOLVED` — chưa gắn tài khoản:** không có đủ chứng cứ, có va chạm tài khoản, dữ liệu thiếu hoặc quy tắc quyền riêng tư không cho phép. Giữ nguyên `event_id`, `anonymous_id` và `session_id` nếu được phép lưu, **không ép** về tài khoản.

| Lớp | Bằng chứng | Dùng cho báo cáo nào? | Không được diễn giải thành |
|:--|:--|:--|:--|
| AUTHENTICATED_EVENT | Token/session server đã xác thực | Hành vi sau đăng nhập, hoạt động của tài khoản | Danh tính sinh học hoặc người duy nhất tuyệt đối. |
| INFERRED_SESSION_PRELOGIN | Cùng phiên có login duy nhất, đúng ranh giới và quy tắc | Khảo sát funnel trước–sau login với nhãn suy luận | Bằng chứng 100% hành vi trước login thuộc chủ tài khoản. |
| UNRESOLVED | Không đủ bằng chứng hoặc bị chặn bởi quy tắc | Phân tích ẩn danh theo phiên/thiết bị được phép | “Không có người dùng” hoặc “không có hành vi”. |

Đối với mọi biểu đồ/metric, cần chỉ rõ **có dùng sự kiện suy luận hay không**. Ví dụ “lượt xem sản phẩm đã liên kết tài khoản” khác “lượt xem sản phẩm trực tiếp có auth ID”. Trộn chúng rồi báo một chỉ số không nhãn sẽ che độ tin cậy.

## 4. Vì sao một máy dùng chung tạo bẫy identity stitching?

Giả sử kiosk `K01` đặt trong cửa hàng. Buổi sáng tài khoản `U202` đăng nhập, mua hàng rồi đăng xuất; sau đó tài khoản `U303` dùng cùng kiosk và đăng nhập. Cả hai phiên có thể giữ **cùng `anonymous_id=K01`**, dù `session_id` khác nhau.

```mermaid
flowchart TD
    K["Cookie K01 trên máy dùng chung"] --> S1["Session k_s01: login U202"]
    K --> S2["Session k_s02: login U303"]
    S1 --> A["Sự kiện đã xác thực: U202"]
    S2 --> B["Sự kiện đã xác thực: U303"]
    S1 --> Q1["Page view ẩn danh trước U202: chưa khẳng định"]
    S2 --> Q2["Page view ẩn danh trước U303: chưa khẳng định"]
```

Một phép **map một–một từ cookie sang người** sẽ phải chọn `U202` hoặc `U303` cho `K01` và làm mất một tài khoản. Một thuật toán kiểu “union” nối tất cả các ID từng cùng xuất hiện trong cùng cookie có thể thậm chí **gộp hai tài khoản đã xác thực thành một nút**, sai nghiêm trọng.

**Đường hợp lệ trong ví dụ:** sự kiện được backend xác thực trực tiếp vẫn thuộc `U202` hoặc `U303` riêng biệt. Những page view ẩn danh trước login ở kiosk được giữ `UNRESOLVED` trong **chính sách bảo thủ** của bài.

**Có thể tồn tại những thiết kế an toàn hơn** với ranh giới “người sử dụng kiosk” rõ ràng, reset phiên, xác thực khách và đồng ý riêng cho liên kết; nhưng **chỉ nhìn cookie và thời gian login** không đủ để chứng minh những hành vi ẩn danh thực sự do cùng người thực hiện.

## 5. Bộ dữ liệu học tập: 22 sự kiện, hai trình duyệt cá nhân và một kiosk

**Đây là dữ liệu giả định**, không phải log của sản phẩm thực. Mọi thời gian trong bảng dưới là **ngày 24/11/2026, múi giờ UTC**. Mỗi dòng là **một `event_id` duy nhất** và mọi sự kiện đã được xếp theo `occurred_at`, chưa có bản ghi đến muộn.

Quy ước:

- `P01`: cookie của một trình duyệt cá nhân, phiên `p_s01`;
- `K01`: cookie của **kiosk dùng chung**, phiên `k_s01` và `k_s02`; **cookie không bị reset** giữa hai tài khoản;
- `P02`: cookie trình duyệt cá nhân khác, phiên `p_s02`;
- `X01`: cookie chỉ có hoạt động ẩn danh, phiên `x_s01`;
- Cột `auth_id` biểu diễn `authenticated_user_id` **được backend xác nhận** tại thời điểm sự kiện; dấu “—” nghĩa là không có.

| Event | UTC | Cookie | Session | `event_name` | `auth_id` |
|:--|:--|:--|:--|:--|:--|
| e01 | 09:00 | P01 | p_s01 | `page_view` | — |
| e02 | 09:02 | P01 | p_s01 | `product_view` | — |
| e03 | 09:04 | P01 | p_s01 | `login_success` | **U101** |
| e04 | 09:06 | P01 | p_s01 | `add_to_cart` | **U101** |
| e05 | 09:08 | P01 | p_s01 | `purchase` | **U101** |
| e06 | 09:10 | P01 | p_s01 | `logout` | **U101** |
| e07 | 10:00 | K01 | k_s01 | `page_view` | — |
| e08 | 10:03 | K01 | k_s01 | `login_success` | **U202** |
| e09 | 10:05 | K01 | k_s01 | `product_view` | **U202** |
| e10 | 10:07 | K01 | k_s01 | `purchase` | **U202** |
| e11 | 10:10 | K01 | k_s01 | `logout` | **U202** |
| e12 | 10:15 | K01 | k_s02 | `page_view` | — |
| e13 | 10:17 | K01 | k_s02 | `login_success` | **U303** |
| e14 | 10:20 | K01 | k_s02 | `product_view` | **U303** |
| e15 | 10:22 | K01 | k_s02 | `purchase` | **U303** |
| e16 | 10:25 | K01 | k_s02 | `logout` | **U303** |
| e17 | 11:00 | P02 | p_s02 | `page_view` | — |
| e18 | 11:03 | P02 | p_s02 | `login_success` | **U404** |
| e19 | 11:05 | P02 | p_s02 | `product_view` | **U404** |
| e20 | 11:06 | P02 | p_s02 | `purchase` | **U404** |
| e21 | 12:00 | X01 | x_s01 | `page_view` | — |
| e22 | 12:02 | X01 | x_s01 | `product_view` | — |

### 5.1. Đối soát dữ liệu gốc

```text
Tổng event_id duy nhất = 22.
Sự kiện có auth_id trực tiếp:
  P01/U101: e03,e04,e05,e06 → 4.
  K01/U202: e08,e09,e10,e11 → 4.
  K01/U303: e13,e14,e15,e16 → 4.
  P02/U404: e18,e19,e20 → 3.
  Tổng = 4 + 4 + 4 + 3 = 15.

Sự kiện chưa có auth_id = 22 − 15 = 7:
  e01,e02,e07,e12,e17,e21,e22.

Tài khoản đã xác thực phân biệt:
  U101, U202, U303, U404 → 4 tài khoản.

Sự kiện purchase đã xác thực:
  e05 U101; e10 U202; e15 U303; e20 U404 → 4.
```

**Không được kết luận toàn bộ dữ liệu thuộc đúng bốn con người.** Bốn là số **tài khoản xác thực phân biệt được quan sát**. Sự kiện từ `X01` có thể thuộc người chưa đăng ký, một người đã có tài khoản trên thiết bị khác, hoặc nhiều người dùng cùng thiết bị. Dữ liệu không cho phép xác định số **người thật** một cách chắc chắn.

### 5.2. Cơ sở nối trước login trong phiên cá nhân

- `P01/p_s01` có **một login thành công U101**, không có bằng chứng nhiều tài khoản cùng cookie trong cửa sổ kiểm tra. Hai sự kiện e01/e02 xảy ra **2–4 phút trước login**, không có logout xen giữa; chính sách giả định của bài **cho phép gắn hồi tố có điều kiện** tới U101.
- `P02/p_s02` có một login U404; e17 ở **3 phút trước login**, có thể gắn hồi tố với nhãn **inferred**.
- `K01` có **hai tài khoản xác thực khác nhau**, U202 và U303; theo **chính sách bảo thủ** của bài, **không gắn** e07 hay e12 cho tài khoản nào, dù chúng nằm trong hai phiên khác nhau.
- `X01/x_s01` chưa có login; e21/e22 **không có cơ sở liên kết**.

**Kết quả sau resolution:**

| Lớp gắn ID | Event | Số event |
|:--|:--|--:|
| **AUTHENTICATED_EVENT** | e03–e06, e08–e11, e13–e16, e18–e20 | **15** |
| **INFERRED_SESSION_PRELOGIN** | e01, e02 → U101; e17 → U404 | **3** |
| **UNRESOLVED** | e07, e12, e21, e22 | **4** |
| **Tổng** | Toàn bộ dữ liệu | **22** |

```text
Tỷ lệ event có auth ID trực tiếp = 15/22 ≈ 68,18%.
Tỷ lệ event có resolved_user_id sau quy tắc = 18/22 ≈ 81,82%.
Tỷ lệ event được suy luận bổ sung = 3/22 ≈ 13,64%.
Tỷ lệ event chưa gắn được = 4/22 ≈ 18,18%.

Trong 7 sự kiện gốc chưa có auth_id:
  3/7 ≈ 42,86% được nối hồi tố có điều kiện.
  4/7 ≈ 57,14% vẫn chưa xác định.
```

Các tỷ lệ trên là **event coverage**, **không** phải phần trăm người dùng được nhận diện, tỷ lệ chính xác của thuật toán hay tỷ lệ chuyển đổi.

## 6. Quy tắc nối định danh bảo thủ cho ví dụ

Trước khi viết mã, phải mô tả **quy tắc định danh**, bao gồm các trường hợp **không được nối**.

### 6.1. Thứ tự ưu tiên bằng chứng

**Bước A — gán trực tiếp theo auth:**

Nếu sự kiện có `authenticated_user_id` được backend xác thực, đặt:

```text
resolved_user_id = authenticated_user_id
resolution_method = AUTHENTICATED_EVENT
resolved_at = occurred_at (trong bảng học tập)
```

Mọi liên kết suy luận phải **không bao giờ ghi đè** giá trị trực tiếp này.

**Bước B — phát hiện cookie có nhiều tài khoản:**

Nhìn trong **cửa sổ quan sát liên kết có định nghĩa** (ở bài: toàn bộ ngày và log giả định), đếm `COUNT(DISTINCT authenticated_user_id)` theo `anonymous_id`:

```text
P01: {U101}        → 1 tài khoản.
K01: {U202, U303}  → 2 tài khoản → cookie shared/ambiguous.
P02: {U404}        → 1 tài khoản.
X01: {}            → 0 tài khoản.
```

Nếu cookie xuất hiện với **từ hai tài khoản trở lên**, chính sách bảo thủ của bài **không nối hồi tố các sự kiện ẩn danh theo cookie đó**. Nó **không** tước quyền gán trực tiếp các sự kiện đã xác thực.

**Bước C — chỉ xét sự kiện trước login cùng phiên rõ ràng:**

Với cookie chỉ thấy **một tài khoản** và một phiên có **đúng một `login_success`**, một sự kiện không auth chỉ có thể được suy luận nếu:

1. `session_id` **trùng** phiên của `login_success` và `anonymous_id` trùng cookie tương ứng;
2. Sự kiện xảy ra **trước** login, trong cửa sổ giả định **không quá 30 phút**;
3. Không có `logout`, một trạng thái xác thực khác hoặc bằng chứng người khác sử dụng phiên **trước login trong cùng phiên**;
4. Không có nhiều login/crossover mâu thuẫn khiến ranh giới phiên không rõ;
5. Có **cơ sở sản phẩm và quyền riêng tư** cho việc gắn hồi tố; nếu thiếu, giữ `UNRESOLVED`.

**30 phút chỉ là tham số minh họa**, không phải giới hạn bảo đảm cùng người. Một người có thể rời máy ở phút thứ 2, người khác login ở phút thứ 3. Khi môi trường **dùng chung máy** hoặc yêu cầu quyền riêng tư nghiêm ngặt, có thể chọn **không hồi tố bất kỳ hành vi ẩn danh nào**.

**Bước D — sau logout không tự gắn cho tài khoản cũ:**

Sau `logout`, sự kiện mới không có auth ID phải trở lại trạng thái **ẩn danh**. Không dùng quy tắc “giữ user_id cuối cùng cho đến khi có login mới” để gán cho chủ cũ. Thiết kế tốt cần xoay session token/anonymous identity theo chính sách được phép, xóa dữ liệu người dùng khỏi UI và chống rò dữ liệu cá nhân khi chuyển tài khoản.

### 6.2. Mẫu quyết định fail-closed

```mermaid
flowchart TD
    A["Một sự kiện sản phẩm"] --> B{"Có user_id được server xác thực tại event?"}
    B -->|"Có"| C["Gắn trực tiếp: AUTHENTICATED_EVENT"]
    B -->|"Không"| D{"Cookie/session có dấu hiệu dùng chung hoặc mâu thuẫn?"}
    D -->|"Có / chưa rõ"| E["UNRESOLVED"]
    D -->|"Không"| F{"Có một login tin cậy, cùng session, trong 30 phút sau event?"}
    F -->|"Không"| E
    F -->|"Có"| G{"Không logout/xung đột và chính sách cho phép hồi tố?"}
    G -->|"Không"| E
    G -->|"Có"| H["INFERRED_SESSION_PRELOGIN; lưu provenance"]
```

**Fail-closed** nghĩa là khi bằng chứng không đủ, thuật toán **để trống resolved_user_id** chứ không “đoán tài khoản có vẻ gần nhất”.

### 6.3. Quy tắc không thể bảo đảm tuyệt đối

Ngay cả `P01` chỉ có một login trong cửa sổ quan sát, **không thể chứng minh chắc chắn** e01/e02 do chủ tài khoản U101 thực hiện. Người khác có thể đã mở trang trước khi chủ máy quay lại. Vì vậy, liên kết hồi tố cần giữ **`resolution_method`**, **`linked_by_event_id`** (ví dụ e03), **`resolved_at`**, phiên bản quy tắc và có thể mức độ tin cậy/điều kiện suy luận, thay vì ghi thành “authenticated event” như thể đã quan sát trực tiếp.

## 7. Hai thời điểm khác nhau: hành vi xảy ra và lúc biết được danh tính

### 7.1. Gắn hồi tố không làm lịch sử thật thay đổi

Trong ví dụ:

```text
e01: 09:00 page_view ẩn danh.
e02: 09:02 product_view ẩn danh.
e03: 09:04 login_success U101.
```

Tới **09:02**, hệ thống **chưa biết** tài khoản nào đứng sau e01/e02. Sau **09:04**, một pipeline offline có thể gắn hai sự kiện trước login cho U101 **với nhãn suy luận**.

Nên phân biệt:

- `occurred_at`: sự kiện thực xảy ra lúc nào;
- `resolved_at`: khi nào có đủ bằng chứng và chính sách cho phép resolution;
- `resolution_method`: trực tiếp hay hồi tố;
- `identity_rule_version`: phiên bản quy tắc và ngưỡng cửa sổ;
- `as_of_at`: thời điểm mà một báo cáo mô phỏng hoặc quyết định **được phép biết** dữ liệu gì.

Nếu dùng liên kết được giải ở 09:04 để huấn luyện mô hình ra quyết định **tại 09:01**, đó là **identity look-ahead leakage**: mô hình đã dùng thông tin login ở tương lai mà hệ thống tại 09:01 chưa biết.

### 7.2. Cách báo hai góc nhìn

**As-of tại thời điểm hành vi:** trước `login_success`, e01/e02 được coi là **ẩn danh**. Phù hợp với mô phỏng quyết định online thực sự tại thời điểm đó.

**Retrospective đã liên kết:** khi làm báo cáo lịch sử sau login, e01/e02 có thể được gắn U101 nếu quy tắc hồi tố hợp lệ, nhưng phải giữ provenance và không diễn giải như đã biết danh tính trước login.

Một bảng identity mapping có thể biểu diễn:

| `event_id` | `occurred_at` | `resolved_user_id` | `resolution_method` | `linked_by_event_id` | `resolved_at` |
|:--|:--|:--|:--|:--|:--|
| e01 | 09:00 | U101 | INFERRED_SESSION_PRELOGIN | e03 | **09:04** |
| e02 | 09:02 | U101 | INFERRED_SESSION_PRELOGIN | e03 | **09:04** |
| e03 | 09:04 | U101 | AUTHENTICATED_EVENT | e03 | **09:04** |
| e07 | 10:00 | — | UNRESOLVED | — | — |
| e12 | 10:15 | — | UNRESOLVED | — | — |

Đây là **cách lưu logic minh họa**; với pipeline thực tế, `resolved_at` có thể là **thời điểm pipeline xác nhận mapping**, muộn hơn `login_success` vì ingestion delay. Nếu cần mô phỏng **thông tin đã sẵn có**, phải dùng thời điểm ingestion/availability thật, không chỉ thời điểm sự kiện đã xảy ra.

## 8. Python/pandas: dựng pipeline nối ID không vượt ranh giới cookie chung máy

Đoạn mã sau tự tạo **22 sự kiện ở mục 5**. Nó không kết nối dữ liệu thật, không dùng cookie để merge mọi tài khoản và **không thực thi khi biên soạn nội dung**. Các `assert` là điều kiện người học có thể chạy để đối chiếu kết quả.

**Quy ước mã:** `authenticated_user_id` là giá trị **server-verified**, không phải ID tùy ý do client gửi. Khi áp dụng sản xuất phải bổ sung chứng cứ xác thực và quy tắc consent, session rotation, ingestion delay như đã nêu.

```python
from datetime import timedelta
import numpy as np
import pandas as pd

# 1. Dữ liệu gốc (22 event). Mọi thời gian cùng ngày UTC.
# Cột lần lượt: event_id, HH:MM, anonymous_id,
# session_id, event_name, authenticated_user_id.
rows = [
    ("e01", "09:00", "P01", "p_s01", "page_view",      None),
    ("e02", "09:02", "P01", "p_s01", "product_view",   None),
    ("e03", "09:04", "P01", "p_s01", "login_success", "U101"),
    ("e04", "09:06", "P01", "p_s01", "add_to_cart",   "U101"),
    ("e05", "09:08", "P01", "p_s01", "purchase",      "U101"),
    ("e06", "09:10", "P01", "p_s01", "logout",        "U101"),
    ("e07", "10:00", "K01", "k_s01", "page_view",      None),
    ("e08", "10:03", "K01", "k_s01", "login_success", "U202"),
    ("e09", "10:05", "K01", "k_s01", "product_view",  "U202"),
    ("e10", "10:07", "K01", "k_s01", "purchase",      "U202"),
    ("e11", "10:10", "K01", "k_s01", "logout",        "U202"),
    ("e12", "10:15", "K01", "k_s02", "page_view",      None),
    ("e13", "10:17", "K01", "k_s02", "login_success", "U303"),
    ("e14", "10:20", "K01", "k_s02", "product_view",  "U303"),
    ("e15", "10:22", "K01", "k_s02", "purchase",      "U303"),
    ("e16", "10:25", "K01", "k_s02", "logout",        "U303"),
    ("e17", "11:00", "P02", "p_s02", "page_view",      None),
    ("e18", "11:03", "P02", "p_s02", "login_success", "U404"),
    ("e19", "11:05", "P02", "p_s02", "product_view",  "U404"),
    ("e20", "11:06", "P02", "p_s02", "purchase",      "U404"),
    ("e21", "12:00", "X01", "x_s01", "page_view",      None),
    ("e22", "12:02", "X01", "x_s01", "product_view",   None),
]

events = pd.DataFrame(
    rows,
    columns=[
        "event_id", "time", "anonymous_id",
        "session_id", "event_name", "authenticated_user_id",
    ],
)
events["occurred_at"] = pd.to_datetime(
    "2026-11-24 " + events["time"], utc=True
)
events = events.drop(columns=["time"])
events = events.sort_values(
    ["occurred_at", "event_id"]
).reset_index(drop=True)

# 2. Hợp đồng dữ liệu và chất lượng tối thiểu.
assert len(events) == 22
assert events["event_id"].is_unique
assert events["occurred_at"].notna().all()
assert events["anonymous_id"].notna().all()
assert events["session_id"].notna().all()
assert events["authenticated_user_id"].notna().sum() == 15
assert events["authenticated_user_id"].dropna().nunique() == 4

# 3. Cookie có nhiều tài khoản đã xác thực trong cửa sổ kiểm tra.
# KHÔNG dùng anonymous_id làm user_id.
auth_by_cookie = (
    events.dropna(subset=["authenticated_user_id"])
    .groupby("anonymous_id")["authenticated_user_id"]
    .nunique()
)
shared_cookies = set(
    auth_by_cookie[auth_by_cookie > 1].index
)
assert shared_cookies == {"K01"}

# 4. Khởi tạo: thông tin server auth được giữ nguyên.
events["resolved_user_id"] = events["authenticated_user_id"].copy()
events["resolution_method"] = np.where(
    events["authenticated_user_id"].notna(),
    "AUTHENTICATED_EVENT",
    "UNRESOLVED",
)
events["linked_by_event_id"] = None
events["resolved_at"] = pd.Series(
    pd.NaT, index=events.index, dtype="datetime64[ns, UTC]"
)
direct = events["authenticated_user_id"].notna()
events.loc[direct, "resolved_at"] = events.loc[direct, "occurred_at"]
events.loc[direct, "linked_by_event_id"] = events.loc[direct, "event_id"]

# 5. Nối ngược CHỈ trong cookie không shared, cùng session,
# có chính xác một login success và không có dấu hiệu xung đột.
MAX_BACKTRACK = pd.Timedelta(minutes=30)
for cookie, cookie_events in events.groupby("anonymous_id", sort=False):
    # Cookie với 2+ account: giữ mọi event ẩn danh UNRESOLVED.
    if cookie in shared_cookies:
        continue
    if auth_by_cookie.get(cookie, 0) != 1:
        continue

    for session, session_events in cookie_events.groupby(
        "session_id", sort=False
    ):
        logins = session_events.loc[
            session_events["event_name"].eq("login_success")
            & session_events["authenticated_user_id"].notna()
        ]
        if len(logins) != 1:
            continue

        login = logins.iloc[0]
        login_time = login["occurred_at"]
        account = login["authenticated_user_id"]

        # Trước login phải chưa có logout/authenticated state,
        # và không được có login của tài khoản khác.
        pre = session_events.loc[
            session_events["occurred_at"] < login_time
        ]
        if pre["event_name"].isin(
            ["logout", "login_success"]
        ).any():
            continue
        if pre["authenticated_user_id"].notna().any():
            continue

        elapsed = login_time - pre["occurred_at"]
        candidates = pre.loc[
            pre["authenticated_user_id"].isna()
            & elapsed.ge(pd.Timedelta(0))
            & elapsed.le(MAX_BACKTRACK)
        ]

        # Không gán đè sự kiện có auth ID; chỉ các event ẩn danh.
        for idx in candidates.index:
            assert pd.isna(events.at[idx, "resolved_user_id"])
            events.at[idx, "resolved_user_id"] = account
            events.at[idx, "resolution_method"] = (
                "INFERRED_SESSION_PRELOGIN"
            )
            events.at[idx, "linked_by_event_id"] = login["event_id"]
            events.at[idx, "resolved_at"] = login_time

# 6. Các kiểm tra fail-closed và bảo toàn dữ liệu.
counts = events["resolution_method"].value_counts()
assert int(counts["AUTHENTICATED_EVENT"]) == 15
assert int(counts["INFERRED_SESSION_PRELOGIN"]) == 3
assert int(counts["UNRESOLVED"]) == 4
assert events["resolved_user_id"].notna().sum() == 18

mapping = events.set_index("event_id")
assert mapping.loc["e01", "resolved_user_id"] == "U101"
assert mapping.loc["e02", "resolved_user_id"] == "U101"
assert mapping.loc["e17", "resolved_user_id"] == "U404"
assert pd.isna(mapping.loc["e07", "resolved_user_id"])
assert pd.isna(mapping.loc["e12", "resolved_user_id"])
assert pd.isna(mapping.loc["e21", "resolved_user_id"])
assert pd.isna(mapping.loc["e22", "resolved_user_id"])

# AUTHENTICATED_EVENT không bị đổi tài khoản.
direct_resolved = events.loc[direct]
assert (
    direct_resolved["resolved_user_id"]
    == direct_resolved["authenticated_user_id"]
).all()

# Inferred event chỉ được giải SAU thời điểm gốc.
inferred = events.loc[
    events["resolution_method"].eq("INFERRED_SESSION_PRELOGIN")
]
assert (
    inferred["resolved_at"] > inferred["occurred_at"]
).all()
assert inferred["linked_by_event_id"].notna().all()

# 4 purchase, đều xác thực trực tiếp.
purchases = events.loc[events["event_name"].eq("purchase")]
assert len(purchases) == 4
assert purchases["resolution_method"].eq(
    "AUTHENTICATED_EVENT"
).all()
assert set(purchases["resolved_user_id"]) == {
    "U101", "U202", "U303", "U404"
}

print("Shared cookie:", shared_cookies)
print("Resolution counts:\n", counts)
print(events[[
    "event_id", "anonymous_id", "session_id", "event_name",
    "authenticated_user_id", "resolved_user_id",
    "resolution_method", "linked_by_event_id", "resolved_at",
]].to_string(index=False))
```

### 8.1. Giới hạn của mã minh họa

Đoạn mã cố ý đơn giản để thấy **vì sao e07/e12 không bị gán sai**. Nó chỉ nên áp dụng khi:

- Tập sự kiện được thu thập trong một **cửa sổ kiểm tra đã xác định** và có kiểm soát thời gian sự kiện đến muộn;
- `authenticated_user_id` thực sự **đáng tin từ server**;
- `session_id` là một ranh giới được phát sinh/đổi đúng cách, không dùng lại giữa các tài khoản một cách lỗi;
- Chính sách cho phép **liên kết hồi tố có điều kiện** trong môi trường phù hợp, và đã thông báo/được chấp thuận khi cần.

**Chưa xử lý đầy đủ cho sản xuất:** login thất bại, reset token, nhiều ngày với clock skew, user xoay ID, thiết bị ngoại tuyến, event đến muộn, sự kiện lặp gửi lại, đa tài khoản dùng đồng thời trong webview, quyền từ chối tracking và yêu cầu xóa dữ liệu. Những tình huống này cần state machine và kiểm thử theo từng loại lỗi, **không** dùng code đồ chơi làm hệ thống định danh thực.

Đặc biệt, việc cookie **chỉ có một tài khoản trong phần dữ liệu hiện thấy** không chứng minh nó không dùng chung ngoài cửa sổ quan sát. Với sản phẩm kiosk/quầy dịch vụ, chính sách hợp lý có thể luôn **không nối ẩn danh trước login** dù mã cookie mới chỉ thấy một tài khoản.

## 9. R cơ bản: áp cùng quy tắc bảo thủ, giữ event_id

Đoạn R sau **tái tạo bộ 22 sự kiện** và chỉ gán hồi tố ở `P01`, `P02`. Không cần gói ngoài `base R`. Khi triển khai thực, nên viết các hàm xử lý log trạng thái với kiểm thử tự động và lưu provenance đầy đủ hơn.

```r
events <- data.frame(
  event_id = sprintf("e%02d", 1:22),
  time = c(
    "09:00","09:02","09:04","09:06","09:08","09:10",
    "10:00","10:03","10:05","10:07","10:10",
    "10:15","10:17","10:20","10:22","10:25",
    "11:00","11:03","11:05","11:06","12:00","12:02"
  ),
  anonymous_id = c(
    rep("P01", 6), rep("K01", 10), rep("P02", 4),
    rep("X01", 2)
  ),
  session_id = c(
    rep("p_s01", 6), rep("k_s01", 5),
    rep("k_s02", 5), rep("p_s02", 4), rep("x_s01", 2)
  ),
  event_name = c(
    "page_view", "product_view", "login_success",
    "add_to_cart", "purchase", "logout",
    "page_view", "login_success", "product_view",
    "purchase", "logout",
    "page_view", "login_success", "product_view",
    "purchase", "logout",
    "page_view", "login_success", "product_view",
    "purchase", "page_view", "product_view"
  ),
  authenticated_user_id = c(
    NA, NA, rep("U101", 4),
    NA, rep("U202", 4),
    NA, rep("U303", 4),
    NA, rep("U404", 3),
    NA, NA
  ),
  stringsAsFactors = FALSE
)

events$occurred_at <- as.POSIXct(
  paste("2026-11-24", events$time),
  format = "%Y-%m-%d %H:%M",
  tz = "UTC"
)
events$time <- NULL

stopifnot(
  nrow(events) == 22L,
  !anyDuplicated(events$event_id),
  sum(!is.na(events$authenticated_user_id)) == 15,
  length(unique(na.omit(events$authenticated_user_id))) == 4
)

# 1. Phát hiện cookie có nhiều tài khoản xác thực.
auth_rows <- events[!is.na(events$authenticated_user_id), ]
auth_count <- tapply(
  auth_rows$authenticated_user_id,
  auth_rows$anonymous_id,
  function(v) length(unique(v))
)
shared_cookies <- names(auth_count)[auth_count > 1]
stopifnot(identical(shared_cookies, "K01"))

# 2. Giữ trực tiếp những sự kiện đã được xác thực.
events$resolved_user_id <- events$authenticated_user_id
events$resolution_method <- ifelse(
  is.na(events$authenticated_user_id),
  "UNRESOLVED", "AUTHENTICATED_EVENT"
)
events$linked_by_event_id <- NA_character_
events$resolved_at <- as.POSIXct(
  rep(NA_real_, nrow(events)),
  origin = "1970-01-01", tz = "UTC"
)
direct <- which(!is.na(events$authenticated_user_id))
events$resolved_at[direct] <- events$occurred_at[direct]
events$linked_by_event_id[direct] <- events$event_id[direct]

# 3. Nối trước login có điều kiện, không dùng cookie shared.
for (cookie in unique(events$anonymous_id)) {
  if (cookie %in% shared_cookies) next
  if (!(cookie %in% names(auth_count))) next
  if (auth_count[[cookie]] != 1) next

  cookie_i <- which(events$anonymous_id == cookie)
  sessions <- unique(events$session_id[cookie_i])
  for (session in sessions) {
    si <- cookie_i[events$session_id[cookie_i] == session]
    li <- si[
      events$event_name[si] == "login_success" &
      !is.na(events$authenticated_user_id[si])
    ]
    if (length(li) != 1) next
    login_time <- events$occurred_at[li]
    user <- events$authenticated_user_id[li]

    pre <- si[events$occurred_at[si] < login_time]
    if (any(events$event_name[pre] %in%
            c("logout", "login_success"))) next
    if (any(!is.na(events$authenticated_user_id[pre]))) next

    lag_seconds <- as.numeric(
      difftime(login_time, events$occurred_at[pre], units="secs")
    )
    eligible <- pre[
      is.na(events$authenticated_user_id[pre]) &
      lag_seconds >= 0 & lag_seconds <= 1800
    ]
    if (length(eligible) == 0) next

    stopifnot(all(is.na(events$resolved_user_id[eligible])))
    events$resolved_user_id[eligible] <- user
    events$resolution_method[eligible] <-
      "INFERRED_SESSION_PRELOGIN"
    events$linked_by_event_id[eligible] <- events$event_id[li]
    events$resolved_at[eligible] <- login_time
  }
}

# 4. Kiểm tra kết quả và ranh giới tài khoản.
counts <- table(events$resolution_method)
stopifnot(
  counts[["AUTHENTICATED_EVENT"]] == 15,
  counts[["INFERRED_SESSION_PRELOGIN"]] == 3,
  counts[["UNRESOLVED"]] == 4
)

by_id <- function(id, field) {
  events[events$event_id == id, field]
}
stopifnot(
  by_id("e01", "resolved_user_id") == "U101",
  by_id("e02", "resolved_user_id") == "U101",
  by_id("e17", "resolved_user_id") == "U404",
  is.na(by_id("e07", "resolved_user_id")),
  is.na(by_id("e12", "resolved_user_id")),
  is.na(by_id("e21", "resolved_user_id")),
  is.na(by_id("e22", "resolved_user_id")),
  all(events$resolved_user_id[direct] ==
      events$authenticated_user_id[direct]),
  sum(events$event_name == "purchase") == 4
)

print(counts)
print(events[, c(
  "event_id", "anonymous_id", "session_id", "event_name",
  "authenticated_user_id", "resolved_user_id",
  "resolution_method", "linked_by_event_id"
)])
```

**Không cần hai ngôn ngữ cho một hệ thống sản xuất** nếu chúng cùng làm một việc: mã R ở đây giúp người học kiểm chứng độc lập logic. Việc Python và R cho cùng số **15/3/4** chỉ chứng minh tính nhất quán của ví dụ, không chứng minh mọi liên kết suy luận là người thật đúng.

## 10. Các anti-pattern cần tránh trong SQL và pipeline sự kiện

### 10.1. Lấy login gần nhất theo cookie là nguy hiểm

Logic tưởng hợp lý:

```sql
-- PHẢN VÍ DỤ: KHÔNG dùng để gán định danh trong sản xuất.
-- Mô tả ý tưởng sai, không phải một query hoàn chỉnh.
-- Cho mỗi event không user_id, lấy user_id của LOGIN GẦN NHẤT
-- trên cùng anonymous_id, bỏ qua session, logout, nhiều account.
```

Trên `K01`, e07 có thể bị gán U202 và e12 bị gán U303; hoặc tệ hơn, một thao tác làm bảng cookie→user sau cùng chỉ giữ **U303** rồi cập nhật cả lịch sử K01. Hai cách đều tuyên bố mạnh hơn chứng cứ.

**Một thiết kế bảng quan hệ an toàn hơn** nên tách:

```text
raw_events(
  event_id, anonymous_id, session_id, occurred_at, ingested_at,
  event_name, server_authenticated_user_id, schema_version
)

identity_resolution(
  event_id, resolved_user_id, resolution_method,
  linked_by_event_id, resolved_at, identity_rule_version
)

account_profiles(
  authenticated_user_id, ...  -- quản lý và truy cập riêng
)
```

Khóa `event_id` của `identity_resolution` nên duy nhất trong **một version** của quy tắc; nếu giữ nhiều phiên bản, khóa ghép có thể là (`event_id`, `identity_rule_version`). Dùng `LEFT JOIN` từ sự kiện gốc sang resolution theo đúng phiên bản, giữ event chưa gắn thay vì xóa.

### 10.2. Không nối bắc cầu qua cookie để gộp tài khoản

```text
Đã quan sát:
  K01 ↔ U202 (phiên k_s01)
  K01 ↔ U303 (phiên k_s02)

Suy luận SAI:
  U202 = U303 vì đều đi qua K01.
```

Đồ thị định danh cần **loại quan hệ**: “cùng thiết bị”, “cùng cookie”, “đăng nhập hợp lệ”, “liên kết tài khoản được người sở hữu xác nhận” là những **cạnh khác nhau**. Chỉ một quy trình **liên kết tài khoản có xác thực/chấp thuận** mới có thể hỗ trợ gộp hai account ID vào cùng danh tính theo chính sách phù hợp; không dùng chung máy làm bằng chứng.

### 10.3. Kiểm tra join nhân dòng

Một người có thể tạo nhiều event `page_view`, nhiều `login_success` vì reload hoặc nhiều trạng thái đơn. Nếu join `events` với `login_events` chỉ theo `anonymous_id`, `N` page views × `M` logins có thể thành `N×M` dòng.

Để phòng tránh:

1. Xác định **grain** của từng bảng (một event, một session, một login, một account).
2. Dedupe `event_id` trước khi tính event counts; lưu bản ghi lỗi trong audit.
3. Phát hiện **cookie có hơn một account** và trường hợp session có nhiều login.
4. Kiểm soát **số hàng trước/sau join** và tính uniqueness của khóa đích.
5. Dùng cửa sổ thời gian và ranh giới phiên **có lý do**, không dùng một cookie cố định cho toàn lịch sử.
6. Không lấy các event được link hồi tố làm “auth events thực tế” trong báo cáo nguồn.

## 11. Quy tắc logout, chuyển tài khoản và dùng chung thiết bị

### 11.1. Logout phải đóng bối cảnh nhận diện

Khi người dùng `U202` logout ở 10:10:

- Session xác thực của `U202` kết thúc theo chính sách hệ thống.
- Sự kiện ẩn danh sau logout **không tự thuộc U202**.
- Giao diện nên xóa thông tin hiển thị/tệp trạng thái của tài khoản cũ để tránh rò rỉ.
- Nếu có tài khoản mới login, tạo ranh giới phiên có thể kiểm toán và xác thực người dùng mới.

Nếu phần mềm giữ `anonymous_id=K01`, hệ thống tracking **không được coi giá trị ấy là bằng chứng người dùng không đổi**.

### 11.2. Chuyển từ U202 sang U303

```text
10:03 login_success U202
10:07 purchase U202
10:10 logout U202
10:15 page_view không auth — unresolved
10:17 login_success U303
10:22 purchase U303
```

Ở mức tài khoản xác thực, mua lúc 10:07 thuộc **U202**, mua lúc 10:22 thuộc **U303**. Ở mức danh tính hành vi trước login, page view 10:15 **không được ép** thành lịch sử của U303 vì cookie được chia sẻ. Đây là kết quả **cố ý giữ thiếu**, không phải lỗi thiếu dữ liệu cần “sửa bằng mọi giá”.

### 11.3. Một tài khoản dùng nhiều thiết bị

**Tình huống khác, độc lập với bảng 22 sự kiện:** U101 đăng nhập trên điện thoại và máy tính cá nhân khác. Backend cùng xác thực `authenticated_user_id=U101` trên hai thiết bị. Khi tính **số tài khoản đã xác thực**, đây là **một tài khoản**, không phải hai người chỉ vì có hai `anonymous_id`.

Tuy nhiên, hành vi **ẩn danh trước login** trên từng thiết bị vẫn phải xét **riêng** theo session, bằng chứng và chính sách. Không tự liên kết mọi cookie từng được U101 sử dụng với nhau rồi gán toàn bộ lịch sử cookie cho U101.

### 11.4. Tài khoản dùng chung cũng là giới hạn khác

Nếu nhiều người dùng **chung một tài khoản đăng nhập** (ví dụ tài khoản cửa hàng), `authenticated_user_id` chỉ định danh **tài khoản**, không phân biệt được người sử dụng vật lý. Vì vậy:

- **Distinct authenticated accounts** khác **distinct people**.
- **Distinct cookies** khác **distinct devices chắc chắn** và khác **distinct people**.
- **Distinct sessions** khác **distinct persons**.

Cần ghi rõ định nghĩa KPI phù hợp, tránh đặt tên `unique_users` mà thực chất là số account hoặc số cookie.

## 12. Chất lượng dữ liệu và đo lường sai lệch của identity resolution

Không chỉ đếm event được gán, cần thiết kế bộ tiêu chí QA:

| Nhóm kiểm tra | Phép đo/gợi ý | Cảnh báo |
|:--|:--|:--|
| **Trùng event** | `COUNT(event_id)` so `COUNT(DISTINCT event_id)` | Retries nhân event, làm phình funnel. |
| **Timestamp** | Sự kiện trước/sau login; `occurred_at` so `ingested_at` | Đồng hồ sai, event tới muộn đảo thứ tự. |
| **Auth source** | Phần event auth có ID được server xác minh | Client gán ID cũ sau logout hoặc giả mạo. |
| **Cookie đa tài khoản** | Số cookie có ≥2 `authenticated_user_id` khác nhau | Nguy cơ dùng chung máy; không stitch theo cookie. |
| **Session đa login** | Số session có nhiều login hoặc nhiều account | Ranh giới phiên lỗi; phải chặn nối hồi tố. |
| **Cross-account contamination** | Sự kiện trực tiếp auth A bị resolution thành B | Lỗi nghiêm trọng; phải bằng 0. |
| **Link trước login** | Số linked pre-login event và khoảng cách tới login | Backtracking quá rộng hoặc không kiểm ranh giới. |
| **Unresolved** | Số event/cookie/session chưa định danh | Không tự coi 0 là dữ liệu tốt; kiểm theo platform/source. |
| **Deletion/consent** | Bản mapping được phép tạo, giữ và xóa đúng yêu cầu? | Liên kết trái mục đích hoặc không xóa đủ bản phái sinh. |
| **As-of correctness** | `resolved_at` có sau thời điểm truy vấn/ra quyết định không? | Look-ahead leakage trong mô hình lịch sử. |
| **Số tài khoản** | `DISTINCT authenticated_user_id` từ nguồn xác thực | Không thay bằng `COUNT(DISTINCT anonymous_id)`. |

### 12.1. Những thước đo cụ thể trên bảng 22 event

```text
Event count nguồn: 22.
Số event auth trực tiếp: 15.
Số event inferred: 3.
Số event unresolved: 4.
Tài khoản auth khác nhau: 4.
Cookie có ≥2 tài khoản auth: 1 (K01).
Event gắn sai tài khoản do ghi đè auth: 0 (điều kiện assert).
Số purchase đã xác thực: 4.
Số cookie khác nhau: 4, KHÔNG là số người thật.
```

Không thể tính **precision của các liên kết suy luận** chỉ từ cùng bảng sự kiện vì **không có ground truth cho chủ nhân thật của e01/e02/e17**. Có thể dùng **mẫu kiểm toán có căn cứ, thiết kế đăng nhập liên tục có chứng cứ độc lập và đánh giá rủi ro**, nhưng không lấy `3/3 linked` làm “100% chính xác”.

### 12.2. Coverage và precision phải đi cùng nhau

Một chính sách **aggressive** có thể gán cả 7 event gốc chưa auth, đạt 100% event coverage sau resolution, nhưng biến e07/e12/e21/e22 thành thông tin gắn tài khoản **không có căn cứ**.

Một chính sách **conservative** của bài gắn thêm 3 event, để 4 unresolved. Nó có **coverage thấp hơn**, đổi lại tránh các liên kết mà quy tắc không hỗ trợ. Điều cần tối ưu không phải một mình “tỷ lệ event có account”, mà là **lợi ích phân tích, xác suất gán sai, chi phí quyền riêng tư và khả năng giải thích**.

### 12.3. Dữ liệu đến muộn có thể thay đổi trạng thái đã suy luận

Giả sử pipeline tạm thấy `K01` chỉ có U202 nên đã nối e07 cho U202. Sau đó log của U303 đến muộn, cho thấy cùng cookie dùng với **hai tài khoản** trong cửa sổ kiểm tra. Quy tắc bảo thủ phải **rút lại liên kết suy luận** trước đó và ghi phiên bản cập nhật, không giữ mapping sai vì nó đã được materialize.

Do đó, bảng phân tích nên hỗ trợ **recompute/backfill có version**, snapshot as-of, thay đổi trạng thái resolution và audit trail. Không nên thiết kế liên kết vĩnh viễn không thể thu hồi dựa trên cookie chưa chứng minh độc quyền.

## 13. Ảnh hưởng tới funnel, cohort và A/B test

### 13.1. Funnel trước–sau login

Với sự kiện e01 → e03 → e05, một báo cáo lịch sử có thể mô tả **một chuỗi quan sát đã nối có điều kiện** cho U101:

```text
e01: page_view (inferred U101)
e02: product_view (inferred U101)
e03: login_success (direct U101)
e04: add_to_cart (direct U101)
e05: purchase (direct U101)
```

Nhưng với kiosk `K01`, không gắn e07 vào U202, cũng không gắn e12 vào U303. Hệ thống vẫn biết **U202 mua** và **U303 mua**, nhưng **không thể khẳng định** hai hành trình trước login tương ứng.

Nếu tính funnel trên tập `resolved_user_id`, số event chưa gắn có thể bị loại khỏi phần trước login. Khi báo tỷ lệ rơi rụng, cần:

- Nêu rõ **quần thể bắt đầu funnel**: phiên ẩn danh, tài khoản, hay người được gán ID?
- Dùng **thứ tự thời gian** với cửa sổ chuyển đổi có định nghĩa;
- Không lấy một `page_view` của cookie kiosk gắn vào hai người để “lấp” funnel;
- Báo phần `UNRESOLVED` và phân tích độ nhạy khi kết luận phụ thuộc vào coverage.

### 13.2. Cohort “người mới” có thể bị định nghĩa sai

“Cookie chưa từng thấy” không đồng nghĩa “người mới”; người cũ có thể xóa cookie hoặc đổi thiết bị. “Tài khoản mới tạo” cũng khác “người lần đầu truy cập”. Phải chọn một định nghĩa cohort:

| Cohort | Đơn vị | Dữ liệu cần | Giới hạn |
|:--|:--|:--|:--|
| First anonymous visit | Cookie/session | `anonymous_id` và event đầu tiên đã thấy | Cookie xoay/xóa, máy chia sẻ. |
| First authenticated login | Tài khoản | `authenticated_user_id` + login thời gian đầu | Không phản ánh lần đầu truy cập ẩn danh. |
| First purchase by account | Tài khoản | Purchase đã xác thực + lịch sử đầy đủ | Account dùng chung hoặc mua trước đăng nhập có thể ảnh hưởng. |

Không âm thầm đổi cohort từ cookie sang account sau khi stitch rồi so retentions trước/sau như thể chúng có cùng định nghĩa.

### 13.3. Tác động tới thử nghiệm A/B

Trong một A/B test, nếu ngẫu nhiên hóa theo **account ID**, nhưng người dùng trước login chưa có account ID, việc **gắn account về quá khứ** có thể làm thay đổi mẫu đo/phân bổ sau khi nhìn outcome. Đây là nguy cơ **selection và look-ahead**.

Nếu random theo **cookie**, nhiều tài khoản chung kiosk có thể nhận cùng arm do cùng cookie; các sự kiện/tài khoản có thể không độc lập. Không suy rằng cookie là **một đơn vị người** khi thiết kế yêu cầu phân theo người.

Quy tắc thực hành:

1. Chốt **randomization unit** và thời điểm đủ điều kiện trước thử nghiệm.
2. Giữ `variant_assigned` từ nguồn randomizer; không gán lại dựa trên `resolved_user_id` tính sau.
3. Nếu cần phân tích theo account sau login, xác định **estimand và cơ chế mapping** trước; cân nhắc bản chất thay đổi quần thể.
4. Kiểm tra một tài khoản có xuất hiện trong nhiều cookie/arm không, và cookie có nhiều tài khoản không.
5. Không gọi uplift do hậu kiểm phân đoạn là tác động nhân quả nếu biến gắn tài khoản phụ thuộc hành vi sau treatment.

**Một hệ thống identity stitching tốt hỗ trợ kiểm toán, nhưng không thay thế thiết kế thử nghiệm hợp lệ.**

## 14. Quyền riêng tư, bảo mật và quản trị định danh

Liên kết hành vi ẩn danh vào tài khoản có thể làm dữ liệu **nhạy cảm hơn**: từ “một trình duyệt đã xem trang” thành “tài khoản này được suy luận đã xem trang”. Trước khi triển khai, cần kiểm tra **cơ sở xử lý dữ liệu, mục đích, thông báo/đồng ý nếu áp dụng, thời hạn lưu, quyền truy cập và khả năng rút lại/xóa liên kết** theo chính sách và quy định liên quan.

### 14.1. Nguyên tắc triển khai giảm rủi ro

- **Không dùng device fingerprinting/IP/user-agent** làm bằng chứng mặc định để xác định con người. IP có thể dùng chung hoặc thay đổi; fingerprint còn đặt ra rủi ro quyền riêng tư.
- Không gửi thông tin đăng nhập, token thô hoặc dữ liệu cá nhân không cần thiết vào event analytics.
- `authenticated_user_id` dùng cho analytics nên là khóa **giả danh hóa phù hợp**, tách khỏi thông tin nhận dạng trực tiếp khi khả thi.
- Giới hạn người có quyền xem **bảng mapping từ cookie/session sang account**, lưu audit về truy cập và xuất dữ liệu.
- Xác định **retention** cho event ẩn danh và mapping suy luận, không giữ lâu không cần thiết.
- Khi user rút quyền cho phép tracking hoặc yêu cầu xóa theo quy trình áp dụng, phải xử lý **cả mapping và bảng phân tích phái sinh** theo phạm vi bắt buộc.
- Nếu là kiosk hoặc môi trường dùng chung, ưu tiên chính sách **không gắn lịch sử ẩn danh**, reset phiên/ID phù hợp và không hiển thị dữ liệu tài khoản trước đó.

### 14.2. Không dùng “khớp xác suất cao” để vượt ranh giới

Một mô hình machine learning có thể dự đoán e07 “có vẻ là U202” với xác suất cao theo thời gian và sản phẩm xem. Nhưng nếu mục tiêu liên kết định danh có nguy cơ đưa **hành vi cá nhân của người khác** vào tài khoản, xác suất dự báo không thay thế **bằng chứng quyền sở hữu và chính sách**. Có những trường hợp phải giữ `UNRESOLVED` dù mô hình có confidence cao.

**Minh bạch:** các trường `resolution_method` và `linked_by_event_id` cho phép người kiểm toán biết đâu là trực tiếp và đâu là suy luận. Không trộn sự kiện suy luận vào hồ sơ cá nhân mà không có nhãn và mục đích được phép.

## 15. Quy trình triển khai từ raw log đến báo cáo

1. **Đặt câu hỏi kinh doanh:** hành vi trước login có ảnh hưởng trải nghiệm đăng nhập/mua thế nào; estimand và quần thể là gì?
2. **Định nghĩa data contract:** `event_id`, `anonymous_id`, `session_id`, auth source, `occurred_at`, `ingested_at`, event name, schema version.
3. **Chốt grain:** một dòng mỗi sự kiện gốc; không nhân dòng từ join log xác thực/đơn hàng.
4. **Đối soát chất lượng nguồn:** unique `event_id`, timestamp, missing, retry và giá trị ID không hợp lệ.
5. **Xác thực bằng chứng:** chỉ chấp nhận `authenticated_user_id` lấy từ backend/session tin cậy.
6. **Phát hiện rủi ro chung máy:** cookie có nhiều tài khoản, session có nhiều login, logout/crossover hoặc ID bị tái sử dụng.
7. **Áp quy tắc fail-closed:** direct auth trước; pre-login chỉ trong session/cửa sổ/điều kiện hợp lệ; còn lại unresolved.
8. **Lưu provenance:** method, login làm chứng, `resolved_at`, phiên bản quy tắc và điều kiện consent.
9. **Chạy assert và audit:** event count bảo toàn, direct auth không đổi, đa tài khoản không bị gộp, inferred chỉ trước login, mapping không trùng.
10. **Tính metric với nhãn coverage:** direct/inferred/unresolved, phân đoạn theo platform, kiosk/shared, version và thời kỳ.
11. **Kiểm tra thời gian thật:** as-of trong online scoring, event đến muộn, khả năng rút lại mapping và xóa dữ liệu.
12. **Báo cáo giới hạn:** chính sách quyết định bỏ liên kết có thể làm funnel chưa đầy đủ; không gọi số cookie là số người.

### 15.1. Mẫu tóm tắt có thể đưa vào báo cáo

> Trong **22 sự kiện giả định**, có **15 sự kiện** chứa tài khoản được xác thực trực tiếp; quy tắc liên kết hồi tố trong cùng phiên với một lần đăng nhập duy nhất bổ sung **3 sự kiện**, còn **4 sự kiện** giữ trạng thái chưa xác định. Một cookie kiosk `K01` được quan sát với **hai tài khoản U202 và U303** nên các sự kiện ẩn danh trước login trên cookie này **không được gán** cho tài khoản nào. Tổng cộng có **4 tài khoản xác thực phân biệt**, **4 sự kiện purchase trực tiếp**, nhưng không thể từ đó suy ra chính xác số con người hoặc tỷ lệ chuyển đổi của khách ẩn danh. Kết quả identity resolution cần được công bố cùng chính sách suy luận và tỷ lệ unresolved.

Đây là **mô tả nguồn và kết quả gắn nhãn**, chưa phải một mô hình phân tích tác động hay kết luận kinh doanh về nguyên nhân.

## 16. Bài tập tự kiểm tra

**Tình huống độc lập với bộ 22 sự kiện:** một ứng dụng đặt lịch muốn theo dõi hành vi trước khi người dùng đăng nhập. Bảng dưới gồm **14 sự kiện giả định**, tất cả cùng ngày và được xếp theo thời gian. Áp dụng **chính sách bảo thủ của mục 6**: có thể suy luận các event trước login trong cùng phiên, cửa sổ 30 phút nếu cookie chỉ thấy một account và không có xung đột; nếu một cookie có từ hai account xác thực thì **không gắn các event ẩn danh** từ cookie ấy. `auth_id` đã được backend xác minh.

| Event | Giờ UTC | Cookie | Phiên | Hành vi | `auth_id` |
|:--|:--|:--|:--|:--|:--|
| v01 | 08:00 | D01 | d_s01 | `page_view` | — |
| v02 | 08:02 | D01 | d_s01 | `product_view` | — |
| v03 | 08:04 | D01 | d_s01 | `login_success` | **U11** |
| v04 | 08:06 | D01 | d_s01 | `purchase` | **U11** |
| v05 | 08:10 | D01 | d_s01 | `logout` | **U11** |
| v06 | 09:00 | S01 | s_s01 | `page_view` | — |
| v07 | 09:03 | S01 | s_s01 | `login_success` | **U22** |
| v08 | 09:06 | S01 | s_s01 | `purchase` | **U22** |
| v09 | 09:10 | S01 | s_s01 | `logout` | **U22** |
| v10 | 09:30 | S01 | s_s02 | `page_view` | — |
| v11 | 09:34 | S01 | s_s02 | `login_success` | **U33** |
| v12 | 09:36 | S01 | s_s02 | `purchase` | **U33** |
| v13 | 10:00 | Z01 | z_s01 | `page_view` | — |
| v14 | 10:02 | Z01 | z_s01 | `search` | — |

**Yêu cầu — tự tính trước khi xem lời giải:**

1. Có bao nhiêu sự kiện gốc, bao nhiêu sự kiện đã có `auth_id` trực tiếp, bao nhiêu tài khoản xác thực phân biệt, và bao nhiêu `purchase` đã xác thực?
2. Cookie nào được dùng bởi **hai account**? Nếu dùng `COALESCE(auth_id, cookie)` làm “user ID”, điều gì có thể sai?
3. Theo chính sách bảo thủ, những event nào được **suy luận liên kết hồi tố** và tới tài khoản nào? Event nào phải giữ `UNRESOLVED`?
4. Tính số event ở ba lớp `AUTHENTICATED_EVENT`, `INFERRED_SESSION_PRELOGIN`, `UNRESOLVED`; đối soát tổng bằng số event gốc.
5. Tính **tỷ lệ event trực tiếp**, **tỷ lệ sau resolution**, và tỷ lệ unresolved trên toàn bộ 14 event.
6. Tại 08:01, mô hình cá nhân hóa online **có được dùng v01 như sự kiện đã xác thực của U11** không? Sau 08:04, báo cáo hồi tố được làm gì khác?
7. Nếu `S01` có logout U22 rồi một event ẩn danh mới xuất hiện trước login U33, có nên gán cho U22, U33 hay để unresolved? Vì sao?
8. Nếu thêm một event `purchase` của U11 trên một trình duyệt khác (tình huống mới), có nên tăng số tài khoản xác thực duy nhất từ 3 lên 4 không? Phân biệt tài khoản và cookie.

### 16.1. Đáp án tự đối chiếu

**1. Đếm gốc:**

```text
Tổng event_id: v01..v14 = 14.

Direct auth:
  D01/U11: v03,v04,v05 → 3.
  S01/U22: v07,v08,v09 → 3.
  S01/U33: v11,v12 → 2.
  Tổng = 3+3+2 = 8.

Tài khoản auth khác nhau: U11, U22, U33 → 3.
Purchase auth: v04, v08, v12 → 3.
```

**2. Cookie shared:** `S01` được ghi với **U22 và U33**. Dùng cookie thay account trong khóa chung có thể khiến hai người dùng chung máy bị coi là một account, hoặc sai việc gán page view cho người vừa login sau đó. `D01` chỉ có U11 trong cửa sổ giả định, `Z01` chưa có account.

**3. Suy luận và unresolved:**

```text
Inferred:
  v01 (08:00) và v02 (08:02) ở d_s01
  → U11 sau login_success v03 lúc 08:04.

Unresolved:
  v06 ở S01/s_s01 (cookie có U22 và U33).
  v10 ở S01/s_s02 (cookie có U22 và U33).
  v13 và v14 ở Z01/z_s01 (chưa có login).
```

**4. Lớp định danh:**

```text
AUTHENTICATED_EVENT = 8.
INFERRED_SESSION_PRELOGIN = 2.
UNRESOLVED = 4.
Tổng = 8 + 2 + 4 = 14 sự kiện.
```

**5. Coverage theo sự kiện:**

```text
Direct auth coverage = 8/14 ≈ 57,14%.
Resolved coverage = (8+2)/14 = 10/14 ≈ 71,43%.
Unresolved coverage = 4/14 ≈ 28,57%.
```

Các tỷ lệ này **không đo precision của suy luận** hoặc phần trăm người dùng có thể nhận diện.

**6. As-of:** tại **08:01** chưa có sự kiện login U11 (diễn ra 08:04), nên mô hình ở 08:01 **không được dùng v01 như hành vi đã xác thực của U11**. Báo cáo làm sau login có thể nối v01/v02 tới U11 **với nhãn `INFERRED_SESSION_PRELOGIN` và `resolved_at=08:04`**, nếu đủ điều kiện và được phép.

**7. Cookie S01 sau logout:** event v10 cần giữ **UNRESOLVED**. Không thể tự kết luận nó thuộc U22 (chủ tài khoản cũ) hay U33 (login tiếp theo) chỉ nhờ cookie và thời gian. Vùng dùng chung máy có nguy cơ người khác tiếp cận.

**8. U11 trên thiết bị khác:** số **tài khoản auth phân biệt** vẫn là **3** nếu backend xác thực cùng `U11`. Số cookie/thiết bị có thể tăng, nhưng không tự biến thành tài khoản mới hay người thật mới.

### 16.2. Python ngắn để đối chiếu bài tập

```python
from collections import Counter

events = [
    # id, cookie, session, event, auth
    ("v01", "D01", "d_s01", "page_view", None),
    ("v02", "D01", "d_s01", "product_view", None),
    ("v03", "D01", "d_s01", "login_success", "U11"),
    ("v04", "D01", "d_s01", "purchase", "U11"),
    ("v05", "D01", "d_s01", "logout", "U11"),
    ("v06", "S01", "s_s01", "page_view", None),
    ("v07", "S01", "s_s01", "login_success", "U22"),
    ("v08", "S01", "s_s01", "purchase", "U22"),
    ("v09", "S01", "s_s01", "logout", "U22"),
    ("v10", "S01", "s_s02", "page_view", None),
    ("v11", "S01", "s_s02", "login_success", "U33"),
    ("v12", "S01", "s_s02", "purchase", "U33"),
    ("v13", "Z01", "z_s01", "page_view", None),
    ("v14", "Z01", "z_s01", "search", None),
]
assert len(events) == 14
assert len({r[0] for r in events}) == 14

auth_accounts = {r[4] for r in events if r[4] is not None}
direct_n = sum(r[4] is not None for r in events)
purchase_n = sum(
    r[3] == "purchase" and r[4] is not None
    for r in events
)
assert auth_accounts == {"U11", "U22", "U33"}
assert direct_n == 8
assert purchase_n == 3

accounts_by_cookie = {}
for _, cookie, _, _, user in events:
    if user is not None:
        accounts_by_cookie.setdefault(cookie, set()).add(user)
shared = {
    cookie for cookie, accounts in accounts_by_cookie.items()
    if len(accounts) > 1
}
assert shared == {"S01"}

# Dữ liệu bài có đủ thông tin để kiểm tra KẾT QUẢ QUY TẮC;
# sản xuất phải dùng thuật toán với timestamp/state machine.
inferred = {"v01": "U11", "v02": "U11"}
unresolved = {"v06", "v10", "v13", "v14"}
counts = Counter({
    "AUTHENTICATED_EVENT": direct_n,
    "INFERRED_SESSION_PRELOGIN": len(inferred),
    "UNRESOLVED": len(unresolved),
})
assert sum(counts.values()) == 14
assert counts == {
    "AUTHENTICATED_EVENT": 8,
    "INFERRED_SESSION_PRELOGIN": 2,
    "UNRESOLVED": 4,
}
assert abs(direct_n / 14 - 8 / 14) < 1e-12
assert abs((direct_n + len(inferred)) / 14 - 10 / 14) < 1e-12
assert abs(len(unresolved) / 14 - 4 / 14) < 1e-12
print("Shared cookies:", shared)
print("Resolution counts:", counts)
```

## 17. Checklist trước khi dùng nối định danh trong phân tích

- [ ] Đã xác định **đơn vị cần đo**: event, session, cookie, account hay người thực; tên metric không đánh tráo các khái niệm.
- [ ] `event_id` có tính duy nhất/được dedupe; không nhân dòng từ join.
- [ ] `authenticated_user_id` là bằng chứng **server-verified**, không phải một ID do client tùy ý gửi.
- [ ] Đã tách `anonymous_id`, `device_id`, `session_id` và `authenticated_user_id` trong schema, không dùng một ID “universal” mơ hồ.
- [ ] Đã phát hiện **cookie/thiết bị có nhiều tài khoản**, session nhiều login và bằng chứng cross-account contamination.
- [ ] Đã xét **login/logout/switch account** như ranh giới, không tiếp tục gán tài khoản cũ sau logout.
- [ ] Mọi liên kết trước login được giới hạn theo **session, thời gian, bằng chứng và chính sách**; không nối dựa vào cookie gần nhất.
- [ ] **Direct auth** không bao giờ bị overwrite bởi liên kết suy luận; unresolved vẫn giữ nguyên.
- [ ] Đã lưu `resolution_method`, nguồn chứng cứ, `resolved_at`, phiên bản quy tắc và trạng thái quyền xử lý dữ liệu.
- [ ] Mô hình ra quyết định **as-of** không dùng login/sự kiện chỉ được biết **sau** thời điểm quyết định.
- [ ] Đã tính **coverage direct/inferred/unresolved** và không dùng coverage làm thước đo precision.
- [ ] Đã chuẩn bị **thu hồi/backfill mapping** khi event đến muộn hoặc phát hiện cookie đa tài khoản.
- [ ] Funnel/cohort/A/B test có **mẫu số và đơn vị rõ ràng**, không gộp nhầm người từ shared device.
- [ ] Đã kiểm tra **quyền riêng tư, giới hạn sử dụng, lưu trữ, xóa dữ liệu và quyền truy cập**.
- [ ] Có bộ kiểm thử bao gồm **máy dùng chung, một account nhiều máy, logout, event trùng, event đến muộn và ID xung đột**.

**Ghi nhớ:** Trước đăng nhập, cookie và thiết bị chỉ là **dấu vết kỹ thuật**, không phải bằng chứng chắc chắn về **một con người**. Sau đăng nhập, tài khoản do backend xác thực cho một liên kết trực tiếp ở **từng sự kiện**. Nối hành vi trước login cần ranh giới phiên, bằng chứng và nhãn suy luận; khi một máy/cookie có nhiều tài khoản, **không gộp các account hoặc gắn bừa lịch sử ẩn danh**. Với DATA_ANALYTICS, giữ những sự kiện **UNRESOLVED** là một quyết định đúng khi chưa đủ bằng chứng, giúp báo cáo hành trình, thử nghiệm và cá nhân hóa đáng tin hơn mà không hy sinh quyền riêng tư.
