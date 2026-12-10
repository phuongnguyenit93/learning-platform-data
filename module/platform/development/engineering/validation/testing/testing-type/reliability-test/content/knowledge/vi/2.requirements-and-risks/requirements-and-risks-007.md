# Ưu tiên kịch bản theo khả năng xảy ra và mức ảnh hưởng

Kiểm thử độ tin cậy có thể tạo ra rất nhiều kịch bản: dependency timeout, node dừng, quá tải, lỗi cấu hình, replication lag, mất kết nối mạng, chứng thư hết hạn hoặc khôi phục backup không thành công. Thời gian và môi trường kiểm thử luôn có giới hạn, vì vậy nhóm cần quyết định kịch bản nào phải kiểm tra trước, kịch bản nào có thể kiểm tra sau và rủi ro nào cần được xử lý bằng thay đổi thiết kế.

Cách tiếp cận phổ biến là đánh giá rủi ro theo hai trục: **khả năng xảy ra (likelihood)** và **mức ảnh hưởng (impact)**. Kịch bản có khả năng xảy ra cao và ảnh hưởng lớn thường cần ưu tiên cao. Tuy nhiên, đánh giá tốt còn phải xem xét phạm vi người dùng, thời gian gián đoạn, dữ liệu, khả năng phát hiện, dependency, mức độ không chắc chắn và hiệu quả của biện pháp kiểm soát.

Bài học này thuộc chương **Yêu cầu và rủi ro** của module **kiểm thử độ tin cậy**. Mục tiêu là chuyển yêu cầu dịch vụ và các failure mode thành danh sách rủi ro có thể so sánh, từ đó chọn thứ tự kiểm thử có căn cứ và lưu lại lý do ưu tiên.

## 1. Từ yêu cầu độ tin cậy đến rủi ro có thể kiểm thử

Yêu cầu độ tin cậy mô tả điều hệ thống cần duy trì. Rủi ro mô tả điều gì có thể xảy ra khiến yêu cầu đó không đạt. Kịch bản kiểm thử mô tả cách tạo hoặc mô phỏng điều kiện ấy để xác minh hành vi và bằng chứng.

Ví dụ với hành trình đặt hàng:

- **Yêu cầu:** người dùng có thể tạo đơn hợp lệ trong giờ cao điểm.
- **Mục tiêu đo:** tỷ lệ tạo đơn thành công đạt SLO; độ trễ p95 không vượt ngưỡng đã thống nhất.
- **Failure mode:** dịch vụ tồn kho phản hồi chậm, khiến request đặt hàng chờ lâu.
- **Rủi ro:** khi tồn kho chậm, thread và connection của order service bị giữ quá lâu; tỷ lệ tạo đơn giảm và các request khác cũng bị ảnh hưởng.
- **Kịch bản kiểm thử:** tiêm độ trễ vào inventory service trong khi chạy tải đại diện, sau đó quan sát latency, timeout, queue, retry, tỷ lệ tạo đơn và khả năng phục hồi.

Một mô tả rủi ro nên nêu được nguyên nhân hoặc điều kiện, sự kiện có thể xảy ra và hậu quả. Có thể dùng cấu trúc:

> Do **[điều kiện/nguyên nhân]**, **[failure mode hoặc sự kiện]** có thể xảy ra, dẫn đến **[ảnh hưởng đến người dùng, dữ liệu hoặc mục tiêu dịch vụ]**.

Ví dụ: “Do cả hai replica cùng dùng một database connection pool, khi database tăng latency, pool có thể cạn ở cả hai replica, khiến hành trình đặt đơn vi phạm SLO.”

Cấu trúc này giúp tránh các mục quá chung như “database không ổn định” hoặc “cần kiểm tra failover”. Mỗi rủi ro cần liên hệ được với yêu cầu, thành phần, hành trình và bằng chứng cần thu thập.

## 2. Hai trục cơ bản: likelihood và impact

### 2.1. Khả năng xảy ra (likelihood)

Likelihood thể hiện khả năng một sự kiện hoặc failure mode xảy ra trong một phạm vi và khoảng thời gian xác định. Trước khi gán mức cao/thấp, hãy trả lời:

- Đang đánh giá xác suất theo một request, một lần triển khai, một lần failover, một giờ vận hành hay một năm?
- Sự kiện kích hoạt là gì: dependency outage, tải vượt ngưỡng, certificate hết hạn hay lỗi do thay đổi?
- Có dữ liệu lịch sử, metric, incident, near miss hoặc thông tin từ nhà cung cấp để hỗ trợ không?
- Mức tải và topology trong thời gian đánh giá có đại diện cho môi trường vận hành không?
- Các thành phần có dùng chung dependency hoặc failure domain khiến lỗi cùng xảy ra không?
- Biện pháp hiện tại có làm giảm xác suất hoặc ngăn lỗi lan truyền không?

Một lỗi hiếm trên mỗi request vẫn có thể xảy ra thường xuyên ở hệ thống có hàng tỷ request. Ngược lại, một sự kiện có xác suất cao trong điều kiện thử nghiệm nhân tạo có thể không thường gặp trong vận hành thực tế. Vì vậy, không nên gán likelihood chỉ dựa trên trực giác hoặc tên gọi của lỗi.

### 2.2. Mức ảnh hưởng (impact)

Impact mô tả hậu quả nếu failure mode xảy ra trong điều kiện đã nêu. Với độ tin cậy, cần đánh giá nhiều chiều:

- **Availability:** chức năng bị gián đoạn hay chỉ suy giảm? Bao nhiêu người dùng hoặc tenant bị ảnh hưởng?
- **Performance:** latency, throughput hoặc tỷ lệ lỗi thay đổi đến mức nào? SLO bị vi phạm trong bao lâu?
- **Data integrity and durability:** dữ liệu có thể mất, ghi trùng, sai thứ tự, sai giá trị hoặc không đối soát được không?
- **Recoverability:** hệ thống có khôi phục trong RTO/RPO không? Có cần thao tác thủ công hoặc phục hồi backup không?
- **Business impact:** hành trình quan trọng như thanh toán, đặt hàng hoặc đăng nhập có bị chặn không?
- **Operational impact:** cần bao nhiêu người, bao lâu và thao tác phức tạp đến mức nào để xử lý?
- **Blast radius:** lỗi ảnh hưởng một instance, một service, một vùng hay toàn bộ khách hàng?

Không nên chỉ dựa vào thời lượng gián đoạn. Một lỗi kéo dài vài giây nhưng làm mất giao dịch đã xác nhận có thể nghiêm trọng hơn một chức năng phụ chậm trong vài phút. Cũng cần đánh giá tác động trực tiếp và tác động dây chuyền: một dependency chậm có thể khiến nhiều service cùng cạn thread pool hoặc retry đồng loạt.

### 2.3. Rủi ro là sự kết hợp của hai trục

Mô hình định tính thường biểu diễn rủi ro bằng ma trận likelihood × impact. Mục đích là tạo thứ tự ưu tiên tương đối, giúp nhóm thảo luận và quyết định nơi cần kiểm thử trước.

| | Impact thấp | Impact trung bình | Impact cao | Impact nghiêm trọng |
|---|---|---|---|---|
| Likelihood thấp | Thấp | Thấp | Trung bình | Cao |
| Likelihood trung bình | Thấp | Trung bình | Cao | Rất cao |
| Likelihood cao | Trung bình | Cao | Rất cao | Rất cao |
| Likelihood rất cao | Cao | Rất cao | Rất cao | Rất cao |

Ma trận trên chỉ là ví dụ. Mỗi tổ chức cần định nghĩa ngưỡng và tên mức phù hợp với dịch vụ. Nếu mọi nhóm dùng cùng một ma trận nhưng hiểu “cao” theo cách khác nhau, điểm số sẽ không thể so sánh.

## 3. Xây dựng thang điểm có định nghĩa rõ ràng

Có thể dùng thang 1–5 cho likelihood và impact. Điều quan trọng là định nghĩa hành vi hoặc khoảng tần suất cho từng mức trước khi chấm.

### 3.1. Ví dụ thang likelihood

Bảng dưới đây minh họa một cách định nghĩa theo tần suất dự kiến trong 12 tháng. Các ngưỡng cần được điều chỉnh theo loại hệ thống, mức phơi nhiễm và dữ liệu thực tế.

| Điểm | Mức | Diễn giải minh họa |
|---:|---|---|
| 1 | Rất thấp | Chưa có tiền lệ trong phạm vi quan sát; điều kiện kích hoạt khó xuất hiện |
| 2 | Thấp | Có thể xảy ra nhưng hiếm; chỉ xuất hiện khi có tổ hợp điều kiện ít gặp |
| 3 | Trung bình | Đã có sự kiện tương tự hoặc có thể xảy ra trong điều kiện vận hành thông thường |
| 4 | Cao | Xảy ra lặp lại, có tín hiệu cảnh báo hoặc đã được ghi nhận nhiều lần |
| 5 | Rất cao | Đang xảy ra thường xuyên hoặc gần như chắc chắn khi điều kiện đã nêu xuất hiện |

Nếu dùng ngưỡng số, hãy ghi rõ mẫu số và thời gian. Ví dụ, “một lần trong 12 tháng” khác với “một lần trên một triệu request”. Không chuyển đổi giữa xác suất theo request và xác suất theo năm nếu chưa biết số lượng request hoặc mức phơi nhiễm trong kỳ.

### 3.2. Ví dụ thang impact

| Điểm | Mức | Diễn giải minh họa |
|---:|---|---|
| 1 | Không đáng kể | Chức năng phụ suy giảm ngắn; người dùng ít nhận thấy; dữ liệu không bị ảnh hưởng |
| 2 | Nhẹ | Một nhóm nhỏ gặp chậm hoặc lỗi tạm thời; có workaround đơn giản |
| 3 | Trung bình | Một hành trình quan trọng bị suy giảm; SLO có thể bị vi phạm; cần can thiệp vận hành |
| 4 | Cao | Nhiều người dùng hoặc chức năng cốt lõi bị gián đoạn; backlog lớn hoặc phục hồi phức tạp |
| 5 | Nghiêm trọng | Mất dịch vụ trên diện rộng, mất hoặc sai dữ liệu quan trọng, vượt RTO/RPO hoặc không thể hoàn tất nghiệp vụ trọng yếu |

Khi một failure mode có nhiều chiều tác động, nên ghi riêng từng chiều. Có thể dùng impact cao nhất làm điểm tổng để tránh một tác động nghiêm trọng bị “làm loãng” bởi các chiều khác có điểm thấp. Nếu tổ chức dùng trọng số, phải ghi rõ trọng số và lý do.

### 3.3. Điểm rủi ro tổng hợp

Một cách xếp hạng đơn giản là:

\[
Risk\ Score = Likelihood\ Score \times Impact\ Score
\]

Với thang 1–5, điểm nằm trong khoảng 1–25. Ví dụ:

- Likelihood 4, impact 5 → điểm 20.
- Likelihood 2, impact 5 → điểm 10.
- Likelihood 4, impact 2 → điểm 8.

Điểm số giúp sắp xếp thảo luận, nhưng không phải xác suất toán học hay dự báo tổn thất chính xác. Likelihood và impact trong thang định tính là các mức thứ bậc; phép nhân hai điểm thứ bậc không biến chúng thành đại lượng đo lường chính xác. Hai rủi ro có cùng điểm 12 vẫn có thể có bản chất rất khác: một rủi ro thường xảy ra nhưng ảnh hưởng vừa phải, một rủi ro hiếm nhưng hậu quả rất nghiêm trọng.

Vì vậy, luôn giữ cả hai điểm thành phần, mô tả rủi ro và lý do chấm. Không nên chỉ lưu một con số.

## 4. Khi có dữ liệu, đánh giá xác suất và tổn thất kỳ vọng

Nếu có dữ liệu đủ tin cậy, nhóm có thể định lượng likelihood thay vì chỉ dùng thang định tính.

Ví dụ, nếu một loại sự cố xảy ra 4 lần trong 2 triệu request, tần suất quan sát được là 2 sự cố trên một triệu request. Nhưng để dùng con số này, phải kiểm tra:

- Hai triệu request có cùng loại, cùng tải và cùng cấu hình không?
- Mỗi sự cố có độc lập với các request khác không?
- Có thay đổi lớn trong thời gian thu thập dữ liệu không?
- Hệ thống có ghi nhận đầy đủ sự cố hay có trường hợp không được phát hiện?
- Mức phơi nhiễm tương lai có tương đương kỳ quan sát không?

Khi xác suất xảy ra trong một kỳ và tổn thất có thể ước tính, có thể tính **expected loss (tổn thất kỳ vọng)**:

\[
Expected\ Loss = P(Event\ in\ Period) \times Impact\ Cost
\]

Ví dụ, nếu xác suất một sự cố trong năm là 10% và chi phí ước tính khi xảy ra là 100.000 đơn vị tiền tệ, tổn thất kỳ vọng theo mô hình đơn giản là 10.000 đơn vị/năm.

Expected loss hữu ích khi so sánh phương án đầu tư hoặc ước lượng lợi ích của kiểm soát. Tuy nhiên, không nên dùng nó làm tiêu chí duy nhất. Một sự kiện có xác suất thấp nhưng làm mất dữ liệu không thể phục hồi hoặc vi phạm một yêu cầu bắt buộc vẫn cần được xử lý theo mức độ nghiêm trọng và chính sách rủi ro của tổ chức.

### 4.1. Phân biệt tần suất sự kiện và xác suất tác động

Một dependency có thể gặp timeout nhiều lần, nhưng retry hoặc cache giúp người dùng không nhận thấy. Khi đánh giá rủi ro, cần phân biệt:

- **Trigger frequency:** tần suất điều kiện kích hoạt xuất hiện, ví dụ dependency timeout.
- **Conditional failure probability:** xác suất điều kiện đó làm chức năng hoặc SLI vi phạm, ví dụ xác suất timeout khiến request đặt hàng thất bại.
- **Impact given failure:** mức ảnh hưởng nếu hành trình thực sự thất bại, ví dụ số đơn bị chặn hoặc dữ liệu cần đối soát.

Có thể biểu diễn khái niệm:

\[
P(User\ Impact) = P(Trigger) \times P(User\ Impact \mid Trigger)
\]

Đây là phân rã theo xác suất có điều kiện. Không được tự giả định các yếu tố độc lập nếu chưa có bằng chứng. Một trigger có thể ảnh hưởng nhiều request cùng lúc, tạo ra lỗi tương quan hoặc nguyên nhân chung.

## 5. Đánh giá mức ảnh hưởng theo SLI/SLO, RTO/RPO và phạm vi người dùng

Impact cần được liên hệ với yêu cầu dịch vụ để có thể kiểm thử và xác minh.

| Góc nhìn | Câu hỏi đánh giá | Bằng chứng cần thu thập |
|---|---|---|
| Availability | Người dùng có hoàn tất được hành trình không? | Tỷ lệ thành công, số người dùng/request bị ảnh hưởng, thời lượng gián đoạn |
| Latency | Độ trễ có vượt SLO không? | p50/p95/p99, timeout, thời gian chờ dependency |
| Data integrity | Có ghi trùng, mất, sai thứ tự hoặc sai giá trị không? | Đối soát, audit log, invariant nghiệp vụ, transaction ID |
| RTO | Dịch vụ phục hồi có vượt thời gian cho phép không? | Timestamp impact start và service restored |
| RPO | Mức dữ liệu có thể mất có vượt giới hạn không? | Transaction cuối cùng có thể phục hồi, checkpoint, log/offset |
| Blast radius | Có bao nhiêu tenant, vùng hoặc chức năng bị ảnh hưởng? | Phân bố traffic, topology, vùng triển khai và phạm vi lỗi |
| Operations | Đội vận hành cần bao lâu và thao tác nào? | Incident timeline, runbook, số bước thủ công, dependency phục hồi |

Ví dụ, một sự cố có thể chỉ ảnh hưởng 2% request nhưng toàn bộ 2% đó là giao dịch thanh toán đã xác nhận. Impact dữ liệu có thể nghiêm trọng dù tỷ lệ request lỗi nhỏ. Ngược lại, một đợt tăng latency ở chức năng tra cứu không quan trọng có thể ảnh hưởng nhiều request nhưng có workaround và không gây mất dữ liệu.

Vì vậy, không dùng tỷ lệ lỗi đơn lẻ để đại diện toàn bộ impact. Cần đánh giá loại request, giá trị nghiệp vụ, dữ liệu và khả năng khôi phục.

## 6. Các yếu tố điều chỉnh thứ tự ưu tiên

Likelihood và impact tạo nền tảng, nhưng thứ tự kiểm thử còn phụ thuộc vào những yếu tố sau.

### 6.1. Mức độ quan trọng của hành trình

Đăng nhập, thanh toán, tạo đơn, ghi nhận giao dịch hoặc xử lý dữ liệu cốt lõi thường cần được kiểm thử sớm hơn chức năng phụ. Hãy xác định hành trình nào gắn với cam kết SLO, doanh thu, dữ liệu quan trọng hoặc hoạt động thiết yếu.

### 6.2. Blast radius và failure domain

Một lỗi chỉ ảnh hưởng một instance có thể có impact thấp nếu failover hoạt động. Một lỗi ở DNS, identity provider, database hoặc control plane có thể tác động đến nhiều service. Ưu tiên xem xét các điểm phụ thuộc chung và nguy cơ lỗi dây chuyền.

### 6.3. Khả năng phát hiện và mức độ quan sát

Một failure mode có thể ít ảnh hưởng khi được phát hiện sớm, nhưng trở nên nghiêm trọng nếu monitoring không nhận ra hoặc không có cảnh báo đúng người. Xem xét thời gian phát hiện, độ bao phủ telemetry, khả năng chẩn đoán và độ tin cậy của alert.

### 6.4. Khả năng phục hồi

Một lỗi có thể có impact lớn nếu không thể phục hồi trong RTO/RPO. Kịch bản restore backup, failover, replication lag và reconciliation nên được ưu tiên khi dữ liệu hoặc thời gian khôi phục là yêu cầu quan trọng.

### 6.5. Thay đổi gần đây và mức độ mới

Một thành phần vừa thay đổi kiến trúc, nâng phiên bản, di chuyển vùng, thay schema hoặc thay dependency có thể có rủi ro chưa được phản ánh trong lịch sử. Lịch sử “chưa từng lỗi” không phải bằng chứng rằng thay đổi mới an toàn.

### 6.6. Mức độ không chắc chắn

Một rủi ro có điểm likelihood trung bình nhưng dựa trên giả định chưa được kiểm chứng có thể cần thử sớm để giảm bất định. Hãy ghi confidence của đánh giá: cao khi có dữ liệu tốt và topology rõ; trung bình khi dữ liệu còn hạn chế; thấp khi chủ yếu dựa trên giả định.

### 6.7. Chi phí và khả năng thực hiện kiểm thử

Một kịch bản có thể có rủi ro cao nhưng cần môi trường riêng hoặc nhiều điều kiện chuẩn bị. Điều đó ảnh hưởng kế hoạch thực hiện, nhưng không tự làm giảm mức rủi ro. Có thể tách hai quyết định:

- Mức ưu tiên rủi ro: cần xác minh đến mức nào và vì sao.
- Mức sẵn sàng kiểm thử: có thể chạy ngay, cần chuẩn bị môi trường hay cần thiết kế thêm.

Nếu chưa thể chạy ngay, hãy ghi việc chuẩn bị như một công việc có chủ sở hữu và thời hạn.

## 7. Quy trình ưu tiên kịch bản theo rủi ro

Một quy trình có thể áp dụng cho một module hoặc một dịch vụ:

1. **Thu thập yêu cầu:** liệt kê SLI/SLO, RTO/RPO, hành trình quan trọng, invariant dữ liệu và các giới hạn nghiệp vụ.
2. **Liệt kê failure mode:** dùng kiến trúc, dependency graph, incident history, near miss, thay đổi gần đây và trao đổi với đội vận hành.
3. **Viết rủi ro theo nguyên nhân – sự kiện – hậu quả:** mỗi mục cần có phạm vi và điều kiện xảy ra.
4. **Ước lượng likelihood:** xác định cửa sổ thời gian hoặc mẫu số, dùng dữ liệu lịch sử và đánh dấu mức độ tin cậy.
5. **Đánh giá impact:** xét availability, latency, integrity, durability, RTO/RPO, blast radius và hành trình người dùng.
6. **Chấm và xếp hạng:** dùng ma trận đã thống nhất; giữ riêng likelihood, impact và lý do.
7. **Áp dụng tiêu chí ưu tiên bổ sung:** nâng mức ưu tiên khi có tác động dữ liệu nghiêm trọng, yêu cầu bắt buộc, failure domain chung hoặc bất định lớn.
8. **Chuyển rủi ro thành kịch bản:** mô tả điều kiện ban đầu, fault injection, tải, quan sát, tiêu chí đạt, điều kiện dừng và phục hồi.
9. **Lập lịch theo mức sẵn sàng:** ưu tiên kiểm thử rủi ro cao có thể chạy an toàn; lên công việc chuẩn bị cho các kịch bản quan trọng còn thiếu điều kiện.
10. **Cập nhật sau kiểm thử:** dùng bằng chứng để điều chỉnh likelihood, impact, giả định và thứ tự ưu tiên.

Không nên coi danh sách rủi ro là tài liệu tĩnh. Khi topology, traffic, dependency, SLO hoặc mức độ sử dụng thay đổi, likelihood và impact có thể thay đổi theo.

## 8. Ví dụ ma trận ưu tiên cho dịch vụ đặt hàng

Giả sử nhóm đánh giá bốn kịch bản với thang likelihood và impact 1–5. Điểm dưới đây chỉ dùng để minh họa cách sắp xếp tương đối.

| Kịch bản | Likelihood | Impact | Điểm | Confidence | Lý do chính |
|---|---:|---:|---:|---|---|
| Inventory service timeout khi cao điểm | 4 | 4 | 16 | Cao | Đã có timeout trong telemetry; có thể làm chậm hành trình đặt đơn |
| Một replica dừng, replica còn lại nhận toàn tải | 3 | 4 | 12 | Trung bình | Chưa có bằng chứng dưới tải cao; nguy cơ saturation dây chuyền |
| Backup database không thể restore | 2 | 5 | 10 | Thấp | Ít xảy ra nhưng có thể vượt RPO và gây mất dữ liệu; chưa diễn tập gần đây |
| Cache của trang tra cứu bị xóa | 4 | 2 | 8 | Cao | Có thể xảy ra khi deploy; chức năng có thể phục hồi sau warm-up |

Nếu chỉ xếp theo điểm nhân, timeout inventory được kiểm thử trước. Tuy nhiên, kịch bản restore backup có impact nghiêm trọng và confidence thấp. Nhóm có thể quyết định kiểm tra khả năng restore sớm để giảm bất định, dù điểm tổng thấp hơn. Đây là lý do cần đọc mô tả và tiêu chí ưu tiên bổ sung, không chỉ sắp xếp số.

### 8.1. Chọn thứ tự thực hiện

Một thứ tự minh họa:

1. **Inventory timeout:** có khả năng xảy ra cao và ảnh hưởng trực tiếp hành trình đặt đơn; dễ mô phỏng bằng dependency simulator.
2. **Replica failover dưới tải:** kiểm tra nguy cơ lỗi tương quan khi tải chuyển sang replica còn lại.
3. **Database restore:** impact rất cao và thiếu bằng chứng gần đây; cần chuẩn bị môi trường phục hồi riêng.
4. **Cache warm-up:** likelihood cao nhưng impact thấp hơn; có thể kiểm tra trong một đợt kiểm thử hiệu năng hoặc sau thay đổi triển khai.

Thứ tự có thể thay đổi theo lịch phát hành, thay đổi kiến trúc, thời điểm cao điểm và mức sẵn sàng của môi trường. Nếu sắp có migration database, kịch bản restore và consistency có thể cần được đẩy lên trước.

## 9. Từ risk register đến test case

Nên lưu một risk register để theo dõi đánh giá và quyết định. Mỗi mục tối thiểu có:

| Trường | Nội dung |
|---|---|
| Risk ID | Mã định danh duy nhất |
| Requirement / SLO | Yêu cầu hoặc mục tiêu dịch vụ liên quan |
| Failure mode | Cách hệ thống có thể hỏng |
| Cause / trigger | Nguyên nhân hoặc điều kiện kích hoạt |
| Consequence | Hậu quả với người dùng, dữ liệu và vận hành |
| Likelihood | Mức điểm, khoảng thời gian và cơ sở dữ liệu |
| Impact | Điểm theo từng chiều và lý do |
| Confidence | Mức tin cậy của đánh giá |
| Existing controls | Timeout, retry, failover, backup, alert hoặc kiểm soát hiện có |
| Risk owner | Người chịu trách nhiệm theo dõi |
| Test scenario | Kịch bản xác minh tương ứng |
| Status / evidence | Trạng thái, kết quả, liên kết bằng chứng và ngày đánh giá |

Ví dụ một mục risk register:

~~~yaml
risk_id: REL-ORDER-004
requirement: Order creation meets availability and latency SLO
failure_mode: Inventory dependency becomes slow
cause_or_trigger:
  - Traffic peak
  - Inventory database saturation
consequence:
  - Order API latency exceeds SLO
  - Request threads and connection pool become saturated
likelihood:
  score: 4
  basis: Repeated timeout signals in recent telemetry
  horizon: next_12_months
impact:
  score: 4
  dimensions:
    availability: high
    performance: high
    data_integrity: medium
confidence: high
existing_controls:
  - Dependency timeout
  - Bounded retry
  - Circuit breaker
test_scenario: inventory-timeout-under-peak-load
priority: high
owner: order-platform-team
review_trigger:
  - Inventory architecture changes
  - Traffic profile changes materially
~~~

Sau khi xác định rủi ro, chuyển nó thành test case có thể thực hiện. Ví dụ:

~~~yaml
scenario: inventory-timeout-under-peak-load
objective: Verify order flow remains within approved degraded-mode behavior
preconditions:
  - Baseline order SLI and latency are recorded
  - Inventory dependency simulator is available
  - Test traffic is isolated
injection:
  target: inventory-simulator
  fault: latency-and-timeout
  duration: 5m
  traffic_profile: representative-peak
observations:
  - order_success_rate
  - order_latency_p95
  - dependency_timeout_rate
  - retry_count
  - circuit_breaker_state
  - thread_pool_usage
  - connection_pool_usage
acceptance:
  - Critical order flow follows the approved SLO or degraded-mode target
  - Retry remains bounded
  - No duplicate order is created
  - Service returns to baseline after dependency recovery
stop_conditions:
  - Test traffic affects unrelated tenants
  - Error rate exceeds the agreed test threshold
  - Duplicate order or data inconsistency is detected
evidence:
  - Metrics, logs, traces, configuration, timestamps, reconciliation
~~~

Risk register giải thích vì sao cần kiểm thử. Test case giải thích cách kiểm thử và điều kiện đạt. Hai tài liệu cần liên kết qua Risk ID hoặc tên kịch bản để kết quả kiểm thử cập nhật được đánh giá rủi ro.

## 10. Sau kiểm thử: đánh giá rủi ro còn lại

Khi một kịch bản đạt, không nên tự động đặt likelihood hoặc impact về 0. Kết quả kiểm thử chỉ cung cấp bằng chứng cho điều kiện, cấu hình, tải và phạm vi đã thử.

Cần phân biệt:

- **Inherent risk:** mức rủi ro trước khi tính các kiểm soát hiện có.
- **Residual risk:** mức rủi ro còn lại sau khi xét kiểm soát và bằng chứng xác minh.
- **Control effectiveness:** kiểm soát có hoạt động như thiết kế trong điều kiện thử hay không.
- **Evidence gap:** điều chưa được thử, chưa quan sát hoặc chưa có dữ liệu đủ tin cậy.

Ví dụ, circuit breaker hoạt động tốt trong bài test dependency timeout có thể giảm nguy cơ retry storm. Nhưng nếu chưa kiểm tra failover khi cả hai replica dùng chung dependency, rủi ro nguyên nhân chung vẫn còn. Tương tự, backup job báo thành công không làm giảm rủi ro mất dữ liệu nếu chưa có bằng chứng restore và đối soát.

Sau mỗi đợt kiểm thử:

1. Ghi kết quả đạt/không đạt và điều kiện đã thử.
2. Xác định kiểm soát nào đã được xác minh.
3. Cập nhật likelihood hoặc impact khi bằng chứng thực sự làm thay đổi đánh giá.
4. Ghi rủi ro còn lại và phần chưa được kiểm thử.
5. Tạo hành động cải tiến, người phụ trách và thời hạn.
6. Xem xét lại mức ưu tiên khi có thay đổi lớn hoặc incident mới.

Một rủi ro chưa thể kiểm thử vẫn cần được theo dõi. Không nên đánh dấu “đã xử lý” chỉ vì kịch bản không thể chạy trong sprint hiện tại.

## 11. Những sai lầm thường gặp khi ưu tiên

- **Chỉ dùng điểm nhân:** hai rủi ro cùng điểm có thể có hậu quả rất khác; cần xem riêng likelihood, impact và mô tả.
- **Không định nghĩa khoảng thời gian:** likelihood “cao” không có nghĩa nếu không rõ đang nói trên một request, một lần triển khai hay một năm.
- **Dựa hoàn toàn vào lịch sử incident:** lỗi chưa từng xảy ra vẫn có thể có impact lớn, nhất là sau thay đổi kiến trúc hoặc dependency.
- **Chỉ xem availability:** bỏ qua mất dữ liệu, ghi trùng, sai thứ tự và khả năng phục hồi.
- **Bỏ qua blast radius:** một dependency dùng chung có thể làm nhiều service cùng suy giảm.
- **Giả định các lỗi độc lập:** hai replica cùng dùng một control plane hoặc config service có thể cùng bị ảnh hưởng.
- **Bỏ qua độ tin cậy của đánh giá:** điểm likelihood dựa trên dữ liệu yếu không nên được trình bày như con số chắc chắn.
- **Nhầm ưu tiên rủi ro với độ dễ kiểm thử:** kịch bản dễ chạy không tự động quan trọng hơn kịch bản khó chạy nhưng hậu quả nghiêm trọng.
- **Không cập nhật sau thay đổi:** traffic, topology, SLO, phiên bản và dependency có thể làm thứ tự rủi ro thay đổi.
- **Không xem incident đang mở hoặc near miss:** các dấu hiệu chưa gây outage vẫn có thể cho thấy likelihood đang tăng.
- **Đánh dấu rủi ro bằng 0 sau một lần test đạt:** kết quả chỉ có giá trị trong phạm vi và điều kiện đã xác minh.

## 12. Checklist ưu tiên kịch bản reliability testing

- [ ] Mỗi rủi ro gắn với một yêu cầu, SLI/SLO, RTO/RPO hoặc hành trình quan trọng.
- [ ] Failure mode, nguyên nhân/trigger và hậu quả được mô tả rõ.
- [ ] Likelihood có phạm vi thời gian hoặc mẫu số và có cơ sở dữ liệu.
- [ ] Impact được xem xét theo availability, performance, data integrity, recoverability và blast radius.
- [ ] Thang điểm và ma trận rủi ro được định nghĩa thống nhất.
- [ ] Điểm likelihood và impact được lưu riêng cùng lý do chấm.
- [ ] Đã ghi confidence và các giả định chưa được xác minh.
- [ ] Dependency chung, lỗi tương quan và nguyên nhân chung được xem xét.
- [ ] Rủi ro có impact dữ liệu nghiêm trọng hoặc vượt RTO/RPO được xem xét riêng.
- [ ] Mỗi rủi ro ưu tiên có test scenario, tiêu chí đạt và bằng chứng cần thu thập.
- [ ] Mức ưu tiên rủi ro được phân biệt với mức sẵn sàng kiểm thử.
- [ ] Risk owner và thời điểm đánh giá lại được xác định.
- [ ] Kết quả kiểm thử cập nhật residual risk và evidence gap.

## 13. Ghi nhớ

Ưu tiên kịch bản theo khả năng xảy ra và mức ảnh hưởng giúp nhóm tập trung nguồn lực vào failure mode có thể làm vi phạm yêu cầu độ tin cậy. Likelihood phải gắn với khoảng thời gian hoặc mức phơi nhiễm; impact phải phản ánh hành trình người dùng, SLI/SLO, dữ liệu, RTO/RPO và phạm vi lan truyền.

Ma trận và điểm số là công cụ hỗ trợ quyết định. Chúng cần đi cùng cơ sở dữ liệu, mức tin cậy, giả định, dependency và bằng chứng kiểm thử. Sau mỗi lần chạy, nhóm cập nhật rủi ro còn lại và điều chỉnh thứ tự ưu tiên khi điều kiện vận hành thay đổi.
