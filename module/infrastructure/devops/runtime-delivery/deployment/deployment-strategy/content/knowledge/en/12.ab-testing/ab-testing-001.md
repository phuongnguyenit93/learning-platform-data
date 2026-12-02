# Phân biệt mục tiêu thử nghiệm sản phẩm với giảm rủi ro triển khai

**A/B testing** và **Canary deployment** đều có thể chia người dùng hoặc request thành các nhóm, nhưng chúng trả lời hai câu hỏi khác nhau. A/B testing tìm hiểu biến thể sản phẩm nào tạo ra kết quả tốt hơn theo một giả thuyết và chỉ số đã định. Canary deployment kiểm tra phiên bản phần mềm mới có vận hành an toàn trong production hay không trước khi mở rộng phát hành. Nếu nhầm hai mục tiêu này, nhóm có thể kết luận một release an toàn chỉ vì một chỉ số sản phẩm tốt, hoặc tuyên bố một thiết kế sản phẩm tốt hơn chỉ vì phiên bản mới không phát sinh lỗi.

Bài học này thuộc chương **Thử nghiệm A/B** của `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, module so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và rủi ro. Nội dung giúp người học phân biệt mục tiêu, đơn vị phân nhóm, cách đo và tiêu chí quyết định của thử nghiệm sản phẩm với quy trình phát hành an toàn; đồng thời hiểu khi nào có thể kết hợp A/B testing, Canary và feature flag trên Kubernetes hoặc cloud.

## 1. Hai câu hỏi khác nhau

Hãy bắt đầu bằng câu hỏi mà nhóm muốn trả lời.

- **A/B testing:** “Biến thể giao diện hoặc hành vi nào giúp người dùng hoàn thành mục tiêu tốt hơn?” Ví dụ, nút “Thanh toán” ở vị trí A hay B làm tăng tỷ lệ hoàn tất đơn hàng?
- **Canary deployment:** “Phiên bản phần mềm mới có hoạt động ổn định và đúng nghiệp vụ khi nhận traffic production không?” Ví dụ, `checkout-api:v2` có làm tăng 5xx, latency hoặc lỗi tính phí so với `v1` không?

```text
                       Có phiên bản / biến thể mới
                                  |
                    +-------------+-------------+
                    |                           |
                    v                           v
             Mục tiêu sản phẩm             Mục tiêu vận hành
                    |                           |
                    v                           v
                A/B Testing               Canary Deployment
                    |                           |
                    v                           v
          Đo tác động tới outcome       Giới hạn phạm vi release
          và kiểm định giả thuyết       và theo dõi health/SLO
                    |                           |
                    v                           v
          Chọn biến thể tốt hơn        Promote, dừng hoặc rollback
```

Hai phương pháp có thể cùng dùng một bộ định tuyến hoặc feature flag để chia nhóm, nhưng kết quả đo và quyết định cuối cùng vẫn khác nhau. A/B testing không thay thế kiểm tra sức khỏe release; Canary không tự chứng minh biến thể sản phẩm làm tăng chuyển đổi.

## 2. So sánh trực tiếp A/B testing và Canary deployment

| Khía cạnh | A/B testing | Canary deployment |
| --- | --- | --- |
| Mục tiêu | Đo tác động của các biến thể sản phẩm hoặc trải nghiệm | Giảm rủi ro khi đưa phiên bản mới vào production |
| Câu hỏi | Biến thể nào tạo outcome tốt hơn? | Release mới có đủ an toàn để mở rộng không? |
| Giả thuyết | Có giả thuyết về hành vi hoặc kết quả người dùng | Có giả thuyết/tiêu chí về độ ổn định, hiệu năng và tính đúng đắn |
| Nhóm | Control và treatment/variant được phân ngẫu nhiên hoặc theo thiết kế | Stable và candidate/Canary được chọn traffic theo tỷ lệ hoặc cohort |
| Đơn vị phân nhóm | User, account, tenant, session hoặc cụm phù hợp để tránh nhiễm chéo | Request, connection, user/tenant cohort hoặc route tùy kiến trúc |
| Chỉ số chính | Conversion, completion, retention, revenue/user hoặc outcome sản phẩm | Error rate, latency, availability, saturation, lỗi nghiệp vụ và SLO |
| Thời gian | Đủ thời gian để đo outcome và tác động trễ | Đủ mẫu và thời gian để đánh giá rủi ro vận hành ở từng chặng |
| Quyết định | Chọn biến thể, giữ control hoặc thiết kế thử nghiệm tiếp | Promote, giữ nguyên tỷ lệ, dừng hoặc rollback release |
| Rủi ro chính | Sai thiết kế, nhiễm chéo, kết luận thống kê sai hoặc gây hại trải nghiệm | Lỗi phiên bản, dữ liệu không tương thích, thiếu capacity hoặc rollback không an toàn |

Một điểm quan trọng: A/B testing thường cần giữ control và treatment đủ lâu để so sánh outcome. Canary thường tăng tỷ lệ candidate theo các chặng và kết thúc khi release được promote hoặc rollback. Vì vậy không nên tự động kết thúc A/B test ngay khi Canary đã lên 100%; thử nghiệm sản phẩm có thể cần tiếp tục theo dõi outcome theo kế hoạch.

## 3. Ví dụ: thay đổi nút thanh toán và thay đổi dịch vụ checkout

Giả sử nhóm đang làm hai thay đổi khác nhau:

**Thay đổi giao diện:** nhóm muốn biết nút thanh toán màu xanh hay màu cam giúp nhiều người hoàn tất đơn hơn. Cả hai biến thể dùng cùng API, cùng quy trình thanh toán và cùng logic backend. Đây là câu hỏi A/B testing. Nhóm cần chia người dùng thành control và treatment, đo tỷ lệ hoàn tất đơn, đồng thời theo dõi guardrail như lỗi thanh toán và tỷ lệ hủy.

**Thay đổi backend:** nhóm phát hành `checkout-api:v2` với thay đổi connection pool và thuật toán tính phí. Đây là câu hỏi Canary. Nhóm cần gửi một phần traffic tới `v2`, theo dõi 5xx, p95/p99, CPU, lỗi tính phí và đối soát dữ liệu. Nếu các ngưỡng đạt, nhóm tăng traffic; nếu lỗi, dừng hoặc rollback.

Hai thay đổi có thể được kết hợp: dùng Canary để đưa backend `v2` tới một phần traffic, đồng thời chạy A/B test giao diện trên những người dùng đủ điều kiện. Khi đó cần theo dõi riêng hai yếu tố để không nhầm tác động của backend với tác động của giao diện.

## 4. Thiết kế A/B testing đúng mục tiêu

Một A/B test có thể được triển khai bằng feature flag hoặc experiment platform, nhưng trước hết phải có thiết kế thực nghiệm rõ ràng.

### 4.1. Xác định giả thuyết

Giả thuyết nên mô tả thay đổi, đối tượng và kết quả mong đợi. Ví dụ:

> Với người dùng mua sắm trên mobile, chuyển nút thanh toán lên gần phần tổng tiền sẽ làm tăng tỷ lệ hoàn tất checkout mà không làm tăng tỷ lệ thanh toán lỗi hoặc hoàn tiền.

Giả thuyết tốt giúp xác định treatment, control, metric chính, guardrail và khoảng thời gian thử nghiệm. Tránh giả thuyết mơ hồ như “giao diện mới tốt hơn” vì không thể xác định tốt hơn theo tiêu chí nào.

### 4.2. Xác định control và treatment

- **Control:** trải nghiệm hiện tại hoặc phương án chuẩn để so sánh.
- **Treatment:** biến thể mới được thử nghiệm.
- **Eligibility:** tiêu chí xác định ai đủ điều kiện tham gia.
- **Assignment:** cách gán một đơn vị vào control hoặc treatment.

Ví dụ, chỉ người dùng đã đăng nhập, dùng ứng dụng mobile và bắt đầu checkout mới đủ điều kiện. Nhóm có thể gán 50% vào control và 50% vào treatment nếu năng lực và mức rủi ro cho phép. Tỷ lệ 50/50 không bắt buộc; tỷ lệ cần phù hợp với thiết kế, chi phí và mức độ ảnh hưởng của thay đổi.

### 4.3. Chọn đơn vị ngẫu nhiên hóa

Đơn vị phân nhóm phải phù hợp với cách người dùng trải nghiệm và cách dữ liệu được phân tích.

| Đơn vị | Khi phù hợp | Nguy cơ nếu chọn sai |
| --- | --- | --- |
| User ID | Người dùng đăng nhập và có hành trình qua nhiều phiên | Người dùng chưa đăng nhập hoặc đổi tài khoản có thể đổi nhóm |
| Browser/device ID | Trải nghiệm chủ yếu gắn với một trình duyệt/thiết bị | Một người dùng nhiều thiết bị có thể vào cả hai nhóm |
| Session ID | Hành trình ngắn, độc lập trong một phiên | Cùng người dùng có thể nhận hai biến thể ở hai phiên khác nhau |
| Tenant/account ID | B2B hoặc dữ liệu/chính sách được chia sẻ theo tổ chức | Số tenant ít hoặc quy mô tenant không đồng đều làm giảm hiệu lực thống kê |
| Cluster/team/store | Thay đổi tác động tới nhóm có tương tác với nhau | Cần nhiều cluster và phân tích có xét tương quan trong cụm |

Nếu người dùng nhìn thấy nhiều biến thể trong cùng một hành trình, trải nghiệm có thể bị nhiễm chéo. Ví dụ, trang giỏ hàng ở control nhưng trang thanh toán ở treatment có thể làm kết quả khó diễn giải. Dùng assignment ổn định theo user hoặc session phù hợp hơn nếu các bước cần nhất quán.

## 5. Chọn metric chính và guardrail

Một thử nghiệm nên có một metric chính được xác định trước, cùng các metric phụ và guardrail. Việc chọn quá nhiều metric chính rồi chỉ báo cáo metric tốt nhất làm tăng nguy cơ kết luận sai.

Ví dụ cho thử nghiệm nút thanh toán:

| Loại metric | Ví dụ | Vai trò |
| --- | --- | --- |
| Primary metric | Tỷ lệ checkout hoàn tất trên số user đủ điều kiện | Đánh giá giả thuyết chính |
| Secondary metric | Thời gian hoàn tất, số bước, tỷ lệ click nút | Giúp hiểu cơ chế tác động |
| Guardrail | Tỷ lệ thanh toán lỗi, hủy đơn, hoàn tiền, khiếu nại | Phát hiện biến thể làm xấu kết quả khác |
| Diagnostic | Lỗi JavaScript, API latency, crash theo thiết bị | Hỗ trợ tìm nguyên nhân |

Metric cần có định nghĩa chính xác: tử số, mẫu số, cửa sổ đo, cách loại bot/test account và cách xử lý người dùng chưa hoàn tất hành trình. Ví dụ, “conversion rate” có thể là số đơn thanh toán thành công chia cho số user bắt đầu checkout, hoặc chia cho số session có hiển thị trang thanh toán; hai cách tính không giống nhau.

Không dùng metric vận hành thay cho outcome sản phẩm. Tỷ lệ 5xx thấp chứng minh một khía cạnh về độ ổn định, không chứng minh giao diện mới làm người dùng mua hàng nhiều hơn. Ngược lại, conversion tăng cũng không đủ nếu tỷ lệ thanh toán lỗi hoặc hoàn tiền tăng vượt guardrail.

## 6. Phân nhóm, assignment và tính nhất quán

Một assignment đáng tin cậy cần ổn định trong suốt thử nghiệm và có thể tái tạo để phân tích. Có thể dùng random assignment lưu ở experiment service hoặc hash ổn định của định danh cùng seed thử nghiệm.

Ví dụ logic đơn giản:

```text
key = authenticated_user_id
bucket = stable_hash(key, experiment_seed) modulo 100

if bucket < 50:
    variant = "treatment"
else:
    variant = "control"
```

Đây là ví dụ minh họa. Trong hệ thống thật, cần xác định xử lý user không có ID, user đổi tenant, assignment đã tồn tại và cách quản lý seed. Không để client tự chọn variant bằng một query parameter nếu kết quả được dùng như dữ liệu thử nghiệm chính thức.

Ghi lại assignment cùng experiment ID, variant, thời điểm, phiên bản rule và thuộc tính eligibility cần thiết. Khi phân tích, dùng nguyên tắc **intention-to-treat**: phân tích theo nhóm được gán ban đầu, kể cả khi một số người không thực sự sử dụng tính năng, trừ khi thiết kế đã xác định cách phân tích khác. Chỉ phân tích những người đã click hoặc hoàn tất có thể tạo bias vì hành vi đó xảy ra sau khi được gán.

### Kiểm tra Sample Ratio Mismatch (SRM)

Nếu thiết kế chia 50/50 nhưng log cho thấy 70/30, đây là dấu hiệu cần điều tra trước khi diễn giải kết quả. SRM có thể do:

- Một nhánh bị lỗi hoặc không ghi event đầy đủ.
- Eligibility hoặc assignment được áp dụng khác nhau giữa các client.
- User bị gán lại khi đổi thiết bị/session.
- Filter dữ liệu hoặc pipeline analytics làm rơi event ở một nhóm.
- Variant làm thay đổi khả năng ghi nhận outcome.

Không chỉ điều chỉnh số liệu để ép về 50/50. Cần tìm nguyên nhân phân phối lệch, xác minh dữ liệu và quyết định có thể tiếp tục thử nghiệm hay phải khởi động lại.

## 7. Cỡ mẫu, thời gian và ý nghĩa thống kê

Kết quả A/B testing có thể dao động ngẫu nhiên. Nhóm cần xác định trước cỡ mẫu và thời gian tối thiểu thay vì dừng thử nghiệm ngay khi dashboard hiển thị một biến thể đang dẫn trước.

Các khái niệm cơ bản:

- **Baseline rate:** tỷ lệ hiện tại của metric chính, ví dụ 20% checkout completion.
- **Minimum Detectable Effect (MDE):** mức thay đổi nhỏ nhất mà nhóm muốn có khả năng phát hiện, ví dụ tăng tương đối 5% hoặc tăng tuyệt đối 1 điểm phần trăm; phải ghi rõ cách biểu đạt.
- **Significance level (alpha):** xác suất chấp nhận false positive theo thiết kế, thường được chọn trước.
- **Power:** xác suất phát hiện hiệu ứng ở mức MDE nếu hiệu ứng thực sự tồn tại.
- **Sample size:** số đơn vị cần thiết trong mỗi nhóm, phụ thuộc baseline, MDE, alpha, power và cách phân nhóm.

Ví dụ, baseline 20% và MDE tuyệt đối 1 điểm phần trăm nghĩa là nhóm muốn phát hiện mức tăng từ 20% lên 21%. Đây là thay đổi tương đối 5%, nhưng không phải tăng 5 điểm phần trăm. Phân biệt hai cách biểu đạt giúp tránh hiểu sai quy mô hiệu ứng.

Không thể đưa ra cỡ mẫu chính xác chỉ từ tỷ lệ traffic. Cần dùng phương pháp tính cỡ mẫu phù hợp với metric (tỷ lệ, trung bình, count), phân phối dữ liệu, số nhóm, randomization unit và thiết kế. Với thử nghiệm theo tenant/cluster, phải tính đến tương quan trong cụm và thường cần nhiều đơn vị hơn so với randomization độc lập theo user.

### Tránh peeking và dừng tùy tiện

Nếu nhóm liên tục kiểm tra p-value và dừng ngay khi thấy có ý nghĩa thống kê, xác suất false positive có thể tăng. Hãy chọn trước một trong các cách:

- Thiết kế fixed-horizon: kết thúc khi đạt cỡ mẫu và thời gian đã định.
- Thiết kế sequential: dùng phương pháp kiểm định tuần tự với quy tắc dừng được xác định trước.
- Bayesian decision framework: xác định prior, likelihood và ngưỡng quyết định trước khi đọc kết quả.

Không trộn các quy tắc sau khi đã nhìn thấy kết quả. Nếu có lý do an toàn để dừng sớm, ví dụ lỗi thanh toán nghiêm trọng, có thể dừng theo guardrail; đó là quyết định bảo vệ người dùng, không phải kết luận thống kê rằng biến thể thua.

## 8. Những yếu tố làm sai lệch A/B test

Kết quả thử nghiệm chỉ có ý nghĩa nếu nhóm và dữ liệu được thu thập đúng.

| Vấn đề | Biểu hiện | Cách giảm rủi ro |
| --- | --- | --- |
| Selection bias | Hai nhóm khác nhau ngay từ trước thử nghiệm | Randomize đúng đơn vị và kiểm tra cân bằng thuộc tính trước thử nghiệm |
| Sample Ratio Mismatch | Số lượng nhóm lệch khỏi tỷ lệ dự kiến | Kiểm tra assignment, eligibility và pipeline event |
| Novelty effect | Người dùng phản ứng mạnh vì tính năng mới lạ lúc đầu | Chọn thời gian quan sát đủ dài và xem hiệu ứng theo thời gian |
| Seasonality | Hành vi thay đổi theo ngày, giờ, kỳ lương hoặc chiến dịch | Chạy qua chu kỳ phù hợp, so sánh đồng thời control/treatment |
| Interference | Người dùng ở hai nhóm ảnh hưởng lẫn nhau | Randomize theo tenant/cluster hoặc dùng thiết kế phù hợp |
| Metric instrumentation | Event bị thiếu hoặc định nghĩa thay đổi giữa nhóm | Kiểm thử event, version schema và pipeline trước khi bắt đầu |
| Multiple comparisons | Thử nhiều metric/segment rồi chỉ chọn kết quả tốt | Xác định metric chính và điều chỉnh phân tích khi cần |
| Peeking | Dừng thử nghiệm theo dao động tạm thời | Dùng quy tắc fixed-horizon hoặc sequential đã định trước |
| Attrition | Một nhóm mất người dùng hoặc event nhiều hơn | Theo dõi tỷ lệ mất dữ liệu và phân tích theo assignment ban đầu |

Phân tích theo segment có thể hữu ích để hiểu tác động khác nhau giữa mobile/desktop hoặc nhóm khách hàng, nhưng nên phân biệt segment đã định trước với segment được tìm ra sau khi xem dữ liệu. Phát hiện sau thử nghiệm thường cần xác nhận bằng một thử nghiệm độc lập.

## 9. Canary dùng metric khác với A/B testing

Canary thường cần các chỉ số phản ánh độ an toàn của release và năng lực phục vụ. Một bảng tiêu chí có thể gồm:

| Nhóm | Metric Canary | Quyết định được hỗ trợ |
| --- | --- | --- |
| Reliability | 5xx, timeout, crash, restart | Dừng hoặc tiếp tục mở rộng |
| Latency | p95/p99, thời gian end-to-end | Đánh giá trải nghiệm kỹ thuật và SLO |
| Saturation | CPU, RAM, throttling, queue lag, connection pool | Kiểm tra khả năng chịu tải |
| Data correctness | Lỗi constraint, bản ghi trùng/mất, đối soát | Xác định release có làm sai dữ liệu không |
| Business guardrail | Thanh toán lỗi, đơn thất bại, hoàn tiền | Ngăn lỗi kỹ thuật gây thiệt hại nghiệp vụ |
| Coverage | Request, endpoint, cohort và số mẫu theo release | Xác định đã quan sát đủ phạm vi chưa |

Canary cũng có thể theo dõi conversion hoặc revenue như guardrail, nhưng mục tiêu chính vẫn là quyết định release có an toàn để mở rộng hay không. Một Canary không cần chứng minh treatment tăng conversion so với control để được promote nếu thay đổi không nhằm cải thiện conversion; nó cần chứng minh phiên bản đáp ứng tiêu chí vận hành và nghiệp vụ đã đặt.

## 10. Kết hợp A/B testing và Canary mà không trộn kết luận

Khi vừa có thay đổi sản phẩm vừa có thay đổi mã, cần tách hai lớp quyết định:

1. **Release safety gate:** dùng Canary để kiểm tra candidate có lỗi, latency, tài nguyên hoặc dữ liệu bất thường không.
2. **Product experiment:** dùng A/B testing để đo outcome của biến thể so với control theo giả thuyết.

Một kiến trúc minh họa:

```text
User / Request
      |
      v
Release router (stable v1 / candidate v2)
      |
      v
Feature / experiment assignment
      |
      +-----------------------------+
      |                             |
      v                             v
Control experience              Treatment experience
      |                             |
      +--------------+--------------+
                     |
                     v
              Product outcome events

Canary gate theo dõi riêng:
release, 5xx, latency, saturation, data correctness
```

Trong thực tế, thứ tự router và experiment assignment phụ thuộc mục tiêu. Nếu chỉ muốn đánh giá một thay đổi UI, cả control và treatment nên chạy trên cùng phiên bản backend ổn định để tránh confounding. Nếu đang Canary backend mới, có thể giới hạn A/B test trong cohort mà cả hai biến thể đều được hỗ trợ và phân tích riêng theo release.

Ví dụ thiết kế hai giai đoạn:

- Giai đoạn 1: Canary backend `v2` với cùng trải nghiệm sản phẩm, kiểm tra SLO và dữ liệu; không thay đổi UI.
- Giai đoạn 2: khi backend `v2` ổn định, chạy A/B test hai cách trình bày checkout trên cùng release `v2`.

Cách tách này giúp nhóm biết thay đổi backend có an toàn không và thay đổi giao diện có cải thiện outcome không. Nếu hai thay đổi được bật cùng lúc mà không có thiết kế phân tích phù hợp, rất khó biết nguyên nhân của conversion hoặc error thay đổi.

### Khi nào cần factorial hoặc multi-factor experiment?

Nếu mục tiêu thực sự là đo cả hai yếu tố — ví dụ backend v1/v2 và UI A/B — có thể thiết kế factorial experiment với các nhóm kết hợp. Tuy nhiên, cần đủ cỡ mẫu, randomization phù hợp và phân tích interaction giữa các yếu tố. Không nên tạo bốn nhóm chỉ vì có thể; phải có giả thuyết và năng lực phân tích cho từng hiệu ứng.

## 11. Dùng feature flag cho A/B testing

Feature flag có thể gán variant cho người dùng, nhưng một flag boolean đơn giản không tự cung cấp đầy đủ nền tảng thử nghiệm. Hệ thống cần hỗ trợ assignment ổn định, exposure event, experiment metadata và phân tích outcome.

Ví dụ logic minh họa:

```javascript
const assignment = await experiments.assign("checkout_button_test", {
  userKey: authenticatedUser.id,
  fallback: "control"
});

if (assignment.variant === "treatment") {
  renderCheckoutButton("primary-top");
} else {
  renderCheckoutButton("primary-bottom");
}

trackExposure({
  experimentId: "checkout_button_test",
  variant: assignment.variant
});
```

Đây là pseudo-code, không phải API chuẩn của một SDK cụ thể. `trackExposure` nên ghi nhận thời điểm người dùng thực sự có cơ hội nhìn thấy biến thể theo định nghĩa của thử nghiệm; chỉ ghi assignment ở server có thể không đủ nếu giao diện chưa được render. Event cần có experiment ID, variant, unit key giả danh và schema version phù hợp.

Không dùng query parameter do người dùng tự sửa làm assignment chính thức. Lấy user/tenant từ identity đã xác thực, giữ assignment ổn định và tránh ghi thông tin cá nhân rõ vào event analytics.

## 12. Dữ liệu, quyền riêng tư và tác động tới người dùng

A/B testing xử lý dữ liệu về hành vi và kết quả người dùng. Trước khi chạy, cần xác định dữ liệu nào được thu thập, mục đích, thời gian lưu, quyền truy cập và cách xử lý yêu cầu quyền riêng tư.

- Thu thập tối thiểu event và thuộc tính cần cho giả thuyết.
- Dùng ID giả danh cho phân tích khi có thể; không đưa email, số điện thoại hoặc token vào metric label.
- Giới hạn quyền xem dữ liệu thử nghiệm và audit truy cập.
- Tránh thử nghiệm làm giảm khả năng tiếp cận, gây nhầm lẫn hoặc tạo thiệt hại không hợp lý cho một nhóm người dùng.
- Định nghĩa guardrail cho thanh toán, bảo mật, lỗi dữ liệu, khiếu nại và các chỉ số bảo vệ người dùng.
- Ghi lại thay đổi, thời gian thử nghiệm, đối tượng đủ điều kiện và cách người dùng được gán nhóm.

Không nên giữ một biến thể gây hại chỉ để đạt cỡ mẫu hoặc chờ ý nghĩa thống kê. Guardrail an toàn có quyền dừng thử nghiệm theo quy tắc đã thống nhất.

## 13. Quy trình vận hành một A/B test

Một quy trình đầy đủ có thể gồm:

1. **Đặt câu hỏi:** xác định vấn đề sản phẩm và giả thuyết có thể kiểm chứng.
2. **Thiết kế:** chọn control/treatment, eligibility, randomization unit, primary metric, guardrail, MDE, alpha, power và quy tắc dừng.
3. **Kiểm tra tracking:** xác minh assignment, exposure, outcome event, loại bot và pipeline analytics.
4. **QA biến thể:** kiểm thử cả hai nhánh trên các thiết bị, trình duyệt và luồng nghiệp vụ liên quan.
5. **Khởi chạy:** bật experiment theo tỷ lệ đã định, xác minh phân phối và kiểm tra SRM.
6. **Giám sát:** theo dõi guardrail, chất lượng dữ liệu và các lỗi có thể gây hại; không diễn giải kết quả tạm thời như kết luận cuối.
7. **Phân tích:** dùng phương pháp đã định trước, báo cáo hiệu ứng, khoảng tin cậy/độ bất định, cỡ mẫu và giới hạn.
8. **Quyết định:** chọn treatment, giữ control, thử nghiệm lại hoặc không triển khai dựa trên kết quả và guardrail.
9. **Kết thúc:** tắt experiment, chốt biến thể mặc định, xóa flag tạm thời và lưu báo cáo.

Nếu biến thể thắng về metric chính nhưng vi phạm guardrail, không nên triển khai chỉ dựa vào metric chính. Nếu kết quả không có ý nghĩa thống kê, điều đó không tự chứng minh hai biến thể tương đương; có thể thử nghiệm thiếu cỡ mẫu hoặc hiệu ứng nhỏ hơn MDE.

## 14. Thực hành: phân biệt A/B testing với Canary trong checkout

**Bối cảnh:** nhóm Checkout chuẩn bị hai thay đổi:

- Backend `checkout-api:v2` tối ưu truy vấn và thay đổi cách tính phí.
- Giao diện mới đưa nút thanh toán lên gần phần tổng tiền.

Nhóm muốn giảm rủi ro phát hành backend và đo xem giao diện mới có cải thiện tỷ lệ hoàn tất checkout hay không.

### Phần A — Thiết kế Canary cho backend

1. Giữ logic UI giống nhau ở mọi người dùng.
2. Đưa một tỷ lệ nhỏ request tới `checkout-api:v2` bằng router/gateway.
3. Theo dõi 5xx, timeout, p95/p99, CPU/RAM, lỗi tính phí và đối soát đơn.
4. Đặt ngưỡng dừng và điều kiện promote trước khi tăng tỷ lệ.
5. Nếu đạt, tăng traffic theo chặng; nếu không đạt, đưa traffic về stable và kiểm tra dữ liệu.

### Phần B — Thiết kế A/B test cho giao diện

1. Viết giả thuyết về vị trí nút và tỷ lệ checkout hoàn tất.
2. Chọn user đã đăng nhập và bắt đầu checkout làm đối tượng đủ điều kiện.
3. Randomize ổn định theo user ID; chia control và treatment theo tỷ lệ đã định.
4. Đặt primary metric là tỷ lệ checkout hoàn tất; guardrail gồm thanh toán lỗi, hủy đơn và hoàn tiền.
5. Tính cỡ mẫu theo baseline và MDE; xác định thời gian chạy qua chu kỳ sử dụng phù hợp.
6. Kiểm tra event exposure, outcome và SRM trước khi diễn giải kết quả.

### Phần C — Kết hợp và phân tích riêng

1. Chỉ bắt đầu A/B test sau khi backend candidate đã vượt qua release safety gate, hoặc thiết kế phân tích có thể tách hiệu ứng backend và UI.
2. Ghi release ID và experiment variant trong telemetry.
3. So sánh SLO theo release; so sánh outcome sản phẩm theo variant.
4. Kiểm tra có sự mất cân bằng giữa variant và release hay không.
5. Báo cáo riêng quyết định promote backend và quyết định chọn UI.

### Phiếu ghi kết quả

| Hạng mục | Canary backend | A/B test giao diện |
| --- | --- | --- |
| Câu hỏi | `v2` có vận hành an toàn không? | Vị trí nút nào cải thiện checkout completion? |
| Nhóm | Stable `v1` và candidate `v2` | Control UI và treatment UI |
| Đơn vị phân nhóm | Request/cohort theo routing policy | User ID đã xác thực |
| Chỉ số chính | Error rate, latency, data correctness theo release | Checkout completion theo user đủ điều kiện |
| Guardrail | SLO, CPU/RAM, queue, lỗi tính phí | Thanh toán lỗi, hủy đơn, hoàn tiền |
| Điều kiện kết thúc | Promote/dừng/rollback theo release gate | Đủ cỡ mẫu/thời gian và quy tắc thống kê |
| Quyết định | Mở rộng hoặc rollback backend | Chọn biến thể hoặc không kết luận |

## 15. Tiêu chí hoàn thành bài thực hành

Người học hoàn thành bài khi có thể:

1. Nêu được câu hỏi khác nhau mà A/B testing và Canary deployment giải quyết.
2. So sánh mục tiêu, nhóm, đơn vị phân nhóm, metric và tiêu chí quyết định của hai kỹ thuật.
3. Thiết kế control/treatment, eligibility và randomization unit phù hợp với hành trình người dùng.
4. Chọn primary metric, secondary metric và guardrail với định nghĩa tử số/mẫu số rõ ràng.
5. Giải thích baseline, MDE, alpha, power, cỡ mẫu, SRM và nguy cơ peeking.
6. Dùng Canary để kiểm tra release safety bằng SLO, telemetry và data correctness.
7. Kết hợp feature flag, Canary và A/B test mà không trộn tác động sản phẩm với tác động của phiên bản backend.
8. Báo cáo kết quả cùng giới hạn, chất lượng dữ liệu và quy tắc dừng đã xác định.

A/B testing giúp nhóm học điều gì tạo ra kết quả sản phẩm tốt hơn; Canary giúp nhóm phát hành phiên bản mới với phạm vi rủi ro được kiểm soát. Có thể dùng chung hạ tầng định tuyến và feature flag, nhưng phải giữ riêng giả thuyết, metric, cách phân tích và quyết định của từng quy trình.
