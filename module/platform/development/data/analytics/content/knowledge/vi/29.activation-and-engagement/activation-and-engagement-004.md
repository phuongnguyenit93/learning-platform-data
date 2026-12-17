# Phân tích điểm bỏ dở trong quá trình làm quen và đề xuất thay đổi

Một sản phẩm có thể có nhiều tài khoản đăng ký mới nhưng rất ít người **trải nghiệm được giá trị cốt lõi**. Báo cáo chỉ hiển thị “tỷ lệ activation 32,5%” chưa đủ để quyết định nên sửa form, thêm hướng dẫn hay thay cơ chế mời đồng đội. Cần biết **người dùng đang ở đâu trong hành trình làm quen (*onboarding*)**, bước nào được đo đúng, họ có đủ điều kiện đi bước tiếp theo không, và sự rời bỏ có thực sự bắt nguồn từ ma sát sản phẩm hay chỉ do **mẫu chưa trưởng thành, đường đi thay thế hoặc lỗi đo lường**.

Bài này hướng dẫn biến hành trình làm quen thành một phân tích **activation–engagement có mẫu số và thời hạn rõ ràng**: xác định người đủ điều kiện, dựng funnel tuần tự, đo điểm bỏ dở, phân đoạn và khám phá nguyên nhân, rồi đề xuất thay đổi dưới dạng **giả thuyết có thể kiểm chứng**. Khi đánh giá một giải pháp, người phân tích phải nhìn cả **tỷ lệ đạt giá trị cốt lõi**, thời gian đạt giá trị, rủi ro đối với trải nghiệm và chất lượng người dùng sau activation; không chỉ tối ưu số lần bấm nút.

Ví dụ xuyên suốt là một sản phẩm SaaS cộng tác dành cho nhóm: **1.200 tài khoản team** đăng ký trong một tuần, trong đó **780 tài khoản tạo dự án đầu tiên, 540 mời đồng đội và 390 đạt giá trị cộng tác trong 14 ngày**. Điểm bỏ dở về số tài khoản lớn nhất ở chặng **tạo dự án → mời đồng đội**, với **240 tài khoản** chưa hoàn tất bước mời đúng cửa sổ. Kết quả đó chỉ cho biết **nơi cần điều tra**, không chứng minh rằng thay đổi nút “Mời” sẽ làm thêm 240 tài khoản activated.

Tài liệu thuộc chương **Kích hoạt và tương tác** của **DATA_ANALYTICS**: chuyển câu hỏi kinh doanh thành kế hoạch phân tích bằng dữ liệu, có thể dùng Python/R để khám phá, phân khúc, đánh giá giả thuyết và đề xuất can thiệp có căn cứ. Ví dụ mã sử dụng **Python, pandas, NumPy và SciPy**; mọi số liệu trong bài là **giả định để học**, không phải số liệu thật của Rental App hay một doanh nghiệp khác.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **đăng ký**, **hoàn tất bước onboarding**, **activation** và **engagement/retention** bằng định nghĩa hành vi có giá trị.
2. Chọn đúng **đơn vị phân tích** và cohort, phân biệt người dùng, tài khoản, workspace, phiên và event.
3. Thiết kế funnel **tuần tự theo sự kiện đã thành công**, với giới hạn thời gian và nhánh hành trình hợp lệ.
4. Tính **tỷ lệ chặng**, **tỷ lệ so cohort gốc**, **số bỏ dở** và **tỷ lệ bỏ dở có điều kiện**.
5. Xác định chặng có nhiều tài khoản chưa đi tiếp mà không nhầm đó là **nguyên nhân** hoặc **giá trị cải thiện kỳ vọng**.
6. Phân tích các nhóm không đi tiếp bằng event chẩn đoán, thời gian đến sự kiện, thiết bị, loại khách và mức trưởng thành dữ liệu.
7. Phân biệt **drop-off thật** với lỗi tracking, trùng event, mất danh tính, hành trình thay thế và tài khoản không đủ điều kiện.
8. Đưa ra các **giả thuyết sản phẩm** theo mức bằng chứng, thiết kế đo kết quả và guardrail cho mỗi đề xuất.
9. Dùng **pandas** tạo tập một dòng/tài khoản, dựng funnel từ event log và kiểm tra bất biến.
10. Tóm tắt findings cùng giới hạn quan sát và đề xuất **thí nghiệm có đối chứng** khi cần xác nhận tác động nhân quả.

## 2. Activation không đồng nghĩa bấm nút hoặc đăng nhập

Trong sản phẩm SaaS làm việc nhóm, mục đích của người dùng không chỉ là tạo tài khoản. Họ muốn **cộng tác để một công việc hoàn tất**.

Một số mốc có ý nghĩa khác nhau:

| Mốc | Người dùng làm gì? | Vai trò trong phân tích |
| --- | --- | --- |
| Đăng ký | Tài khoản được tạo thành công | Bắt đầu cohort; **chưa chứng minh đã thấy giá trị**. |
| Xác minh | Xác thực email thành công | Bảo đảm điều kiện truy cập; có thể là rào cản. |
| Tạo workspace | Khởi tạo không gian làm việc | Bước thiết lập. |
| Tạo dự án đầu tiên | Lưu thành công một dự án thật | **Hành động dẫn đường** tới giá trị. |
| Mời đồng đội | Hệ thống chấp nhận lời mời hợp lệ | Bắt đầu kết nối nhóm; chưa có nghĩa người được mời tham gia. |
| Đồng đội chấp nhận | Một thành viên mới tham gia nhóm | Bằng chứng về tương tác hai phía. |
| **Hoàn thành tác vụ cộng tác** | Tác vụ trong dự án được hoàn thành sau khi **ít nhất hai thành viên có đóng góp hợp lệ** | **Ứng viên activation** vì phản ánh giá trị cộng tác đầu tiên. |
| Quay lại tuần sau | Tiếp tục sử dụng có ý nghĩa sau activation | **Engagement/retention**, không phải chính lần activation. |

Trong bài, activation được định nghĩa là **tài khoản đầu tiên đạt trạng thái hoàn thành một tác vụ cộng tác hợp lệ trong 14 ngày từ khi tạo tài khoản**, trên đường đi đúng thứ tự. Backend chỉ phát `shared_task_completed` khi task được hoàn tất và điều kiện **có ít nhất hai thành viên có đóng góp** đã được xác thực. Một người tự tạo rồi tự hoàn tất task đơn lẻ **không thỏa activation này**.

> **Phân biệt giả thuyết và chân lý:** “Hoàn thành tác vụ cộng tác” là **ứng viên đo time-to-value**, cần được kiểm tra xem có dự báo khả năng sử dụng lâu dài hay giá trị doanh nghiệp không. Không coi metric được chọn hôm nay là định nghĩa duy nhất và vĩnh viễn cho mọi phân khúc.

### 2.1. Activation, engagement và retention

- **Activation**: một tài khoản **lần đầu** trải nghiệm được giá trị cốt lõi theo ngưỡng hành vi đã định.
- **Engagement**: **mức độ sử dụng có ý nghĩa**, ví dụ số tuần có tác vụ cộng tác hoàn tất, số thành viên hợp tác, tần suất dự án hoạt động.
- **Retention**: **tiếp tục thực hiện hành vi có ý nghĩa ở giai đoạn sau**, trên cùng cohort đủ thời gian theo dõi.

Một tài khoản có thể activated vào ngày thứ 9 rồi **không quay lại**; nó vẫn là activated theo KPI 14 ngày, nhưng retention có thể kém. Ngược lại, tài khoản đăng nhập hằng ngày nhưng chưa có tác vụ cộng tác không đương nhiên là **activated theo định nghĩa đã chốt**.

## 3. Xác định quần thể đủ điều kiện, grain và cửa sổ

Để mọi tỷ lệ có cùng ý nghĩa, ví dụ chính sử dụng:

- **Cohort:** 1.200 tài khoản **team** có `account_created` thành công từ **05/10 đến hết 11/10/2026, UTC**.
- **Điều kiện đủ:** ngay lúc tạo tài khoản, các account thuộc gói team, được phép tạo workspace và mời thành viên. Tài khoản solo không có quyền mời **không nằm trong quần thể nghiên cứu**; đây là quy tắc thiết lập **trước khi quan sát outcome**.
- **Đơn vị phân tích:** `account_id` duy nhất, **không phải** lượt xem, phiên hay `user_id` của từng thành viên.
- **Từng chặng:** sự kiện thành công ở backend, không thay bằng click CTA.
- **Cửa sổ chính:** kết quả activation được xét trong **14 ngày kể từ `account_created`**.
- **Ngày chốt:** báo cáo minh họa được đọc tại **01/11/2026 (UTC)**, sau khi cohort cuối đã đủ 14 ngày cùng độ trễ nạp dữ liệu giả định được xử lý.

Nếu một tài khoản có năm thành viên, mười dự án và một tác vụ cộng tác đầu tiên, nó vẫn chỉ đóng góp **một** vào tử số activated của cohort.

### 3.1. Vì sao không dùng session làm mẫu số?

Một tài khoản gặp trục trặc có thể mở onboarding 8 lần, trong khi tài khoản khác thành công ngay lần đầu. Nếu dùng **session** để đếm “bỏ dở”, nhóm có nhiều lần thử có thể bị thổi phồng. Với mục tiêu **tài khoản đạt giá trị trong 14 ngày**, mẫu số phải là **tài khoản đủ điều kiện**; session và event attempts chỉ dùng để **chẩn đoán ma sát**.

### 3.2. Khi nào phải dùng user thay vì account?

Nếu sản phẩm hướng đến **cá nhân tự sử dụng** và activation được định nghĩa theo lợi ích của từng người, `user_id` có thể phù hợp. Trong sản phẩm cộng tác theo team, kết quả tác vụ là hành vi nhiều thành viên của **một account**. Phải chọn grain dựa trên **đối tượng được hưởng giá trị và đơn vị quyết định**, không dựa trên bảng nào dễ truy vấn nhất.

## 4. Vẽ hành trình có các mốc quan sát được

Định nghĩa các sự kiện canonical:

~~~text
account_created (t0, account)
      │
      ▼ trong 2 ngày từ t0
email_verified
      │
      ▼ trong 3 ngày từ t0
workspace_created
      │
      ▼ trong 7 ngày từ t0
project_created
      │
      ▼ trong 10 ngày từ t0
teammate_invited
      │
      ├── invite_accepted
      │       └── shared_task_completed
      │             (activation trong 14 ngày từ t0)
      │
      ├── invite_failed ── điều tra lỗi kỹ thuật
      │
      └── chưa tiếp tục ── điều tra động cơ, UI, quyền, missing
~~~

**Thứ tự là điều kiện quan trọng:** sự kiện `project_created` phải xảy ra **sau** `workspace_created` được tính, `teammate_invited` sau `project_created`, `shared_task_completed` sau khi có lời mời được chấp nhận. Các thời hạn là **mốc tuyệt đối tính từ account_created**, trừ khi định nghĩa metric nói khác.

### 4.1. Hợp đồng cửa sổ thời gian

Với \(t_0\) là timestamp account tạo thành công:

| Chặng | Event thành công | Thời hạn so với \(t_0\) | Điều kiện kèm theo |
| --- | --- | --- | --- |
| Đăng ký | `account_created` | \(t_0\) | Account đúng quần thể đã khóa. |
| Xác minh | `email_verified` | **[0, 2 ngày)** | Sau khi account tạo. |
| Workspace | `workspace_created` | **[0, 3 ngày)** | Sau xác minh hợp lệ. |
| Dự án | `project_created` | **[0, 7 ngày)** | Sau workspace. |
| Mời đồng đội | `teammate_invited` | **[0, 10 ngày)** | Lời mời được backend chấp nhận sau dự án. |
| Chấp nhận lời mời | `invite_accepted` | **[0, 12 ngày)** | Sau invitation hợp lệ. |
| **Activation** | `shared_task_completed` | **[0, 14 ngày)** | Sau accepted, đáp ứng tiêu chí cộng tác. |

Ký hiệu **[0, 14 ngày)** nghĩa là:

\[
t_0\leq t_{\mathrm{activation}}<t_0+14\text{ ngày}.
\]

Mốc đúng \(t_0+14\) ngày **không thuộc** cửa sổ theo quy ước nửa mở đã chọn. Một doanh nghiệp có thể chọn chính sách biên khác, nhưng phải **thống nhất và test**; không thay đổi giữa các tuần.

### 4.2. “Không đi tiếp” trong một chặng có thể là đường đi thay thế

Không phải mọi sản phẩm đều yêu cầu cùng một hành trình. Người dùng solo có thể có giá trị từ một checklist cá nhân **mà không cần mời đồng đội**. Vì bài này chỉ đo **tài khoản team có quyền cộng tác từ baseline**, các tài khoản solo đã được loại **theo điều kiện đủ định trước**.

Trong sản phẩm thật, nếu có nhánh team và solo, hãy thiết kế **hai hành trình hoặc hai activation contracts** hợp lệ thay vì coi người dùng solo là thất bại ở bước mời. Không nên loại tài khoản **sau khi thấy họ không mời ai** để làm tăng tỷ lệ activation.

## 5. Event nào đo chặng thành công và event nào chẩn đoán lỗi?

| Event | Nguồn đáng tin | Trigger thành công | Vai trò |
| --- | --- | --- | --- |
| `account_created` | Auth/backend | Transaction tạo account đã commit | Mẫu số cohort. |
| `email_verified` | Auth/backend | Token xác minh hợp lệ và trạng thái đã cập nhật | Chặng xác minh. |
| `workspace_created` | Product backend | Workspace được lưu hợp lệ | Chặng thiết lập. |
| `project_created` | Product backend | Dự án thật được lưu | Chặng tiến gần giá trị. |
| `invite_panel_viewed` | Client | Giao diện mời được hiển thị, có consent hợp lệ | Chẩn đoán khả năng tìm thấy CTA. |
| `invite_submitted` | Client | Người dùng yêu cầu gửi lời mời | Ý định, **chưa phải mời thành công**. |
| `invite_failed` | Backend | API gửi lời mời trả kết quả thất bại | Chẩn đoán lỗi, có `error_category` an toàn. |
| `teammate_invited` | Product backend | Hệ thống đã tạo lời mời hợp lệ | **Chặng mời**. |
| `invite_accepted` | Product backend | Người được mời chấp nhận hợp lệ | Chặng bổ trợ. |
| `shared_task_completed` | Product backend | Có task hoàn thành theo điều kiện **ít nhất hai thành viên đóng góp** | **Activation**. |
| `project_archived` | Product backend | Dự án bị lưu trữ | Guardrail bền vững hoạt động. |
| `member_uninvited` | Product backend | Lời mời bị thu hồi | Guardrail spam/nhầm người nhận. |

**Không** coi `invite_submitted` là `teammate_invited`, hoặc `task_complete_clicked` là `shared_task_completed` trước khi backend xác nhận trạng thái. Một lời mời gửi lại ba lần không đếm ba **account đã đạt chặng mời**.

### 5.1. Schema bắt buộc và idempotency

Một event nghiệp vụ đáng tin nên có:

- `event_id`: khóa riêng của **một business event logic**, giữ nguyên khi retry.
- `event_name`, `schema_version`, `source_system`, `environment`.
- `account_id` và, khi cần, `actor_user_id`.
- `event_time` UTC của nghiệp vụ và `received_at` của pipeline.
- `workspace_id`, `project_id`, `invite_id` hoặc `task_id` theo loại event.
- `result`, `error_category` hoặc `criterion_version` khi có ý nghĩa.

Chỉ đếm canonical event sau khi loại retry và xác minh schema. Nếu cùng `event_id` mang hai payload mâu thuẫn, **quarantine để điều tra**, không chỉ giữ bản đầu mà không kiểm tra. Không đưa email của người được mời, access token, nội dung task hoặc thông tin nhạy cảm thô vào event phân tích.

### 5.2. Hợp đồng activation phải có version

Giả sử trước đây `shared_task_completed` chỉ yêu cầu một người tick “xong”, sau đó backend đổi thành **ít nhất hai thành viên có đóng góp**. Nếu vẫn gọi event/metric cùng tên mà **đổi âm thầm**, biểu đồ activation có thể giảm đột ngột dù người dùng không thay đổi. Cần version cho event/metric và kế hoạch so sánh trước–sau, ví dụ `activation_team_v1` và `activation_team_v2`.

## 6. Bộ dữ liệu cohort 1.200 tài khoản

Mỗi dòng của bảng sau mô tả các **tài khoản thuộc cohort ngày đăng ký**. Mọi cột chặng sau là **tập con tuần tự** của cột trước, đạt deadline và thứ tự quy định; các tổng là số **account duy nhất**. Cột `accepted` chỉ để chẩn đoán chặng giữa mời và activation.

| Ngày tạo account (UTC) | Đăng ký | Xác minh ≤2 ngày | Workspace ≤3 ngày | Dự án ≤7 ngày | Mời ≤10 ngày | Chấp nhận ≤12 ngày | **Activated ≤14 ngày** |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 05/10/2026 | 150 | 135 | 120 | 95 | 66 | 56 | 47 |
| 06/10/2026 | 160 | 144 | 128 | 104 | 72 | 60 | 51 |
| 07/10/2026 | 175 | 158 | 141 | 113 | 78 | 65 | 57 |
| 08/10/2026 | 180 | 162 | 144 | 117 | 81 | 67 | 59 |
| 09/10/2026 | 190 | 171 | 152 | 125 | 87 | 72 | 63 |
| 10/10/2026 | 170 | 153 | 136 | 110 | 76 | 64 | 55 |
| 11/10/2026 | 175 | 157 | 139 | 116 | 80 | 66 | 58 |
| **Tổng** | **1.200** | **1.080** | **960** | **780** | **540** | **450** | **390** |

Kiểm tra các bất biến:

\[
1200\ge1080\ge960\ge780\ge540\ge450\ge390.
\]

Tỷ lệ activation của **toàn bộ cohort đủ điều kiện**:

\[
\boxed{
\mathrm{Activation}_{14d}
=\frac{390}{1200}
=32{,}50\%.
}
\]

Đây là **ước lượng mô tả** trên cohort được ghi nhận và đã trưởng thành; không có nhóm thử nghiệm để khẳng định tác động của một cải tiến.

### 6.1. Dữ liệu này đã chốt khi nào?

Cohort cuối bắt đầu 11/10/2026, nên cửa sổ 14 ngày của tài khoản cuối kết thúc khoảng **25/10/2026**, tùy giờ đăng ký. Báo cáo giả định chốt **01/11/2026** sau khi đã kiểm soát các event đến trễ.

Nếu chạy báo cáo ngày **15/10**, tài khoản đăng ký ngày 11/10 mới có bốn ngày quan sát; việc chưa hoàn thành tác vụ cộng tác **không chứng minh** họ thất bại trong mục tiêu 14 ngày.

## 7. Funnel: tỷ lệ chặng khác tỷ lệ so cohort

Với \(N_k\) là số account đã hoàn thành đến chặng \(k\):

\[
\mathrm{StageConversion}_k=\frac{N_k}{N_{k-1}},
\qquad
\mathrm{StageDropOff}_k=1-\frac{N_k}{N_{k-1}}.
\]

Nếu mẫu số là toàn bộ cohort \(N_0=1200\):

\[
\mathrm{CumulativeConversion}_k=\frac{N_k}{N_0}.
\]

| Chặng hoàn thành | Account đạt chặng | Tỷ lệ trên chặng trước | Bỏ dở từ chặng trước | Tỷ lệ trên 1.200 signup |
| --- | ---: | ---: | ---: | ---: |
| Đăng ký | **1.200** | — | — | **100,00%** |
| Xác minh | **1.080** | **90,00%** | **120 / 1.200 = 10,00%** | **90,00%** |
| Workspace | **960** | **88,89%** | **120 / 1.080 = 11,11%** | **80,00%** |
| Dự án | **780** | **81,25%** | **180 / 960 = 18,75%** | **65,00%** |
| Mời đồng đội | **540** | **69,23%** | **240 / 780 = 30,77%** | **45,00%** |
| Chấp nhận lời mời | **450** | **83,33%** | **90 / 540 = 16,67%** | **37,50%** |
| **Activation** | **390** | **86,67%** | **60 / 450 = 13,33%** | **32,50%** |

Nếu muốn vẽ funnel **bỏ qua chặng phụ `invite_accepted`**, tỷ lệ từ **mời → activation** là:

\[
\frac{390}{540}
=\boxed{72{,}22\%},
\qquad
\frac{540-390}{540}
=\boxed{27{,}78\%\text{ bỏ dở}}.
\]

Hai cách funnel đều hợp lệ khi ghi **các chặng nào đang được hiển thị**. Không được so 86,67% của **accepted → activated** với 72,22% của **invited → activated** mà quên rằng **mẫu số khác nhau**.

### 7.1. Nơi rơi nhiều nhất theo số lượng

Số tài khoản chưa đi tiếp:

\[
\begin{aligned}
1200-1080&=120,\\
1080-960&=120,\\
960-780&=180,\\
780-540&=\boxed{240},\\
540-450&=90,\\
450-390&=60.
\end{aligned}
\]

Đoạn **dự án → mời đồng đội** mất nhiều account nhất trong những chặng liền nhau (**240**). Nó cũng có tỷ lệ bỏ dở chặng lớn nhất trong bảng (**30,77%**). Đây là **ưu tiên điều tra có lý**, không phải lời khẳng định “chỉ cần sửa lời mời sẽ cứu được 240 người”.

### 7.2. Vì sao không cộng drop-off rates?

Các tỷ lệ **10%, 11,11%, 18,75%, 30,77%, ...** dùng **mẫu số khác nhau**, nên tổng của chúng không phải 67,5% hay tỷ lệ mất toàn cohort. Bỏ dở toàn hành trình:

\[
\frac{1200-390}{1200}
=\frac{810}{1200}
=\boxed{67{,}50\%}.
\]

Hoặc nhân các tỷ lệ đi tiếp có điều kiện:

\[
\frac{1080}{1200}
\times\frac{960}{1080}
\times\frac{780}{960}
\times\frac{540}{780}
\times\frac{450}{540}
\times\frac{390}{450}
=\frac{390}{1200}
=\boxed{32{,}50\%}.
\]

### 7.3. Phân biệt count của sự kiện với count account

Một account có thể tạo ba dự án, mời năm người hoặc hoàn tất nhiều task. Nhưng ở bảng funnel, mỗi account **đếm một lần/chặng**, nếu có **ít nhất một sự kiện hợp lệ** theo thứ tự và cửa sổ.

Không dùng `COUNT(*)` trên event log thô rồi gọi là số account đã mời; phải dedup và tổng hợp đúng theo `account_id`.

## 8. Điểm bỏ dở lớn nhất cần phân rã thành các tình huống

Trong **240 tài khoản đã tạo dự án nhưng chưa gửi lời mời thành công** đúng hạn, giả sử dữ liệu chẩn đoán đã được đối soát cho thấy **ba trạng thái loại trừ nhau**:

| Trạng thái cuối trong cửa sổ | Account | Tỷ trọng trên 240 | Những gì quan sát được | Điều chưa biết |
| --- | ---: | ---: | --- | --- |
| Không có `invite_panel_viewed` được ghi nhận | **100** | **41,67%** | Không thấy event hiển thị panel trong log hợp lệ. | Người dùng không thấy CTA hay tracking client bị thiếu? |
| Có xem panel nhưng không gửi `invite_submitted` | **80** | **33,33%** | Có dấu hiệu tiếp xúc giao diện mời. | Vì sao không gửi: không có đồng đội, copy khó hiểu, thiếu quyền? |
| Có gửi, backend từ chối và không có `teammate_invited` thành công | **60** | **25,00%** | Có lỗi trên luồng gửi lời mời. | Tỷ lệ lỗi có thể sửa, có retry sang đường khác không? |
| **Tổng** | **240** | **100,00%** | Chỉ mô tả trạng thái đã đo. | **Không chứng minh được tác động của giải pháp.** |

Ví dụ này giả định việc phân loại đã xử lý **multi-attempt**: một account từng gặp lỗi nhưng **sau đó mời thành công** đã nằm trong **540 đi tiếp**, không nằm trong 60 lỗi bỏ dở.

### 8.1. Không thấy event không có nghĩa người dùng không thấy UI

Với `invite_panel_viewed` là event client, browser blocker, mất mạng, không đồng ý tracking hoặc lỗi SDK có thể khiến **không ghi nhận** dù người dùng đã mở panel. Vì thế 100 account đầu là **“không ghi nhận panel_viewed”**, không được viết **“100 account chắc chắn không tìm thấy nút”**.

Cần đánh giá coverage của event client, đối chiếu log server và thử nghiệm thực tế ở nhiều nền tảng trước khi quyết định nút mời thiếu khả năng khám phá.

### 8.2. Lỗi API và lựa chọn không mời là hai vấn đề khác nhau

Nếu 60 account có backend `invite_failed`, việc sửa lỗi kỹ thuật có thể giảm **ma sát không mong muốn**. Nhưng không thể suy rằng sửa lỗi sẽ tạo **60 account activated**: sau khi mời thành công, người được mời còn phải **chấp nhận**, hai người còn phải hợp tác và hoàn tất task.

Trong một **giả định giới hạn cực đại**: nếu cả 60 account gặp lỗi đều chuyển thành lời mời thành công, số account đạt chặng mời có thể từ **540 lên 600**, khi **780 account tạo dự án** không đổi:

\[
\frac{600}{780}-\frac{540}{780}
=\frac{60}{780}
\approx\boxed{+7{,}69\text{ điểm phần trăm ở chặng mời}}.
\]

Đó **không phải ước lượng causal uplift**, chưa nói được bao nhiêu account về sau đạt activation.

## 9. Chặng mời → activation cũng cần tách thành các cơ chế

Trong 540 tài khoản đã mời thành công:

- **450/540 = 83,33%** có người được mời chấp nhận đúng cửa sổ.
- **90/540 = 16,67%** chưa có acceptance hợp lệ.
- Trong 450 account đã có acceptance, **390/450 = 86,67%** đạt shared task.
- **60/450 = 13,33%** có acceptance nhưng chưa hoàn tất task cộng tác trong 14 ngày.

Vì thế chặng mời → activation có thể gồm **hai vấn đề sản phẩm khác nhau**:

1. **Người được mời không tham gia**: nội dung/thời điểm lời mời, quyền truy cập, lỗi delivery, nhu cầu cộng tác.
2. **Đã tham gia nhưng chưa tạo giá trị chung**: khó tìm task đầu tiên, không rõ phân công, thiếu hướng dẫn, không đủ thời gian hoặc tác vụ không phù hợp.

Hai chặng cần **event, thông điệp và hướng can thiệp khác nhau**; sửa CTA mời chưa giải quyết được toàn bộ điểm bỏ dở sau acceptance.

### 9.1. “Chưa activated” không đồng nghĩa “rời sản phẩm vĩnh viễn”

Một account có thể hoàn tất shared task **ngày thứ 16**, nằm ngoài KPI 14 ngày nhưng vẫn đạt giá trị về sau. Hãy cân nhắc hiển thị thêm:

- **Activation within 7/14/28 days** trên các cohort đã trưởng thành tương ứng.
- **Thời gian đến activation** (*time to value*) và tỷ lệ chưa có event đến lúc kết thúc theo dõi.
- **Engagement sau activation** ở một cửa sổ tách biệt.

Không thay KPI 14 ngày bằng “ever activated” trong dashboard giữa chừng mà không version lại metric.

## 10. Phân khúc chỉ nên giúp điều tra, không tự chứng minh nguyên nhân

Giả sử một phép phân rã **tương thích với tổng cohort** của nhóm **780 account đã tạo dự án** như sau:

| Thiết bị tại lần tạo dự án | Đã tạo dự án | Đã mời trong cửa sổ | Tỷ lệ mời trên đã tạo dự án | Đạt activation | Activation trên đã mời |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Desktop** | **480** | **360** | **75,00%** | **270** | **75,00%** |
| **Mobile** | **300** | **180** | **60,00%** | **120** | **66,67%** |
| **Tổng** | **780** | **540** | **69,23%** | **390** | **72,22%** |

Chênh tỷ lệ đi từ project sang invite:

\[
\frac{360}{480}-\frac{180}{300}
=0{,}75-0{,}60
=\boxed{+15{,}00\text{ điểm phần trăm (Desktop - Mobile)}}.
\]

Nhưng số account không mời ở mỗi nhóm lại **bằng nhau**:

\[
480-360=120,\qquad300-180=120.
\]

**Tỷ lệ rơi cao hơn không tự đồng nghĩa số rơi lớn hơn**, và cũng chưa xác định người dùng Mobile bị UI gây cản trở.

### 10.1. Những câu hỏi cần kiểm tra khi phân khúc theo thiết bị

- Device là **thiết bị lúc tạo dự án**, lúc đăng ký hay lúc bắt đầu mời? Có đổi thiết bị không?
- Có cùng điều kiện **mời thành viên** và cùng tập account đủ điều kiện?
- Mobile có khác về **quy mô nhóm, nguồn đăng ký, khu vực, độ mới của account**?
- Event `invite_panel_viewed` có **coverage khác** giữa web và mobile?
- Có phiên bản app cũ hoặc **lỗi API theo thiết bị**?
- Phân khúc có được xác định **trước khi xem kết quả** không, hay chọn sau khi nhìn hàng chục nhóm?

Vì device có thể được người dùng tự chọn, khác biệt 15 pp **không thể được gọi ngay là hiệu ứng của thiết bị hoặc giao diện mobile**. Để biết một redesign mobile có tạo cải thiện hay không, cần thiết kế so sánh hoặc thí nghiệm phù hợp.

### 10.2. Tỷ lệ nhóm nhỏ có thể không ổn định

Nếu một phân khúc chỉ có **4 account** và 3 mời đồng đội, tỷ lệ 75% không có độ chính xác như 360/480. Báo cả **n**, không chỉ %; khi chia quá nhiều nhóm, cân nhắc khoảng bất định, đa kiểm định và ngưỡng công bố vì quyền riêng tư.

## 11. Thời gian đến giá trị: không chỉ tỷ lệ hoàn tất

Hai phiên bản onboarding có thể cùng activation 32,5% sau 14 ngày nhưng khác:

- Một nhóm đạt giá trị **trong vài giờ**, nhóm kia phải mất **10 ngày**.
- Một nhóm có 32,5% activated ổn định, nhóm kia có nhiều account đạt giá trị **sát ngày thứ 14**.
- Một nhóm có invite thành công nhanh nhưng người nhận trả lời chậm.

Định nghĩa:

\[
\mathrm{TimeToActivation}_i
=t_{\mathrm{first\ valid\ activation},i}
-t_{\mathrm{account\ created},i}.
\]

Chỉ tính độ trễ trên những tài khoản đã activated sẽ tạo tập **có điều kiện trên thành công**. Nếu muốn mô tả **thời gian đến activation của toàn cohort**, cần xử lý tài khoản **chưa có activation** dưới dạng kiểm duyệt thời gian (*right censoring*) và chọn phương pháp sống sót (*survival/time-to-event*) phù hợp.

### 11.1. Tách mốc thời gian theo chặng

Có thể đo thêm:

\[
T_{\mathrm{project\to invite}}
=t_{\mathrm{first\ valid\ invite}}
-t_{\mathrm{first\ project}},
\]

\[
T_{\mathrm{invite\to accept}}
=t_{\mathrm{accept}}-t_{\mathrm{invite}},
\]

\[
T_{\mathrm{accept\to value}}
=t_{\mathrm{activation}}-t_{\mathrm{accept}}.
\]

Đếm số account **mời thành công trong 10 ngày từ signup** trả lời câu hỏi khác với **mời trong vòng 24 giờ sau tạo dự án**. Nếu cần cả hai, phải đặt tên metric và mốc bắt đầu rõ ràng.

### 11.2. Chọn lịch đo đúng mốc signup

Nếu một account tạo lúc **23:50 UTC**, cộng “14 ngày lịch” theo ngày có thể cho kết quả khác cộng **14 × 24 giờ** từ timestamp thực. Kế hoạch bài này dùng cửa sổ **timestamp nửa mở**, không lấy `DATE_DIFF` nguyên ngày rồi tự cho rằng mọi event ngày thứ 14 đều hợp lệ.

## 12. Chất lượng dữ liệu: một điểm rơi có thể do tracking

Trước khi báo có **240 account bỏ dở ở bước mời**, cần xác nhận:

| Kiểm tra | Câu hỏi phải trả lời | Sai lệch có thể gây ra |
| --- | --- | --- |
| **Khóa account** | Account có nhiều thành viên có được đếm một lần? | Nhân bản mẫu số hoặc tử số. |
| **Cohort đã trưởng thành** | Tất cả account đủ 14 ngày và có watermark/backfill? | Cohort mới trông rơi nhiều giả. |
| **Event semantics** | `teammate_invited` chỉ phát khi backend chấp nhận lời mời? | Đếm click thành thành công. |
| **Dedup/retry** | Một invite retry có `event_id` ổn định? | Tăng giả số invitation. |
| **Thứ tự chặng** | Event project/invite/activation nằm đúng thứ tự và deadline? | Đếm nhầm hành vi từ trước signup hoặc ngoài cửa sổ. |
| **Nguồn dữ liệu** | Event server có đối soát với bảng workspace/invitation/task? | Thiếu event tạo ra drop-off giả. |
| **Client SDK** | Coverage `invite_panel_viewed` có khác app/web không? | Kết luận sai về không nhìn thấy UI. |
| **Eligibility** | Tất cả account có quyền mời tại baseline? | Đếm khách không đủ điều kiện thành người rơi. |
| **Múi giờ** | Event time và ngày signup cùng UTC/quy tắc cohort? | Mốc ngày, thời gian đến giá trị bị lệch. |
| **Experiment assignment** | Có thay phiên bản UI hoặc flow giữa các nhóm? | Tương quan và nhiễm chéo, khó giải thích chênh. |
| **Đường đi khác** | Có cách cộng tác không cần invite, hoặc invite ngoài sản phẩm? | Funnel quá hẹp so với hành trình thật. |

**Quan trọng:** khi missingness khác giữa thiết bị hoặc giữa các phiên bản UI, không tự điền 0 hoặc loại những account thiếu sự kiện để làm biểu đồ sạch. Điều đó có thể tạo **selection bias** và thay đổi estimand.

## 13. Thiết kế giả thuyết nguyên nhân: từ “đâu?” sang “vì sao?”

**Quan sát:** 240/780 account đã tạo dự án nhưng không mời thành công đúng deadline.

**Các giả thuyết cần kiểm chứng:**

| Giả thuyết | Tín hiệu liên quan | Kiểm tra tiếp theo | Điều có thể thay đổi |
| --- | --- | --- | --- |
| Người dùng không thấy CTA mời | 100 account không có `invite_panel_viewed` trong log | QA coverage, session replay được phép, test usability, audit vị trí CTA | Đưa CTA rõ vào màn hình hoàn thành tạo dự án. |
| Người dùng thấy nhưng chưa muốn mời | 80 account xem panel không gửi | Phân loại lý do, nghiên cứu người dùng, thời điểm mời, phân tích quy mô nhóm | Giải thích lợi ích và cho phép mời vào thời điểm phù hợp. |
| Luồng gửi lời mời lỗi | 60 account gửi nhưng không có invite thành công, có lỗi backend | Đối soát mã lỗi, retry, phiên bản app, tỷ lệ lỗi theo API | Sửa lỗi trước khi tối ưu copy hoặc màu nút. |
| Người được mời không phản hồi | 90 account có invite không có acceptance | Kiểm tra delivery, token expiry, quyền, trạng thái lời mời | Link mời dễ tham gia, nhắc có kiểm soát. |
| Thành viên đã tham gia nhưng chưa hoàn tất task | 60 account đã accepted nhưng chưa activated | Xem task assign/complete, nội dung hướng dẫn, độ phức tạp dự án | Gợi ý tác vụ cộng tác đầu tiên hoặc template. |

Không phải tín hiệu nào cũng chứng minh giả thuyết. Đặc biệt, một khách không gửi invite có thể **không cần mời thêm người**, nên giải pháp ép họ mời ngay có thể tăng clicks nhưng làm xấu trải nghiệm.

### 13.1. Phân biệt “xử lý lỗi” với “tăng trưởng”

Nếu nguồn billing hoặc backend cho thấy lỗi API mời có thể tái hiện và ảnh hưởng người dùng, cần **sửa lỗi để bảo đảm chức năng đúng**. Việc này không đòi hỏi phải chờ p-value của một A/B để chứng minh lỗi nên tồn tại.

Nhưng khi muốn tuyên bố sửa lỗi đó **làm activation tăng X pp**, vẫn cần cách ước lượng có căn cứ, ví dụ rollout có đối chứng và guardrail. Số lỗi là **quy mô ảnh hưởng khả dĩ**, chưa phải uplift đã đo.

## 14. Đề xuất thay đổi: thiết kế theo cơ chế và rủi ro

Có thể ưu tiên các hướng sau theo trình tự **độ chắc chắn về vấn đề → mức tác động giả định → chi phí/rủi ro**:

| Đề xuất | Cơ chế kỳ vọng | Metric gần | Metric đích | Guardrail |
| --- | --- | --- | --- | --- |
| **Sửa lỗi API gửi invite** | Giảm các attempt thất bại không mong muốn | `invite_failed` / attempts giảm; backend success tăng | **Activation 14 ngày** | Lời mời trùng, lỗi server, thời gian phản hồi. |
| **CTA mời ngay sau khi tạo dự án** | Tăng khả năng phát hiện bước mời | `invite_panel_viewed`, invitation success/account | **Activation 14 ngày** | Bỏ onboarding, đóng panel, hài lòng. |
| **Giải thích lợi ích cộng tác trong panel** | Người dùng hiểu tại sao nên mời đồng đội | View → valid invite | **Activation 14 ngày** | Spam lời mời, complaints, opt-out. |
| **Link mời ít bước hơn** | Giảm ma sát acceptance | Invite → accept trong 12 ngày | **Activation 14 ngày** | Truy cập sai người, lỗi quyền, bảo mật. |
| **Mẫu tác vụ cộng tác đầu tiên** | Rút ngắn thời gian từ acceptance đến giá trị | Accept → shared task, time to value | **Activation 14 ngày** | Task rác, xóa dự án, hoạt động bề mặt. |

**Nút CTA**, **lời giải thích lợi ích** và **template** là các **giả thuyết thiết kế**, chưa phải kết luận nên rollout. Một gợi ý “mời đồng đội” có thể tăng số lời mời nhưng **không tăng dự án thật sự được dùng**; cần đo hành vi giá trị cốt lõi và các tác dụng phụ.

### 14.1. Cách ưu tiên có thể giải thích

Một cách thực dụng:

1. **Lỗi kỹ thuật được xác nhận:** sửa và kiểm tra regression trước.
2. **Đường đi có volume lớn và bằng chứng rõ:** 240 project accounts chưa invite, nhưng phải phân tích lý do và cơ cấu.
3. **Giả thuyết có rủi ro thấp, phép đo rõ:** đề xuất thí nghiệm CTA sau tạo dự án.
4. **Vấn đề downstream:** nếu acceptance hoặc collaborative task là nút thắt, can thiệp sau invite có thể phù hợp hơn.
5. **Mức tin cậy vào data:** không ưu tiên chỉ số client có coverage đáng ngờ hơn nguồn server chưa được đối soát.

ICE/RICE hoặc Impact × Confidence / Effort có thể giúp **xếp hàng công việc**, nhưng điểm số chủ quan **không thay bằng chứng nhân quả**; ghi rõ lý do chấm điểm.

## 15. Kế hoạch A/B để kiểm chứng một thay đổi

Giả sử nhóm đề xuất **CTA mời đồng đội ngay trên màn hình “Dự án đã tạo”** thay vì đặt trong menu phụ. Nếu tính năng cộng tác tác động giữa các thành viên, **randomize theo account** thường phù hợp hơn randomize theo từng user: mọi thành viên trong cùng account nên thấy phiên bản nhất quán.

### 15.1. Thiết kế sơ bộ

| Thành phần | Định nghĩa gợi ý |
| --- | --- |
| **Quần thể** | Account team mới đủ điều kiện, chính sách loại trừ đặt **trước randomization**. |
| **Đơn vị gán** | `account_id` ổn định; A/B 50:50 theo account. |
| **A** | Flow mời hiện tại. |
| **B** | CTA mời hiển thị ngay khi tạo dự án thành công. |
| **Primary KPI** | **Activation 14 ngày / toàn bộ account được phân bổ đủ điều kiện**. |
| **Secondary** | Project → invite, invite → accept, time-to-value, tỷ lệ created project. |
| **Guardrail** | Lời mời bị báo spam, lỗi API, task rác, hủy account, latency, support. |
| **Cửa sổ** | Từng account đủ 14 ngày từ mốc đăng ký/gán theo kế hoạch; có độ trễ ETL. |
| **Kiểm tra chất lượng** | SRM theo **account**, assignment cố định, không nhiễm biến thể, schema match. |

**Điểm quan trọng:** nếu chỉ đưa vào phân tích những account **đã tạo dự án** và việc tạo dự án có thể bị B ảnh hưởng, đó là **điều kiện sau randomization** và có thể tạo selection bias. Để đánh giá tác động chính sách lên toàn bộ onboarding, primary nên là **activation trên account được phân bổ** theo quy tắc ITT; project → invite là **secondary mechanism metric**.

### 15.2. MDE, power và khả năng thu đủ số mẫu

Ví dụ thử nghiệm muốn phát hiện tăng **+5 điểm phần trăm tuyệt đối** từ baseline activation **32,5% lên 37,5%**, với \(\alpha=0,05\) hai phía và power 80%. Công thức xấp xỉ bình thường cho **hai tỷ lệ độc lập** cho cỡ mẫu khoảng:

\[
n_{\mathrm{per\ arm}}
\approx
\frac{\left[
1{,}96\sqrt{2\bar p(1-\bar p)}
+
0{,}842\sqrt{p_A(1-p_A)+p_B(1-p_B)}
\right]^2}
{(p_B-p_A)^2},
\]

trong đó \(p_A=0{,}325,\ p_B=0{,}375,\ \bar p=0{,}35\), cho khoảng **1.430 account/nhánh** trước dự phòng.

Đây chỉ là **kế hoạch sơ bộ**: không tính mất dữ liệu, multiplicity, các lớp ngẫu nhiên hóa phức tạp, sự tương quan giữa tài khoản hoặc yêu cầu guardrail. Cần tính lại theo phương pháp phân tích sẽ dùng thực tế; có thể mô phỏng power. Không dừng khi p-value lần đầu thấp nếu chưa có **thiết kế sequential** phù hợp.

### 15.3. Vì sao không chỉ đo tỷ lệ mời?

Giả sử B tăng invite rate từ 69,23% lên 77% nhưng **không tăng activation**, đồng thời tăng complaints. Kết quả không chứng minh onboarding tốt hơn; nó có thể chỉ là thêm **lời mời không có giá trị**.

Phép đo thành công nên gắn với **time-to-value** và engagement có ý nghĩa, không chỉ bấm CTA.

## 16. Đánh giá tác động sau thay đổi mà không lẫn nguyên nhân

Khi thí nghiệm kết thúc và cohort đủ 14 ngày, báo:

- Tử số/mẫu số **activated accounts/assigned eligible accounts** ở A và B.
- **Risk difference** theo điểm phần trăm và **uplift tương đối**, cùng khoảng tin cậy trực tiếp cho đại lượng muốn ước lượng.
- Kiểm định theo **kế hoạch alpha/power**, giải thích chưa chắc nếu khoảng rộng.
- Guardrail và quality QA: event completeness, SRM, tính toàn vẹn phân bổ, lỗi track, thời gian theo dõi.
- Heterogeneous effects nếu **phân khúc đã chốt trước**, với kiểm định tương tác phù hợp khi muốn nói hiệu ứng khác nhau.
- **Giới hạn** đối với các account mới, kênh, quốc gia, mùa vụ và chính sách rollout.

Không lấy “B có p-value <0,05 ở mobile, A/B không khác ở desktop” để tự suy kết luận **hiệu ứng khác giữa hai thiết bị**; cần kiểm tra trực tiếp **tương tác** hoặc chênh hiệu ứng, và lưu ý multiple testing.

### 16.1. Nếu không thể randomize?

Có thể cân nhắc rollout từng bước, nhóm đối chứng theo điều kiện nghiệp vụ, interrupted time series hoặc matching/DiD, nhưng mỗi phương pháp có **giả định nhận diện** và rủi ro confounding. Đừng so activation tuần trước/sau redesign rồi gọi chênh là hiệu ứng của redesign nếu đồng thời thay kênh acquisition hoặc chính sách dùng thử.

## 17. Python: tạo bảng cohort và kiểm tra các tổng

Mã dưới đây tự tạo số liệu học tập trong bảng mục 6. Các đoạn có thể chạy **tuần tự trong cùng môi trường Python** với `pandas`, `NumPy` và `SciPy` nếu thư viện đã cài. Chúng không tải dữ liệu ngoài hoặc ghi file.

### 17.1. Dữ liệu bảy ngày

~~~python
import numpy as np
import pandas as pd

daily = pd.DataFrame(
    [
        ("2026-10-05", 150, 135, 120,  95, 66, 56, 47),
        ("2026-10-06", 160, 144, 128, 104, 72, 60, 51),
        ("2026-10-07", 175, 158, 141, 113, 78, 65, 57),
        ("2026-10-08", 180, 162, 144, 117, 81, 67, 59),
        ("2026-10-09", 190, 171, 152, 125, 87, 72, 63),
        ("2026-10-10", 170, 153, 136, 110, 76, 64, 55),
        ("2026-10-11", 175, 157, 139, 116, 80, 66, 58),
    ],
    columns=[
        "signup_day", "registered", "verified",
        "workspace", "project", "invited", "accepted", "activated",
    ],
)
daily["signup_day"] = pd.to_datetime(
    daily["signup_day"], utc=True
)

stage_cols = [
    "registered", "verified", "workspace",
    "project", "invited", "accepted", "activated",
]
total = daily[stage_cols].sum()
expected = [1200, 1080, 960, 780, 540, 450, 390]

np.testing.assert_array_equal(total.to_numpy(), expected)
assert (daily[stage_cols].diff(axis=1).iloc[:, 1:] <= 0).all().all()
assert (daily[stage_cols] >= 0).all().all()
assert daily["signup_day"].is_unique
print("Tổng từng chặng:\n", total)
~~~

Tính `daily.diff(axis=1)` ở trên chỉ hoạt động vì `stage_cols` đã được **sắp theo đúng thứ tự funnel**. Trong sản xuất, các nhánh khác nhau có thể không lồng nhau; không áp một invariant thứ tự lên những chỉ số **không thuộc cùng strict funnel**.

### 17.2. Chặng, tỷ lệ bỏ dở và tỷ lệ lũy kế

~~~python
funnel = pd.DataFrame({
    "stage": stage_cols,
    "accounts": total.to_numpy(),
})
funnel["previous_accounts"] = funnel["accounts"].shift(1)
funnel["step_conversion"] = (
    funnel["accounts"] / funnel["previous_accounts"]
)
funnel["step_dropoff_count"] = (
    funnel["previous_accounts"] - funnel["accounts"]
)
funnel["step_dropoff_rate"] = (
    1 - funnel["step_conversion"]
)
funnel["cumulative_conversion"] = (
    funnel["accounts"] / funnel["accounts"].iloc[0]
)

assert np.isclose(
    funnel.loc[funnel["stage"] == "invited", "step_conversion"].iloc[0],
    540 / 780,
)
assert np.isclose(
    funnel.loc[funnel["stage"] == "invited", "step_dropoff_count"].iloc[0],
    240,
)
assert np.isclose(
    funnel.iloc[-1]["cumulative_conversion"], 390 / 1200
)

print(funnel.to_string(index=False))
~~~

Dòng đầu không có **chặng trước**, nên `previous_accounts`, `step_conversion` và `step_dropoff_rate` là `NaN`, **không phải lỗi**. Không tự điền 0% hoặc 100% vào cột step conversion khi chưa định nghĩa.

## 18. Python: dựng event log cấp account từ dữ liệu học tập

Mục tiêu của đoạn mã là chỉ ra vì sao phải tìm **event thành công đúng thứ tự và cửa sổ**, không chỉ gộp `COUNT(event_name)`; mọi ID là giả.

### 18.1. Sinh tài khoản và event canonical theo đúng các chặng

Để dễ kiểm tra, fixture cố ý đặt các event vào những mốc cố định tính từ signup: verified **+1 ngày**, workspace **+2 ngày**, project **+3 ngày**, invite **+5 ngày**, accept **+7 ngày**, shared task **+9 ngày**. Đây **không phải phân phối thời gian thực tế**; vì thời gian tạo sẵn bằng nhau, không dùng nó để suy percentile time-to-value của sản phẩm thật.

~~~python
accounts_rows = []
event_rows = []
sources = {
    "account_created": "auth_backend",
    "email_verified": "auth_backend",
    "workspace_created": "product_backend",
    "project_created": "product_backend",
    "teammate_invited": "product_backend",
    "invite_accepted": "product_backend",
    "shared_task_completed": "product_backend",
}

def add_event(account_id, name, when):
    event_rows.append({
        "event_id": f"{account_id}:{name}:first",
        "account_id": account_id,
        "event_name": name,
        "event_time": when,
        "received_at": when + pd.Timedelta(minutes=2),
        "schema_version": 1,
        "source_system": sources[name],
        "environment": "prod",
    })

stages = [
    ("verified", "email_verified", 1),
    ("workspace", "workspace_created", 2),
    ("project", "project_created", 3),
    ("invited", "teammate_invited", 5),
    ("accepted", "invite_accepted", 7),
    ("activated", "shared_task_completed", 9),
]

for row in daily.itertuples(index=False):
    signup_at = row.signup_day + pd.Timedelta(hours=12)
    for j in range(row.registered):
        account_id = (
            f"acct_{row.signup_day.strftime('%Y%m%d')}_{j + 1:04d}"
        )
        accounts_rows.append({
            "account_id": account_id,
            "signup_at": signup_at,
        })
        add_event(account_id, "account_created", signup_at)

        for stage_col, name, offset_days in stages:
            if j < getattr(row, stage_col):
                add_event(
                    account_id, name,
                    signup_at + pd.Timedelta(days=offset_days),
                )

accounts = pd.DataFrame(accounts_rows)
events = pd.DataFrame(event_rows)

assert len(accounts) == 1200
assert accounts["account_id"].is_unique
assert events["event_id"].is_unique
assert events["account_id"].isin(accounts["account_id"]).all()
assert events["event_time"].dt.tz is not None
assert events["source_system"].notna().all()
assert events["environment"].eq("prod").all()
assert events["received_at"].ge(events["event_time"]).all()
print(events["event_name"].value_counts())
~~~

Với dữ liệu thật, `event_id` phải phân biệt **các business events logic khác nhau**. Khóa `account_id:event_name:first` chỉ phù hợp fixture vì mỗi account có tối đa một event thành công/chặng. Trong production, một account có thể tạo nhiều project, gửi nhiều invite hoặc hoàn tất nhiều task; cần event ID bất biến qua retry, không gộp mọi event cùng tên của một account thành một bản.

### 18.2. Mô phỏng event retry nhưng không nhân account

~~~python
duplicate = (
    events.loc[events["event_name"] == "teammate_invited"]
          .head(1)
          .copy()
)
duplicate["received_at"] = (
    duplicate["received_at"] + pd.Timedelta(minutes=10)
)
raw_events = pd.concat(
    [events, duplicate], ignore_index=True
)

assert raw_events["event_name"].eq("teammate_invited").sum() == 541
assert raw_events["event_id"].duplicated().sum() == 1

# Trong thực tế phải kiểm tra payload mâu thuẫn trước khi dedup.
canonical = (
    raw_events.sort_values(["received_at", "event_id"])
              .drop_duplicates("event_id", keep="first")
              .reset_index(drop=True)
)
assert canonical["event_id"].is_unique
assert canonical["event_name"].eq("teammate_invited").sum() == 540
~~~

Ví dụ cho thấy raw **541** invitation events vì retry, nhưng canonical vẫn có **540** sự kiện logic trong fixture. Với KPI **account mời thành công**, tiếp tục dùng **tập account duy nhất**, không chỉ số event logic.

## 19. Python: kiểm tra strict funnel theo thời gian và account

Với fixture có một event thành công/chặng, có thể đưa event time thành bảng rộng **một hàng/account**. Mã dưới đây kiểm tra đồng thời:

1. Tài khoản thuộc cohort đã khóa.
2. Event nằm **sau** mốc trước.
3. Event nằm **trước** deadline tương ứng tính từ signup.
4. Chặng trước đã đạt theo đúng funnel.

~~~python
wide = canonical.pivot_table(
    index="account_id",
    columns="event_name",
    values="event_time",
    aggfunc="min",
)
journey = (
    accounts.set_index("account_id")
            .join(wide)
)

def within_window(event_at, signup_at, days):
    return (
        event_at.notna()
        & signup_at.notna()
        & (event_at >= signup_at)
        & (event_at < signup_at + pd.Timedelta(days=days))
    )

stage_contract = [
    ("verified_2d", "email_verified", 2),
    ("workspace_3d", "workspace_created", 3),
    ("project_7d", "project_created", 7),
    ("invited_10d", "teammate_invited", 10),
    ("accepted_12d", "invite_accepted", 12),
    ("activated_14d", "shared_task_completed", 14),
]

prev_ok = pd.Series(True, index=journey.index)
prev_at = journey["account_created"]
for result_col, event_name, deadline_days in stage_contract:
    event_at = journey[event_name]
    event_valid = (
        within_window(event_at, journey["account_created"], deadline_days)
        & (event_at > prev_at)
    )
    journey[result_col] = prev_ok & event_valid
    prev_ok = journey[result_col]
    prev_at = event_at

observed = {
    col: int(journey[col].sum())
    for col, _, _ in stage_contract
}
assert observed == {
    "verified_2d": 1080,
    "workspace_3d": 960,
    "project_7d": 780,
    "invited_10d": 540,
    "accepted_12d": 450,
    "activated_14d": 390,
}
assert len(journey) == 1200
print(observed)
print("Activation rate 14d:", f"{journey['activated_14d'].mean():.2%}")
~~~

**Giới hạn quan trọng:** khi event thật có thể lặp, `pivot_table(..., aggfunc="min")` lấy **sự kiện đầu tiên toàn lịch sử**, không nhất thiết là **sự kiện đầu tiên hợp lệ sau mốc trước**. Nếu một account tạo dự án trước workspace rồi tạo dự án khác đúng thứ tự, phải tìm **ít nhất một event hợp lệ sau workspace** thay vì loại cả account vì event đầu đến quá sớm. Trong production, triển khai một **state machine theo account**, `EXISTS` với điều kiện thời gian hoặc tìm **first qualifying event**, giữ tất cả attempts cần chẩn đoán.

### 19.1. Bắt lỗi khi không đủ 14 ngày

~~~python
as_of = pd.Timestamp("2026-11-01T00:00:00Z")
last_maturity = accounts["signup_at"].max() + pd.Timedelta(days=14)
assert as_of >= last_maturity

# Lọc cohort chưa đủ tuổi phải làm trước việc kết luận không activated.
def is_mature(signup_timestamp, as_of_timestamp, days=14):
    return signup_timestamp + pd.Timedelta(days=days) <= as_of_timestamp

assert accounts["signup_at"].map(
    lambda ts: is_mature(ts, as_of, 14)
).all()
~~~

Trong hệ thống thực, cần cộng thêm độ trễ event ingestion hoặc watermark đã được SLA hóa. `as_of` chỉ là thời điểm đọc dữ liệu; **không đủ** để bảo đảm hệ thống đã backfill mọi event.

## 20. Python: phân rã thiết bị và khoảng bất định

Bảng phân rã thiết bị ở mục 10 là **một cách phân chia giả định của các tổng cùng cohort**, nhưng được đưa thành bảng riêng để tránh ngộ nhận rằng dữ liệu theo thiết bị được suy ra từ các account IDs fixture ở mục 18.

~~~python
by_device = pd.DataFrame({
    "device_at_first_project": ["Desktop", "Mobile"],
    "project_accounts": [480, 300],
    "invited_accounts": [360, 180],
    "activated_accounts": [270, 120],
})
by_device["invite_rate"] = (
    by_device["invited_accounts"] / by_device["project_accounts"]
)
by_device["activation_after_invite"] = (
    by_device["activated_accounts"] / by_device["invited_accounts"]
)

assert by_device["project_accounts"].sum() == 780
assert by_device["invited_accounts"].sum() == 540
assert by_device["activated_accounts"].sum() == 390

p_desktop = float(by_device.loc[0, "invite_rate"])
p_mobile = float(by_device.loc[1, "invite_rate"])
diff_pp = 100 * (p_desktop - p_mobile)
assert np.isclose(p_desktop, 0.75)
assert np.isclose(p_mobile, 0.60)
assert np.isclose(diff_pp, 15)

print(by_device.to_string(index=False))
print("Desktop minus Mobile invite rate (pp):", diff_pp)
~~~

Nếu giả định đơn giản **các account độc lập** trong hai nhóm thiết bị, sai số chuẩn Wald xấp xỉ của chênh:

\[
SE(\hat p_D-\hat p_M)
\approx\sqrt{\frac{0{,}75(0{,}25)}{480}
+\frac{0{,}60(0{,}40)}{300}}
\approx0{,}0345.
\]

Khoảng 95% xấp xỉ cho chênh quan sát:

\[
15{,}0\text{ pp}\pm1{,}96(3{,}45\text{ pp})
\approx\boxed{[+8{,}24;+21{,}76]\text{ pp}}.
\]

Đây là minh họa **bất định chọn mẫu có điều kiện theo giả định độc lập**, không loại trừ khác biệt khách hàng giữa thiết bị, selection sau khi tạo dự án, nhiều phân khúc được thăm dò hoặc bias do tracking. **CI không biến so sánh quan sát thành causal effect của UI Mobile.**

## 21. SQL tư duy: dùng cohort và mốc đủ điều kiện, không nhân JOIN

Đoạn SQL sau là **khung gần cú pháp PostgreSQL** để minh họa grain. Tên bảng chỉ là giả định. Mục tiêu tính account **đã tạo dự án** và **có lời mời thành công sau dự án**, theo cửa sổ 7/10 ngày từ signup. Với dữ liệu thật cần dedup event trước, lọc production, chốt quần thể đủ điều kiện và xử lý schema version.

~~~sql
-- Pseudocode khung: một record account / cohort,
-- giữ event_time UTC và lọc event canonical theo event_id.
WITH cohort AS (
    SELECT
        account_id,
        created_at AS signup_at
    FROM accounts
    WHERE created_at >= TIMESTAMP '2026-10-05 00:00:00'
      AND created_at <  TIMESTAMP '2026-10-12 00:00:00'
      AND plan_at_signup = 'team'
      AND collaboration_allowed_at_signup = TRUE
),
first_project AS (
    SELECT
        c.account_id,
        MIN(e.event_time) AS first_project_at
    FROM cohort c
    JOIN canonical_events e
      ON e.account_id = c.account_id
     AND e.event_name = 'project_created'
     AND e.event_time >= c.signup_at
     AND e.event_time < c.signup_at + INTERVAL '7 days'
    GROUP BY c.account_id
),
invited_after_project AS (
    SELECT DISTINCT p.account_id
    FROM first_project p
    JOIN cohort c ON c.account_id = p.account_id
    JOIN canonical_events e
      ON e.account_id = p.account_id
     AND e.event_name = 'teammate_invited'
     AND e.event_time > p.first_project_at
     AND e.event_time < c.signup_at + INTERVAL '10 days'
)
SELECT
    COUNT(*) AS cohort_accounts,
    COUNT(p.account_id) AS project_accounts,
    COUNT(i.account_id) AS invited_after_project_accounts
FROM cohort c
LEFT JOIN first_project p ON p.account_id = c.account_id
LEFT JOIN invited_after_project i ON i.account_id = c.account_id;
~~~

**Cảnh báo:** SQL này cố ý **chưa** kiểm chứng xác minh và workspace đúng thứ tự nên **không phải strict funnel đầy đủ**; nó chỉ minh họa chặng project → invite. Ngoài ra dùng `MIN(project_created)` có thể bỏ sót một project khác hợp lệ khi event đầu không đúng ngữ nghĩa/cửa sổ của funnel đầy đủ. Trong production phải chọn **first qualifying project sau workspace**, rồi **first qualifying invite sau project**, không âm thầm nối các event không tương thích.

### 21.1. Các nguồn đối chứng cần có

So bảng analytics với:

- Tài khoản tạo từ **auth/account database**.
- Workspace/dự án từ **product database**.
- Lời mời và trạng thái acceptance từ **invitation service**.
- Task completion có tiêu chí cộng tác từ **backend/domain model**.

Nếu 780 account tạo dự án trong database nhưng chỉ có 700 `project_created` trong event pipeline, cần sửa độ bao phủ trước khi gọi **80 account là chưa tạo dự án**.

## 22. Dashboard hợp lý cho onboarding và engagement

Một dashboard giúp người điều hành đọc theo thứ tự:

**Tầng 1 — Kết quả chính:** `activated_14d / eligible signup accounts` theo cohort **đã đủ 14 ngày**, kèm count, denominator và trạng thái dữ liệu.

**Tầng 2 — Funnel:** số account và tỷ lệ có điều kiện của **account → verify → workspace → project → invite → accept → shared task**; có drill-down nhưng không thay đổi denominator âm thầm.

**Tầng 3 — Chẩn đoán:** breakdown **project → invite** theo no panel event, panel no submit, backend failure; **invite → accept**, **accept → task**; phân phối time-to-value và chất lượng dữ liệu.

**Tầng 4 — Chất lượng sau activation:** số tuần có hoạt động cộng tác có ý nghĩa, retention của cohort đủ ngày, tài khoản hủy, spam invitations, task không có giá trị, tickets và lỗi hệ thống.

### 22.1. Cách biểu diễn trực quan

- **Funnel dạng thanh ngang** hoặc bảng khi người đọc cần so count từng chặng; bắt đầu từ 0, có nhãn mẫu số.
- **Đường theo cohort tuần** để xem activation 14 ngày biến đổi theo thời gian, **chỉ vẽ cohort đã trưởng thành**, không nối qua tuần thiếu như số 0.
- **Cột nhóm/heatmap có chú giải** cho thiết bị hoặc nguồn khách, hiển thị đủ `n` và tránh công bố nhóm quá nhỏ.
- **Biểu đồ time-to-event** phù hợp nếu muốn phân tích tốc độ activation khi có censoring.

Đừng vẽ tỷ lệ **540/780** và **390/1200** trên cùng biểu đồ rồi gắn chung nhãn “conversion rate” không nói rõ mẫu số.

## 23. Checklist bàn giao đề xuất thay đổi

| Câu hỏi QA | Cần có trong báo cáo |
| --- | --- |
| Tài khoản nào nằm trong cohort? | `account_created`, thời gian, điều kiện team đủ quyền cộng tác tại signup. |
| Đơn vị gì được đếm? | Một `account_id`/chặng; event attempts là metrics riêng. |
| Có đủ thời gian theo dõi? | Mọi cohort qua **14 ngày**, watermark/ETL delay đạt yêu cầu. |
| Activation có đúng giá trị không? | Shared task thực, có **hai thành viên đóng góp**, version metric ổn định. |
| Funnel có đúng thứ tự và deadline không? | First qualifying event, timestamp UTC, giới hạn nửa mở. |
| Có nhánh hợp lệ bị bỏ qua? | Solo vs team, nhập dự án, mời ngoài hệ thống, luồng khác. |
| Click và backend success có phân biệt không? | Có `invite_submitted` vs `teammate_invited`, event retry được dedup. |
| Điểm rơi lớn nhất ở đâu? | **240/780** tại project → invite, **không suy ngay nguyên nhân**. |
| Có chẩn đoán nguyên nhân? | 100/80/60 là phân loại log, có caveat coverage và alternative. |
| Phân khúc có đủ dữ liệu? | Device/source, n, sự khác biệt nền, nhiều kiểm định. |
| Đề xuất có đo được không? | Mô tả giả thuyết, primary **activation 14d**, secondary và guardrail. |
| Kết luận có giới hạn? | Không gọi tương quan thành nhân quả, chưa có uplift A/B. |
| Privacy được tuân thủ? | Consent, giới hạn truy cập, không ghi danh tính/email lời mời thô. |

## 24. Mẫu báo cáo ngắn cho nhóm sản phẩm

> Trong cohort giả định **1.200 tài khoản team** đăng ký ngày **05–11/10/2026** và đã đủ thời gian quan sát, **390 tài khoản (32,50%)** đạt lần đầu hoàn thành một tác vụ cộng tác hợp lệ trong **14 ngày**. Trong funnel tuần tự, **780 tài khoản tạo dự án** và **540 mời đồng đội thành công**, nên chặng **tạo dự án → mời** có **240 account chưa đi tiếp (30,77% của người đã tạo dự án)** — mức bỏ dở lớn nhất giữa các chặng kề nhau. Dữ liệu chẩn đoán giả định chia 240 account thành **100 không có event mở giao diện mời, 80 xem nhưng chưa gửi và 60 có lỗi backend**; các trạng thái này chưa xác định được nguyên nhân thực, đặc biệt khi tracking client có thể thiếu. Đề xuất trước mắt là **xác minh/sửa lỗi API**, kiểm tra khả năng tìm thấy CTA và thử nghiệm **CTA mời ngay sau khi tạo dự án** theo **randomization cấp tài khoản**, với activation 14 ngày là KPI chính, cùng guardrail về lời mời không mong muốn, lỗi và chất lượng cộng tác. Chưa có thí nghiệm, vì vậy **không khẳng định giải pháp sẽ tăng activation bao nhiêu**.

Đoạn báo cáo này phân biệt **quan sát, giả thuyết, kiểm chứng kỹ thuật và tác động cần đo**, đồng thời ghi rõ mẫu số, cửa sổ và hành động khả thi.

## 25. Những sai lầm thường gặp

1. **Gọi “đăng nhập thành công” là activation** khi người dùng chưa thấy giá trị cốt lõi.
2. **Dùng số event làm số account** và bị nhân bởi retry hoặc một account nhiều dự án.
3. **Không chốt cohort và thời hạn**, làm nhóm đăng ký hôm qua trông thất bại hơn nhóm đăng ký tháng trước.
4. **Lấy click CTA làm sự kiện mời thành công**, dù backend có thể trả lỗi.
5. **Lấy `MIN(event_time)` toàn lịch sử** mà không xét event hợp lệ sau chặng trước.
6. **Bỏ qua nhánh solo hoặc khách không có quyền mời**, rồi gán họ là account bỏ dở.
7. **Đổi mẫu số giữa các chặng** mà không đổi nhãn KPI.
8. **Cộng các tỷ lệ drop-off có điều kiện** để thành tỷ lệ bỏ dở toàn cohort.
9. **Thấy 240 account chưa mời, kết luận 240 account có thể cứu bằng CTA mới** mà không có bằng chứng.
10. **Không thấy `invite_panel_viewed` thì chắc chắn không tìm thấy nút**, bỏ qua lỗi SDK và consent.
11. **Coi 60 backend failures là 60 account sẽ activated nếu sửa lỗi**.
12. **So mobile–desktop rồi quy lỗi cho mobile UI**, dù khác cơ cấu người dùng và thiết bị tự chọn.
13. **Tối ưu số lời mời mà bỏ guardrail**, dẫn đến spam, lời mời rác và thành viên không tham gia.
14. **Lọc chỉ người đã tạo dự án sau randomization** khi so tác động lên toàn bộ onboarding.
15. **Coi CI hoặc p-value của so sánh quan sát là bằng chứng nhân quả**.
16. **Dùng event đến muộn theo `received_at`** làm ngày hành vi, tạo funnel sai thứ tự.
17. **Trộn time-to-value của người đã activated với toàn bộ cohort**, bỏ qua censoring của người chưa activated.
18. **Đổi định nghĩa activation giữa các kỳ không version**, tạo xu hướng giả.
19. **Thấy p-value dưới 0,05 giữa kỳ và tự dừng thử nghiệm**, không có phương pháp sequential phù hợp.
20. **Chỉ báo kết quả cuối mà không có mẫu số, kiểm tra chất lượng, giới hạn và hành động tiếp theo**.

## 26. Bài tập vận dụng

**Bài 1–15** dùng đúng cohort giả định **1.200 tài khoản team** ở mục 6. **Bài 16–20** là các tình huống độc lập hoặc lập kế hoạch, không cộng dữ liệu vào cohort chính. Hãy giải trước rồi xem phần tự đối chiếu.

1. Phân biệt **đăng ký**, **activation** và **engagement** trong SaaS cộng tác.
2. Vì sao KPI bài này chọn `account_id` thay vì số event hoặc session?
3. Viết định nghĩa activation 14 ngày: event canonical, thời hạn, thứ tự, điều kiện đủ của quần thể.
4. Tính tỷ lệ activation toàn cohort từ 390 tài khoản, kèm tử số/mẫu số.
5. Tính tỷ lệ đi tiếp từ đăng ký → xác minh, xác minh → workspace, workspace → dự án.
6. Tính tỷ lệ từ dự án → mời, số account bỏ dở và tỷ lệ bỏ dở có điều kiện.
7. Tính tỷ lệ từ mời → chấp nhận, chấp nhận → activation và mời → activation nếu bỏ chặng accepted trên biểu đồ.
8. Tính **tỷ lệ bỏ dở toàn hành trình** và giải thích vì sao không bằng tổng các drop-off rates.
9. Trong 240 account chưa mời, ba trạng thái chẩn đoán **100/80/60** chiếm bao nhiêu phần trăm? Loại nào chưa thể khẳng định nguyên nhân chỉ từ event log?
10. Giả sử 60 account có backend failure đều được sửa và tất cả đều mời thành công; chặng invite trên 780 account có thể tăng tối đa bao nhiêu pp **trong giả định này**? Có suy ra activation tăng đúng mức đó không?
11. Tính tỷ lệ mời của Desktop và Mobile và chênh theo pp; có đủ để gọi đây là hiệu ứng nhân quả của device không?
12. Tính số tài khoản chưa mời theo Desktop và Mobile; so với việc chỉ nhìn tỷ lệ, thông tin nào khác được làm rõ?
13. Một account có hai `project_created`: một trước workspace, một sau workspace trong 7 ngày; tại sao dùng `MIN(project_created)` toàn lịch sử có thể sai?
14. Nếu account đăng ký ngày 11/10 mới theo dõi đến 15/10, có được xếp chưa activated 14 ngày là thất bại không?
15. Nêu ba guardrail cần theo dõi nếu đặt CTA mời đồng đội lớn hơn trong onboarding.
16. **Tình huống riêng:** 100 account đăng ký 5 ngày trước, 20 activated trong 14 ngày quan sát chưa đủ. Có nên đưa 80 còn lại vào nhóm thất bại 14 ngày ngay không? Làm gì để báo sớm trung thực?
17. **Tình huống riêng:** cùng `event_id` của `teammate_invited` được hệ thống nhận ba lần. Raw event và canonical event có bao nhiêu bản?
18. **Tình huống riêng:** 4 account Mobile có 3 lời mời thành công, và 480 Desktop có 360. Hai tỷ lệ đều 75%; có nên kết luận độ chính xác tương tự không?
19. Thiết kế sơ bộ A/B cho CTA mời: đơn vị randomize, primary, secondary, cửa sổ, guardrail và nguy cơ khi chỉ lọc account đã tạo dự án.
20. Viết 4–5 câu cho quản lý gồm **tổng cohort, activation, điểm bỏ dở, giới hạn nguyên nhân, đề xuất thay đổi và cách kiểm chứng**.

### Tự đối chiếu

1. **Đăng ký** là account được tạo; **activation** là lần đầu hoàn thành tác vụ cộng tác hợp lệ trong 14 ngày; **engagement** là mức sử dụng có ý nghĩa liên tục, không đồng nghĩa chính lần activation.
2. Sản phẩm phục vụ **team account**, một account có nhiều user/session/event. Đếm `account_id` một lần/chặng tránh nhân bản và đúng đơn vị ra quyết định.
3. Cohort account team đủ quyền cộng tác tại signup; strict funnel từ `account_created` qua các chặng theo thứ tự; activation khi `shared_task_completed` (hai thành viên đóng góp) xảy ra **sau accepted và trước \(t_0+14\) ngày**.
4. \(390/1200=\boxed{32,50\%}\).
5. \(1080/1200=\boxed{90,00\%}\); \(960/1080=\boxed{88,89\%}\); \(780/960=\boxed{81,25\%}\).
6. \(540/780=\boxed{69,23\%}\); số bỏ dở \(780-540=\boxed{240}\); tỷ lệ bỏ dở \(240/780=\boxed{30,77\%}\).
7. \(450/540=\boxed{83,33\%}\); \(390/450=\boxed{86,67\%}\); nếu bỏ chặng accepted, \(390/540=\boxed{72,22\%}\).
8. \((1200-390)/1200=810/1200=\boxed{67,50\%}\). Các drop-off rates từng bước dùng **mẫu số khác nhau**, không cộng trực tiếp; đi tiếp toàn hành trình là tích các tỷ lệ có điều kiện.
9. \(100/240=\boxed{41,67\%}\), \(80/240=\boxed{33,33\%}\), \(60/240=\boxed{25,00\%}\). Không có event panel **không chứng minh không thấy UI**; mở panel mà không gửi **không chứng minh** UI khó; backend error cần đối soát và kiểm tra retry.
10. Chặng invite có thể từ **540 lên 600** trong giả định tối đa, chênh \(60/780=\boxed{+7,69\text{ pp}}\). Không suy ra **activation** tăng tương ứng; còn accept và hoàn thành task.
11. Desktop \(360/480=\boxed{75,00\%}\); Mobile \(180/300=\boxed{60,00\%}\), chênh \(\boxed{15,00\text{ pp}}\). Đây là **so sánh quan sát**, có khác biệt cơ cấu/selection/tracking; chưa chứng minh do UI.
12. Desktop \(480-360=\boxed{120}\), Mobile \(300-180=\boxed{120}\). Tỷ lệ Mobile rơi cao hơn, nhưng **số account rơi** ở hai nhóm bằng nhau.
13. Event đầu có thể trước workspace và **không đủ điều kiện**, trong khi event sau workspace hợp lệ. Cần tìm **first qualifying event sau mốc trước**, không lấy min toàn lịch sử.
14. **Không.** Chỉ có 4 ngày theo dõi; KPI 14 ngày chưa trưởng thành, cần đánh dấu pending/censored thay vì coi thất bại.
15. Ví dụ **spam/complaints về lời mời**, **tỷ lệ task cộng tác thật** (tránh task rác), **lỗi/latency API**, churn hoặc hỗ trợ khách hàng.
16. **Không** đưa 80 account vào thất bại 14 ngày. Có thể báo **activation đã quan sát đến ngày 5** với nhãn tạm thời, hoặc dùng phương pháp time-to-event có censoring phù hợp; chờ cohort trưởng thành cho KPI cố định.
17. Raw nhận **3** bản, canonical **1** business event nếu `event_id`/payload xác nhận cùng một sự kiện.
18. **Không.** 3/4 có độ bất định lớn hơn nhiều 360/480 dù cùng 75%; cần hiện `n` và CI/phương pháp phù hợp, không công bố nhóm quá nhỏ nếu chính sách hạn chế.
19. Randomize **theo account**; primary `activated_14d` / **mọi account được phân bổ đủ điều kiện**; secondary project → invite, invite → accept, time-to-value; guardrail spam, hủy, lỗi, task rác. Theo dõi đủ 14 ngày. Lọc chỉ account tạo project **sau gán** có thể tạo selection bias nếu B ảnh hưởng việc tạo project.
20. Ví dụ: “Cohort giả định **1.200 tài khoản team** có **390 activated trong 14 ngày (32,50%)**. Chặng tạo dự án → mời có **240/780 account chưa đi tiếp (30,77%)**, nhiều nhất giữa các chặng kề nhau. Phân rã log thành 100 không ghi nhận xem panel, 80 xem nhưng chưa gửi và 60 lỗi backend **chưa đủ để gắn nguyên nhân chắc chắn**, nhất là khi tracking có thể thiếu. Đề xuất đối soát/sửa lỗi mời, thử CTA mời rõ hơn và hướng dẫn tạo task cộng tác; đánh giá bằng **A/B theo account**, primary activation 14 ngày cùng guardrail.”

## Ghi nhớ

**Phân tích điểm bỏ dở phải bắt đầu từ định nghĩa giá trị cốt lõi, cohort và mẫu số đúng — không bắt đầu từ việc tìm một cột funnel thấp nhất.** Với cohort **1.200 tài khoản team**, **390/1.200 = 32,50%** đạt activation trong 14 ngày, còn chặng **dự án → mời** có **240/780 = 30,77%** chưa đi tiếp. Đây là **cơ hội điều tra**, chưa phải hiệu ứng dự báo nếu sửa CTA. Hãy phân biệt **event backend thành công với click**, **account với event**, **kỳ chưa trưởng thành với thất bại**, **drop-off có điều kiện với toàn cohort**, **phân khúc quan sát với causal effect**. Mỗi đề xuất nên có **giả thuyết cơ chế, mức bằng chứng, primary activation, guardrail, kiểm tra chất lượng và phương án thử nghiệm** để khuyến nghị được kiểm chứng bằng dữ liệu.
