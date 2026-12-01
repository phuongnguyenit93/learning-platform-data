# Xác định chỉ báo mức dịch vụ (SLI) phù hợp với hành vi thực tế

Chỉ báo mức dịch vụ (Service Level Indicator — SLI) là phép đo cho biết dịch vụ đang thực hiện một năng lực quan trọng tốt đến đâu từ góc nhìn của người sử dụng hoặc nghiệp vụ. Một SLI hữu ích phản ánh điều mà người dùng thực sự trải nghiệm: yêu cầu có hoàn tất không, kết quả có chính xác không, dữ liệu có đủ mới không, và công việc được xử lý trong thời gian chấp nhận được không.

Trong phạm vi **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, xác định SLI là một phần của việc đánh giá mức sẵn sàng vận hành trước khi đưa dịch vụ vào production. Module xem xét quyền sở hữu, SLI/SLO, năng lực hệ thống, cảnh báo, runbook và ứng phó sự cố; vì vậy SLI cần giúp nhóm nhận biết dịch vụ có đang đáp ứng hành vi nghiệp vụ đã cam kết hay không, đồng thời cung cấp bằng chứng để Operational Readiness Review (ORR) đánh giá khả năng giám sát và xử lý khi chất lượng suy giảm.

Không phải mọi metric thu thập được đều là SLI. CPU, bộ nhớ, số kết nối hay số pod có thể giải thích nguyên nhân của vấn đề, nhưng chúng thường không trực tiếp cho biết người dùng có hoàn thành công việc hay không. SLI tốt bắt đầu từ một hành vi quan trọng, xác định rõ sự kiện được đo, điều kiện được tính là thành công, mẫu số, khoảng thời gian và nguồn dữ liệu. Nhờ vậy, các nhóm có thể đưa ra quyết định dựa trên trải nghiệm thực tế thay vì chỉ dựa vào cảm giác hệ thống “đang xanh”.

## 1. Hiểu SLI từ hành vi của người dùng

### 1.1. Bắt đầu bằng kết quả người dùng cần đạt

Trước khi chọn metric, hãy mô tả người dùng đang cố hoàn thành việc gì. Ví dụ:

- Người mua muốn tạo đơn hàng và nhận được xác nhận hợp lệ.
- Nhân viên vận hành muốn tra cứu trạng thái đơn hàng và nhận kết quả đủ mới.
- Hệ thống đối tác muốn gửi một webhook và biết yêu cầu đã được tiếp nhận an toàn.
- Người dùng muốn tải báo cáo đã hoàn tất trước thời hạn nghiệp vụ.
- Một dịch vụ downstream muốn nhận sự kiện trong thời gian đủ ngắn để tiếp tục quy trình.

Mỗi hành vi có thể đi qua nhiều thành phần. Một request tạo đơn có thể đi qua gateway, ứng dụng, database và broker. Nếu API trả HTTP 200 sau khi chỉ ghi nhận yêu cầu vào hàng đợi, người gọi đã nhận được xác nhận tiếp nhận nhưng đơn hàng có thể chưa được xử lý hoàn tất. SLI cần mô tả đúng cam kết tại ranh giới đó: “đã tiếp nhận” hay “đã hoàn tất nghiệp vụ”. Không nên dùng một chỉ báo cho cả hai ý nghĩa.

Hãy viết hành vi dưới dạng câu có thể kiểm chứng:

> Với một yêu cầu hợp lệ được gửi đến chức năng tạo đơn, người gọi nhận được xác nhận tiếp nhận đúng hợp đồng; sau đó đơn được lưu bền vững và quy trình xử lý hoàn tất trong khoảng thời gian nghiệp vụ chấp nhận.

Câu mô tả này có thể tạo ra nhiều SLI: tỷ lệ tiếp nhận thành công, tỷ lệ hoàn tất xử lý và thời gian từ lúc tiếp nhận đến lúc hoàn tất. Chúng đo các phần khác nhau của hành trình và giúp xác định chính xác nơi chất lượng suy giảm.

### 1.2. SLI là phép đo, không phải mục tiêu

Các khái niệm thường được dùng cùng nhau nhưng có vai trò khác nhau:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Metric | Giá trị đo được từ hệ thống | Số request, CPU utilization, thời gian xử lý |
| SLI | Metric hoặc phép tổng hợp được định nghĩa để biểu thị chất lượng một hành vi dịch vụ | Tỷ lệ yêu cầu hợp lệ hoàn tất thành công |
| SLO | Mục tiêu chất lượng cần đạt trong một cửa sổ thời gian | Tỷ lệ hoàn tất thành công đạt mục tiêu đã thống nhất trong 30 ngày |
| SLA | Cam kết dịch vụ có điều khoản với khách hàng hoặc bên liên quan, thường kèm hệ quả khi vi phạm | Cam kết mức sẵn sàng theo hợp đồng |
| KPI | Chỉ số theo dõi kết quả kinh doanh hoặc hiệu quả tổ chức | Tỷ lệ chuyển đổi đơn hàng, doanh thu mỗi ngày |

Một metric có thể được dùng để tính SLI, nhưng chỉ khi nó đại diện hợp lý cho hành vi đã chọn. SLI không tự quy định mục tiêu đạt bao nhiêu; mục tiêu thuộc SLO. SLA có thể dùng một số SLI hoặc cách đo tương tự nhưng phải tuân theo định nghĩa hợp đồng. KPI có thể liên quan đến kết quả nghiệp vụ nhưng không phải mọi KPI đều đo độ tin cậy của dịch vụ.

## 2. Quy trình xác định SLI

Có thể xác định SLI theo các bước sau:

1. Chọn hành vi hoặc hành trình nghiệp vụ quan trọng cần bảo vệ.
2. Xác định ranh giới đo và đối tượng sử dụng kết quả.
3. Xác định sự kiện đủ điều kiện được đưa vào phép đo.
4. Định nghĩa điều kiện thành công và thất bại một cách kiểm chứng được.
5. Chọn loại SLI, tử số, mẫu số, đơn vị và cửa sổ đo.
6. Chọn nguồn telemetry, cách gắn nhãn và cách xử lý dữ liệu thiếu/trùng.
7. Kiểm tra SLI có phản ánh trải nghiệm thực tế qua tình huống bình thường và tình huống lỗi.
8. Ghi định nghĩa, owner, giới hạn và cách sử dụng trong dashboard, alert, SLO và ORR.

### 2.1. Chọn hành vi quan trọng

Không bắt đầu bằng câu hỏi “chúng ta có metric nào?”. Hãy bắt đầu bằng “người dùng cần dịch vụ làm được điều gì?”. Liệt kê các hành vi theo mức độ quan trọng, tần suất sử dụng, tác động nếu thất bại và khả năng quan sát.

Ví dụ với một dịch vụ thương mại điện tử:

| Hành vi | Tác động khi suy giảm | Câu hỏi SLI |
|---|---|---|
| Tạo đơn hàng | Người mua không thể hoàn tất giao dịch | Bao nhiêu yêu cầu hợp lệ tạo được đơn hợp lệ? |
| Xem trạng thái đơn | Người dùng không biết tình trạng đơn | Bao nhiêu lượt tra cứu trả kết quả đúng và đủ mới? |
| Tiếp nhận thanh toán | Đơn có thể bị treo hoặc ghi nhận sai | Bao nhiêu giao dịch được xác nhận đúng trong thời hạn? |
| Gửi thông báo | Người dùng chậm nhận thông tin | Bao nhiêu thông báo được giao cho nhà cung cấp hoặc người nhận đúng hạn? |
| Đối soát định kỳ | Sai lệch dữ liệu có thể kéo dài | Bao nhiêu kỳ đối soát hoàn tất trước hạn và không còn bản ghi chưa xử lý? |

Một dịch vụ có thể có nhiều hành vi quan trọng. Không cần tạo SLI cho mọi thao tác nội bộ; ưu tiên hành vi ảnh hưởng trực tiếp đến người dùng, dữ liệu, quy trình quan trọng hoặc nghĩa vụ vận hành.

### 2.2. Xác định ranh giới đo

Ranh giới đo quyết định điều gì nằm trong trách nhiệm của SLI. Có thể đo từ phía client, tại API gateway, trong ứng dụng hoặc xuyên suốt một hành trình bất đồng bộ.

- **Client-side:** phản ánh gần trải nghiệm người dùng nhất, bao gồm một phần độ trễ mạng và lỗi ngoài ứng dụng. Phù hợp với hành vi có thể đo từ ứng dụng khách hoặc synthetic probe.
- **Edge/gateway:** đo những gì dịch vụ nhận được tại điểm vào; hữu ích cho API public và các hợp đồng request/response.
- **Service-side:** đo kết quả xử lý bên trong ranh giới dịch vụ; giúp phân tích lỗi do ứng dụng hoặc dependency.
- **End-to-end:** theo dõi từ lúc bắt đầu đến khi nghiệp vụ hoàn tất, kể cả queue và worker; đặc biệt quan trọng với xử lý bất đồng bộ.

Một SLI server-side có thể tốt trong khi trải nghiệm client vẫn kém do DNS, TLS, mạng, frontend hoặc provider bên ngoài. Ngược lại, đo từ client có thể bao gồm lỗi nằm ngoài quyền kiểm soát của nhóm dịch vụ. Vì vậy cần ghi rõ ranh giới và dùng thêm chỉ báo chẩn đoán khi cần phân biệt nguyên nhân.

### 2.3. Xác định sự kiện đủ điều kiện

Mẫu số của SLI phải thể hiện đúng tập hành vi mà người dùng kỳ vọng. Với API, cần xác định request nào được tính: request hợp lệ, request đã qua xác thực, request không bị giới hạn bởi quota hay tất cả request đến gateway. Với job, cần xác định một lần chạy, một kỳ lịch hay một bản ghi đầu vào là đơn vị đo. Với consumer, đơn vị có thể là message đủ điều kiện được broker giao.

Ghi rõ cách xử lý:

- Request lỗi do dữ liệu đầu vào không hợp lệ có được tính vào mẫu số hay không.
- Request bị từ chối do người gọi không có quyền có thuộc hành vi dịch vụ đang cam kết hay không.
- Request bị hủy bởi client trước khi dịch vụ nhận có được tính hay không.
- Retry của cùng một giao dịch được tính là một hành vi nghiệp vụ hay nhiều lần thử kỹ thuật.
- Message trùng, message poison hoặc message bị đưa vào DLQ được tính như thế nào.
- Job bị bỏ qua theo lịch bảo trì có được loại khỏi mẫu số theo quy tắc đã công bố hay không.

Quy tắc phải được định nghĩa trước khi xem kết quả. Nếu thay đổi quy tắc loại trừ sau khi thấy số liệu xấu, SLI có thể trở nên sai lệch và không còn dùng được để so sánh theo thời gian.

## 3. Thiết kế công thức SLI rõ ràng

Một SLI thường có thể biểu diễn bằng tỷ lệ sự kiện tốt trên tổng số sự kiện đủ điều kiện, hoặc bằng phân phối của một đại lượng như độ trễ. Điều quan trọng là định nghĩa tử số, mẫu số, đơn vị và thời điểm bắt đầu/kết thúc.

### 3.1. Tỷ lệ thành công

Với tập sự kiện đủ điều kiện (E), trong đó (G) là các sự kiện đáp ứng điều kiện thành công:

\[
SLI_{success}=\frac{|G|}{|E|}\times 100\%
\]

Ví dụ: trong một cửa sổ đo có 10.000 yêu cầu tạo đơn hợp lệ, 9.970 yêu cầu tạo ra kết quả đúng theo hợp đồng. Tỷ lệ thành công là 99,7%. Trước khi dùng con số này, cần chắc chắn các request trùng, request retry, lỗi xác thực và request không hợp lệ đã được xử lý theo quy tắc đã định nghĩa.

### 3.2. Tỷ lệ lỗi

Nếu lỗi được định nghĩa là phần bù của sự kiện thành công trong cùng tập đủ điều kiện:

\[
SLI_{error}=\frac{|E|-|G|}{|E|}\times 100\%
\]

Tỷ lệ thành công và tỷ lệ lỗi là hai cách trình bày cùng một khía cạnh khi tập sự kiện và quy tắc phân loại giống nhau. Cần tránh định nghĩa success ở một dashboard và error ở dashboard khác với mẫu số khác nhau, vì chúng sẽ không còn đối chiếu được.

### 3.3. Độ trễ theo ngưỡng

Đối với latency, có thể định nghĩa tỷ lệ sự kiện hoàn tất trong ngưỡng (T):

\[
SLI_{latency}=\frac{\#\{e\in E: latency(e)\leq T\}}{|E|}\times 100\%
\]

Ví dụ, tỷ lệ request hợp lệ có thời gian phản hồi dưới 300 ms. Ngưỡng phải gắn với hành vi và kỳ vọng người dùng; một giá trị thấp hơn không tự động tốt nếu response chưa hoàn tất nghiệp vụ hoặc chứa dữ liệu sai.

### 3.4. Độ mới dữ liệu

Với một kết quả hoặc bản sao dữ liệu, có thể đo tuổi dữ liệu khi người dùng truy vấn:

\[
Age = t_{observed}-t_{source}
\]

SLI có thể là tỷ lệ lượt đọc trả về dữ liệu có tuổi nhỏ hơn hoặc bằng ngưỡng cho phép. Phải phân biệt thời điểm dữ liệu được tạo, thời điểm được commit, thời điểm đồng bộ và thời điểm được đọc. Dùng timestamp không đồng nhất hoặc đồng hồ lệch có thể làm kết quả sai.

### 3.5. Tính hoàn tất đúng hạn

Với công việc được kích hoạt theo lịch hoặc sự kiện, có thể đo tỷ lệ công việc hoàn tất trước deadline:

\[
SLI_{on\_time}=\frac{\#\text{ công việc hoàn tất đúng hạn}}{\#\text{ công việc đến hạn}}\times 100\%
\]

Mẫu số là công việc đến hạn trong kỳ, không phải chỉ những job đã chạy thành công. Nếu job không được kích hoạt hoặc bị treo, nó vẫn phải xuất hiện như một lần không đạt khi đã qua deadline. Đây là khác biệt quan trọng để tránh che giấu công việc bị bỏ lỡ.

## 4. Các loại SLI phổ biến và khi nào nên dùng

Không phải dịch vụ nào cũng cần mọi loại SLI. Chọn loại phù hợp với hành vi và rủi ro thực tế.

| Loại SLI | Đo điều gì | Hành vi phù hợp |
|---|---|---|
| Availability / success | Hành vi có hoàn tất theo hợp đồng không | API, giao dịch, thao tác người dùng |
| Latency | Hành vi hoàn tất nhanh đến mức nào | Tra cứu, tạo giao dịch, phản hồi tương tác |
| Correctness | Kết quả có đúng về nội dung và quy tắc nghiệp vụ không | Tính giá, số dư, quyền truy cập, trạng thái giao dịch |
| Freshness | Dữ liệu có đủ mới tại thời điểm cần dùng không | Dashboard, bản sao đọc, đồng bộ dữ liệu |
| Durability | Dữ liệu đã xác nhận có còn tồn tại và đọc lại được không | Ghi đơn, lưu hồ sơ, lưu kết quả quan trọng |
| Throughput / capacity | Dịch vụ xử lý được lượng công việc cần thiết không | API tải lớn, stream, batch và consumer |
| Processing lag | Công việc bất đồng bộ chậm bao lâu so với thời điểm được tạo | Queue, event pipeline, worker |
| Completion / timeliness | Tác vụ hoàn tất trước thời hạn nghiệp vụ không | Batch, đối soát, báo cáo định kỳ |
| Coverage | Phạm vi dữ liệu hoặc đối tượng cần xử lý đã được bao phủ chưa | Đồng bộ, kiểm kê, xử lý theo lô |

### 4.1. Availability và success

Availability thường được dùng cho khả năng thực hiện yêu cầu khi người dùng cần. Đừng mặc định HTTP 2xx luôn đồng nghĩa thành công. Ví dụ, API trả `202 Accepted` có thể chỉ xác nhận message đã được tiếp nhận. Nếu người dùng cần biết quy trình cuối cùng hoàn tất, cần thêm SLI theo dõi trạng thái công việc.

Định nghĩa thành công có thể cần kiểm tra nhiều điều kiện: phản hồi đúng schema, trạng thái nghiệp vụ hợp lệ, thay đổi dữ liệu đã commit và kết quả có thể được truy vấn lại. Với một số chức năng, thành công là trả về kết quả “không tìm thấy” theo hợp đồng, chứ không phải chỉ trả HTTP 200.

### 4.2. Latency

Latency cần đo đúng khoảng thời gian người dùng chờ. Với request đồng bộ, có thể đo từ lúc gateway nhận request đến khi response được gửi, hoặc từ client gửi đến khi nhận đủ response. Với quy trình bất đồng bộ, cần đo cả thời gian từ lúc yêu cầu được tiếp nhận đến khi kết quả cuối cùng sẵn sàng.

Phân phối latency thường lệch và có đuôi dài. Trung bình có thể che giấu một nhóm nhỏ người dùng phải chờ rất lâu. Hãy xem xét percentile như p50, p90, p95 hoặc p99 tùy quy mô và hành vi, đồng thời kiểm tra số lượng mẫu. Một percentile ở mức rất cao trên lượng traffic nhỏ có thể dao động mạnh; nên kết hợp với tỷ lệ sự kiện hoàn tất trong ngưỡng để hiểu mức ảnh hưởng.

### 4.3. Correctness

Một dịch vụ có thể phản hồi nhanh và không phát sinh lỗi kỹ thuật nhưng vẫn trả kết quả sai. Với thao tác tính toán, phân quyền hoặc cập nhật trạng thái, correctness có thể quan trọng hơn availability thuần túy.

Định nghĩa correctness cần có nguồn chuẩn để so sánh, quy tắc nghiệp vụ và cách phát hiện sai lệch. Ví dụ, SLI có thể đo tỷ lệ giao dịch có tổng tiền được tính đúng theo quy tắc đã áp dụng, hoặc tỷ lệ bản ghi sau đồng bộ khớp với source of truth. Không nên chỉ dựa vào mã HTTP hoặc log “success” để suy ra tính đúng đắn.

### 4.4. Freshness

Freshness quan trọng khi người dùng cần dữ liệu cập nhật trong một khoảng thời gian. Một truy vấn có thể trả kết quả nhanh nhưng dữ liệu đã cũ. Đo freshness bằng tuổi dữ liệu, thời gian trễ đồng bộ hoặc tỷ lệ lượt đọc nằm trong ngưỡng tuổi cho phép.

Chọn mốc thời gian phù hợp với ý nghĩa nghiệp vụ. Với bảng điều khiển, có thể đo thời gian từ lúc sự kiện phát sinh đến lúc xuất hiện trong dashboard. Với trạng thái thanh toán, có thể đo từ lúc provider xác nhận đến lúc hệ thống nội bộ hiển thị trạng thái đó.

### 4.5. Durability và correctness của thao tác ghi

Khi dịch vụ xác nhận đã lưu dữ liệu, người dùng kỳ vọng dữ liệu không biến mất sau restart hoặc failover. SLI durability có thể theo dõi tỷ lệ ghi đã được xác nhận nhưng vẫn đọc lại được sau một khoảng thời gian hoặc sau một quy trình khôi phục được xác định.

Đây là chỉ báo khó đo liên tục nếu không có kiểm tra chuyên biệt. Có thể kết hợp kiểm thử định kỳ, synthetic transaction và kiểm tra đối soát. Phải phân biệt dữ liệu đã được xác nhận bền vững với dữ liệu chỉ nằm trong buffer hoặc được tiếp nhận tạm thời.

## 5. Chọn SLI cho API đồng bộ

API đồng bộ thường có ranh giới request/response rõ, nhưng cần mô tả chính xác điều gì được coi là hoàn tất.

Với mỗi operation quan trọng, xác định:

- Request nào đủ điều kiện được tính.
- Kết quả thành công theo hợp đồng và nghiệp vụ.
- Mốc bắt đầu/kết thúc đo latency.
- Timeout của client, gateway, service và dependency.
- Cách phân loại lỗi do caller, do dịch vụ và do dependency.
- Cách xử lý retry, idempotency và request trùng.
- Nhãn phân đoạn cần thiết như operation, region, tenant tier hoặc phiên bản API.

Ví dụ, SLI cho `POST /orders` có thể là tỷ lệ request hợp lệ tạo được đơn hàng có mã định danh và trạng thái ban đầu đúng trong response. Nếu API chỉ tiếp nhận xử lý bất đồng bộ, định nghĩa success ở bước tiếp nhận và bổ sung SLI cho tỷ lệ đơn hoàn tất trong thời hạn. Khi phân tích latency, đo cả thời gian phản hồi API và thời gian hoàn tất đơn nếu cả hai đều ảnh hưởng đến trải nghiệm.

Không gộp mọi route vào một tỷ lệ chung nếu một route ít dùng nhưng rất quan trọng có thể bị che bởi route có lưu lượng lớn. Có thể tạo SLI riêng cho hành vi quan trọng hoặc phân đoạn theo operation, miễn là mỗi phân đoạn có ý nghĩa và đủ lượng mẫu để diễn giải.

## 6. Chọn SLI cho luồng bất đồng bộ, queue và event

Với xử lý bất đồng bộ, HTTP response hoặc trạng thái publish thành công chỉ phản ánh một phần hành trình. Người dùng hoặc hệ thống tiêu thụ thường quan tâm message có được xử lý đúng và đúng hạn không.

Các mốc thời gian cần phân biệt:

1. `created_at`: thời điểm nghiệp vụ tạo ra công việc hoặc sự kiện.
2. `accepted_at`: thời điểm dịch vụ xác nhận đã tiếp nhận.
3. `published_at`: thời điểm message được broker chấp nhận.
4. `started_at`: thời điểm consumer bắt đầu xử lý.
5. `completed_at`: thời điểm kết quả nghiệp vụ hoàn tất và được lưu bền vững.

Từ các mốc này có thể xác định các độ trễ khác nhau: thời gian chờ publish, tuổi message trong queue, thời gian xử lý của consumer và end-to-end completion latency. Chọn khoảng đo phù hợp với cam kết. Nếu người dùng chờ kết quả cuối cùng, SLI chính nên đo từ `created_at` hoặc `accepted_at` đến `completed_at`.

Các SLI hữu ích cho queue/consumer gồm:

- Tỷ lệ message đủ điều kiện được xử lý thành công.
- Tỷ lệ công việc hoàn tất trước deadline nghiệp vụ.
- Tuổi message cũ nhất chưa xử lý hoặc processing lag.
- Tỷ lệ message vào DLQ hoặc cần can thiệp thủ công.
- Tỷ lệ kết quả đúng và không tạo side effect trùng.
- Thời gian từ lúc publish đến lúc trạng thái cuối cùng được cập nhật.

Queue depth đơn thuần là metric chẩn đoán. Một queue có nhiều message nhưng consumer xử lý nhanh hơn tốc độ đến có thể không gây suy giảm; queue nhỏ nhưng message cũ bị kẹt có thể là vấn đề nghiêm trọng. Vì vậy cần đo tuổi message hoặc độ trễ so với deadline, không chỉ đếm số lượng.

Đối với retry, đừng tính mỗi lần thử là một công việc nghiệp vụ độc lập nếu người dùng chỉ gửi một yêu cầu. Theo dõi số lần thử như metric vận hành, nhưng SLI hoàn tất nên dựa trên định danh công việc duy nhất. Message trùng cần được xử lý theo semantics của hệ thống; nếu cùng một nghiệp vụ bị thực hiện hai lần, đó có thể là thất bại correctness dù consumer đã ACK cả hai message.

## 7. Chọn SLI cho scheduler, batch và công việc định kỳ

Với job định kỳ, chỉ đo thời lượng của các lần chạy thành công sẽ bỏ qua job không khởi chạy hoặc bị bỏ lỡ. Cần có danh sách kỳ chạy dự kiến hoặc deadline để mẫu số phản ánh mọi công việc đến hạn.

Các SLI có thể gồm:

- Tỷ lệ kỳ chạy hoàn tất trước deadline.
- Tỷ lệ bản ghi đủ điều kiện được xử lý thành công.
- Tỷ lệ batch hoàn tất mà không có bản ghi lỗi chưa được giải quyết.
- Độ trễ từ thời điểm dữ liệu sẵn sàng đến khi kết quả được công bố.
- Tỷ lệ dữ liệu sau xử lý khớp với tổng kiểm soát hoặc nguồn chuẩn.

Ví dụ, một job đối soát chạy mỗi giờ. SLI phù hợp có thể là tỷ lệ kỳ đối soát hoàn tất trong vòng 20 phút sau thời điểm dự kiến và không còn giao dịch ở trạng thái chưa được phân loại. Một metric `job_duration_seconds` thấp không chứng minh job đã xử lý đủ dữ liệu; job có thể kết thúc nhanh vì chỉ xử lý một phần bản ghi.

Đối với batch, xác định rõ đơn vị thành công: toàn bộ batch, từng bản ghi hay từng partition. Nếu một batch có 100.000 bản ghi và 3 bản ghi lỗi, việc đánh dấu cả batch thành công có thể che giấu sai lệch; ngược lại, đánh dấu cả batch thất bại có thể phóng đại tác động nếu phần lớn kết quả đã được commit an toàn. Hãy định nghĩa SLI theo cam kết nghiệp vụ và bổ sung chỉ báo cho partial failure.

## 8. Chọn SLI cho luồng dữ liệu và hệ thống lưu trữ

Luồng dữ liệu thường có nhiều điểm có thể làm sai lệch kết quả: producer, broker, consumer, transformation, datastore và hệ thống báo cáo. Cần xác định nơi dữ liệu được coi là đã tiếp nhận, đã lưu bền vững và đã sẵn sàng cho người dùng.

Các câu hỏi hữu ích:

- Dữ liệu có bị mất, nhân đôi hoặc thay đổi thứ tự không?
- Bản ghi có đến được đích cuối cùng trong thời gian cần thiết không?
- Dữ liệu đọc có phản ánh trạng thái mới nhất mà hợp đồng yêu cầu không?
- Các bản ghi quan trọng có được lưu bền vững sau xác nhận không?
- Có thể phát hiện chênh lệch giữa nguồn và đích không?

Với đồng bộ dữ liệu, SLI có thể là tỷ lệ bản ghi đến đích trong cửa sổ thời gian, độ trễ replication, tỷ lệ bản ghi khớp sau đối soát hoặc tỷ lệ lần đọc trả dữ liệu trong ngưỡng freshness. Với lưu trữ, cần phân biệt latency ghi, tỷ lệ ghi thành công và durability; ba khía cạnh này không thay thế cho nhau.

Không dùng một phép đo tổng hợp duy nhất nếu nó che khuất nhóm dữ liệu có mức độ quan trọng khác nhau. Có thể phân đoạn theo loại giao dịch, nguồn dữ liệu, region hoặc nhóm khách hàng theo tier, nhưng cần tránh nhãn có cardinality quá cao hoặc chứa thông tin nhạy cảm.

## 9. Từ SLI đến telemetry có thể tin cậy

Một SLI chỉ đáng tin khi nguồn dữ liệu phản ánh đúng sự kiện và không bị mất, đếm trùng hoặc thay đổi ngữ nghĩa giữa các phiên bản.

### 9.1. Chọn nguồn đo

| Nguồn | Phù hợp với | Hạn chế cần xem xét |
|---|---|---|
| Metrics từ gateway | Request rate, status, latency tại edge | Có thể không biết kết quả nghiệp vụ cuối cùng |
| Metrics từ ứng dụng | Operation, trạng thái nghiệp vụ, dependency call | Cần thống nhất instrumentation và tránh bỏ sót đường code |
| Distributed traces | Độ trễ end-to-end, quan hệ giữa các thành phần | Sampling có thể làm thiếu mẫu; trace không nên là mẫu số duy nhất nếu bị lấy mẫu |
| Event/audit log | Trạng thái tiếp nhận, hoàn tất, đối soát và thao tác quan trọng | Cần bảo đảm event được phát bền vững, có schema và không chứa dữ liệu nhạy cảm không cần thiết |
| Synthetic monitoring | Trải nghiệm từ góc nhìn bên ngoài, kiểm tra đường đi định kỳ | Không đại diện toàn bộ traffic hoặc mọi nhóm người dùng |
| Client telemetry | Trải nghiệm thực tế ở phía người dùng | Có thể bị giới hạn bởi quyền riêng tư, thiết bị và kết nối |
| Database/broker telemetry | Commit, replication lag, backlog, consumer state | Thường là chỉ báo thành phần, cần liên kết với hành vi nghiệp vụ |

Đối với tỷ lệ thành công, bộ đếm sự kiện thường phù hợp hơn trace đã sampling. Với latency, histogram cho phép tính phân phối trên lượng request lớn. Synthetic probe bổ sung góc nhìn độc lập, đặc biệt khi traffic người dùng thấp, nhưng cần tách rõ kết quả probe khỏi SLI traffic thật nếu hai nguồn có ngữ nghĩa khác nhau.

### 9.2. Đảm bảo định nghĩa nhất quán

Tên metric và label cần ổn định qua phiên bản. Nếu đổi cách phân loại status code, tên operation hoặc cách đánh dấu completion, dashboard có thể tạo ra bước nhảy giả. Khi thay đổi instrumentation, cần ghi phiên bản và kiểm tra tính liên tục của dữ liệu trước khi so sánh.

Các nguyên tắc thực hành:

- Dùng một định danh giao dịch hoặc công việc để nối các bước, không đưa ID cá nhân vào label metric.
- Phân biệt request, attempt, message và business transaction.
- Đếm sự kiện hoàn tất sau khi trạng thái đã được commit theo semantics đã định nghĩa.
- Xử lý event đến muộn, duplicate và out-of-order một cách rõ ràng.
- Theo dõi telemetry pipeline của chính hệ thống đo, để biết khi nào metric bị thiếu hoặc trễ.
- Lưu định nghĩa metric, query và dashboard cùng owner để có thể kiểm tra lại.

### 9.3. Ví dụ PromQL minh họa

Giả sử ứng dụng phát bộ đếm `service_requests_total` với các label `operation` và `result`, trong đó `result="good"` chỉ được tăng khi request hợp lệ hoàn tất theo hợp đồng. Tỷ lệ thành công trong cửa sổ 5 phút có thể được biểu diễn như sau:

```promql
sum(rate(service_requests_total{operation="create_order", result="good"}[5m]))
/
sum(rate(service_requests_total{operation="create_order"}[5m]))
```

Đây chỉ là ví dụ cú pháp. Nó chỉ đúng nếu bộ đếm có mẫu số bao gồm tất cả request đủ điều kiện và mỗi request chỉ được ghi nhận một lần. Nếu metric được tăng trước khi kết quả nghiệp vụ được commit, hoặc label `result` không phản ánh đầy đủ lỗi, công thức sẽ cho kết quả sai dù truy vấn chạy thành công.

Với latency, histogram có thể hỗ trợ tính percentile:

```promql
histogram_quantile(
  0.95,
  sum by (le) (rate(service_request_duration_seconds_bucket{operation="create_order"}[5m]))
)
```

Percentile cần được đọc cùng với volume, error rate và tỷ lệ vượt ngưỡng. Với SLI dạng tỷ lệ request dưới ngưỡng, có thể dùng bucket histogram hoặc bộ đếm riêng cho sự kiện đạt ngưỡng, miễn là mẫu số nhất quán.

## 10. Phân đoạn SLI để tránh che giấu vấn đề

Một SLI tổng thể có thể trông tốt dù một nhóm người dùng hoặc một đường xử lý quan trọng đang gặp lỗi. Hãy phân đoạn khi có khác biệt thực sự về hành vi, hợp đồng hoặc tác động.

Các chiều phân đoạn thường hữu ích:

- Operation hoặc journey nghiệp vụ.
- Region, zone hoặc cell triển khai.
- Phiên bản API hoặc phiên bản client.
- Nhóm dịch vụ hoặc mức độ quan trọng của tenant.
- Loại công việc, event hoặc job schedule.
- Nhóm kết quả như success, validation rejection, dependency failure và internal error.

Ví dụ, một dịch vụ có 99,95% request thành công tổng thể nhưng route xác nhận thanh toán chỉ đạt 96%. SLI tổng có thể che giấu vấn đề nếu route thanh toán có ít traffic hơn các route tra cứu. Phân đoạn theo operation giúp ORR và đội trực nhìn thấy đường đi quan trọng.

Không phân đoạn vô hạn. Label có cardinality cao làm tăng chi phí telemetry và có thể khiến dashboard khó đọc. Không đưa email, số điện thoại, order ID, token hoặc dữ liệu nhận dạng vào label. Dùng các nhóm đã chuẩn hóa và chỉ giữ chiều phân đoạn có giá trị vận hành.

## 11. Kiểm tra SLI có phản ánh hành vi thật hay không

Sau khi định nghĩa SLI, hãy thử nó với các tình huống cụ thể. Một SLI tốt phải thay đổi theo cách hợp lý khi trải nghiệm tốt lên hoặc xấu đi.

### 11.1. Kiểm tra tình huống bình thường

- Khi người dùng hoàn tất giao dịch đúng, SLI success tăng như mong đợi.
- Khi request hợp lệ bị từ chối do lỗi nội bộ, SLI success giảm.
- Khi dữ liệu đến chậm, SLI freshness hoặc completion latency phản ánh sự chậm trễ.
- Khi job không chạy, mẫu số vẫn phản ánh kỳ đến hạn sau khi deadline trôi qua.
- Khi consumer nhận message nhưng không hoàn tất, SLI end-to-end không được ghi nhận thành công sớm.

### 11.2. Kiểm tra tình huống lỗi

| Tình huống | SLI cần phản ánh | Câu hỏi xác minh |
|---|---|---|
| Gateway trả 5xx | Success/availability giảm | Request có được tính vào mẫu số không? |
| Dependency timeout | Success hoặc latency xấu đi | Lỗi có bị phân loại nhầm là lỗi caller không? |
| API trả 202 nhưng worker bị treo | Completion latency hoặc timeliness xấu đi | SLI có đợi trạng thái cuối cùng không? |
| Message bị đưa vào DLQ | Completion hoặc correctness không đạt | DLQ có được tính là chưa hoàn tất không? |
| Job bị bỏ lỡ | Timeliness giảm | Có lịch kỳ vọng làm mẫu số không? |
| Dữ liệu cũ được trả nhanh | Freshness giảm | SLI có đo tuổi dữ liệu thay vì chỉ latency không? |
| Kết quả tính toán sai nhưng HTTP 200 | Correctness giảm | Có nguồn chuẩn hoặc kiểm tra nghiệp vụ không? |
| Telemetry pipeline ngừng gửi | Chất lượng dữ liệu đo không đáng tin | Có phát hiện mất dữ liệu đo không? |

### 11.3. Dùng thử nghiệm để kiểm chứng

Có thể dùng synthetic transaction, fault injection, test tải hoặc diễn tập vận hành trong môi trường phù hợp để tạo ra tình huống đã biết. Quan sát SLI có phản ánh đúng không và đối chiếu với log, trace, trạng thái dữ liệu hoặc kết quả nghiệp vụ.

Ví dụ, tạm dừng consumer trong pre-production rồi gửi một số message thử. Queue depth tăng là tín hiệu thành phần; processing lag và end-to-end completion latency phải tăng theo. Khi consumer hoạt động lại và xử lý xong, SLI hoàn tất cần phản ánh công việc đã hoàn tất. Nếu SLI vẫn xanh trong khi người dùng chờ kết quả, định nghĩa hoặc instrumentation chưa phù hợp.

## 12. Các sai lệch thường gặp khi thiết kế SLI

| Sai lệch | Vì sao gây hiểu nhầm | Cách khắc phục |
|---|---|---|
| Dùng CPU hoặc memory làm SLI duy nhất | Đo tài nguyên, không đo trực tiếp kết quả người dùng | Giữ chúng làm metric chẩn đoán; bổ sung SLI theo hành vi |
| Coi HTTP 2xx là thành công nghiệp vụ | Có thể chỉ xác nhận tiếp nhận hoặc trả lỗi nghiệp vụ trong payload | Định nghĩa success theo hợp đồng và trạng thái cuối cùng |
| Chỉ đo thời gian xử lý bên trong | Bỏ qua queue, mạng hoặc thời gian chờ bên ngoài | Chọn ranh giới client-side hoặc end-to-end phù hợp |
| Chỉ đo job thành công | Bỏ qua kỳ chạy bị bỏ lỡ | Dùng lịch kỳ vọng/deadline làm mẫu số |
| Chỉ theo dõi queue depth | Không cho biết message cũ nhất hoặc công việc trễ bao lâu | Đo lag, age và completion deadline |
| Dùng trung bình latency | Che giấu đuôi phân phối và người dùng chờ lâu | Xem percentile, tỷ lệ dưới ngưỡng và volume |
| Không định nghĩa request đủ điều kiện | Mẫu số thay đổi tùy dashboard hoặc người viết query | Ghi rõ inclusion/exclusion trước khi tính |
| Đếm retry như giao dịch mới | Có thể làm sai tỷ lệ thành công theo nghiệp vụ | Phân biệt transaction với attempt |
| Sampling trace làm mẫu số | Mẫu không đại diện và có thể thay đổi theo tải | Dùng counter/histogram không sampling cho SLI chính |
| Gộp mọi operation | Lưu lượng lớn che lỗi của chức năng quan trọng | Phân đoạn theo hành vi hoặc operation |
| Không theo dõi chất lượng telemetry | Metric mất dữ liệu nhưng dashboard vẫn có vẻ bình thường | Có chỉ báo freshness/completeness của pipeline đo |
| Thay đổi công thức mà không ghi nhận | Mất khả năng so sánh lịch sử | Version hóa định nghĩa và đánh dấu thời điểm thay đổi |

Một SLI cũng có thể bị tối ưu sai nếu nhóm chỉ tập trung cải thiện con số mà bỏ qua kết quả thực. Ví dụ, giảm latency bằng cách trả xác nhận sớm trước khi dữ liệu được lưu bền vững sẽ làm metric đẹp hơn nhưng tăng rủi ro mất dữ liệu. Hãy kiểm tra các chỉ báo bổ sung và điều kiện thành công để tránh khuyến khích hành vi không mong muốn.

## 13. Đưa SLI vào SLO, dashboard và cảnh báo

Sau khi SLI được định nghĩa và kiểm chứng, nhóm có thể chọn SLO phù hợp. SLO cần xác định mục tiêu, cửa sổ đo, cách xử lý ngoại lệ và owner. Không đặt mục tiêu chỉ vì một con số “đẹp”; cần cân nhắc kỳ vọng người dùng, mức độ quan trọng, khả năng kỹ thuật và chi phí vận hành.

Dashboard nên hiển thị:

- Giá trị SLI hiện tại và xu hướng trong cửa sổ phù hợp.
- Số lượng sự kiện đủ điều kiện để người xem hiểu độ tin cậy của mẫu.
- Phân đoạn theo operation hoặc nhóm người dùng quan trọng.
- Các thành phần chẩn đoán như dependency error, saturation, queue lag và job duration.
- Trạng thái telemetry để nhận biết dữ liệu đo bị thiếu hoặc trễ.

Cảnh báo nên tập trung vào suy giảm có ý nghĩa đối với người dùng hoặc nguy cơ không đạt SLO. Với SLI dạng tỷ lệ, cần cân nhắc cả tỷ lệ lỗi và số lượng sự kiện; một tỷ lệ cao trên vài request có thể không cùng ý nghĩa với hàng nghìn giao dịch thất bại. Với batch và job, cảnh báo theo deadline và tuổi công việc thường có ý nghĩa hơn một ngưỡng CPU cố định.

SLI hỗ trợ chẩn đoán nhưng không thay thế runbook. Khi alert kích hoạt, runbook cần chỉ rõ cách xác nhận ảnh hưởng, dashboard liên quan, phụ thuộc cần kiểm tra, thao tác giảm thiểu và cách xác minh chất lượng đã phục hồi.

## 14. Ghi định nghĩa SLI thành hồ sơ có thể review

Mỗi SLI cần có một bản ghi rõ ràng để kỹ sư, SRE, Product Owner và reviewer ORR hiểu cùng một cách.

| Trường | Nội dung |
|---|---|
| `sli_id` | Mã định danh ổn định |
| Tên và hành vi | Hành vi người dùng/nghiệp vụ được đo |
| Ranh giới | Client, edge, service hoặc end-to-end |
| Đơn vị sự kiện | Request, transaction, message, record, batch hoặc kỳ chạy |
| Điều kiện đủ điều kiện | Quy tắc đưa sự kiện vào mẫu số |
| Điều kiện tốt | Quy tắc tính sự kiện đạt vào tử số |
| Công thức và đơn vị | Tỷ lệ, thời gian, tuổi dữ liệu hoặc số lượng |
| Cửa sổ đo | Khoảng thời gian hoặc kỳ nghiệp vụ |
| Nguồn telemetry | Metric, event, log, synthetic hoặc client telemetry |
| Phân đoạn | Operation, region, tier hoặc loại công việc |
| Loại trừ | Các trường hợp không tính và lý do |
| Owner | Người chịu trách nhiệm về định nghĩa và chất lượng đo |
| Giới hạn | Sampling, độ trễ telemetry, sai số hoặc dữ liệu thiếu |
| Liên kết vận hành | SLO, dashboard, alert và runbook liên quan |
| Phiên bản | Phiên bản định nghĩa và ngày hiệu lực |

### 14.1. Mẫu định nghĩa SLI

```yaml
sli:
  id: SLI-ORDER-001
  name: Order creation success
  user_journey: "Người mua tạo được đơn hàng hợp lệ"
  boundary: service_and_persisted_business_result
  event_unit: business_transaction
  eligible_event: "Yêu cầu tạo đơn hợp lệ, đã được dịch vụ tiếp nhận"
  good_event: "Đơn có ID và trạng thái ban đầu hợp lệ đã được commit"
  formula: "good_business_transactions / eligible_business_transactions"
  unit: ratio
  measurement_window: 30d
  telemetry:
    source: application_counter
    good_metric: 'order_creation_transactions_total{result="good"}'
    total_metric: order_creation_transactions_total
  dimensions:
    - operation
    - region
  exclusions:
    - "Request không hợp lệ theo hợp đồng, được phân loại trước khi xử lý"
  owner: "[service owner]"
  limitations:
    - "Cần giám sát tính đầy đủ của event commit"
  slo_reference: "[link to agreed SLO]"
  dashboard: "[link to dashboard]"
  runbook: "[link to runbook]"
  definition_version: 1
```

Đây là mẫu minh họa. Khi triển khai thật, tên metric, label, nguồn dữ liệu và quy tắc loại trừ phải khớp với instrumentation hiện có. Nếu transaction có thể được retry, metric cần dùng định danh giao dịch nghiệp vụ để tránh đếm nhiều lần.

## 15. SLI và yêu cầu Operational Readiness Review

Trong ORR, reviewer cần xác nhận không chỉ việc có dashboard mà cả việc SLI có ý nghĩa, đáng tin và có người chịu trách nhiệm.

| Câu hỏi ORR | Bằng chứng cần xem |
|---|---|
| SLI có xuất phát từ hành vi quan trọng không? | Mô tả user journey, mức độ quan trọng và ranh giới đo |
| Định nghĩa success/eligible có rõ không? | Công thức, tử số, mẫu số, quy tắc loại trừ và đơn vị sự kiện |
| SLI có phản ánh xử lý bất đồng bộ đến kết quả cuối cùng không? | Event timeline, trace, consumer/job metric và completion state |
| Telemetry có đầy đủ và ổn định không? | Instrumentation, kiểm tra counter, histogram và chất lượng pipeline |
| SLI có được kiểm chứng khi lỗi xảy ra không? | Kết quả fault test, synthetic test hoặc diễn tập |
| Có owner và quy trình thay đổi định nghĩa không? | Service catalog, tài liệu SLI versioned và change record |
| SLI được sử dụng trong vận hành ra sao? | SLO, dashboard, alert, runbook và lịch trực |

Một SLI chưa được kiểm chứng hoặc không có nguồn dữ liệu đáng tin cần được ghi nhận là khoảng trống. Nếu SLI là cơ sở cho quyết định go-live, khoảng trống này có thể chặn ORR cho đến khi nhóm chứng minh được cách đo hoặc có phương án thay thế được chấp nhận.

## 16. Ví dụ tổng hợp: chọn SLI cho dịch vụ đặt hàng

Giả sử dịch vụ đặt hàng có API tạo đơn, API xem trạng thái, broker phát sự kiện, worker xử lý thông báo và job đối soát thanh toán. Các hành vi cần bảo vệ có thể được mô tả như sau:

| Hành vi | SLI đề xuất | Sự kiện tốt | Mẫu số |
|---|---|---|---|
| Tạo đơn | Tỷ lệ tạo đơn hợp lệ thành công | Giao dịch có ID và trạng thái hợp lệ đã commit | Giao dịch tạo đơn hợp lệ đã tiếp nhận |
| Phản hồi tạo đơn | Tỷ lệ phản hồi trong ngưỡng latency | Response hoàn tất trong ngưỡng đã chọn | Request tạo đơn đủ điều kiện |
| Xử lý đơn bất đồng bộ | Tỷ lệ hoàn tất đúng hạn | Đơn đạt trạng thái cuối theo quy tắc trong deadline | Đơn đến hạn hoàn tất trong kỳ |
| Tra cứu trạng thái | Tỷ lệ truy vấn đúng và đủ mới | Trạng thái hợp lệ, tuổi dữ liệu dưới ngưỡng | Lượt tra cứu đủ điều kiện |
| Gửi thông báo | Tỷ lệ thông báo được giao đúng hạn | Provider xác nhận tiếp nhận hoặc người nhận xác nhận theo cam kết | Thông báo đủ điều kiện đến hạn |
| Đối soát thanh toán | Tỷ lệ kỳ đối soát hoàn tất và không còn sai lệch chưa phân loại | Kỳ chạy hoàn tất, dữ liệu được đối chiếu theo quy tắc | Kỳ đối soát đến hạn |

Các SLI này không nên gộp thành một tỷ lệ “sức khỏe đơn hàng”. Người dùng có thể tạo đơn thành công trong khi thông báo bị chậm; thanh toán có thể đã được xác nhận bên ngoài nhưng trạng thái nội bộ chưa cập nhật. Các chỉ báo riêng giúp nhóm biết chức năng nào bị ảnh hưởng và runbook nào cần kích hoạt.

```mermaid
flowchart LR
    C[Client] -->|Request| API[Order API]
    API --> DB[(Order DB)]
    API -->|Accepted event| Q[(Broker)]
    Q --> W[Order Worker]
    W --> DB
    W --> N[Notification]
    S[Reconciliation Job] --> P[Payment Provider]
    P --> S
    S --> DB
```

Các điểm đo có thể đặt ở nhiều vị trí: API đo tiếp nhận và phản hồi; database/event ghi nhận commit; worker ghi nhận completion; notification ghi nhận delivery theo định nghĩa đã chọn; job ghi nhận từng kỳ đến hạn. Correlation ID giúp nối các bước trong trace hoặc log, trong khi counter/histogram không sampling cung cấp phép đo ổn định cho tỷ lệ và latency.

Khi consumer bị dừng, SLI tạo đơn có thể vẫn tốt nếu API tiếp nhận và lưu sự kiện thành công. SLI hoàn tất đơn hoặc processing lag phải phản ánh sự chậm trễ. Khi database ghi nhận thành công nhưng dữ liệu mất sau failover, SLI durability hoặc kiểm tra đối soát phải phát hiện vấn đề. Khi payment provider chậm, SLI tiếp nhận thanh toán và thời gian cập nhật trạng thái sẽ cho thấy tác động khác nhau. Đây là lý do cần định nghĩa SLI theo từng hành vi thực tế.

## 17. Tiêu chí hoàn thành việc xác định SLI

Một SLI có thể đưa vào review khi đáp ứng các điều kiện sau:

1. Gắn với hành vi người dùng hoặc kết quả nghiệp vụ có ý nghĩa.
2. Ranh giới đo và đơn vị sự kiện được xác định rõ.
3. Điều kiện đủ điều kiện, thành công, thất bại và loại trừ có thể kiểm chứng.
4. Công thức, tử số, mẫu số, đơn vị và cửa sổ đo được ghi lại.
5. Nguồn telemetry đủ tin cậy, không dùng dữ liệu sampling làm mẫu số khi không phù hợp.
6. Xử lý đồng bộ, bất đồng bộ, retry, duplicate, job bị bỏ lỡ và partial failure đúng với semantics nghiệp vụ.
7. Có phân đoạn cần thiết để không che giấu lỗi ở hành vi quan trọng.
8. Đã kiểm tra SLI với tình huống bình thường và tình huống lỗi.
9. Có owner, phiên bản định nghĩa, dashboard, SLO/alert và runbook liên quan.
10. Các giới hạn về dữ liệu đo, sampling, độ trễ hoặc thiếu telemetry được ghi rõ.

Khi xác định SLI theo hành vi thực tế, nhóm vận hành có thể nhìn thấy chất lượng mà người dùng trải nghiệm, phân biệt vấn đề nghiệp vụ với vấn đề hạ tầng và ưu tiên khắc phục đúng chỗ. Đây là nền tảng để thiết lập SLO có ý nghĩa, cảnh báo có thể hành động và một quyết định ORR dựa trên bằng chứng.
