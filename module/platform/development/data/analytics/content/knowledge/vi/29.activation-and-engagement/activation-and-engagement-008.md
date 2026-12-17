# Đo tỷ lệ dùng tính năng trên nhóm đã có quyền truy cập

Một ứng dụng cho thuê ra mắt tính năng **Lưu tìm kiếm** để người dùng lưu tiêu chí tìm tài sản phù hợp. Sau hai tuần, dashboard ghi “3.200 người sử dụng tính năng trên 12.000 người dùng đăng ký = 26,7%”. Một quản lý sản phẩm khác lại báo “3.200 trên 8.000 người có quyền truy cập = 40%”. Cả hai phép chia có thể đúng về số học, nhưng chỉ **40%** trả lời câu hỏi cụ thể **“Trong nhóm có quyền truy cập, bao nhiêu người đã dùng tính năng?”** — nếu tử số, quyền truy cập và cửa sổ thời gian được định nghĩa nhất quán.

Sai lệch mẫu số là vấn đề lớn trong phân tích **activation & engagement**. Một tính năng có thể đang được triển khai cho 60% người dùng, còn lại chưa được cấp quyền; lấy mọi người làm mẫu số có thể khiến tỷ lệ dùng trông thấp vì người chưa có khả năng sử dụng. Ngược lại, chỉ lấy người **đã thấy nút tính năng** làm mẫu số có thể khiến tỷ lệ trông cao giả, vì việc thấy nút có thể phụ thuộc hành vi sau khi tính năng được cấp quyền. Cần phân biệt **đủ điều kiện, được cấp quyền, đã bật khả dụng, đã được hiển thị và đã sử dụng có ý nghĩa**.

Bài học **“Đo tỷ lệ dùng tính năng trên nhóm đã có quyền truy cập”** thuộc chương **Kích hoạt và tương tác** của module **DATA_ANALYTICS**. Module hướng tới chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, rồi đưa ra khuyến nghị có căn cứ. Bài này tập trung vào việc viết **metric contract** cho feature use rate, xác minh tập người **thực sự có khả năng dùng** trong đúng cửa sổ, xây dataset user-level có thể tái lập, phát hiện lỗi tracking và diễn giải tỷ lệ một cách phù hợp với quyết định sản phẩm.

*Các tên tính năng, số lượng người dùng, mốc thời gian và kết quả xuyên suốt là ví dụ giả định cho việc học, không phải số liệu thật của bất kỳ doanh nghiệp nào.*

## Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt **eligible**, **entitled/granted access**, **feature enabled**, **exposed/discovered**, **attempted**, **meaningful use** và **repeat use**.
2. Viết công thức feature use rate có **tử số, mẫu số, grain, quần thể, cửa sổ, timezone và chính sách xử lý quyền truy cập** rõ ràng.
3. Giải thích vì sao **tất cả user đăng ký**, **người đã thấy tính năng** và **người đã dùng tính năng** là ba mẫu số/quần thể khác nhau.
4. Tạo cohort đủ điều kiện quan sát theo **thời điểm có quyền truy cập** và một cửa sổ như 7 ngày, không so user có một ngày với user có bảy ngày.
5. Phân biệt **ever used**, **first use**, **weekly active use**, **repeat use** và **số lần sử dụng**, không đổi đơn vị mà giữ cùng tên KPI.
6. Xử lý rollout theo plan, feature flag, role, workspace, khu vực và thời điểm thu hồi/quyền thay đổi.
7. Kiểm tra event contract và lỗi phát trùng, thiếu, user identity, event time/ingest time và sự kiện dùng khi không có quyền.
8. Tính tỷ lệ theo phân khúc và cohort; tránh trung bình tỷ lệ không trọng số, mẫu số hậu can thiệp và Simpson's paradox.
9. Tạo phép đối soát và tính feature use rate bằng **SQL, Python hoặc R** trên dữ liệu tự chứa.
10. Diễn giải tỷ lệ dùng cùng **activation, engagement, retention, guardrails**, độ bất định và giới hạn của quyết định rollout.

## 1. Chốt câu hỏi trước khi chốt phép chia

Một câu “Bao nhiêu người dùng tính năng?” có thể có ít nhất bốn nghĩa:

| Câu hỏi | Chỉ số có thể phù hợp | Trường hợp sử dụng |
| --- | --- | --- |
| Bao nhiêu người đã dùng **ít nhất một lần** sau khi được cấp quyền? | **7-day first-use rate among granted users** | Onboarding và khám phá tính năng mới |
| Bao nhiêu người có quyền sử dụng và **có dùng trong tuần vừa qua**? | **Weekly feature-active user rate among access holders** | Theo dõi mức độ sử dụng đang diễn ra |
| Người đã dùng lần đầu có **quay lại** dùng trong khoảng theo dõi? | **Repeat-use rate among first-time users** | Đánh giá sự duy trì hành vi |
| Tính năng được sử dụng **bao nhiêu lần**? | **Meaningful actions per access holder** | Cường độ hành động và quy mô tải xử lý |

Các chỉ số trên không thay thế nhau. **3.200 người dùng lần đầu** không có nghĩa có **3.200 lần dùng**, vì một người có thể tạo nhiều tìm kiếm lưu. **Một người xem nút** cũng không đồng nghĩa đã lưu tìm kiếm thành công.

### 1.1. Decision contract cho tính năng “Lưu tìm kiếm”

Câu hỏi đề xuất:

> Trong những người dùng **đã có quyền sử dụng Lưu tìm kiếm tại thời điểm bắt đầu cohort**, tỷ lệ tạo **ít nhất một tìm kiếm lưu thành công trên server trong 7 ngày tiếp theo** là bao nhiêu?

Một decision contract ngắn cần ghi:

- **Quyết định:** Tiếp tục cải thiện khả năng tìm thấy/nội dung hướng dẫn hay mở rộng quyền truy cập?
- **Người ra quyết định:** Product manager và Product Analytics.
- **Quần thể:** User có quyền sử dụng hợp lệ theo entitlement tại mốc cohort.
- **Outcome:** Ít nhất một hành động `saved_search_created` được server xác nhận thành công.
- **Horizon:** 7 ngày theo thời điểm bắt đầu có quyền.
- **Đơn vị:** Một user, không phải event hoặc session.
- **Ngưỡng hành động:** Mục tiêu sử dụng và guardrails do nhóm chốt trước khi đọc số.
- **Giới hạn:** Use rate không tự chứng minh tính năng tạo giá trị kinh doanh hay hiệu quả nhân quả của rollout.

**Metric phải gắn với điều kiện được phép hành động.** Nếu feature đang bị chặn bởi permission, họ không có cơ hội sử dụng và không nên bị tính là **người không dùng dù có quyền** trong mẫu số feature-use-rate này.

## 2. Phân biệt bảy trạng thái trong hành trình truy cập tính năng

Sơ đồ khái niệm:

~~~text
Registered users
      |
      v
Eligible by product policy
      |
      v
Granted entitlement / permission
      |
      v
Feature available / enabled for the user
      |
      v
Feature entry point displayed (exposed)
      |
      v
User opens / attempts feature
      |
      v
Meaningful successful use
      |
      v
Repeat meaningful use
~~~

Đây là **khung hành trình**, không phải bảo đảm mọi hệ thống luôn có thứ tự tuần tự như vậy: một số tính năng có thể được gọi qua API hoặc shortcut mà không cần hiển thị entry point. Các trạng thái phải được định nghĩa theo sản phẩm thật, không suy diễn từ một chuỗi event lý tưởng.

| Trạng thái | Ví dụ | Dùng để trả lời câu hỏi nào? | Không nên nhầm với |
| --- | --- | --- | --- |
| **Registered** | Có tài khoản | Reach quy mô đăng ký | Có quyền truy cập |
| **Eligible** | Plan/region/role đáp ứng chính sách | Có thể được cấp quyền theo policy | Đã được cấp quyền thật |
| **Entitled / granted** | Service permissions cho user dùng tính năng | Quần thể quyền truy cập theo hợp đồng | Đã nhìn thấy hoặc đã dùng |
| **Enabled / available** | Feature flag, build và cấu hình cho phép hoạt động | Tính năng thật sự khả dụng | Chỉ tồn tại entitlement trên giấy |
| **Exposed / discovered** | Nút Lưu tìm kiếm đã được hiển thị | Khả năng tìm thấy tính năng | Đã sử dụng có ý nghĩa |
| **Attempted** | Nhấn Lưu nhưng server báo lỗi | Ý định thử dùng và lỗi phễu | Dùng thành công |
| **Meaningful use** | Server tạo thành công một saved search | Tỷ lệ dùng tính năng | Lượt click hoặc raw event có thể trùng |
| **Repeat use** | Quay lại lưu/áp dụng tìm kiếm vào một dịp khác | Thói quen và engagement | User đã dùng lần đầu |

Bài học có thể gọi các trạng thái chính là **eligible → access → exposed → use**, nhưng trong metric contract phải chọn **access** ở tầng nào là có ý nghĩa. Nếu entitlement tồn tại nhưng tính năng bị global kill switch tắt, thì có thể không công bằng khi tính người đó là **có cơ hội thực sự dùng**. Báo cáo nên nêu rõ policy dành cho tình huống này.

### 2.1. “Đã có quyền truy cập” phải được chứng minh bằng nguồn nào?

Nguồn phù hợp thường là **entitlement/permission service**, **feature-flag assignment**, **subscription/seat status** hoặc **access-control table** được xem là chuẩn, tùy hệ thống. Không chứng minh quyền bằng cách **tìm thấy event dùng tính năng**, vì như vậy mọi người trong mẫu số đã dùng và tỷ lệ mặc nhiên là 100%.

Một bản ghi quyền tối thiểu có thể gồm:

| Trường | Ý nghĩa |
| --- | --- |
| `user_id` | Định danh user ổn định |
| `feature_key` | Ví dụ `saved_search` |
| `grant_at` | Mốc được cấp quyền, UTC |
| `revoke_at` | Mốc thu hồi quyền nếu có |
| `status` | Được cấp/bị chặn/chưa cấp |
| `workspace_id` hoặc `tenant_id` | Nếu quyền thuộc workspace |
| `role` / `plan` | Điều kiện nghiệp vụ, cần snapshot đúng thời điểm |
| `flag_version` | Phiên bản feature flag/rollout |
| `source_updated_at` | Phục vụ đối soát lịch sử quyền |
| `source_system` | Nguồn chuẩn, provenance |

Đối với một user có nhiều workspace, đơn vị có thể là **user × workspace × feature** chứ không đơn giản `user_id`; sẽ bàn ở phần về grain.

## 3. Công thức feature use rate trên tập có quyền

Định nghĩa một cohort \(C\) gồm các user có quyền truy cập hợp lệ theo hợp đồng và có **đủ thời gian quan sát**. Với user \(i\), đặt:

- \(A_i=1\) nếu user thuộc cohort **đã có quyền** tại mốc xác định.
- \(U_i^{(7d)}=1\) nếu user có **ít nhất một use event hợp lệ trong 7 ngày** kể từ mốc đó.
- \(M_i=1\) nếu outcome 7 ngày đã trưởng thành/được xác minh theo nguồn.

Một feature-use-rate user-level:

\[
\widehat p_{\mathrm{use\mid access}}
=
\frac{
\sum_i \mathbf 1(A_i=1,M_i=1,U_i^{(7d)}=1)
}{
\sum_i \mathbf 1(A_i=1,M_i=1)
}.
\]

Trong cách viết đơn giản:

\[
\boxed{
\text{Feature use rate 7d}
=
\frac{\#\text{user có quyền và dùng thành công trong 7d}}
{\#\text{user có quyền, đủ 7d quan sát}}
}.
\]

Để tử số là tập con của mẫu số, phải bảo đảm:
- Cùng **đơn vị user**, không phải event/click.
- Cùng **feature** và quyền áp dụng.
- Use event nằm trong **cửa sổ đủ điều kiện**.
- User trong tử số có mặt trong **cohort mẫu số**.
- Permission đã được xác nhận tại mốc cohort theo contract.
- Không lấy user có outcome chưa trưởng thành và mặc định `U_i=0`.

### 3.1. Không dùng số lần dùng làm tử số của một tỷ lệ user

Một user dùng 15 lần vẫn chỉ đóng góp **1** trong mẫu tử số “user đã dùng”. Để đo cường độ, định nghĩa:

\[
\text{Actions per access holder}
=
\frac{\text{tổng meaningful actions hợp lệ của cohort}}
{\text{tổng access holders trong cohort}}.
\]

Đại lượng này có thể **lớn hơn 1**, không phải tỷ lệ xác suất 0–100%. Một số event có thể bị phát lại khi retry, nên cần tính **action nghiệp vụ duy nhất** hoặc công thức riêng cho event delivery.

### 3.2. Không nhầm reach với use

Có thể báo đồng thời:

\[
\text{Access coverage}
=
\frac{\#\text{người có quyền}}
{\#\text{người thuộc quần thể chính sách}},
\]

\[
\text{Use among access}
=
\frac{\#\text{người dùng thành công}}
{\#\text{người có quyền}},
\]

\[
\text{Use among all registered}
=
\frac{\#\text{người dùng thành công}}
{\#\text{người đăng ký}}.
\]

Ba chỉ số đều có thể hữu ích, nhưng phục vụ ba câu hỏi khác nhau: **rollout reach**, **feature uptake** và **tổng độ phủ sản phẩm**. Gọi cả ba chung là “adoption” khiến nhóm dễ ra quyết định sai.

### 3.3. Chỉ lấy người exposed có làm use rate tốt hơn không?

\[
\text{Use among exposed}
=
\frac{\#\text{user exposed và dùng}}
{\#\text{user exposed}}.
\]

Đây có thể là một **chỉ số chẩn đoán funnel**, nhưng không thay \(\text{Use among access}\) khi câu hỏi là khả năng uptake của toàn bộ người đã được cấp quyền. Exposure có thể phụ thuộc cách người dùng truy cập, thiết bị, mức hoạt động và tác động của thiết kế sau khi được cấp quyền. Đặc biệt trong A/B test, lọc người **đã nhìn thấy** có thể tạo **selection bias** sau randomization.

## 4. Ví dụ số học xuyên suốt: vì sao 26,7% khác 40%?

Giả sử vào mốc cohort \(T_0\), sản phẩm có **12.000 user đăng ký**. Trong số đó, **8.000 user đã được cấp và có thể dùng Lưu tìm kiếm**, còn **4.000 chưa có quyền** theo policy/rollout. Cohort 8.000 đã đủ 7 ngày kể từ \(T_0\), nguồn server ghi outcome đầy đủ.

| Trạng thái tại mốc và sau 7 ngày | Số user giả định | Quan hệ với cohort |
| --- | ---: | --- |
| Tất cả user đăng ký | **12.000** | Tập lớn hơn quần thể access |
| **User có quyền truy cập khả dụng tại \(T_0\)** | **8.000** | Mẫu số của 7-day use rate |
| User chưa có quyền tại \(T_0\) | **4.000** | Không tính là “không dùng dù có quyền” |
| User được hiển thị entry point ít nhất một lần | **5.600** | Chỉ số exposure/discovery |
| User mở giao diện Lưu tìm kiếm | **4.800** | Chỉ số hành động đầu phễu |
| **User tạo ≥1 saved search thành công** | **3.200** | Tử số meaningful use |
| User tạo/thực hiện meaningful action ở ≥2 dịp riêng | **2.000** | Nhóm repeat use, nằm trong 3.200 |

Giả định để phép phân tích funnel đơn giản: 3.200 user meaningful đều thuộc nhóm 4.800 mở giao diện, và nhóm mở giao diện đều thuộc nhóm 5.600 được hiển thị entry point. Trong sản phẩm thật, người dùng có thể dùng tính năng qua API/shortcut và không đi qua các bước ấy; cần kiểm tra tính bao phủ của event funnel.

### 4.1. Tỷ lệ đúng theo câu hỏi “trong nhóm có quyền”

\[
p_{\mathrm{use\mid access}}
=
\frac{3.200}{8.000}
=\boxed{40\%}.
\]

**Diễn giải:** Trong cohort gồm những người đã có quyền và đủ thời gian quan sát, **40%** tạo ít nhất một tìm kiếm lưu thành công trong bảy ngày. Điều này **không nói** 40% toàn bộ user đã đăng ký dùng tính năng.

### 4.2. Vì sao dùng toàn bộ user cho mẫu số cho ra kết luận khác?

\[
p_{\mathrm{use\mid registered}}
=
\frac{3.200}{12.000}
\approx\boxed{26{,}67\%}.
\]

Con số này hữu ích nếu muốn mô tả **độ phủ tính năng trên toàn bộ người dùng đăng ký**, nhưng không đo **uptake among access holders**. Có **4.000 người chưa có quyền**, nên dùng con số 26,67% để phê phán “người có quyền không chịu dùng” sẽ gây hiểu nhầm.

### 4.3. Phân tách rollout và uptake

\[
p_{\mathrm{access\mid registered}}
=\frac{8.000}{12.000}
=\boxed{66{,}67\%}.
\]

Trong ví dụ với giả định mọi người dùng thành công đều đã có quyền:

\[
\underbrace{\frac{3.200}{12.000}}_{\text{use/register}}
=
\underbrace{\frac{8.000}{12.000}}_{\text{access/register}}
\times
\underbrace{\frac{3.200}{8.000}}_{\text{use/access}}
\approx 0{,}2667.
\]

Vậy tỷ lệ phủ toàn sản phẩm có thể tăng chỉ vì **nhiều người được cấp quyền hơn**, dù tỷ lệ sử dụng trong nhóm có quyền không thay đổi. Cần báo **hai thành phần**, không chỉ một tỷ lệ chung.

### 4.4. “Use among exposed” và repeat rate

Theo giả định funnel:

\[
p_{\mathrm{use\mid exposed}}
=
\frac{3.200}{5.600}
\approx\boxed{57{,}14\%}.
\]

Nếu báo 57,14% mà không ghi **among exposed**, người đọc có thể tưởng adoption của toàn bộ người có quyền đã cao hơn mức 40%.

Repeat-user rate giữa người đã dùng:

\[
p_{\mathrm{repeat\mid used}}
=
\frac{2.000}{3.200}
=\boxed{62{,}5\%}.
\]

Repeat-user rate giữa mọi access holders:

\[
p_{\mathrm{repeat\mid access}}
=
\frac{2.000}{8.000}
=\boxed{25\%}.
\]

Cùng con số 2.000 nhưng mẫu số thay đổi làm ý nghĩa khác. “62,5% người đã dùng quay lại dùng” **không tương đương** “62,5% người có quyền quay lại”.

## 5. Phân khúc theo plan: mẫu số phải có cùng quyền thực sự

Giả sử trong 8.000 access holders ở phần 4:

| Plan đã được ghi trước mốc cohort | User có quyền | User dùng thành công trong 7d | 7-day use rate |
| --- | ---: | ---: | ---: |
| **Pro** | **4.000** | **1.200** | **30%** |
| **Business** | **3.000** | **1.500** | **50%** |
| **Enterprise** | **1.000** | **500** | **50%** |
| **Tổng** | **8.000** | **3.200** | **40%** |

Tỷ lệ gộp:

\[
\frac{1.200+1.500+500}{4.000+3.000+1.000}
=\frac{3.200}{8.000}=\boxed{40\%}.
\]

Trung bình không trọng số của ba tỷ lệ:

\[
(30\%+50\%+50\%)/3\approx\boxed{43{,}33\%}.
\]

**43,33% là trung bình của ba nhóm plan với trọng số bằng nhau**, không phải tỷ lệ user có quyền đã dùng. Muốn tính adoption của **toàn cohort**, phải gộp đúng tử số và mẫu số hoặc dùng trọng số phù hợp với quần thể đích.

### 5.1. Không tự gọi Business “hiệu quả gấp đôi” Pro

50% so 30% là chênh **+20 điểm phần trăm**, hay Business có use rate **1,67 lần Pro** theo tỷ số tỷ lệ quan sát. Nhưng hai nhóm có thể khác nhau về mục tiêu, mức độ phù hợp tính năng, quy mô tổ chức, nhu cầu lưu tìm kiếm và thời gian tham gia. Đây là **so sánh mô tả**, không tự chứng minh gói Business **gây ra** tỷ lệ sử dụng cao hơn.

### 5.2. Plan có thể không bảo đảm cùng tính năng khả dụng

Một số hệ thống bật feature theo **plan × region × app version × role × workspace × flag**. Nếu plan Enterprise mặc định có quyền nhưng một số user bị tắt bởi kill switch hoặc chỉ admin được sử dụng, **không** tính mọi Enterprise user là access holder chỉ vì họ có gói Enterprise. Cần kiểm tra **quyền effective**, không chỉ policy ở mức gói.

**Quyền đã có tại thời điểm cohort** là điều kiện phân tích; việc nâng cấp plan sau khi dùng feature có thể là **hệ quả** của hành vi, nên phân loại nhóm theo plan hiện tại để so hiệu ứng lịch sử có thể tạo sai lệch thời gian.

## 6. Khi quyền thay đổi theo thời gian: snapshot, cohort và risk set

Có hai cách định nghĩa phổ biến, phục vụ câu hỏi khác nhau.

**Static baseline cohort:** Chọn user có access tại \(T_0\), theo dõi **7 ngày kế tiếp**. Người được cấp quyền ở ngày \(T_0+3\) **không thuộc cohort gốc**, dù có thể dùng tính năng trong ba ngày sau đó. Đây là cách bài toán phần 4 được định nghĩa.

**Rolling grant cohorts:** Mỗi user bước vào cohort từ **lần có quyền hợp lệ**. Cửa sổ của user \(i\) là:

\[
W_i=[t_i^{grant},\ t_i^{grant}+7\text{ ngày}).
\]

Với rolling cohorts, “7-day use rate” đo khả năng sử dụng trong **bảy ngày đầu kể từ lần được cấp quyền**, thay vì sau một ngày mốc chung của toàn sản phẩm.

### 6.1. Khi nào quyền đã thực sự bắt đầu?

Nếu feature flag được bật ngày 1 nhưng app build cần tới ngày 3 mới có tính năng, định nghĩa access cần rõ:

- **Entitlement effective**: service cho phép user gọi tính năng từ ngày 1.
- **Feature actually available**: user có thể thực hiện hành động từ ngày 3.
- **Exposure first viewed**: user nhìn thấy entry point vào ngày 5.

Để đo **use within seven days of real access**, có thể chọn mốc quyền thực sự khả dụng, với điều kiện mốc đó được quan sát từ **cấu hình/hệ thống quyền**, không từ outcome người dùng. Không tự thay `grant_at` bằng `first_use_at`: lấy ngày dùng đầu tiên làm ngày bắt đầu sẽ khiến **mọi người đã dùng có thành công ở thời điểm 0** và tỷ lệ méo.

### 6.2. Thu hồi quyền trong cửa sổ đo

Giả sử user được cấp quyền ngày 1 và bị thu hồi ngày 3. Phải chọn chính sách trước khi tính:

1. **Grant-cohort intent-to-offer:** Giữ user trong cohort đã cấp quyền, đo có use trong bảy ngày đầu. Chỉ số này phản ánh **chính sách cấp quyền ban đầu**, kể cả người bị thu hồi sớm; cần báo revoke rates.
2. **Use while access active:** Chỉ xét action trong các khoảng quyền có hiệu lực; có thể đo **user-days có quyền** và cường độ sử dụng theo thời gian được phép, nhưng đó là **đơn vị/estimand khác**.
3. **Minimum access duration policy:** Chỉ phân tích những người có quyền tối thiểu \(d\) ngày nếu chính sách này được xác định trước độc lập với outcome. Nếu quyền bị thu hồi **do hành vi sau grant**, việc lọc có thể gây **selection bias**.

**Không tự loại người bị thu hồi khỏi mẫu số sau khi thấy họ không dùng** để đẩy tỷ lệ tăng. Báo cáo nên có tỷ lệ bị thu hồi/chặn và lý do, tránh che thất bại triển khai sau grant.

### 6.3. Người chưa đủ thời gian quan sát

Nếu phân tích vào ngày 10 và user được cấp quyền ngày 8, họ **chưa có đủ bảy ngày**. Không coi việc chưa sử dụng sau hai ngày là thất bại của 7-day use rate.

Có thể dùng:
- **Matured cohort:** Chỉ phân tích user được cấp quyền đủ sớm để quan sát đầy đủ horizon + ingest grace.
- **Time-to-first-use:** Mô hình survival với **right censoring**, nếu mục tiêu và giả định phù hợp, thay vì ép outcome chưa trưởng thành thành 0.
- **Shorter-horizon rate:** Báo riêng use within 24h/48h; không trộn với 7d mà giữ tên cũ.

**Snapshot cùng ngày chốt** cần áp dụng cho mọi nhánh, plan và cohort. Dữ liệu log đến muộn có thể khiến cohort mới trông kém giả so cohort cũ nếu không có ingestion grace.


## 7. Ví dụ cohort quyền mới: vì sao trung bình ba tuần không bằng tỷ lệ gộp

Đây là **bộ dữ liệu minh họa độc lập** với cohort 8.000 người ở phần 4. Tính năng được cấp quyền theo ba tuần. Mỗi user xuất hiện trong **một grant cohort** (lần cấp quyền hợp lệ đầu tiên trong kỳ) và được theo dõi **đủ bảy ngày kể từ grant**:

| Tuần cấp quyền | User mới được cấp quyền | User dùng thành công trong 7 ngày | 7-day use rate |
| --- | ---: | ---: | ---: |
| **W1** | **500** | **300** | **60%** |
| **W2** | **1.500** | **600** | **40%** |
| **W3** | **3.000** | **900** | **30%** |
| **Tổng** | **5.000** | **1.800** | **36%** |

Tỷ lệ gộp theo đúng user:

\[
p_{\mathrm{all}}=\frac{300+600+900}{500+1.500+3.000}
=\frac{1.800}{5.000}
=\boxed{36\%}.
\]

Trung bình không trọng số ba tỷ lệ:

\[
\frac{60+40+30}{3}
=\boxed{43{,}33\%}.
\]

**36% đo tỷ lệ trong tất cả 5.000 người mới có quyền.** **43,33% đo tỷ lệ trung bình của ba tuần khi mỗi tuần có trọng số bằng nhau**. Nếu câu hỏi là “trong tất cả người được cấp quyền”, không dùng 43,33%.

### 7.1. Vì sao đường use rate theo tuần giảm?

Có thể có nhiều lời giải thích cạnh tranh:

- W1 được cấp quyền cho **nhóm chủ động yêu cầu dùng** trước khi rollout rộng (selection).
- W2/W3 có nhiều user mới với nhu cầu thấp hơn.
- UI, hướng dẫn, marketing hoặc điều kiện sử dụng thay đổi theo lịch.
- Tính năng B có novelty ở nhóm đầu, nhưng **bảng này không đo cùng user qua nhiều tuần** nên không tự chứng minh novelty giảm.
- Tracking/permission snapshot khác giữa tuần, hoặc W3 chưa đủ 7 ngày thật.
- Dao động lấy mẫu, đặc biệt khi W1 chỉ 500 user.

Nếu muốn tách **cohort composition** khỏi xu hướng, phân tích theo các biến tiền grant như nhu cầu, plan, khu vực và nguồn tiếp cận; báo tỷ lệ theo cohort cùng cơ cấu tham chiếu nếu cần. Chuẩn hóa nhóm đã được chọn **sau use** không giải quyết câu hỏi này.

### 7.2. Hai loại “weekly feature use” rất khác

- **W1 grant cohort 7d rate**: 300/500 người được cấp quyền W1 có dùng trong **bảy ngày đầu sau grant**.
- **Calendar-week feature-active among current access**: Bao nhiêu user **đang có quyền trong tuần W1** đã dùng ít nhất một lần **trong tuần lịch W1**.

Chỉ số thứ hai có thể gồm user được cấp quyền từ trước, có độ dài quyền và mức quen tính năng khác nhau. Không được nối hai đường hoặc lấy chung mẫu số rồi gọi cùng “weekly adoption”.

## 8. Đơn vị đo: user, account, workspace, seat hay tổ chức?

Tính năng có thể được bật theo **tài khoản, nhóm, workspace, tổ chức hoặc subscription**. Đếm sai đơn vị làm feature use rate sai ngay cả khi event không hỏng.

| Cấp quyền | Câu hỏi cần đo | Đơn vị mẫu số phù hợp |
| --- | --- | --- |
| **User-level** | Người có quyền đã dùng? | `user_id` |
| **Workspace-level** | Bao nhiêu workspace được cấp quyền có ít nhất một người dùng? | `workspace_id` |
| **User-seat-level** | Bao nhiêu seat được cấp và dùng? | `workspace_id × user_id` hoặc seat ID ổn định |
| **Organization-level** | Bao nhiêu tổ chức dùng tính năng ít nhất một lần? | `organization_id` |
| **Device-level availability** | Bao nhiêu thiết bị có build khả dụng và dùng? | Device ID, nếu đây thật sự là quyết định |
| **Session-level reach** | Bao nhiêu phiên có dùng? | Session ID; không thay user-level adoption |

Ví dụ: một tổ chức có 50 người có quyền, nhưng chỉ một admin dùng tính năng. Khi đó có thể:
- **Organization adoption = 1/1 = 100%**.
- **User adoption = 1/50 = 2%**.

Hai tỷ lệ này đều có thể đúng, nhưng trả lời hai câu hỏi rất khác. Báo “100% user adoption” từ 1/1 tổ chức là sai.

### 8.1. User có nhiều workspace

Một user có thể dùng tính năng ở workspace A nhưng không có quyền ở workspace B. Nếu event chỉ chứa `user_id` mà không có `workspace_id`, khó gán use vào **đúng quyền**. Khi đó:
- Nguồn entitlement nên giữ khóa `(user_id, workspace_id, feature_key)` nếu đó là grain thật.
- Event nghiệp vụ nên có workspace/tenant để đối soát đúng scope.
- Các phép JOIN theo user_id đơn lẻ có thể **nhân dòng hoặc gán nhầm quyền**.
- Không dùng một `COUNT(DISTINCT user_id)` để trả lời use rate ở mức seat khi người thuộc nhiều workspace.

### 8.2. Feature flags và chính sách truy cập lồng nhau

Một quyền sử dụng thực tế có thể cần **subscription active**, **role allowed**, **feature flag on**, **supported app version**, **region allowed** và **không bị kill switch**. Nên định nghĩa effective access như một điều kiện logic dựa trên nguồn chuẩn:

\[
\text{effective\_access}_i(t)
=
\text{entitled}_i(t)\land
\text{role\_allowed}_i(t)\land
\text{flag\_enabled}_i(t)\land
\text{supported}_i(t).
\]

Trong một số thiết kế, app version là điều kiện khả dụng nhưng **phiên bản đã cài** lại phụ thuộc lựa chọn sau grant; cần cân nhắc câu hỏi đang đo **entitlement** hay **cơ hội thực tế**. Đừng tự lọc người không nâng cấp app rồi kết luận người được quyền dùng tích cực hơn, vì bỏ nhóm này có thể che trở ngại adoption.

### 8.3. Access service không có lịch sử đầy đủ

Một bảng `current_permissions` chỉ cho biết trạng thái **hôm nay**, không cho biết ai có quyền **ngày 1**. Nếu tính cohort lịch sử từ quyền hiện tại, người bị revoke hoặc vừa được grant sẽ bị phân loại sai.

Nên dùng **historical entitlement log** hoặc snapshot theo ngày đủ tin cậy, có `valid_from`, `valid_to` hoặc grant/revoke event. Nếu nguồn lịch sử không khôi phục được, báo giới hạn; không giả định quyền hiện tại áp dụng cho toàn bộ quá khứ.

## 9. Event contract: khi nào gọi là “đã dùng” tính năng?

Ví dụ “Lưu tìm kiếm” có thể phát các event:

| Event name minh họa | Khi nào ghi? | Có tính là meaningful use? |
| --- | --- | --- |
| `saved_search_entry_viewed` | Nút/tấm giới thiệu được render và có thể nhìn thấy | **Không** |
| `saved_search_opened` | Mở dialog/chức năng | **Không**; chỉ attempt/explore |
| `saved_search_create_clicked` | Nhấn nút lưu | **Không** nếu server chưa xác nhận |
| `saved_search_creation_failed` | Server từ chối hoặc lỗi xác thực | **Không**, nhưng quan trọng cho guardrail |
| **`saved_search_created`** | Server commit một saved search hợp lệ | **Có** theo contract trong bài |
| `saved_search_applied` | User dùng lại saved search để lọc tài sản | Có thể là metric **repeat/engagement khác** |
| `saved_search_deleted` | User xóa saved search | Không phải use thành công mới; có thể là guardrail |

Không tự đặt mọi sự kiện mở dialog bằng với use. Người dùng có thể nhấp nhưng không hoàn tất lưu vì lỗi hoặc không thấy lợi ích.

### 9.1. Các trường event tối thiểu

~~~json
{
  "event_name": "saved_search_created",
  "schema_version": 1,
  "event_id": "evt_demo_001",
  "saved_search_id": "ss_demo_001",
  "user_id": "user_demo_001",
  "workspace_id": "workspace_demo_01",
  "feature_key": "saved_search",
  "occurred_at": "2026-12-02T09:00:00Z",
  "ingested_at": "2026-12-02T09:00:02Z",
  "result": "accepted"
}
~~~

Tất cả giá trị là **ID giả**. Nguồn server có thể định nghĩa saved search tạo thành công bằng một bản ghi `saved_search_id` duy nhất. Nếu collector retry và gửi cùng event nhiều lần, **use rate ở grain user** vẫn chỉ đếm user một lần, còn **actions/user** cần dedup theo business `saved_search_id` thích hợp. Không dùng mỗi `event_id` khi resend có thể sinh ID mới.

### 9.2. Điều kiện một event được đưa vào tử số

Một meaningful use hợp lệ cần đồng thời:
1. Event name và schema đúng phiên bản.
2. `result="accepted"` hoặc status server tương đương.
3. User và workspace/tenant đối soát được với nguồn quyền.
4. Event time nằm trong `[grant_at, grant_at+7d)`.
5. Business key không phải bản gửi trùng của cùng hành động.
6. Không phải test/bot hoặc sự kiện bị loại theo policy đã chốt.
7. Nguồn outcome đủ trưởng thành và không có missing tracking làm thiên lệch.

Nếu người dùng có event **khi không có quyền**, không cứ thế đưa vào tử số feature-use-rate. Đây là **data-quality hoặc access-control anomaly cần điều tra**: có thể log entitlement thiếu, event bị gắn sai ID, hoặc bug kiểm soát truy cập.

## 10. Kiểm tra dữ liệu: không để mẫu số bị tạo từ event dùng

Một nguồn sai phổ biến là truy vấn:

~~~sql
-- SAI cho use rate among access holders:
SELECT COUNT(DISTINCT user_id)
FROM feature_events
WHERE event_name = 'saved_search_created';
~~~

Đây chỉ cho biết **số user có use event**, không có **mẫu số user có quyền nhưng không dùng**. Nếu sau đó INNER JOIN entitlement với event rồi lấy `COUNT(DISTINCT user_id)` làm mẫu số, mọi user trong mẫu đã dùng và tỷ lệ có thể mặc nhiên đạt 100%.

### 10.1. Mẫu số chuẩn cần đến từ bảng cấp quyền độc lập với outcome

Trình tự xây dataset:

1. **Chốt quần thể**: user có quyền từ entitlement/feature flag source.
2. **Chốt mốc quyền** và horizon theo cohort.
3. **Kiểm tra maturity** của cửa sổ outcome cho mỗi người.
4. Tạo một bảng **một dòng mỗi user được cấp quyền** (hoặc đúng grain của sản phẩm).
5. **LEFT JOIN** các meaningful events thuộc đúng cửa sổ và nguồn xác nhận.
6. Gộp thành cờ `used_7d ∈ {0,1}` cho từng user; không đếm hàng join.
7. Báo số user trong cohort, user dùng và tỷ lệ, kèm tình trạng missing/unknown.

Sơ đồ:

~~~text
Access entitlement cohort
user_id  grant_at  eligible  mature
      |
      | LEFT JOIN / EXISTS
      v
Meaningful successful use events
user_id  saved_search_id  occurred_at
      |
      v
One row per eligible access holder
user_id  used_7d
u01      1
u02      0
u03      0
...
      |
      v
SUM(used_7d) / COUNT(access holders)
~~~

### 10.2. Bốn loại 0 dễ bị gộp sai

- **True zero:** User có quyền và nguồn xác minh không có hành động thành công trong cửa sổ.
- **No exposure:** User có quyền nhưng chưa thấy entry point; đây có thể là lý do không dùng, vẫn thuộc mẫu số use among access.
- **Not mature:** User chưa đủ bảy ngày; **không được ép 0** khi tính 7-day conversion trưởng thành.
- **Unknown/missing tracking:** Sự kiện có thể đã xảy ra nhưng chưa được ghi hoặc source-of-truth không sẵn; **không mặc định 0**.

Một thứ năm: **No access**. Đây không phải 0 trong chỉ số **among access**, mà là **ngoài mẫu số**. Trong phân tích toàn bộ registered users, cần phân loại nhóm này riêng để hiểu rollout coverage.

### 10.3. QA theo cohort và phân khúc

| Kiểm tra | Kỳ vọng | Nguy cơ khi không đạt |
| --- | --- | --- |
| **Unique access IDs** | Một dòng/grain hợp lệ cho user/feature/cohort | Duplicate entitlement nhân mẫu số |
| **Grant timestamp** | UTC, xuất phát nguồn permission chuẩn | Sai cửa sổ đo |
| **Feature key** | Không trộn hai tính năng khác nhau | Tử số của feature khác |
| **Privilege parity** | Permission thực tế đúng role/workspace/flag | Người không thể dùng bị tính là không dùng |
| **Event validation** | Chỉ accepted meaningful use | Click/failed submit bị coi là dùng |
| **Action dedup** | Một business action không bị nhân bởi retry | Actions/user tăng giả |
| **Identity mapping** | User use event khớp user access | Sử dụng khi không có quyền |
| **Maturity** | Có đủ 7 ngày + ingestion grace | Người mới grant bị coi thất bại |
| **Time/window** | `[start,end)`, timezone nhất quán | Event ở ranh bị tính sai |
| **NULL policy** | Missing/unknown được ghi riêng | Tỷ lệ bị méo theo nhóm |
| **Segment baseline** | Plan/region/role tính ở mốc grant | Bị phân nhóm bởi hành vi sau use |
| **Outlier/automation** | Loại bot/test theo chính sách có chứng cứ | Tỷ lệ tăng do tự động hóa |
| **Source-of-truth** | Server action/permission được đối soát | Client logs mất/nhân trùng |
| **Reproduce report** | Có query version, snapshot, as-of | Kết quả thay mỗi lần chạy |

Nếu thấy **used users > access holders**, có lỗi grain hoặc window. Nhưng kể cả khi tỷ lệ 0–100%, vẫn có thể sai vì cùng lúc **thiếu nhiều user không dùng** và thêm nhiều event sai.

## 11. Fixture tự chứa: có quyền, chưa đủ cửa sổ và event bất thường

Đây là **một bộ dữ liệu giả định độc lập** với cohort 8.000 và rolling cohort 5.000 ở phần 4–7. Dùng nó để thực hành SQL/Python/R và kiểm tra **một dòng trên mỗi user có quyền**.

- Thời điểm phân tích: **`as_of = 2026-12-10T00:00:00Z`**.
- Horizon: **7 ngày** kể từ `grant_at`.
- Ingestion grace: **1 ngày**.
- Cohort chỉ gồm user đã đủ **7 ngày + 1 ngày grace**.
- Trong fixture này không có revoke trong cửa sổ và mọi quyền được giả định khả dụng.
- Meaningful action: server accepted `saved_search_created`.
- Quyền của user `u09` **không có**; event của họ được đặt vào fixture làm **anomaly**, không tính là successful adoption trong cohort.
- User `u10` được grant muộn, **chưa trưởng thành**, không tính là 0.

### 11.1. Entitlement records giả định

| user_id | plan | grant_at (UTC) | Trạng thái tại as_of |
| --- | --- | --- | --- |
| u01 | Pro | 2026-12-01 00:00 | Mature |
| u02 | Pro | 2026-12-01 00:00 | Mature |
| u03 | Pro | 2026-12-01 00:00 | Mature |
| u04 | Pro | 2026-12-01 00:00 | Mature |
| u05 | Business | 2026-12-01 00:00 | Mature |
| u06 | Business | 2026-12-01 00:00 | Mature |
| u07 | Enterprise | 2026-12-01 00:00 | Mature |
| u08 | Enterprise | 2026-12-01 00:00 | Mature |
| **u09** | Basic | **Không được grant** | **No access** |
| **u10** | Pro | **2026-12-05 00:00** | **Not mature** |

### 11.2. Raw events đã tạo sẵn cho bài tập

| event_id | user_id | event_name | saved_search_id | occurred_at (UTC) | result |
| --- | --- | --- | --- | --- | --- |
| ev01 | u01 | saved_search_created | ss01 | 2026-12-02 | accepted |
| ev02 | u02 | saved_search_entry_viewed | — | 2026-12-02 | rendered |
| ev03 | u05 | saved_search_created | ss05 | 2026-12-03 | accepted |
| **ev04** | u05 | **saved_search_created** | **ss05** | 2026-12-03 | accepted |
| ev05 | u06 | saved_search_created | ss06 | 2026-12-05 | accepted |
| ev06 | u07 | saved_search_created | ss07 | 2026-12-07 | accepted |
| **ev07** | **u09** | **saved_search_created** | **ss09** | 2026-12-02 | accepted |
| ev08 | **u10** | saved_search_created | ss10 | 2026-12-06 | accepted |

Ở đây `ev04` là **bản phát lặp của cùng business action `ss05`**, không phải user mới. `ev07` là use event **không có entitlement được ghi**, cần điều tra thay vì giả vờ thuộc mẫu số. `ev08` của user có quyền nhưng **chưa đủ thời gian quan sát**, không tính vào 7-day use rate **của cohort mature** ở snapshot này.

### 11.3. Kết quả mong đợi

Tập quyền đã trưởng thành: **u01–u08**, tổng **8** user.

Tập meaningful use thuộc cohort: **u01, u05, u06, u07**, tổng **4** user, dù u05 có hai raw rows cùng `ss05`.

\[
\text{Use rate among mature access holders}
=\frac{4}{8}=\boxed{50\%}.
\]

Theo plan:
- **Pro:** 1/4 = **25%**.
- **Business:** 2/2 = **100%**.
- **Enterprise:** 1/2 = **50%**.

Không khẳng định Business luôn tốt nhất vì mẫu chỉ **2 người**. Trong các nguồn thật, phải báo n/CI hoặc độ bất định phù hợp và kiểm tra khác biệt về nhu cầu/plan.

**Cảnh báo dữ liệu:** Có **một raw event duplicate** cho `ss05` và **một event từ user chưa có quyền** `u09`. Hai cảnh báo này không làm thay đổi đáp án 4/8 trong fixture khi nguồn/chính sách đã được xác minh, nhưng ở production cần xác minh access-control và tracking.


## 12. SQL PostgreSQL: đo 7-day use rate từ nguồn quyền, không từ event

Ví dụ này chạy trên **fixture của phần 11** và dùng cú pháp PostgreSQL. Toàn bộ số liệu được khai báo trong các CTE `VALUES`, không truy cập bảng thật. Trong bộ dữ liệu nguồn thực tế, thay CTE bằng quan hệ entitlement và canonical action với **cùng granularity và mốc thời gian**.

~~~sql
WITH
access_grants(user_id, plan, grant_at_text) AS (
    VALUES
    ('u01', 'Pro',        '2026-12-01 00:00:00+00'),
    ('u02', 'Pro',        '2026-12-01 00:00:00+00'),
    ('u03', 'Pro',        '2026-12-01 00:00:00+00'),
    ('u04', 'Pro',        '2026-12-01 00:00:00+00'),
    ('u05', 'Business',   '2026-12-01 00:00:00+00'),
    ('u06', 'Business',   '2026-12-01 00:00:00+00'),
    ('u07', 'Enterprise', '2026-12-01 00:00:00+00'),
    ('u08', 'Enterprise', '2026-12-01 00:00:00+00'),
    -- u09 không có quyền trong nguồn entitlement.
    ('u10', 'Pro',        '2026-12-05 00:00:00+00')
),
feature_events(
    event_id, user_id, event_name, saved_search_id,
    occurred_at_text, result
) AS (
    VALUES
    ('ev01', 'u01', 'saved_search_created',      'ss01',
      '2026-12-02 09:00:00+00', 'accepted'),
    ('ev02', 'u02', 'saved_search_entry_viewed', NULL,
      '2026-12-02 09:00:00+00', 'rendered'),
    ('ev03', 'u05', 'saved_search_created',      'ss05',
      '2026-12-03 09:00:00+00', 'accepted'),
    ('ev04', 'u05', 'saved_search_created',      'ss05',
      '2026-12-03 09:00:00+00', 'accepted'),  -- retry delivery
    ('ev05', 'u06', 'saved_search_created',      'ss06',
      '2026-12-05 09:00:00+00', 'accepted'),
    ('ev06', 'u07', 'saved_search_created',      'ss07',
      '2026-12-07 09:00:00+00', 'accepted'),
    ('ev07', 'u09', 'saved_search_created',      'ss09',
      '2026-12-02 09:00:00+00', 'accepted'),  -- no access: QA
    ('ev08', 'u10', 'saved_search_created',      'ss10',
      '2026-12-06 09:00:00+00', 'accepted')   -- cohort immature
),
access_cohort AS (
    SELECT
        user_id,
        plan,
        grant_at_text::timestamptz AS grant_at
    FROM access_grants
    WHERE grant_at_text::timestamptz
          + INTERVAL '8 days'
          <= TIMESTAMPTZ '2026-12-10 00:00:00+00'
),
used_users AS (
    SELECT DISTINCT c.user_id
    FROM access_cohort c
    JOIN feature_events e ON e.user_id = c.user_id
    WHERE e.event_name = 'saved_search_created'
      AND e.result = 'accepted'
      AND e.occurred_at_text::timestamptz >= c.grant_at
      AND e.occurred_at_text::timestamptz
          < c.grant_at + INTERVAL '7 days'
)
SELECT
    COALESCE(c.plan, 'ALL') AS plan,
    COUNT(*) AS access_users,
    SUM(CASE WHEN u.user_id IS NOT NULL THEN 1 ELSE 0 END)
      AS used_users,
    AVG(CASE WHEN u.user_id IS NOT NULL THEN 1.0 ELSE 0.0 END)
      AS use_rate
FROM access_cohort c
LEFT JOIN used_users u ON u.user_id = c.user_id
GROUP BY GROUPING SETS ((c.plan), ())
ORDER BY GROUPING(c.plan), c.plan;
~~~

Kết quả kỳ vọng:

| plan | access_users | used_users | use_rate |
| --- | ---: | ---: | ---: |
| Business | 2 | 2 | 1,00 |
| Enterprise | 2 | 1 | 0,50 |
| Pro | 4 | 1 | 0,25 |
| **ALL** | **8** | **4** | **0,50** |

### 12.1. Những điểm SQL cố ý bảo vệ

- **`access_grants` là nguồn mẫu số**, không dùng `feature_events` để xác định ai có quyền.
- `u10` **có grant**, nhưng không đủ 8 ngày gồm horizon + grace tại `as_of` nên không vào cohort trưởng thành.
- `u09` có raw event nhưng **không có grant**, nên không thể tự xuất hiện trong mẫu số; event này phải được báo thành **QA anomaly** ngoài KPI.
- CTE `used_users` dùng `SELECT DISTINCT c.user_id`, nên duplicate `ss05` của u05 **không nhân tử số user-level**.
- `LEFT JOIN` giữ cả u02/u03/u04/u08 không dùng tính năng.
- `GROUPING SETS` xuất tỷ lệ theo plan và đúng **tổng số user**, không lấy trung bình 25%, 100%, 50%.
- Cửa sổ `[grant_at, grant_at + 7 days)` loại event đúng ranh cuối, nhất quán với metric contract.

### 12.2. Truy vấn bổ sung cho phát hiện event không có quyền

Trong dữ liệu thật, sau khi xây bảng entitlement historical chuẩn hóa:

~~~sql
-- Pseudocode SQL: thay đúng tên bảng/khóa/permission history.
SELECT
    e.user_id,
    e.saved_search_id,
    e.occurred_at
FROM canonical_saved_search_events e
LEFT JOIN effective_feature_access_history a
  ON a.user_id = e.user_id
 AND a.feature_key = 'saved_search'
 AND a.valid_from <= e.occurred_at
 AND (a.valid_to IS NULL OR e.occurred_at < a.valid_to)
WHERE e.result = 'accepted'
  AND a.user_id IS NULL;
~~~

Đây là **khung chẩn đoán**, không truy cập nguồn thật. Với hệ thống dùng workspace/tenant, JOIN phải bao gồm khóa đó. Kết quả “event không khớp quyền” có thể do **mất lịch sử entitlement**, **sai timestamp**, **identity mapping** hoặc bug kiểm soát truy cập; không kết luận vi phạm quyền từ một phép LEFT JOIN chưa QA.

### 12.3. Vì sao không chỉ dùng query đếm event theo ngày?

Một báo cáo `COUNT(DISTINCT user_id)` theo ngày từ event cho biết **những người đã dùng trong ngày**. Nó không biết bao nhiêu người **có quyền nhưng không dùng**, ai được cấp quyền giữa ngày, và kết quả bảy ngày của user mới được grant. Hai thông tin này phải đến từ **access history** và **cohort logic**, không tự xuất hiện từ log use.

## 13. Python pandas: tạo cohort trưởng thành và dùng đúng cờ user-level

Đoạn mã dùng **Python 3, pandas** và fixture độc lập phần 11, không gọi API hoặc database. Nó kiểm tra: quyền trưởng thành, meaningful event, retry duplicate, user không có quyền và tỷ lệ theo plan.

~~~python
import pandas as pd


# Historical entitlement: mỗi user trong fixture được grant một lần.
grants = pd.DataFrame([
    ("u01", "Pro",        "2026-12-01T00:00:00Z"),
    ("u02", "Pro",        "2026-12-01T00:00:00Z"),
    ("u03", "Pro",        "2026-12-01T00:00:00Z"),
    ("u04", "Pro",        "2026-12-01T00:00:00Z"),
    ("u05", "Business",   "2026-12-01T00:00:00Z"),
    ("u06", "Business",   "2026-12-01T00:00:00Z"),
    ("u07", "Enterprise", "2026-12-01T00:00:00Z"),
    ("u08", "Enterprise", "2026-12-01T00:00:00Z"),
    ("u10", "Pro",        "2026-12-05T00:00:00Z"),
], columns=["user_id", "plan", "grant_at"])

grants["grant_at"] = pd.to_datetime(
    grants["grant_at"], utc=True
)

events = pd.DataFrame([
    ("ev01", "u01", "saved_search_created",      "ss01",
     "2026-12-02T09:00:00Z", "accepted"),
    ("ev02", "u02", "saved_search_entry_viewed", None,
     "2026-12-02T09:00:00Z", "rendered"),
    ("ev03", "u05", "saved_search_created",      "ss05",
     "2026-12-03T09:00:00Z", "accepted"),
    ("ev04", "u05", "saved_search_created",      "ss05",
     "2026-12-03T09:00:00Z", "accepted"),  # retry duplicate
    ("ev05", "u06", "saved_search_created",      "ss06",
     "2026-12-05T09:00:00Z", "accepted"),
    ("ev06", "u07", "saved_search_created",      "ss07",
     "2026-12-07T09:00:00Z", "accepted"),
    ("ev07", "u09", "saved_search_created",      "ss09",
     "2026-12-02T09:00:00Z", "accepted"),  # no entitlement
    ("ev08", "u10", "saved_search_created",      "ss10",
     "2026-12-06T09:00:00Z", "accepted"),  # not mature
], columns=[
    "event_id", "user_id", "event_name",
    "saved_search_id", "occurred_at", "result"
])

events["occurred_at"] = pd.to_datetime(
    events["occurred_at"], utc=True
)

assert grants["user_id"].is_unique
assert events["event_id"].is_unique
assert grants["grant_at"].notna().all()

as_of = pd.Timestamp("2026-12-10T00:00:00Z")
horizon = pd.Timedelta(days=7)
ingestion_grace = pd.Timedelta(days=1)

# 1) Dòng trong mẫu số đến từ quyền, không từ user có event.
cohort = grants.loc[
    grants["grant_at"] + horizon + ingestion_grace <= as_of
].copy()
assert len(cohort) == 8
assert "u10" not in set(cohort["user_id"])
assert "u09" not in set(cohort["user_id"])

# 2) Những event được server xác nhận tạo thành công.
meaningful = events.loc[
    (events["event_name"] == "saved_search_created")
    & (events["result"] == "accepted")
].copy()

# 3) Event từ user chưa có grant phải được điều tra riêng.
unauthorized_ids = (
    set(meaningful["user_id"])
    - set(grants["user_id"])
)
print("Event users with no recorded grant:", unauthorized_ids)
assert unauthorized_ids == {"u09"}

# 4) JOIN event vào access cohort đã trưởng thành.
candidate = meaningful.merge(
    cohort[["user_id", "grant_at"]],
    on="user_id",
    how="inner",
    validate="many_to_one"
)
candidate = candidate.loc[
    (candidate["occurred_at"] >= candidate["grant_at"])
    & (candidate["occurred_at"]
       < candidate["grant_at"] + horizon)
].copy()

# 5) Cùng saved_search_id từ retry chỉ là một action nghiệp vụ.
actions = candidate.drop_duplicates(
    subset=["user_id", "saved_search_id"]
)
used_ids = set(actions["user_id"])

cohort["used_7d"] = cohort["user_id"].isin(used_ids).astype(int)
print("Total mature access users:", len(cohort))
print("Meaningful users:", cohort["used_7d"].sum())
print("Use rate:", cohort["used_7d"].mean())

by_plan = cohort.groupby("plan").agg(
    access_users=("user_id", "nunique"),
    used_users=("used_7d", "sum")
)
by_plan["rate"] = (
    by_plan["used_users"] / by_plan["access_users"]
)
print(by_plan.to_string())

# 6) Đối chiếu phép tính logic, không kiểm chứng nguồn production.
assert len(candidate) == 5        # gồm retry của ss05
assert len(actions) == 4          # bốn saved_search_id thật
assert len(used_ids) == 4
assert cohort["used_7d"].sum() == 4
assert cohort["used_7d"].mean() == 0.5

assert by_plan.loc["Pro", "access_users"] == 4
assert by_plan.loc["Pro", "used_users"] == 1
assert by_plan.loc["Business", "access_users"] == 2
assert by_plan.loc["Business", "used_users"] == 2
assert by_plan.loc["Enterprise", "access_users"] == 2
assert by_plan.loc["Enterprise", "used_users"] == 1
~~~

### 13.1. Tại sao vẫn dùng `drop_duplicates` sau khi đã tính user-level?

Với chỉ số **có dùng ít nhất một lần**, cờ user-level vẫn cho kết quả đúng nếu một user có nhiều event. Tuy nhiên `drop_duplicates` theo business key giúp kiểm tra **số lần action thực** và phát hiện raw retry. Cần giữ hai KPI tách riêng: **user use rate** và **actions per holder**.

Đừng áp dụng `drop_duplicates(subset=["user_id"])` để tạo nguồn actions nếu bạn còn muốn biết một user có **hai saved searches hợp lệ**. Chỉ dùng `user_id` khi tạo **cờ người đã dùng**, không dùng để xóa bản ghi nghiệp vụ khác ID.

### 13.2. Những gì mã không kiểm tra

- Cơ chế cập nhật/thu hồi quyền trong ngày và nhiều workspace.
- Một người có nhiều định danh thiết bị hoặc anonymous_id.
- Xác minh server accepted là đúng phiên bản event contract.
- Thiếu event có hệ thống theo app version hoặc khu vực.
- Quyền bị chặn bởi feature flag dù entitlement vẫn active.
- Ingestion grace có đủ bao phủ log đến muộn trên hệ thống thật không.

Mã là **bài thực hành tái lập phép tính**, không chứng minh KPI production đã đạt chất lượng.

## 14. R base: cùng fixture, cùng mẫu số entitlement

Đoạn R dưới đây không cần package bên ngoài; dùng lại các record giả định như ở phần Python. Dữ liệu được tái tạo trong mã, không đọc tệp bên ngoài.

~~~r
grants <- data.frame(
  user_id = c(
    "u01", "u02", "u03", "u04",
    "u05", "u06", "u07", "u08", "u10"
  ),
  plan = c(
    "Pro", "Pro", "Pro", "Pro",
    "Business", "Business", "Enterprise", "Enterprise", "Pro"
  ),
  grant_at = as.POSIXct(
    c(rep("2026-12-01 00:00:00", 8),
      "2026-12-05 00:00:00"),
    tz = "UTC"
  ),
  stringsAsFactors = FALSE
)

events <- data.frame(
  event_id = sprintf("ev%02d", 1:8),
  user_id = c(
    "u01", "u02", "u05", "u05",
    "u06", "u07", "u09", "u10"
  ),
  event_name = c(
    "saved_search_created",
    "saved_search_entry_viewed",
    rep("saved_search_created", 6)
  ),
  saved_search_id = c(
    "ss01", NA, "ss05", "ss05",
    "ss06", "ss07", "ss09", "ss10"
  ),
  occurred_at = as.POSIXct(c(
    "2026-12-02 09:00:00",
    "2026-12-02 09:00:00",
    "2026-12-03 09:00:00",
    "2026-12-03 09:00:00",
    "2026-12-05 09:00:00",
    "2026-12-07 09:00:00",
    "2026-12-02 09:00:00",
    "2026-12-06 09:00:00"
  ), tz = "UTC"),
  result = c(
    "accepted", "rendered",
    rep("accepted", 6)
  ),
  stringsAsFactors = FALSE
)

stopifnot(
  length(unique(grants$user_id)) == nrow(grants),
  length(unique(events$event_id)) == nrow(events)
)

as_of <- as.POSIXct("2026-12-10 00:00:00", tz = "UTC")
horizon_seconds <- 7 * 24 * 60 * 60
grace_seconds <- 1 * 24 * 60 * 60

# 1) Denominator = cohort có quyền và đã trưởng thành.
mature <- subset(
  grants,
  grant_at + horizon_seconds + grace_seconds <= as_of
)
stopifnot(nrow(mature) == 8L)

# 2) Meaningful accepted events, không phải view/click.
meaningful <- subset(
  events,
  event_name == "saved_search_created" & result == "accepted"
)

# 3) Có use event nhưng không có grant trong nguồn.
missing_grant_users <- setdiff(
  meaningful$user_id, grants$user_id
)
stopifnot(identical(missing_grant_users, "u09"))

# 4) Event của user thuộc mẫu số, đúng khoảng bảy ngày.
joined <- merge(
  meaningful,
  mature[, c("user_id", "grant_at")],
  by = "user_id",
  all = FALSE
)
qualified <- subset(
  joined,
  occurred_at >= grant_at
  & occurred_at < grant_at + horizon_seconds
)

# 5) Business action dedup; user flag vẫn chỉ một lần/user.
unique_actions <- qualified[
  !duplicated(
    qualified[, c("user_id", "saved_search_id")]
  ),
]
mature$used_7d <- as.integer(
  mature$user_id %in% unique_actions$user_id
)

stopifnot(
  nrow(qualified) == 5L,
  nrow(unique_actions) == 4L,
  sum(mature$used_7d) == 4L,
  mean(mature$used_7d) == 0.5
)

mature$access_unit <- 1L
summary <- aggregate(
  cbind(access_unit, used_7d) ~ plan,
  data = mature,
  FUN = sum
)
summary$rate <- summary$used_7d / summary$access_unit
print(summary)

stopifnot(
  summary$used_7d[summary$plan == "Pro"] == 1L,
  summary$used_7d[summary$plan == "Business"] == 2L,
  summary$used_7d[summary$plan == "Enterprise"] == 1L
)
~~~

Kết quả mô tả tương ứng: **mature access holders = 8**, **user meaningful use = 4**, **tỷ lệ 50%**, có **một raw retry** và **một use event không ghi nhận quyền**. Đây là kết quả kỳ vọng từ dataset tự chứa; chưa thực thi mã trong bước viết tài liệu.

### 14.1. Đừng nhân dữ liệu khi JOIN entitlement vào event

Trong SQL, Python và R, nếu bảng entitlement có **nhiều interval trên cùng user**, một event có thể JOIN vào nhiều dòng quyền trùng nhau. Khi đó:
- Phải chuẩn hóa interval hoặc dùng điều kiện **time-bound** đúng.
- Có thể cần kết hợp `user_id + workspace_id + feature_key`.
- Kiểm tra row count trước/sau JOIN, duplicate keys và overlap interval.
- Tạo output **một dòng/user-cohort** trước khi tính tỷ lệ.

Không chỉ dựa vào kết quả 0–100% để kết luận JOIN chính xác. Các lỗi thiếu và thừa đôi khi có thể triệt tiêu ở tỷ lệ tổng.

## 15. Phân biệt activation, feature use, engagement và retention

Trong nhiều sản phẩm, “activation” được dùng cho bước người dùng **đạt giá trị đầu tiên**, còn “feature use” đo sử dụng một tính năng cụ thể. Hai khái niệm có thể trùng trong một luồng, nhưng không đồng nhất theo mặc định.

| Khái niệm | Ví dụ | Câu hỏi |
| --- | --- | --- |
| **Access coverage** | 8.000/12.000 user có quyền | Tính năng được triển khai tới bao nhiêu người? |
| **Feature discovery** | 5.600/8.000 access holders nhìn thấy entry point | Người có quyền có cơ hội nhìn thấy tính năng? |
| **Attempt rate** | 4.800/8.000 access holders mở chức năng | Người có quyền có thử tương tác? |
| **Meaningful feature use** | 3.200/8.000 tạo saved search thành công | Bao nhiêu người thật sự dùng? |
| **Activation milestone** | Tạo saved search **và nhận ít nhất một kết quả phù hợp** | Bao nhiêu người đạt giá trị sản phẩm đã định nghĩa? |
| **Repeat engagement** | 2.000/3.200 used users dùng lại | Người đã thử có tiếp tục sử dụng? |
| **Product retention** | User quay lại hoạt động ở kỳ tiếp theo | Người dùng có duy trì quan hệ với sản phẩm? |
| **Downstream business value** | Request thuê hợp lệ hoặc hoàn tất giao dịch | Việc dùng tính năng có đi cùng giá trị chính? |

Một người có thể dùng Lưu tìm kiếm một lần mà không bao giờ mở lại; **feature adoption** có thể cao trong ngắn hạn nhưng không tạo retention. Ngược lại, chức năng không cần dùng thường xuyên vẫn có giá trị lớn, nên **repeat frequency thấp không tự chứng minh thất bại**.

### 15.1. Phễu cho nhóm có quyền

Với bộ số phần 4, nếu assumptions các bước lồng nhau đúng:

~~~text
Access holders               8.000   100,0%
    |
    v
Entry point exposed          5.600    70,0% of access
    |
    v
Feature opened               4.800    60,0% of access
    |
    v
Saved search created         3.200    40,0% of access
    |
    v
Repeat meaningful use        2.000    25,0% of access
~~~

Từ funnel có thể đặt câu hỏi:
- **Discovery:** Vì sao 2.400 người có quyền chưa thấy entry point?
- **Interest:** Trong người đã thấy, vì sao 800 người chưa mở?
- **Completion:** Trong 4.800 người mở, vì sao chỉ 3.200 hoàn tất tạo saved search?
- **Repeat value:** Trong 3.200 người đã dùng, vì sao 1.200 chưa quay lại?

**Những hiệu số này chỉ mô tả trạng thái trong giả định funnel lồng nhau**, chưa chứng minh nguyên nhân hoặc được phép quy trách nhiệm cho UI. Cần kiểm tra đa thiết bị, tính hợp lệ của từng event và thời gian giữa các bước. Với API/shortcut, funnel có thể không lồng nhau.

### 15.2. Tránh "survivor funnel" khi so A/B

Nếu phiên bản B khiến nhiều người nhìn thấy tính năng hơn A, việc so **use among exposed** của B và A chỉ trong nhóm exposed có thể bị chọn lọc sau treatment. Để đánh giá **tác động khuyến khích dùng trên toàn quần thể có quyền trước randomization**, ưu tiên cờ meaningful use trên **toàn bộ user được randomize đủ điều kiện**, giữ assignment và thời gian đo.

## 16. Khi nào ước lượng tỷ lệ có bất định thống kê?

Một tỷ lệ \(3.200/8.000=40\%\) là mô tả **chính xác của cohort được đo** nếu data source và định nghĩa đúng. Nhưng khi muốn suy ra xu hướng cho **người tương lai hoặc quần thể rộng hơn**, cần xem dữ liệu được lấy mẫu/tạo ra như thế nào và độ biến thiên.

Với giả định các **user-level outcomes Bernoulli độc lập và cùng xác suất \(p\)**, SE xấp xỉ cho tỷ lệ mẫu:

\[
SE(\hat p)
\approx \sqrt{\frac{\hat p(1-\hat p)}{n}}.
\]

Với \(n=8.000,\hat p=0{,}40\):

\[
SE
\approx\sqrt{\frac{0{,}4(0{,}6)}{8.000}}
=\sqrt{0{,}00003}
\approx\boxed{0{,}00548=0{,}548\text{ pp}}.
\]

Khoảng Wald hai phía 95% minh họa:

\[
0{,}40\pm1{,}96(0{,}00548)
\approx\boxed{[38{,}93\%;41{,}07\%]}.
\]

**Cần diễn giải đúng:** Đây là khoảng xấp xỉ theo **giả định mẫu độc lập và mô hình Bernoulli**, không phải xác suất 95% số người trong cohort thực nằm trong khoảng (số thực đã quan sát là 40%). Nó cũng không phản ánh lỗi tracking, thay đổi plan mix, churn, seasonality hoặc phụ thuộc trong cùng workspace.

### 16.1. Khi mô hình độc lập không hợp lệ

- Nhiều user thuộc cùng tổ chức/workspace có thể hành động tương quan.
- Nếu quyền được cấp ngẫu nhiên theo **tổ chức**, đơn vị randomization là tổ chức, không phải mọi user.
- Cohort được chọn theo nhu cầu chủ động trước rollout, không đại diện người tương lai.
- Một user có nhiều cửa sổ tuần không phải nhiều user độc lập.
- Rare event hoặc n nhỏ khiến Wald CI không phù hợp.

Có thể cân nhắc CI theo cụm, hierarchical model hoặc bootstrap theo đơn vị phù hợp. Nhưng **không dùng CI để "chữa" sai số mẫu số/nguồn**; data QA phải đi trước inference.

### 16.2. Không dùng p-value để kết luận tính năng có giá trị

Tỷ lệ use among access đạt 40% không có đối chứng chỉ cho biết **bao nhiêu người đã dùng**, không chứng minh **cấp quyền hoặc tính năng gây tăng request thuê**. Nếu cần đánh giá causal impact của onboarding/feature, thiết kế A/B hay natural experiment với giả định rõ, outcome downstream và guardrails.

## 17. A/B test về khám phá tính năng: chọn mẫu số trước treatment

Giả sử nhóm muốn kiểm định **đổi vị trí nút Lưu tìm kiếm** có giúp người đã có quyền sử dụng tính năng nhiều hơn không.

Một thử nghiệm **giả định độc lập** được thiết kế:
- Xác định **10.000 user đã có quyền và đủ điều kiện** trước khi randomize.
- Gán ngẫu nhiên **5.000 A / 5.000 B**, mỗi user một nhánh.
- Giữ cùng quy tắc quyền cho A và B trong kỳ, theo dõi bảy ngày.
- Outcome là user có ít nhất một `saved_search_created` thành công.
- Số người dùng: **1.500 A**, **1.750 B**.

Tỷ lệ meaningful use theo **assignment cohort**:

\[
p_A=\frac{1.500}{5.000}=\boxed{30\%},
\quad
p_B=\frac{1.750}{5.000}=\boxed{35\%}.
\]

\[
\Delta_{\mathrm{ITT}}=35\%-30\%
=\boxed{+5\text{ điểm phần trăm}}.
\]

Đây là chênh quan sát dưới phân bổ ngẫu nhiên trong tình huống giả định. Để kết luận confirmatory, vẫn cần CI/kiểm định theo kế hoạch, data quality, guardrails, interference và phân tích nhiều lần nếu có.

### 17.1. Khi exposure khác giữa hai nhánh

Giả sử có **4.000 người ở A** và **4.500 ở B** đã thấy nút. Nếu những người có meaningful use đều đã thấy nút, thì:

\[
p_{A,\mathrm{use\mid exposed}}
=\frac{1.500}{4.000}
=\boxed{37{,}5\%},
\]

\[
p_{B,\mathrm{use\mid exposed}}
=\frac{1.750}{4.500}
\approx\boxed{38{,}89\%}.
\]

Chênh giữa các người exposed chỉ khoảng **+1,39 pp**, khác với chênh **+5 pp** trong toàn cohort đã randomize. Đây **không phải bằng chứng tác động ITT nhỏ đi**, mà là **một estimand/nhóm người khác**: exposure có thể bị thay đổi bởi thiết kế nút mới, nên lọc sau treatment có thể tạo selection bias.

Báo cáo nên giữ:
- **Primary:** use rate theo những người đã có quyền trước randomization.
- **Secondary:** exposure rate, open rate và error rate theo assignment cohort.
- **Exploratory funnel:** use conditional on exposed, ghi rõ là mô tả/không giữ tính ngẫu nhiên.
- **Guardrails:** latency, crash, ticket, thao tác sai, conversion downstream.

### 17.2. Khi quyền truy cập cũng thay đổi bởi treatment

Nếu B làm nhiều user được cấp quyền hơn A (ví dụ bản onboarding tự động grant), mẫu số **chỉ người được grant sau treatment** là biến hậu treatment. So “use among granted B” với “use among granted A” có thể không còn là causal ITT từ randomization ban đầu.

Cần phân biệt hai câu hỏi:
1. Chính sách B **làm bao nhiêu người trong toàn cohort được randomize sử dụng tính năng**?
2. Trong mỗi nhánh, những người **đã được cấp quyền thực tế** có sử dụng với tỷ lệ nào?

Câu 1 dùng quần thể **trước randomization**, phù hợp chính sách thử nghiệm. Câu 2 hữu ích để chẩn đoán phễu nhưng có nguy cơ selection. Nếu muốn ước lượng tác động trong **principal strata** hoặc actual exposure, cần thiết kế/giả định nhận diện riêng, không chỉ đổi mẫu số.


## 18. Trình bày dashboard sao cho mẫu số không bị hiểu nhầm

Dashboard feature adoption nên hiển thị **số người dùng, số người có quyền, mốc cấp quyền và cửa sổ outcome** bên cạnh phần trăm. “40% adoption” không nói được liệu 4.000 người chưa có quyền đang bị tính là không dùng, hay chỉ 5.600 người đã thấy entry point được chọn làm mẫu số.

### 18.1. Một metric card có thể tái lập

~~~text
LƯU TÌM KIẾM — 7-DAY USE AMONG ACCESS HOLDERS
40,0%   (3.200 / 8.000 user có quyền tại T0)
Feature: saved_search
Outcome: ≥1 saved_search_created accepted trên server
Horizon: [T0, T0+7 ngày)
Maturity: T0+7 ngày + ingestion grace
Excluded: 4.000 registered users chưa có quyền tại T0
Metric owner: Product Analytics
Access source: Entitlement / feature permission
Data quality: kiểm tra quyền, nguồn outcome, unique user
~~~

Trong dashboard thật, thay `T0` bằng thời gian cụ thể, gắn metric version, nguồn, timezone, `as_of` và trạng thái kiểm tra dữ liệu. Không để thẻ màu xanh “đạt mục tiêu” nếu outcome chỉ trưởng thành ở một phần cohort.

### 18.2. Những chỉ số nên đặt cạnh nhau

| Câu hỏi | Metric | Tác dụng |
| --- | --- | --- |
| Rollout đã tới bao nhiêu người? | **Access coverage = access holders / eligible policy population** | Phân biệt phạm vi cấp quyền với sử dụng |
| Người có quyền có nhìn thấy? | **Exposure rate among access** | Phát hiện vấn đề khám phá tính năng |
| Người có quyền có thử? | **Attempt/open rate among access** | Quan sát mức quan tâm, friction |
| Người có quyền có dùng thành công? | **Meaningful use rate among access** | KPI trung tâm của bài |
| Người đã dùng có quay lại? | **Repeat use among first users** | Chất lượng tương tác lâu hơn |
| Có lỗi/chi phí ngoài dự kiến? | **Failed saves, latency, ticket, privacy complaints** | Guardrails |
| Có giá trị downstream? | **Qualified requests, retention, business outcome** | Không chỉ tối ưu click |
| Có thể tin số liệu không? | **Permission parity, event parity, maturity, missingness** | QA trước quyết định |

### 18.3. Những biểu đồ phù hợp

- **Funnel theo cohort có quyền:** Access → exposed → attempted → meaningful use → repeat. Ghi số đếm và mẫu số, chỉ dùng nếu các bước thực sự lồng nhau theo định nghĩa sản phẩm.
- **Cohort chart theo ngày từ grant:** Mỗi hàng là tuần được cấp quyền, các cột ngày từ grant; ô chưa đủ 7 ngày phải được gắn **chưa trưởng thành**, không tô màu như 0.
- **Bar/dot theo plan/role/khu vực:** Tỷ lệ kèm n; không để 100% ở n=2 trông chắc chắn hơn 40% ở n=4.000.
- **Time series:** Ghi rõ calendar active rate hay 7-day grant-cohort rate. Không nối hai estimand vào một đường chung.

Khi tỷ lệ tăng/giảm bất thường, hãy mở **cả tử số và mẫu số** để xem sự thay đổi đến từ hành vi hay từ cấp quyền, nguồn event, cách gộp hoặc ingestion.

## 19. Từ feature use rate đến khuyến nghị sản phẩm

Câu hỏi quyết định có thể là: **“Mở rộng quyền cho nhóm chưa được cấp, hay cải thiện hành trình sử dụng trong nhóm đã có quyền?”**

### 19.1. Ma trận reach × uptake

| Tình huống | Diễn giải tạm thời | Cần kiểm tra |
| --- | --- | --- |
| **Reach thấp, uptake cao** | Một nhóm nhỏ được grant có tỷ lệ dùng cao | Nhóm được chọn trước có nhu cầu đặc biệt? Có áp dụng sang người chưa cấp? |
| **Reach cao, uptake thấp** | Nhiều người có quyền nhưng chưa dùng | Không thấy entry point? UX khó? Không có nhu cầu? Logging sai? |
| **Reach cao, uptake cao** | Sử dụng mạnh trong diện phủ rộng | Giá trị downstream, repeat engagement, guardrails |
| **Reach thấp, uptake thấp** | Vướng cả rollout và adoption | Access policy, entitlement, khả năng dùng thực, độ phù hợp sản phẩm |

Không có ô nào trên bảng tự động trả lời “nên rollout ngay”. Nó chỉ giúp **xếp hướng điều tra**.

### 19.2. Phân tích nơi mất người trong phễu

Với giả định funnel phần 4:
- 8.000 access holders, 5.600 exposed → **2.400 chưa có exposure được ghi**.
- 5.600 exposed, 4.800 opened → **800 chưa mở**.
- 4.800 opened, 3.200 meaningful use → **1.600 chưa hoàn thành use**.
- 3.200 meaningful use, 2.000 repeat → **1.200 chưa lặp lại**.

Các hiệu số này là **mô tả có điều kiện của các tập giả định lồng nhau**. Chúng không tự chứng minh người dùng thấy tính năng nhưng không quan tâm, hay tính năng gặp lỗi. Có thể là do thiếu event, nhu cầu khác biệt, API shortcut hoặc retention horizon không phù hợp.

### 19.3. Quy trình quyết định gồm năm bước

1. **Kiểm tra metric:** Access entitlement ở đâu, effective access có thật không, action nào là meaningful, cohort có đủ 7 ngày và log đúng?
2. **Phân tách reach/uptake:** Đừng sửa onboarding chỉ vì use/registered thấp nếu nguyên nhân là nhiều người chưa được grant.
3. **Xem phân khúc tiền hành vi:** Plan tại grant, vùng, role, lịch sử nhu cầu trước grant; không nhóm người theo số lần dùng sau treatment để suy nhân quả.
4. **Xem giá trị và an toàn:** Saved search có gắn với hành vi tìm thuê hữu ích không, có tăng spam thông báo, lỗi lưu, latency, ticket hoặc vi phạm quyền không?
5. **Chọn hành động:** Cải thiện discovery, hoàn thành tác vụ, trải nghiệm giá trị đầu tiên, rollout thử có đối chứng, hoặc hoãn do nguồn chưa tin cậy.

Không dùng **mức use rate cao trong nhóm được chọn trước** làm bằng chứng mọi người chưa có quyền sẽ dùng tương tự. Nếu muốn ước lượng giá trị rollout, cần thiết kế thử nghiệm hoặc nghiên cứu có tính đến selection và các quần thể khác nhau.

### 19.4. Báo cáo mẫu cho quản lý sản phẩm

> “Trong cohort 8.000 người có quyền và đã đủ bảy ngày quan sát, 3.200 người (**40%**) tạo ít nhất một tìm kiếm lưu thành công. Ở toàn bộ 12.000 user đăng ký, 8.000 người (**66,67%**) có quyền nên tỷ lệ 26,67% trên toàn bộ registered users không đo uptake của riêng nhóm được cấp quyền. Tỷ lệ theo plan là Pro 30%, Business 50%, Enterprise 50%, nhưng đây là so sánh quan sát giữa các nhóm khác nhau, không phải tác động của plan. Cần kiểm tra dữ liệu quyền/tracking, nơi người dùng rời phễu và giá trị downstream trước khi đề xuất mở rộng quyền.”

Một báo cáo có căn cứ cần ghi **định nghĩa, thời điểm, số n, điều chưa biết và hành động tiếp theo**, không chỉ một biểu đồ tỷ lệ.

## 20. Những lỗi diễn giải thường gặp

| Sai lầm | Nguyên nhân | Cách sửa |
| --- | --- | --- |
| Dùng tất cả registered users làm mẫu số “among access” | Trộn người chưa có quyền | Access holders là denominator; registered coverage báo riêng |
| Dùng chỉ người có `feature_opened` làm mẫu số | Bỏ người có quyền chưa khám phá | Chỉ số exposed/attempted ghi riêng |
| Dùng `current_plan` để suy quyền một tháng trước | Bỏ lịch sử grant/revoke | Entitlement history/snapshot theo thời điểm |
| Mọi người gói Pro đều có quyền | Role, region, flag, build có thể chặn | Effective access theo contract |
| Lấy `first_use_at` làm thời điểm bắt đầu quyền | Điều kiện hóa theo outcome | Chọn grant/available time không dựa trên use |
| Người grant hôm qua không dùng = thất bại 7d | Chưa trưởng thành | Mature cohort hoặc censoring |
| Dùng raw action event count làm số user dùng | Nhiều event/user, retry | Unique user trên canonical meaningful actions |
| `COUNT(DISTINCT event_id)` là số action thật | Retry có thể đổi event_id | Dùng business key phù hợp |
| Đếm unique user làm unique actions | Mất nhiều action hợp lệ cùng user | Action ID cho intensity; user ID cho user rate |
| User nhiều workspace chỉ lấy user_id | Gán sai quyền và event | Grain user × workspace khi phù hợp |
| Xóa user bị revoke khỏi mẫu sau khi thấy kết quả | Có thể chọn lọc hậu hành vi | Chốt chính sách ở grant, báo revoke |
| Average tỷ lệ của các plan = tỷ lệ toàn cohort | Nhóm có n khác nhau | Gộp numerators/denominators hoặc trọng số đích |
| Business 50% vs Pro 30% là do plan gây ra | Nhóm không randomize, nhu cầu khác | Ghi so sánh mô tả, tránh ngụ ý nhân quả |
| A/B only-exposed là ITT | Exposure sau randomization | Primary theo pre-randomized access cohort |
| 100% ở n=2 là kết quả chắc chắn | Bất định rất lớn | Báo n và phương pháp CI phù hợp |
| CI đẹp chứng minh tracking đúng | CI không chữa missing/selection | QA quyền và source-of-truth trước suy luận |
| Use rate cao nghĩa tính năng tạo giá trị | Có thể là click tò mò hoặc action vô ích | Activation milestone, business outcome, guardrails |

**Nhầm mẫu số và nhầm “đã dùng”** thường nghiêm trọng hơn một sai số làm tròn nhỏ. Khi gặp dashboard 40%, cần hỏi: **40% của ai, trong bao lâu và hành động nào được coi là dùng?**


## 21. Bài tập độc lập: đo adoption trên người đủ quyền và trưởng thành

*Tình huống sau sử dụng số liệu giả định **độc lập** với các ví dụ 8.000 access holders, 5.000 rolling grants và fixture u01–u10 ở phần trên. Không cộng các bộ số với nhau.*

Một ứng dụng cho thuê đang đánh giá tính năng **Thông báo tài sản phù hợp**. Ở mốc chốt đã ghi nhận:
- **2.000 user đăng ký**.
- **1.400 user được cấp quyền**; trong đó **1.200** đã đủ **bảy ngày từ grant cộng ingestion grace**.
- **600 user chưa có quyền**; **200 user có quyền nhưng chưa đủ cửa sổ**.
- Trong **1.200 user có quyền và đã trưởng thành**, **840** từng thấy entry point và **480** mở màn hình tạo thông báo.
- **360 user** tạo được ít nhất một cấu hình thông báo hợp lệ trên server trong bảy ngày từ grant.
- **180 user trong số 360** có meaningful repeat use theo định nghĩa sản phẩm.
- Server ghi **400 cấu hình thông báo nghiệp vụ khác nhau** từ cohort 360 người; client ghi **450 raw create events**, trong đó **50 bản phát thừa do retry**, không có event nghiệp vụ thiếu theo giả định bài học.

Phân khúc trong **1.200 người đã trưởng thành**:

| Plan tại thời điểm grant | User có quyền, mature | User tạo cấu hình thành công |
| --- | ---: | ---: |
| **Basic** | **600** | **120** |
| **Pro** | **400** | **160** |
| **Business** | **200** | **80** |
| **Tổng** | **1.200** | **360** |

### Phần A — Metric contract và số học

1. Viết **tử số, mẫu số, grain, source-of-truth và horizon** cho “7-day meaningful use among access holders”.
2. Tính 7-day use rate trong cohort trưởng thành.
3. Tính access coverage của 1.400 người có quyền trên 2.000 registered users và giải thích khác biệt với use rate.
4. Tính tỷ lệ use trong nhóm đã exposed, giả sử meaningful users đều có exposure.
5. Tính repeat rate **among first users** và **among mature access holders**.
6. Tính use rate từng plan. Tính **tỷ lệ toàn cohort** và trung bình **không trọng số** ba tỷ lệ; giải thích vì sao khác.
7. Tính **server accepted configurations per mature access holder** và **raw events per mature access holder**. Chúng có phải user adoption rates không?
8. Tính số raw event bị trùng, tỷ lệ hàng dư trên raw, và raw cao hơn canonical bao nhiêu phần trăm so với canonical.
9. Nếu dashboard ghi `360/2.000` là “7-day use rate among access”, sai ở đâu?
10. Nếu 200 người chưa trưởng thành bị thêm vào mẫu số và coi là 0, tỷ lệ sẽ thành bao nhiêu? Vì sao đây không phải phép đo 7-day cùng horizon?

### Phần B — Xử lý nguồn và tính hợp lệ

11. Khi có bảng quyền và bảng sự kiện sử dụng, dùng `INNER JOIN` hay `LEFT JOIN` làm trục chính để không mất user có quyền nhưng chưa dùng?
12. Nếu user có quyền ở workspace A, nhưng use event thuộc workspace B, cần xử lý khóa và sự kiện đó như thế nào?
13. `COUNT(DISTINCT event_id)` có khử được bản retry nếu producer tạo event_id mới không?
14. Nếu chỉ có plan hiện tại và không có lịch sử grant/revoke, có thể tính tỷ lệ của cohort ba tháng trước một cách chính xác không?
15. Nếu A/B test làm thay đổi xác suất user được grant sau randomization, vì sao so tỷ lệ sử dụng **chỉ trong granted users** giữa A/B có rủi ro selection bias?
16. Một user có thể dùng feature qua API/shortcut mà không tạo entry-point view event. Có nên loại họ khỏi meaningful-use numerator không?

### Phần C — Đưa ra khuyến nghị

17. Product manager muốn mở quyền cho 600 user chưa có quyền vì tỷ lệ use among access đã là 30%. Hãy nêu **hai nhóm bằng chứng** cần thêm.
18. Có người nói: “Business tốt gấp đôi Basic vì người dùng Business 40% còn Basic 20%.” Hãy sửa câu ấy để không khẳng định sai nhân quả.
19. Nêu ít nhất **ba guardrails hoặc business outcomes** nên theo dõi bên cạnh use rate.
20. Viết đoạn báo cáo khoảng 4–5 câu có đủ tử số/mẫu số, độ trưởng thành, raw duplicate và giới hạn kết luận.

**Hãy tự giải trước khi đọc đáp án.** Có những câu chỉ có thể trả lời “chưa đủ dữ liệu để kết luận tác động”, nhưng cần nói cụ thể thiếu điều kiện/bằng chứng nào.

## 22. Lời giải bài tập và cách diễn giải

### Đáp án phần A — Quyền truy cập, tỷ lệ và mẫu số

**1. Metric contract.** Mẫu số là **1.200 user có quyền hợp lệ và đã trưởng thành** tại thời điểm chốt, không phải 2.000 registered users. Tử số là **360 user** có ≥1 configuration được server xác nhận trong cửa sổ `[grant_at,grant_at+7d)`. Grain là **một user**, sử dụng entitlement history và canonical server actions, với dữ liệu được chốt sau ingestion grace.

**2. Feature use rate among mature access:**

\[
\widehat p_{\mathrm{use\mid access}}
=\frac{360}{1.200}
=\boxed{30\%}.
\]

**3. Access coverage:**

\[
\frac{1.400}{2.000}
=\boxed{70\%}.
\]

**70%** nói về việc cấp quyền trên toàn bộ registered users, không phải số người sử dụng. Trong 1.400 người đã có quyền, có **200 người chưa đủ 7 ngày**, cần tách khỏi mẫu số của chỉ số 7d trưởng thành.

**4. Use among exposed:**

\[
\frac{360}{840}
\approx\boxed{42{,}86\%}.
\]

Đó là tỷ lệ **có điều kiện trên nhóm exposed**, không thay 30% use among access. Nếu feature có lối vào khác không phát view event, giả định mọi used user đã exposed cần xác minh riêng.

**5. Repeat use:**

\[
\frac{180}{360}
=\boxed{50\%\text{ among first users}},
\qquad
\frac{180}{1.200}
=\boxed{15\%\text{ among mature access holders}}.
\]

**6. Theo plan:**
- Basic: \(120/600=\boxed{20\%}\).
- Pro: \(160/400=\boxed{40\%}\).
- Business: \(80/200=\boxed{40\%}\).

Tỷ lệ tổng hợp của **tất cả người có quyền đã trưởng thành**:

\[
\frac{120+160+80}{600+400+200}
=\frac{360}{1.200}
=\boxed{30\%}.
\]

Trung bình không trọng số của ba plan:

\[
\frac{20+40+40}{3}
=\boxed{33{,}33\%}.
\]

33,33% là tỷ lệ bình quân giữa **ba nhóm có trọng số bằng nhau**, không phải tỷ lệ người dùng trong quần thể 1.200 người.

**7. Số action/event trên mỗi người:**

\[
\text{Canonical actions/user}
=\frac{400}{1.200}
\approx\boxed{0{,}3333},
\]

\[
\text{Raw events/user}
=\frac{450}{1.200}
=\boxed{0{,}375}.
\]

Đây là **cường độ theo số lần**, không phải xác suất một user đã dùng. Một user có thể tạo nhiều configuration hợp lệ; raw events còn bị resend.

**8. Duplicate:**

\[
450-400=\boxed{50\text{ hàng raw dư}}.
\]

Phần hàng dư trên raw:

\[
\frac{50}{450}
\approx\boxed{11{,}11\%}.
\]

Raw cao hơn canonical nếu lấy canonical làm mẫu số:

\[
\frac{50}{400}
=\boxed{12{,}5\%}.
\]

Các tỷ lệ khác nhau vì dùng **hai mẫu số khác nhau**.

**9.** \(360/2.000=\boxed{18\%}\) đo **tỷ trọng registered users thuộc nhóm 360 user đã dùng trong mature cohort**, không phải use rate trong nhóm có quyền. Nó cũng không chắc là “use among all registered” nếu những người có quyền **chưa trưởng thành** đã dùng nhưng bị loại khỏi tử số 360.

**10.** Nếu thêm 200 immature như 0:

\[
\frac{360}{1.400}
\approx\boxed{25{,}71\%}.
\]

Đây **không** là tỷ lệ use within seven days trên cùng horizon: 200 user có ít thời gian hơn và outcome chưa biết. Cần chờ đủ cửa sổ, hoặc dùng thiết kế survival/right-censoring phù hợp và ghi metric khác.

### Đáp án phần B — Mẫu số độc lập với outcome

**11.** Bắt đầu từ **bảng quyền** và dùng **LEFT JOIN/EXISTS** với event. `INNER JOIN` đơn thuần từ event sẽ bỏ người có quyền chưa dùng, khiến denominator bị co và có thể đưa tỷ lệ lên gần 100%.

**12.** Dùng khóa theo grain quyền như **(user_id, workspace_id, feature_key)** cùng interval quyền ở đúng thời điểm. Event workspace B không được coi là use hợp lệ trong access scope A; ghi data-quality/access-control anomaly và xác minh lịch sử/ID.

**13.** Không. Retry có thể tạo **event_id mới** cho cùng business configuration, nên distinct event_id vẫn thừa. Dùng canonical action key (ví dụ `configuration_id`) cho action count; dùng user ID cho cờ meaningful use.

**14.** Không thể xác minh quyền lịch sử chỉ từ plan hôm nay. Cần historical entitlement/grant/revoke/flag snapshots, hoặc ghi giới hạn chưa thể tái tạo cohort quá khứ.

**15.** Grant là trạng thái **sau treatment** và bị treatment tác động, nên lọc chỉ người đã grant có thể chọn những người khác nhau giữa A/B và làm mất tính so sánh do randomization. ITT nên dựa trên **toàn quần thể được randomize trước can thiệp** nếu câu hỏi là tác động của chính sách.

**16.** Nếu event meaningful hợp lệ và người dùng có quyền, **vẫn tính người đó là used** dù không có view event; exposure là trạng thái để chẩn đoán funnel, không nên thành điều kiện eligibility tùy tiện.

### Đáp án phần C — Hành động có căn cứ

**17.** Cần hai nhóm bằng chứng:
- **Khả năng áp dụng/selection:** 600 user chưa có quyền có nhu cầu, plan, khu vực, hành vi trước grant tương đương nhóm đã cấp không? Có bị chọn vì không phù hợp hoặc có rào cản permission không?
- **Giá trị/rủi ro:** Dùng tính năng có đi cùng request hợp lệ, retention, chất lượng trải nghiệm không? Có tăng lỗi, spam thông báo, ticket, latency hay lo ngại quyền riêng tư không? Nếu cần tác động nhân quả, dùng rollout thử có đối chứng khi khả thi.

**18.** Nên viết: “Tỷ lệ sử dụng 7d trong nhóm đã có quyền trưởng thành là **40% ở Business** và **20% ở Basic**, chênh **+20 điểm phần trăm**, tỷ số quan sát **gấp 2 lần**. Đây là so sánh **mô tả** giữa hai plan, không chứng minh plan Business gây tăng use.”

**19.** Ví dụ: failed configuration rate, latency/timeout, số notification người dùng cho là spam, unsubscribe rate, hỗ trợ/complaints, retention, số request thuê hợp lệ, lỗi quyền truy cập/định danh. Chọn và định nghĩa theo mục tiêu/risks của tính năng.

**20. Đoạn báo cáo mẫu:**

> “Trong cohort có quyền truy cập và đã đủ bảy ngày quan sát, **360/1.200 user (30%)** tạo thành công ít nhất một cấu hình thông báo. Ở thời điểm chốt, **1.400/2.000 user (70%)** đã được cấp quyền, nhưng 200 người được cấp mới chưa trưởng thành nên không được tính là thất bại 7d. Client ghi 450 create events so với 400 cấu hình hợp lệ từ server, tức có **50 hàng raw dư** theo giả định đối soát; cần dùng canonical source để đo số action. Mức sử dụng khác giữa các plan chỉ là so sánh mô tả, không chứng minh hiệu quả nhân quả của plan. Trước rollout rộng, cần kiểm tra tính phù hợp với nhóm chưa có quyền, chất lượng tracking, giá trị downstream và guardrails.”

### Bài học quan trọng từ phần lời giải

Cùng một sản phẩm có thể có **access coverage 70%**, **7-day use among mature access 30%**, **use among exposed 42,86%** và **repeat among first users 50%**. Những con số này **không mâu thuẫn** khi denominator, horizon và quần thể được ghi đúng. Chỉ số có ích là chỉ số trả lời đúng **câu hỏi kinh doanh đã đặt ra**.

## 23. Checklist đo tỷ lệ dùng tính năng trên nhóm có quyền

### Định nghĩa trước khi tính

- [ ] Đã viết câu hỏi kinh doanh và hành động cần hỗ trợ.
- [ ] Có feature key và phiên bản metric contract cụ thể.
- [ ] Phân biệt **eligible**, **entitled**, **effective access**, **exposed**, **attempted**, **meaningful use**.
- [ ] Mẫu số lấy từ **nguồn quyền**, không từ người đã có use event.
- [ ] Tử số là người có **action hợp lệ**, không chỉ click/view.
- [ ] Cùng grain theo user, workspace, seat hoặc organization đã định nghĩa.
- [ ] Nếu một user có nhiều workspace, scope của entitlement và event được đối soát.
- [ ] Có chính sách cho quyền thay đổi theo thời gian và mốc revoke.
- [ ] Mốc grant/availability không lấy từ `first_use_at`.
- [ ] Cửa sổ `[grant_at,grant_at+7d)` và timezone rõ.
- [ ] Có ingestion grace, ngày chốt và điều kiện trưởng thành.
- [ ] User chưa trưởng thành không được ép 0 trong metric 7d.

### Chất lượng dữ liệu và tính toán

- [ ] Entitlement history/snapshot có thể xác minh access tại thời điểm trong quá khứ.
- [ ] Mỗi user-cohort có đúng một dòng theo grain đã chọn.
- [ ] Dùng LEFT JOIN/EXISTS để giữ user có quyền nhưng chưa dùng.
- [ ] Event meaningful được xác nhận từ canonical server source.
- [ ] Event name/schema/status hợp lệ, có business action ID khi cần.
- [ ] Retry duplicate không nhân số user hoặc số action hợp lệ.
- [ ] Phân biệt unique users với unique actions và raw delivery events.
- [ ] Có QA event dùng tính năng khi không có quyền.
- [ ] Có QA grant/revoke, feature flag, supported build và permission thực tế.
- [ ] Maturity và missing tracking được kiểm tra theo plan, ngày, khu vực, thiết bị.
- [ ] Không impute missing/unknown = 0 tùy tiện.
- [ ] Kiểm tra event time, ingestion time và ranh cửa sổ.
- [ ] Query và dữ liệu có version, snapshot, as-of và owner rõ.
- [ ] Báo cả numerator và denominator, không chỉ một tỷ lệ phần trăm.

### Diễn giải và quyết định

- [ ] Access coverage được báo riêng với use among access.
- [ ] Use among exposed ghi rõ là funnel/conditional metric.
- [ ] Không gọi số lần action/user là tỷ lệ user adoption.
- [ ] Không trộn calendar weekly active với 7-day grant-cohort use.
- [ ] Gộp nhóm dùng đúng tổng tử số/mẫu số hoặc trọng số quần thể.
- [ ] Không lấy trung bình ba plan rates như tỷ lệ toàn bộ access holders.
- [ ] Khi so plan/cohort, luôn trình bày n và khác biệt quần thể.
- [ ] Không suy plan gây tăng use chỉ từ so sánh mô tả.
- [ ] Nếu A/B, xác định quần thể trước randomization và estimand ITT.
- [ ] Không lọc người exposed/granted hậu treatment rồi coi là ITT nếu trạng thái bị treatment tác động.
- [ ] Có CI/phương pháp bất định phù hợp nếu muốn suy ra quần thể rộng hơn.
- [ ] Không coi CI đẹp là bằng chứng data quality đã đạt.
- [ ] Có metric tree: exposure → attempt → meaningful use → repeat → giá trị.
- [ ] Có guardrails lỗi, latency, ticket, spam, quyền riêng tư hoặc rủi ro phù hợp.
- [ ] Đã phân biệt tín hiệu uptake với bằng chứng **giá trị kinh doanh**.
- [ ] Có cân nhắc selection của nhóm được cấp quyền ban đầu trước khi mở rollout.
- [ ] Khi nguồn entitlement/event chưa tin cậy, sẵn sàng **hoãn kết luận**.
- [ ] Báo rõ điều gì đã đo, điều gì chưa biết và kiểm tra tiếp theo.

**Ghi nhớ:** Muốn đo **tỷ lệ dùng tính năng trên nhóm đã có quyền truy cập**, hãy xây mẫu số từ **quyền truy cập hợp lệ ở đúng thời điểm**, bảo đảm đủ cửa sổ quan sát, rồi đếm **người có hành động có ý nghĩa được xác nhận**. Đừng dùng tất cả registered users thay cho access holders, đừng chỉ lấy người đã nhìn thấy tính năng, và đừng đồng nhất raw event count với số user dùng. Trong DATA_ANALYTICS, một chỉ số có định nghĩa và nguồn đối soát rõ mới giúp phân tích activation, engagement và khuyến nghị sản phẩm đáng tin.
