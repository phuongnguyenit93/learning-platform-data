# Xác định cỡ mẫu tối thiểu và xử lý hệ thống có ít lưu lượng

**Chương: Triển khai Canary**

Bài học thuộc dịch vụ `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`. Canary đưa một phần traffic production đến phiên bản mới trong khi phần còn lại tiếp tục dùng phiên bản ổn định. Nhóm vận hành quan sát chất lượng của hai nhóm trước khi tăng tỷ lệ traffic hoặc hoàn tất phát hành.

Quyết định tăng traffic cần dựa trên số liệu đủ đại diện. Với hệ thống có ít request, một khoảng thời gian không thấy lỗi có thể chỉ phản ánh số mẫu quá nhỏ. Bài học này hướng dẫn xác định đơn vị quan sát, baseline, mức thay đổi cần phát hiện, cỡ mẫu, thời gian thu thập và cách bổ sung bằng chứng khi traffic thấp.

## 1. Cỡ mẫu trả lời câu hỏi gì?

Cỡ mẫu là số quan sát cần thu thập để đánh giá một chỉ số với mức độ chắc chắn đã chọn. Trong Canary, câu hỏi thường gặp là:

- Tỷ lệ lỗi của phiên bản mới có tăng so với phiên bản ổn định không?
- Độ trễ p95 hoặc p99 có vượt mức chấp nhận không?
- Tỷ lệ thanh toán, đăng ký hoặc xử lý job thành công có giảm không?
- Đã quan sát đủ request, người dùng hoặc giao dịch để tăng traffic chưa?

Không có một con số mẫu tối thiểu dùng được cho mọi dịch vụ. Cỡ mẫu phụ thuộc vào:

1. **Baseline:** mức bình thường của metric trước phát hành.
2. **Mức thay đổi cần phát hiện (MDE):** thay đổi nhỏ nhất có ý nghĩa vận hành mà nhóm muốn nhận diện.
3. **Mức ý nghĩa (alpha):** xác suất chấp nhận cảnh báo dương tính giả theo thiết kế kiểm định.
4. **Power:** xác suất phát hiện thay đổi đã định nghĩa nếu thay đổi đó thực sự xảy ra.
5. **Đơn vị quan sát:** request, phiên người dùng, tài khoản, giao dịch hay job.
6. **Phân bổ traffic:** tỷ lệ Canary và Stable, cùng mức độ độc lập của các quan sát.
7. **Tính đại diện:** thời điểm, route, vùng, loại người dùng và loại dữ liệu được bao phủ.

Cỡ mẫu chỉ có ý nghĩa khi cách lấy mẫu và metric phù hợp với rủi ro cần phát hiện. Hàng chục nghìn request đến một endpoint health đơn giản không thể thay thế vài trăm giao dịch checkout thực tế nếu điều cần bảo vệ là tỷ lệ checkout thành công.

## 2. Chọn metric và đơn vị quan sát trước khi tính mẫu

Trước khi tính, hãy xác định rõ tử số, mẫu số và nhóm so sánh.

| Metric | Tử số / giá trị đo | Mẫu số / đơn vị quan sát | Lưu ý |
|---|---|---|---|
| HTTP 5xx rate | Số request 5xx | Tổng request hợp lệ | Phân biệt lỗi do client, dependency và phiên bản |
| Timeout rate | Số request timeout | Tổng request có thể timeout | Dùng cùng timeout policy ở hai nhóm |
| Tỷ lệ giao dịch thành công | Số giao dịch hoàn tất | Số giao dịch bắt đầu hợp lệ | Theo dõi theo transaction ID, tránh đếm retry thành giao dịch mới |
| Tỷ lệ job thành công | Job hoàn tất đúng hạn | Job được nhận xử lý | Phân biệt loại job và độ phức tạp |
| Session failure | Session bị lỗi hoặc mất trạng thái | Session hoạt động | Một người có nhiều request nhưng chỉ là một session |
| Latency | Thời gian phản hồi | Tập request đại diện | So sánh phân phối và percentile, không chỉ trung bình |
| CPU/memory | Mức sử dụng theo thời gian | Pod hoặc khoảng thời gian | Cần so sánh cùng tải và cùng loại workload |

Chọn đơn vị quan sát theo cách phiên bản được phân phối:

- Nếu load balancer chọn phiên bản theo từng request và các request gần độc lập, request có thể là đơn vị phù hợp.
- Nếu một người dùng được ghim vào một phiên bản trong cả session, đơn vị phân bổ có thể là user hoặc session.
- Nếu một tenant hoặc tài khoản có nhiều request liên quan, cần xem xét tương quan trong cùng tenant.
- Với giao dịch có nhiều lần retry, hãy định nghĩa một giao dịch logic và theo dõi toàn bộ vòng đời của nó.

Không coi các request lặp từ cùng một người dùng là hoàn toàn độc lập nếu hành vi của chúng tương quan. Khi phân bổ theo user, tenant hoặc session, cỡ mẫu cần tính theo số đơn vị độc lập đó hoặc điều chỉnh cho hiệu ứng nhóm.

## 3. Thiết lập baseline và mức thay đổi cần phát hiện

Baseline nên lấy từ phiên bản Stable trong điều kiện tải có thể so sánh với Canary. Có thể dùng cửa sổ gần đây đủ dài để bao phủ biến động theo giờ, ngày trong tuần và loại traffic.

Ví dụ:

- HTTP 5xx rate của Stable: 1%.
- Nhóm muốn phát hiện mức tăng lên 2%.
- Mức chênh lệch tuyệt đối cần phát hiện: 1 điểm phần trăm.
- Alpha hai phía: 5%.
- Power mục tiêu: 80%.

Đây là ví dụ tính toán cho metric tỷ lệ lỗi nhị phân. Mức 1% lên 2% là MDE trong ví dụ, không phải ngưỡng phù hợp cho mọi hệ thống. Với thanh toán hoặc an toàn dữ liệu, một mức tăng nhỏ hơn có thể đã không chấp nhận được; mức MDE càng nhỏ thường đòi hỏi nhiều mẫu hơn.

Phân biệt hai cách diễn đạt:

- **Chênh lệch tuyệt đối:** từ 1% lên 2% là tăng 1 điểm phần trăm.
- **Thay đổi tương đối:** từ 1% lên 2% là tỷ lệ lỗi tăng 100% so với baseline.

Trong Canary, cần ghi rõ cách diễn đạt để tránh đặt ngưỡng sai.

## 4. Tính cỡ mẫu cho một tỷ lệ

Nếu mục tiêu là ước lượng một tỷ lệ với biên sai số E ở mức tin cậy đã chọn, công thức xấp xỉ cho mẫu độc lập là:

```text
n ≈ z² × p × (1 - p) / E²
```

Trong đó:

- `n` là số quan sát cần thu thập.
- `p` là tỷ lệ dự kiến.
- `E` là biên sai số tuyệt đối mong muốn.
- `z` là hệ số theo mức tin cậy; với khoảng tin cậy 95% hai phía, z xấp xỉ 1,96.

Khi chưa biết p, dùng p = 0,5 cho ước lượng bảo thủ vì p(1-p) đạt cực đại tại 0,5.

Ví dụ, muốn ước lượng một tỷ lệ chưa biết với độ chính xác khoảng ±1 điểm phần trăm ở mức tin cậy 95%:

```text
n ≈ 1,96² × 0,5 × 0,5 / 0,01²
  ≈ 9.604 quan sát
```

Nếu metric là lỗi hiếm và baseline đã biết gần đúng, có thể dùng p dự kiến để tính mẫu nhỏ hơn cho mục tiêu ước lượng. Tuy nhiên, khi cần **so sánh hai phiên bản và phát hiện mức tăng lỗi**, phải tính cỡ mẫu cho phép so sánh hai tỷ lệ, không chỉ dùng công thức ước lượng một tỷ lệ.

Với tỷ lệ lỗi nhỏ, không nên chỉ dùng xấp xỉ chuẩn khi số lỗi kỳ vọng rất thấp. Hãy dùng khoảng tin cậy Wilson hoặc exact binomial để trình bày độ bất định.

## 5. Tính cỡ mẫu để so sánh Canary và Stable

Với hai nhóm độc lập, phân bổ mẫu bằng nhau và metric dạng tỷ lệ, công thức xấp xỉ thường dùng là:

```text
n mỗi nhóm ≈
[ z(1-α/2) × √(2 × p̄ × (1-p̄))
  + z(1-β) × √(p0 × (1-p0) + p1 × (1-p1)) ]²
/ (p1 - p0)²
```

Trong đó:

- `p0` là tỷ lệ lỗi baseline.
- `p1` là tỷ lệ lỗi mới cần phát hiện.
- `p̄ = (p0 + p1) / 2`.
- `α` là mức ý nghĩa.
- `1-β` là power.
- `n` là số quan sát cần có trong mỗi nhóm khi phân bổ bằng nhau.

Ví dụ với baseline 1%, cần phát hiện lỗi tăng lên 2%, alpha 5% hai phía và power 80%, phép tính xấp xỉ cho kết quả khoảng **2.300 quan sát mỗi nhóm**. Đây là mức minh họa cho hai nhóm độc lập, không điều chỉnh cho phân nhóm, tương quan hoặc nhiều lần kiểm tra trong quá trình rollout.

Với Canary chỉ nhận 5% traffic, nhóm Canary là nhóm thu thập mẫu chậm hơn. Khi Canary có 2.300 request hợp lệ, Stable đã nhận phần lớn traffic còn lại; cần bảo đảm nhóm Stable cũng được lấy mẫu trong cùng thời gian và điều kiện tương đương.

Nếu tỷ lệ phân bổ hai nhóm rất khác nhau, cỡ mẫu tối ưu không còn là công thức phân bổ bằng nhau ở trên. Hãy dùng công cụ thống kê hỗ trợ phân bổ không cân bằng hoặc chọn trước số mẫu tối thiểu cho từng nhóm. Không được coi số mẫu Stable rất lớn là bù được cho số mẫu Canary quá nhỏ.

## 6. Ước lượng thời gian đạt cỡ mẫu trong traffic thấp

Khi biết tổng tốc độ request hợp lệ và tỷ lệ traffic Canary, có thể ước lượng thời gian thu thập:

```text
Tốc độ mẫu Canary = Tổng tốc độ request × Tỷ lệ Canary
Thời gian đạt mẫu = Cỡ mẫu Canary / Tốc độ mẫu Canary
```

Ví dụ cần 2.300 request Canary:

| Tổng traffic hợp lệ | Canary weight | Tốc độ Canary | Thời gian ước tính |
|---:|---:|---:|---:|
| 1 request/giây | 5% | 0,05 request/giây | Khoảng 12,8 giờ |
| 1 request/giây | 10% | 0,10 request/giây | Khoảng 6,4 giờ |
| 0,2 request/giây | 5% | 0,01 request/giây | Khoảng 64 giờ |
| 0,2 request/giây | 20% | 0,04 request/giây | Khoảng 16 giờ |

Đây là ước lượng lý tưởng giả định traffic ổn định, mọi request đều hợp lệ và phân bổ đúng trọng số. Thời gian thực tế có thể dài hơn do giờ thấp điểm, session affinity, route không được chọn ngẫu nhiên, request bị loại khỏi metric hoặc traffic tập trung vào một số người dùng.

Tăng Canary weight giúp thu thập mẫu nhanh hơn nhưng đồng thời tăng số người dùng có thể chịu ảnh hưởng. Chỉ tăng tỷ lệ khi nhóm vận hành chấp nhận mức phơi nhiễm cao hơn và đã xác minh các guardrail hiện tại.

Không nên chọn tỷ lệ Canary chỉ để đạt mẫu nhanh. Hãy xác định mức rủi ro tối đa trước, sau đó tính thời gian quan sát tương ứng.

## 7. Đọc khoảng tin cậy và xử lý trường hợp không có lỗi

Một kết quả quan sát cần được đọc cùng khoảng tin cậy. Tỷ lệ lỗi 0/100 không chứng minh phiên bản không có lỗi; nó chỉ nói rằng chưa quan sát thấy lỗi trong 100 mẫu.

Khi không có sự kiện lỗi trong n quan sát độc lập, quy tắc gần đúng “3/n” cho cận trên 95% của tỷ lệ lỗi:

```text
Cận trên 95% ≈ 3 / n
```

Ví dụ:

| Quan sát | Lỗi ghi nhận | Cận trên 95% xấp xỉ |
|---:|---:|---:|
| 100 request | 0 | 3% |
| 300 request | 0 | 1% |
| 1.000 request | 0 | 0,3% |
| 3.000 request | 0 | 0,1% |

Vì vậy, nếu Canary chỉ có 100 request và không thấy lỗi, chưa đủ bằng chứng để kết luận tỷ lệ lỗi thấp hơn 0,1%. Muốn chứng minh một mức lỗi hiếm hơn, cần số mẫu lớn hơn đáng kể hoặc kết hợp phương pháp kiểm tra khác.

Nên báo cáo đồng thời:

- Số request Canary và Stable.
- Số lỗi và tỷ lệ lỗi.
- Khoảng tin cậy của từng nhóm hoặc chênh lệch giữa hai nhóm.
- Thời gian thu thập và phân bố traffic.
- Các route, vùng hoặc loại người dùng được bao phủ.

Với tỷ lệ hiếm, dùng Wilson hoặc exact binomial thay vì chỉ dựa vào xấp xỉ chuẩn. Nếu khoảng tin cậy còn bao gồm cả mức tăng có thể gây hại, kết quả nên được coi là chưa đủ bằng chứng.

## 8. Latency và metric không phải tỷ lệ cần cỡ mẫu khác

Công thức tỷ lệ lỗi không áp dụng trực tiếp cho p95/p99 latency, CPU, memory hoặc giá trị liên tục.

Với latency:

- So sánh phân phối của Canary và Stable dưới tải tương đương.
- Theo dõi p50, p95, p99 và tỷ lệ vượt SLO.
- Dùng histogram có bucket phù hợp, tránh chỉ lưu một giá trị trung bình.
- Có thể dùng bootstrap hoặc phương pháp thống kê phù hợp để ước lượng khoảng tin cậy cho percentile.
- Đảm bảo số request đủ lớn ở phần đuôi phân phối; p99 của 100 request chỉ dựa trên khoảng một quan sát ở đuôi và rất không ổn định.

Với chỉ số nghiệp vụ, chọn đơn vị logic như giao dịch, tài khoản hoặc job. Một tài khoản có hàng nghìn request không đồng nghĩa có hàng nghìn người dùng độc lập. Với metric theo user hoặc tenant, phân tích theo nhóm phân bổ thực tế.

Không gộp tất cả route thành một tỷ lệ nếu một route quan trọng có thể bị che khuất bởi lượng lớn request ở route ít rủi ro. Hãy định nghĩa metric cho các luồng quan trọng trước khi phát hành.

## 9. Traffic thấp: các phương án tăng chất lượng bằng chứng

Khi hệ thống có ít traffic, có thể kết hợp nhiều phương án. Mỗi phương án trả lời một câu hỏi khác nhau và có giới hạn riêng.

| Phương án | Cách áp dụng | Giá trị | Giới hạn |
|---|---|---|---|
| Kéo dài thời gian Canary | Giữ tỷ lệ nhỏ qua nhiều chu kỳ hoạt động | Thu thập thêm mẫu production và bao phủ giờ/ngày khác nhau | Phát hành kéo dài; vẫn có thể không đủ mẫu |
| Tăng tỷ lệ có kiểm soát | Tăng từ 5% lên 10% hoặc 20% sau khi guardrail đạt | Tăng tốc độ lấy mẫu | Tăng phạm vi ảnh hưởng nếu phiên bản có lỗi |
| Cohort có chủ đích | Chọn nhân viên nội bộ, tenant thử nghiệm hoặc nhóm người dùng đại diện | Kiểm tra luồng ít gặp và trải nghiệm end-to-end | Không đại diện hoàn toàn cho toàn bộ traffic |
| Synthetic monitoring | Tạo request định kỳ cho luồng quan trọng | Kiểm tra tính sẵn sàng và luồng nghiệp vụ có kiểm soát | Không thay thế hành vi người dùng production; cần tránh side effect |
| Shadow traffic | Nhân bản request production sang Green nhưng không gửi response Green về người dùng | So sánh hành vi hoặc latency mà không chuyển response | Có thể tăng tải; phải chặn ghi và side effect |
| Replay dữ liệu | Phát lại request đã ẩn danh trong staging hoặc môi trường cô lập | Tạo tải lặp lại được và kiểm tra tính tương thích | Dữ liệu lịch sử có thể không phản ánh trạng thái production hiện tại |
| Load test | Tạo tải đại diện trong môi trường kiểm thử | Kiểm tra capacity, saturation và hiệu năng | Không chứng minh đầy đủ hành vi dưới trạng thái production thật |
| Kiểm tra offline | Unit, integration, contract, migration và replay test | Phát hiện lỗi trước khi nhận traffic thật | Không thay thế Canary production |

### 9.1. Kéo dài thời gian thay vì tăng rủi ro quá sớm

Nếu Canary chỉ có vài request mỗi giờ, giữ một tỷ lệ nhỏ qua nhiều chu kỳ có thể an toàn hơn việc tăng ngay lên tỷ lệ lớn. Cần bao phủ:

- Giờ cao điểm và thấp điểm.
- Ngày làm việc và cuối tuần nếu hành vi khác nhau.
- Các loại người dùng, tenant và route.
- Tác vụ nền hoặc batch theo lịch.
- Chu kỳ hết hạn token, refresh session hoặc xử lý queue.

Thời gian quan sát cần gắn với chu kỳ nghiệp vụ. Một ứng dụng chỉ có job chạy mỗi đêm không thể được đánh giá đầy đủ sau 30 phút dù đã có một số request API.

### 9.2. Tăng tỷ lệ Canary có điều kiện

Có thể dùng các bước như 1%, 5%, 10%, 20%, 50%, 100%, nhưng đây chỉ là lộ trình ví dụ. Mỗi bước cần:

1. Đạt ngưỡng guardrail đã định.
2. Có đủ mẫu tối thiểu cho metric đang xét hoặc ghi rõ bằng chứng còn thiếu.
3. Không có lỗi nghiêm trọng, lỗi dữ liệu hoặc side effect không mong muốn.
4. Đủ capacity để nhóm Canary tăng tải.
5. Có khả năng dừng hoặc chuyển traffic về Stable.

Nếu hệ thống ít traffic, tỷ lệ 5% có thể chỉ nhận một vài request trong nhiều giờ. Tăng lên 20% giúp tăng tốc lấy mẫu nhưng phải cân nhắc mức ảnh hưởng tối đa nếu phiên bản lỗi. Có thể giới hạn Canary theo một số tenant thử nghiệm để tăng độ tập trung, đồng thời theo dõi rằng cohort đó có đại diện cho luồng cần kiểm tra hay không.

### 9.3. Shadow traffic và replay an toàn

Shadow traffic gửi bản sao request đến Green trong khi response thật vẫn đến từ Blue. Cần bảo đảm:

- Request Green không ghi database production hoặc phát sinh side effect.
- Các thao tác gửi email, thanh toán, webhook, publish message và tạo job được vô hiệu hóa hoặc chuyển sang sandbox.
- Dữ liệu nhạy cảm được xử lý theo chính sách bảo vệ dữ liệu.
- Tải nhân đôi không làm quá tải database hoặc downstream.
- Kết quả so sánh theo cùng request ID và release ID.

Replay cần dùng dữ liệu được phép sử dụng, đã loại bỏ hoặc giả danh thông tin nhạy cảm khi cần. Không phát lại các thao tác ghi production như thể chúng là request mới.

## 10. Tránh kết luận sai khi traffic ít hoặc phân bổ lệch

Các tình huống sau có thể làm số liệu Canary không đáng tin:

- **Session affinity:** weight 10% không nhất thiết có nghĩa 10% request được phân bổ cho Canary; một số session có thể tạo rất nhiều request cùng backend.
- **Traffic không đại diện:** nhóm thử nghiệm chỉ dùng một route hoặc một loại tài khoản nên bỏ sót luồng khác.
- **Giờ hoạt động khác nhau:** Canary chạy ban đêm còn Stable được so sánh bằng số liệu ban ngày.
- **Retry làm phình mẫu:** một request lỗi được retry nhiều lần có thể tạo nhiều bản ghi và làm sai mẫu số.
- **Mix traffic khác nhau:** Canary nhận nhiều request nặng hơn hoặc nhẹ hơn Stable.
- **Cỡ mẫu theo tenant quá nhỏ:** vài tenant lớn chi phối toàn bộ metric.
- **Nhiều lần xem kết quả:** liên tục kiểm tra và dừng ngay khi một lần thấy kết quả thuận lợi làm tăng nguy cơ kết luận dương tính giả.
- **Metric bị thiếu:** log hoặc trace của Green không gắn release ID nên không phân biệt được phiên bản.

Biện pháp kiểm soát:

1. Dùng cùng định nghĩa metric và cách lọc request cho cả hai nhóm.
2. Gắn version, release ID, route, region và cohort vào telemetry.
3. Phân bổ ngẫu nhiên theo đúng đơn vị quan sát nếu hạ tầng hỗ trợ.
4. So sánh các nhóm traffic tương đồng hoặc phân tầng theo route/tenant.
5. Loại retry trùng theo request hoặc transaction ID khi tính metric phù hợp.
6. Định nghĩa trước thời điểm đánh giá, cỡ mẫu và ngưỡng dừng.
7. Nếu cần kiểm tra liên tục, dùng phương pháp sequential testing hoặc quy tắc dừng đã thiết kế trước; không áp dụng tùy tiện cùng một ngưỡng kiểm định lặp lại mỗi phút.

## 11. Quy tắc quyết định khi chưa đủ mẫu

Kết quả Canary nên có ít nhất ba trạng thái:

| Trạng thái | Điều kiện | Hành động |
|---|---|---|
| Pass | Đủ mẫu, khoảng tin cậy và guardrail nằm trong ngưỡng chấp nhận, không có lỗi nghiêm trọng | Có thể tăng traffic theo bước đã định |
| Fail | Vượt ngưỡng lỗi, có lỗi dữ liệu/an toàn hoặc metric nghiệp vụ giảm vượt giới hạn | Dừng rollout, đưa traffic về Stable hoặc rollback theo runbook |
| Inconclusive | Chưa đủ mẫu, khoảng tin cậy quá rộng hoặc traffic không đại diện | Giữ nguyên tỷ lệ, kéo dài quan sát hoặc bổ sung bằng chứng |

Không đổi trạng thái Inconclusive thành Pass chỉ vì chưa quan sát thấy lỗi. Khi mẫu nhỏ, kết quả không có ý nghĩa thống kê có thể đơn giản là chưa đủ dữ liệu.

Một quy tắc vận hành nên xác định:

- Ngưỡng dừng ngay cho lỗi nghiêm trọng như mất dữ liệu, sai quyền truy cập hoặc giao dịch sai.
- Ngưỡng thống kê cho error rate, latency và metric nghiệp vụ.
- Mẫu tối thiểu và cửa sổ thời gian tối đa.
- Người có quyền quyết định tăng traffic hoặc dừng release.
- Cách xử lý nếu hết thời gian mà vẫn chưa đủ mẫu.

Nếu đến hết cửa sổ phát hành mà mẫu vẫn thiếu, có thể giữ phiên bản ở một cohort nhỏ, hoãn phát hành rộng hoặc dùng thêm kiểm thử offline/shadow. Không nên tăng lên 100% chỉ để hoàn thành lịch phát hành.

## 12. Ví dụ kế hoạch Canary cho dịch vụ ít traffic

Giả sử một API nội bộ có trung bình 0,2 request/giây. Nhóm muốn kiểm tra liệu error rate có tăng từ 1% lên 2% hay không. Với giả định đơn giản hai nhóm độc lập, alpha 5%, power 80%, mẫu minh họa cần khoảng 2.300 request ở mỗi nhóm.

Nếu chỉ phân bổ 5% traffic cho Canary:

- Tốc độ Canary dự kiến: 0,2 × 5% = 0,01 request/giây.
- Thời gian đạt 2.300 request: khoảng 64 giờ nếu traffic ổn định liên tục.
- Cần kiểm tra thêm giờ cao điểm, route hiếm, session và job theo lịch.
- Nếu traffic thực tế thấp hơn hoặc nhiều request bị loại, thời gian sẽ dài hơn.

Kế hoạch có thể là:

1. Chạy unit, integration, contract và migration test trước.
2. Dùng preview hoặc shadow traffic để kiểm tra response và hành vi không side effect.
3. Chọn một cohort thử nghiệm có đại diện cho luồng nghiệp vụ.
4. Bắt đầu Canary 5% và đặt ngưỡng dừng nghiêm ngặt.
5. Theo dõi số mẫu, CI, error rate, latency, session failure và metric nghiệp vụ.
6. Nếu chưa đủ mẫu, giữ tỷ lệ hoặc tăng có kiểm soát sau khi đánh giá blast radius.
7. Chỉ tăng lên bước tiếp theo khi đạt cả ngưỡng thống kê và điều kiện vận hành.
8. Nếu hết cửa sổ mà chưa đủ mẫu, ghi nhận Inconclusive và chọn phương án phát hành tiếp theo dựa trên rủi ro.

Các con số chỉ minh họa cách lập kế hoạch. Cần tính lại theo baseline thật, mức MDE được chấp nhận, traffic distribution và đơn vị phân bổ thực tế.

## 13. Bài thực hành: thiết kế cỡ mẫu và xử lý traffic thấp

Thực hiện trong lab hoặc staging với dữ liệu thử. Dùng một service có thể phân bổ traffic theo weight và gắn version vào metrics.

**Bước 1 – Chọn metric**

- Chọn một metric tỷ lệ, ví dụ HTTP 5xx hoặc giao dịch thành công.
- Xác định rõ tử số, mẫu số và đơn vị quan sát.
- Ghi baseline từ phiên bản Stable.
- Chọn mức thay đổi tối thiểu cần phát hiện.

**Bước 2 – Tính cỡ mẫu**

- Chọn alpha và power phù hợp với mức rủi ro.
- Tính mẫu cho một tỷ lệ hoặc so sánh hai tỷ lệ.
- Ghi rõ giả định độc lập, phân bổ mẫu và khoảng tin cậy.
- Kiểm tra xem mẫu có quá nhỏ đối với lỗi hiếm không.

**Bước 3 – Ước lượng thời gian**

- Đo tốc độ traffic hợp lệ trong cửa sổ đại diện.
- Tính tốc độ Canary theo weight.
- Ước lượng thời gian đạt mẫu và bổ sung chu kỳ giờ/ngày cần bao phủ.
- So sánh thời gian cần thiết với cửa sổ phát hành cho phép.

**Bước 4 – Mô phỏng traffic thấp**

- Đặt weight nhỏ và quan sát tốc độ mẫu.
- Thử tăng weight một bước trong giới hạn blast radius đã chọn.
- So sánh thời gian đạt mẫu và mức traffic chịu ảnh hưởng.
- Ghi nhận tác động của session affinity hoặc phân bổ lệch.

**Bước 5 – Bổ sung bằng chứng**

- Tạo synthetic request cho luồng quan trọng.
- Thử shadow traffic với side effect bị vô hiệu hóa.
- Replay dữ liệu thử trong môi trường cô lập.
- Phân biệt kết quả test bổ sung với mẫu production thực tế.

**Bước 6 – Quyết định**

- Đánh dấu Pass, Fail hoặc Inconclusive.
- Thử một tình huống lỗi để xác nhận ngưỡng dừng.
- Thử chuyển traffic về Stable.
- Lưu cỡ mẫu, CI, thời gian và lý do quyết định.

### Phiếu ghi nhận

| Nội dung | Kết quả cần ghi |
|---|---|
| Metric | Định nghĩa tử số, mẫu số và đơn vị |
| Baseline | Tỷ lệ hoặc phân phối của Stable |
| MDE | Mức thay đổi nhỏ nhất cần phát hiện |
| Alpha / Power | Mức ý nghĩa và khả năng phát hiện |
| Cỡ mẫu | Số mẫu Canary và Stable cần có |
| Traffic | Tốc độ request và tỷ lệ Canary |
| Thời gian | Thời gian ước lượng và cửa sổ quan sát |
| Độ tin cậy | Khoảng tin cậy và giả định |
| Tính đại diện | Route, region, tenant, user và chu kỳ nghiệp vụ |
| Bổ sung | Synthetic, shadow, replay hoặc load test |
| Quyết định | Pass / Fail / Inconclusive và lý do |
| Rollback | Thời điểm, thao tác và bằng chứng phục hồi |

## 14. Tiêu chí hoàn thành

Một quyết định Canary có cơ sở khi nhóm vận hành chứng minh được:

- Metric và đơn vị quan sát phản ánh đúng rủi ro cần kiểm tra.
- Baseline, MDE, alpha và power được xác định trước khi xem kết quả.
- Cỡ mẫu được tính theo loại metric và cách phân bổ traffic.
- Thời gian đạt mẫu được ước lượng từ traffic thực tế.
- Khoảng tin cậy và độ bất định được báo cáo cùng số lỗi.
- Traffic đủ đại diện hoặc giới hạn của mẫu được ghi rõ.
- Các phương án synthetic, shadow, replay và load test được dùng đúng mục đích, không thay thế bằng chứng production.
- Có trạng thái Inconclusive khi chưa đủ mẫu.
- Ngưỡng dừng, rollback và người ra quyết định đã được xác định.
- Chỉ tăng traffic khi bằng chứng thống kê và guardrail vận hành đều đạt yêu cầu.

Canary là quá trình giảm rủi ro bằng cách quan sát phiên bản mới trên một phần traffic. Khi traffic thấp, chất lượng quyết định phụ thuộc vào cách chọn metric, đơn vị mẫu và thời gian quan sát. Nếu chưa đủ dữ liệu, hãy thể hiện rõ độ bất định và bổ sung bằng chứng phù hợp trước khi mở rộng phạm vi phát hành.
