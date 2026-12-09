# Hội tụ, độ trễ và các điều kiện để tiến tới trạng thái yêu cầu

## 1. Khai báo trạng thái đích không đồng nghĩa trạng thái đã đạt

Trong mô hình desired state, người dùng mô tả trạng thái mà hệ thống cần có: số bản sao dịch vụ, phiên bản phần mềm, cấu hình mạng, quyền truy cập hoặc dung lượng tài nguyên. Một controller quan sát trạng thái thực tế, so sánh với trạng thái mong muốn rồi thực hiện những thay đổi cần thiết.

Ví dụ:

```yaml
service:
  name: checkout
  desiredReplicas: 3
  image: registry.example/checkout:v4
```

Tệp cấu hình này mô tả mục tiêu. Nó không tự tạo ba bản sao, không bảo đảm image tải được và cũng không chứng minh các bản sao đã sẵn sàng nhận lưu lượng. Sau khi cấu hình được chấp nhận, controller còn phải thực hiện công việc và quan sát kết quả.

Vì vậy cần phân biệt:

- **Desired state:** trạng thái mà người dùng hoặc hệ thống điều khiển yêu cầu.
- **Observed state:** trạng thái mà controller quan sát được từ tài nguyên hoặc dịch vụ thực tế.
- **Reconciliation:** quá trình so sánh hai trạng thái và thực hiện hành động để giảm khác biệt.
- **Convergence:** trạng thái thực tế tiến tới mức tương đương với trạng thái mong muốn theo tiêu chí đã định nghĩa.

Một yêu cầu có thể được tiếp nhận thành công nhưng vẫn đang chờ hội tụ. Giao diện và API nên biểu diễn rõ khác biệt này.

## 2. Vòng lặp reconciliation

Controller thường hoạt động theo vòng lặp lặp lại thay vì chạy một chuỗi lệnh duy nhất rồi kết thúc:

```text
Đọc desired state
        |
        v
Quan sát trạng thái thực tế
        |
        v
So sánh và tính phần chênh lệch
        |
        v
Chọn hành động cần thiết
        |
        v
Gọi API / tạo / cập nhật / xóa tài nguyên
        |
        v
Chờ sự kiện hoặc lần quan sát tiếp theo
        |
        +--------------------> Lặp lại
```

Controller không nhất thiết biết chính xác mọi thay đổi đã hoàn tất ngay sau khi gửi yêu cầu. API có thể trả về trước khi tài nguyên được tạo xong; dịch vụ bên dưới có thể cần thời gian tải image, cấp phát IP, gắn volume hoặc khởi động tiến trình.

Ở lần quan sát sau, controller đọc trạng thái mới và quyết định có cần hành động tiếp hay không. Nếu trạng thái đã đạt mục tiêu, vòng lặp có thể không cần tạo thay đổi nào. Nếu trạng thái vẫn lệch, controller tiếp tục xử lý hoặc ghi nhận điều kiện cản trở.

### Reconciliation hướng tới trạng thái

Một controller tốt thường tính hành động từ trạng thái hiện tại và trạng thái mong muốn. Ví dụ, nếu cần ba bản sao nhưng mới có hai bản sẵn sàng, nó có thể yêu cầu tạo thêm bản sao. Nếu đã có bốn bản, nó có thể yêu cầu giảm về ba theo chính sách.

Điều này khác với một danh sách lệnh kiểu “tạo thêm một bản sao”. Lệnh tăng một bản sao nếu bị gửi lại nhiều lần có thể tạo dư tài nguyên; yêu cầu “đảm bảo tổng số bản sao là ba” có thể được đánh giá lại nhiều lần mà vẫn hướng về cùng mục tiêu.

## 3. Định nghĩa hội tụ

Gọi `D` là desired state, `O(t)` là observed state tại thời điểm `t`, và `≈` là quan hệ tương đương theo tiêu chí của hệ thống. Với một hệ thống trạng thái rời rạc, có thể nói hệ thống đã hội tụ ổn định nếu tồn tại thời điểm `t₀` sao cho:

\[
\forall t \ge t_0,\quad O(t) \approx D
\]

Nếu trạng thái là đại lượng liên tục, có thể mô tả quá trình tiến tới mục tiêu bằng khoảng cách `d` giảm dần: `d(O(t), D) → 0`. Trong vận hành, hệ thống thường dùng điều kiện dung sai hoặc cửa sổ ổn định thay vì đòi hỏi bằng nhau tuyệt đối.

Không phải mọi trường đều cần giống nhau tuyệt đối. Ví dụ, trạng thái mong muốn yêu cầu ba bản sao sẵn sàng; trạng thái thực tế có thể có thêm metadata do nền tảng tự sinh, ID tài nguyên hoặc timestamp. Những trường đó không nhất thiết là một phần của tiêu chí hội tụ.

Do đó, mỗi hệ thống cần xác định:

- Trường nào thuộc trạng thái mong muốn và trường nào chỉ do nền tảng quản lý.
- Giá trị nào cần khớp chính xác, giá trị nào được phép nằm trong một khoảng.
- Trạng thái nào được xem là đủ sẵn sàng để phục vụ.
- Có cần duy trì trạng thái trong một khoảng thời gian để tránh báo sẵn sàng quá sớm không.
- Điều gì xảy ra nếu một tài nguyên biến mất sau khi đã hội tụ.

### Hội tụ tức thời và hội tụ theo thời gian

Một số thao tác có thể hoàn tất gần như ngay lập tức, chẳng hạn cập nhật một trường metadata. Những thao tác khác cần nhiều bước và phụ thuộc bên ngoài. Trong các hệ thống phân tán, trạng thái quan sát được thường cập nhật trễ so với yêu cầu.

Vì thế, hội tụ thường là thuộc tính theo thời gian: hệ thống có thể tạm thời lệch mục tiêu trong khi đang tiến tới trạng thái đích. Một lần đọc trạng thái ở giữa quá trình không đủ để kết luận hệ thống thất bại.

## 4. Các điều kiện để hệ thống có thể hội tụ

Desired state chỉ có thể đạt được khi nhiều điều kiện cùng đúng. Các điều kiện phổ biến gồm:

1. **Mục tiêu ổn định:** desired state không liên tục bị thay đổi nhanh hơn tốc độ xử lý.
2. **Controller hoạt động:** tiến trình điều khiển còn chạy, có thể nhận sự kiện hoặc thực hiện lần reconcile tiếp theo.
3. **Quan sát được trạng thái:** controller có quyền và khả năng đọc trạng thái thực tế đủ chính xác.
4. **Có quyền thay đổi:** danh tính của controller có quyền tạo, cập nhật hoặc xóa tài nguyên cần thiết.
5. **Phụ thuộc sẵn sàng:** API, mạng, registry, storage, scheduler hoặc dịch vụ cần thiết có thể truy cập.
6. **Đủ năng lực tài nguyên:** quota, CPU, bộ nhớ, dung lượng, địa chỉ và các giới hạn khác cho phép đạt mục tiêu.
7. **Hành động có hiệu lực:** thao tác mà controller gửi thực sự có khả năng tạo ra thay đổi mong muốn.
8. **Không có tác nhân cạnh tranh liên tục:** một controller hoặc người vận hành khác không liên tục ghi đè cùng trường theo giá trị đối nghịch.
9. **Có cơ chế thử lại và phục hồi:** lỗi tạm thời không làm vòng điều khiển dừng vĩnh viễn; công việc được lên lịch lại công bằng và có cơ hội chạy khi phụ thuộc hồi phục.

Nếu một điều kiện không được thỏa mãn, hệ thống có thể đứng yên ở trạng thái chưa hội tụ hoặc dao động giữa nhiều trạng thái. Việc hiển thị nguyên nhân cụ thể giúp người vận hành phân biệt chậm bình thường với một điều kiện cản trở thực sự.

## 5. Độ trễ hội tụ đến từ đâu?

Thời gian từ lúc yêu cầu được ghi nhận đến khi trạng thái đạt mục tiêu thường gồm nhiều thành phần:

\[
T_{converge} = T_{queue} + T_{observe} + T_{plan} + T_{act} + T_{ready}
\]

Đây là cách phân rã khái niệm, không phải công thức đo bắt buộc. Trong hệ thống thực tế, các thành phần có thể chồng lấp hoặc lặp lại qua nhiều vòng reconcile.

| Thành phần | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Queue delay | Thời gian chờ controller xử lý | Hàng đợi nhiều yêu cầu |
| Observation delay | Thời gian trước khi controller nhìn thấy trạng thái mới | Cache hoặc API cập nhật chậm |
| Planning delay | Thời gian tính hành động tiếp theo | Tính phụ thuộc hoặc chọn node |
| Actuation delay | Thời gian API hoặc hệ thống bên dưới thực hiện yêu cầu | Tạo VM, gắn volume, tải image |
| Readiness delay | Thời gian tài nguyên khởi động và vượt kiểm tra sẵn sàng | Ứng dụng warm-up, kiểm tra health |

Nếu controller chỉ reconcile theo chu kỳ, một thay đổi có thể phải đợi đến lần quét tiếp theo. Nếu controller được đánh thức bằng event, độ trễ có thể thấp hơn nhưng vẫn phụ thuộc hàng đợi, độ trễ truyền sự kiện và khả năng xử lý.

### Độ trễ không đồng nghĩa lỗi

Một tài nguyên có thể đang ở trạng thái `Pending` vì scheduler chưa tìm được node phù hợp, hoặc `Starting` vì image đang được tải. Nếu hệ thống vẫn có tiến triển và chưa vượt ngưỡng thời gian, đây có thể là trạng thái trung gian bình thường.

Ngược lại, một tài nguyên ở `Pending` quá lâu do quota hết hoặc image không tồn tại là một vấn đề cần xử lý. Vì vậy, trạng thái hiện tại cần đi kèm thời điểm cập nhật gần nhất, lý do và dấu hiệu tiến triển.

## 6. Eventual consistency và eventual convergence

Hai khái niệm này có liên quan nhưng không giống nhau.

- **Eventual consistency:** các bản sao hoặc thành phần dữ liệu sẽ tiến tới cùng một giá trị nếu không còn cập nhật mới và quá trình truyền đồng bộ tiếp tục thành công.
- **Eventual convergence:** vòng điều khiển sẽ đưa trạng thái thực tế tới trạng thái mong muốn nếu các giả định và điều kiện hội tụ được đáp ứng.

Một hệ thống có thể có eventual consistency ở lớp lưu trữ nhưng vẫn không hội tụ desired state nếu controller thiếu quyền tạo tài nguyên. Ngược lại, controller có thể tính đúng hành động nhưng quan sát trạng thái trễ do hệ thống lưu trữ đồng bộ chậm.

Eventual không có nghĩa là “chắc chắn xảy ra trong thời gian ngắn”. Nó chỉ mô tả kết quả cuối trong những giả định nhất định. Nếu cần cam kết thời gian, hệ thống phải định nghĩa SLA hoặc SLO riêng cho thời gian hội tụ.

## 7. Đồ thị phụ thuộc và thứ tự tạo tài nguyên

Một trạng thái đích có thể bao gồm nhiều tài nguyên phụ thuộc nhau. Ví dụ, ứng dụng cần secret, volume, network, service account và database trước khi pod có thể sẵn sàng.

```text
Secret -----+
            |
Volume -----+----> Workload ----> Readiness
            |
Network ----+
            |
ServiceAccount
```

Controller có thể cần tạo hoặc xác nhận các phụ thuộc trước khi khởi động workload. Nếu phụ thuộc không tồn tại hoặc không sẵn sàng, trạng thái tổng thể chưa thể hội tụ.

### Phụ thuộc vòng

Nếu A cần B sẵn sàng nhưng B lại cần A sẵn sàng, đồ thị phụ thuộc có chu trình. Một controller ngây thơ có thể chờ vô hạn vì không thành phần nào bắt đầu được.

Khi thiết kế, cần xác định rõ:

- Phụ thuộc nào là bắt buộc trước khi tạo tài nguyên.
- Phụ thuộc nào chỉ cần trước khi báo Ready.
- Có thể tạo một phần tài nguyên trước rồi hoàn thiện sau hay không.
- Chu trình có thể được phá bằng trạng thái trung gian hoặc handshake hay không.

Không phải mọi quan hệ phụ thuộc đều cần tuần tự hóa hoàn toàn. Các tài nguyên độc lập có thể được tạo song song nếu không có ràng buộc xung đột.

## 8. Readiness, liveness và trạng thái sẵn sàng phục vụ

Tài nguyên tồn tại không có nghĩa nó sẵn sàng phục vụ. Ví dụ, một tiến trình có thể đã chạy nhưng chưa kết nối được database hoặc chưa nạp xong dữ liệu.

Nên phân biệt:

- **Created/Provisioned:** tài nguyên đã được tạo.
- **Running:** tiến trình hoặc thành phần đã khởi động.
- **Ready:** thành phần đáp ứng điều kiện để nhận công việc hoặc lưu lượng.
- **Healthy:** kiểm tra sức khỏe đang đạt theo chính sách.
- **Available:** hệ thống có đủ thành phần sẵn sàng theo yêu cầu tổng thể.

Liveness thường trả lời tiến trình có còn sống hoặc cần được khởi động lại không. Readiness trả lời tiến trình có nên nhận lưu lượng hay chưa. Một tiến trình có thể liveness tốt nhưng readiness chưa đạt.

Với desired replicas bằng ba, hệ thống có thể có ba đối tượng được tạo nhưng chỉ hai đối tượng Ready. Nếu mục tiêu nghiệp vụ là ba bản sao sẵn sàng, controller không nên báo hội tụ chỉ dựa trên số đối tượng tồn tại.

### Điều kiện readiness nên đo đúng khả năng phục vụ

Kiểm tra readiness nên dựa trên điều kiện có ý nghĩa đối với người dùng, chẳng hạn:

- Ứng dụng có thể xử lý một yêu cầu kiểm tra đơn giản.
- Các phụ thuộc bắt buộc đã kết nối.
- Cấu hình và dữ liệu cần thiết đã được nạp.
- Thành phần đã tham gia cluster hoặc đăng ký với service discovery.
- Không vượt giới hạn lỗi hoặc trạng thái suy giảm mà chính sách không chấp nhận.

Kiểm tra quá nông có thể báo Ready sớm; kiểm tra quá nặng có thể làm hệ thống mất Ready vì một phụ thuộc không quan trọng. Cần chọn điều kiện đúng với hợp đồng phục vụ.

## 9. Retry, backoff và jitter

Lỗi tạm thời như timeout, mất kết nối hoặc giới hạn tốc độ thường cần được thử lại. Nhưng thử lại liên tục không có khoảng nghỉ có thể làm hệ thống quá tải hơn.

Exponential backoff tăng khoảng nghỉ sau mỗi lần thất bại:

\[
delay_n = \min(delay_{max}, delay_0 \times 2^n)
\]

Trong đó `delay_0` là khoảng nghỉ ban đầu, `n` là số lần thử lại và `delay_max` là giới hạn trên.

Jitter thêm một thành phần ngẫu nhiên để nhiều controller không cùng thử lại đúng một thời điểm. Nếu hàng nghìn tài nguyên cùng thất bại vì một dịch vụ ngoài, retry đồng bộ có thể tạo “thundering herd” và làm dịch vụ tiếp tục quá tải.

### Phân loại lỗi trước khi retry

Không phải lỗi nào cũng nên thử lại vô hạn:

| Loại lỗi | Ví dụ | Cách xử lý phù hợp |
| --- | --- | --- |
| Tạm thời | Timeout, connection reset, HTTP 503 | Retry có backoff và jitter |
| Giới hạn tốc độ | HTTP 429 hoặc quota tạm thời | Tôn trọng Retry-After nếu có, giảm tốc độ |
| Cấu hình không hợp lệ | Thiếu trường, sai kiểu, tham chiếu sai | Báo lỗi rõ; chờ người sửa cấu hình |
| Thiếu quyền | Không được phép tạo hoặc cập nhật tài nguyên | Dừng hành động bị cấm, yêu cầu cấp quyền |
| Hết năng lực | Hết quota, thiếu node hoặc dung lượng | Báo điều kiện cản trở, thử lại khi có thay đổi |
| Phụ thuộc không tồn tại | Image/tag hoặc secret không tìm thấy | Kiểm tra tên, phiên bản hoặc chờ phụ thuộc được tạo |

Retry một lỗi cấu hình không hợp lệ thường chỉ tạo thêm tải và log nhiễu. Controller nên ghi nhận lỗi không thể tự phục hồi và chỉ thử lại khi có sự kiện thay đổi liên quan.

## 10. Idempotency giúp reconciliation an toàn khi lặp

Controller có thể bị khởi động lại sau khi gửi yêu cầu nhưng trước khi ghi nhận kết quả. Lần reconcile tiếp theo có thể gửi lại cùng một hành động. Vì vậy, thao tác cần có tính idempotent hoặc có cơ chế chống thực hiện trùng.

Một thao tác idempotent cho cùng trạng thái đầu vào và mục tiêu sẽ không tạo thêm thay đổi ngoài ý muốn khi được lặp lại. Ví dụ:

- “Đảm bảo cấu hình timeout là 30 giây” có thể lặp lại an toàn.
- “Tăng timeout thêm 5 giây” không idempotent nếu gửi lặp.
- “Đảm bảo có một tài nguyên với định danh X” có thể idempotent nếu API dùng định danh ổn định và xử lý create-if-absent.
- “Tạo một tài nguyên mới với ID tự sinh” có thể tạo bản sao nếu retry không có idempotency key.

Khi API bên dưới không idempotent, controller cần dùng request ID, idempotency key, kiểm tra trạng thái trước khi gửi hoặc lưu tiến độ để tránh lặp tác dụng phụ.

## 11. Drift: trạng thái thực tế lệch khỏi trạng thái mong muốn

Drift là sự khác biệt giữa desired state và observed state. Drift có thể xuất hiện do:

- Người vận hành sửa tài nguyên trực tiếp ngoài controller.
- Một tiến trình khác ghi đè cấu hình.
- Tài nguyên bị xóa hoặc hỏng.
- Một thay đổi tự động từ nền tảng.
- Dữ liệu trạng thái quan sát bị trễ.
- Một phần của thao tác trước đó thành công, phần còn lại thất bại.

Controller cần chính sách xử lý drift:

1. **Revert:** đưa tài nguyên về desired state.
2. **Adopt:** chấp nhận trạng thái hiện tại và cập nhật nguồn mong muốn nếu được phép.
3. **Report only:** chỉ cảnh báo, không tự thay đổi.
4. **Escalate:** yêu cầu người có thẩm quyền quyết định.

Chính sách phụ thuộc mức độ quan trọng và quyền sở hữu tài nguyên. Tự động revert mọi thay đổi thủ công có thể gây mất dữ liệu hoặc xung đột với quy trình khẩn cấp. Ngược lại, không sửa drift có thể khiến hệ thống tiếp tục ở trạng thái không được hỗ trợ.

### Tránh nhiều writer tranh chấp

Nếu nhiều controller cùng quản lý một trường, chúng có thể liên tục ghi đè lẫn nhau. Kết quả là trạng thái dao động thay vì hội tụ.

Nên xác định:

- Ai là owner của từng tài nguyên hoặc trường.
- Trường nào được chia sẻ và theo cơ chế merge nào.
- Cách phát hiện update conflict hoặc optimistic concurrency failure.
- Ai được phép thực hiện thay đổi khẩn cấp và thay đổi đó được phản ánh lại desired state ra sao.

## 12. Oscillation: khi hệ thống không ổn định

Oscillation là hiện tượng controller liên tục chuyển trạng thái qua lại mà không tiến gần mục tiêu ổn định.

Ví dụ:

- Controller A yêu cầu ba replica, controller B yêu cầu bốn replica.
- Một chính sách tự động tăng CPU khi tải cao, chính sách khác giảm CPU khi chi phí vượt ngưỡng; hai chính sách liên tục kích hoạt nhau.
- Controller cập nhật một trường dựa trên giá trị quan sát, nhưng tác nhân khác liên tục ghi giá trị khác.

Các cách giảm dao động:

- Chỉ định một owner rõ ràng cho mỗi trường hoặc nhóm tài nguyên.
- Dùng hysteresis: ngưỡng bật và ngưỡng tắt khác nhau để tránh phản ứng với dao động nhỏ.
- Dùng cooldown hoặc thời gian ổn định trước khi áp dụng thay đổi tiếp.
- Giới hạn tốc độ thay đổi và số lần rollout đồng thời.
- Phân biệt nhiễu tạm thời với drift thực sự.
- Ghi lại lịch sử desired/observed để xác định tác nhân gây thay đổi.

## 13. Hysteresis và cửa sổ ổn định

Một controller phản ứng ngay với mọi dao động nhỏ có thể liên tục thay đổi trạng thái. Hysteresis dùng hai ngưỡng khác nhau cho hành động bật và tắt.

Ví dụ, autoscaler có thể tăng số replica khi CPU vượt 75%, nhưng chỉ giảm khi CPU xuống dưới 45% và duy trì đủ lâu. Khoảng cách giữa hai ngưỡng giúp tránh tăng giảm liên tục quanh một mốc.

Một số điều kiện hội tụ cũng cần cửa sổ ổn định. Ví dụ, chỉ báo Available khi đủ ba replica Ready liên tục trong 30 giây. Cửa sổ này giảm nguy cơ báo thành công dựa trên một quan sát nhất thời.

Hysteresis và thời gian ổn định làm tăng độ trễ phản ứng. Chọn ngưỡng và thời gian dựa trên mức độ nhạy của hệ thống, chi phí thay đổi và yêu cầu phục vụ.

## 14. Partial success và tiến trình nhiều bước

Một trạng thái đích có thể cần nhiều tài nguyên. Một phần có thể thành công trong khi phần khác thất bại.

Ví dụ, controller đã tạo network và volume nhưng workload chưa chạy vì image không tải được. Nếu chỉ trả `FAILED`, người dùng không biết phần nào đã hoàn thành. Nếu trả `SUCCESS`, kết quả lại gây hiểu nhầm.

Nên biểu diễn trạng thái tổng thể cùng trạng thái thành phần:

```yaml
status:
  phase: Reconciling
  conditions:
    - type: NetworkReady
      status: "True"
    - type: StorageReady
      status: "True"
    - type: WorkloadReady
      status: "False"
      reason: ImagePullFailed
      message: Image checkout:v4 could not be retrieved
```

Đây là cấu trúc minh họa, không phải schema chuẩn của một nền tảng cụ thể. Mục tiêu là cho thấy trạng thái từng điều kiện và nguyên nhân giúp chẩn đoán tiến trình nhiều bước.

Controller cũng cần xác định hành động bù trừ khi một bước thất bại. Có tài nguyên nên được giữ lại để retry; có tài nguyên tạm có thể xóa; có tài nguyên chứa dữ liệu không được xóa tự động. Chính sách này cần dựa trên tính an toàn và khả năng phục hồi.

## 15. Điều kiện trạng thái và generation

Một API desired state có thể lưu một phiên bản hoặc generation của cấu hình mong muốn. Controller ghi nhận nó đã quan sát và xử lý đến phiên bản nào.

Ví dụ khái niệm:

```yaml
metadata:
  generation: 12
status:
  observedGeneration: 11
  phase: Reconciling
```

Điều này cho biết cấu hình mong muốn đã thay đổi đến generation 12, nhưng status mới chỉ phản ánh quá trình xử lý generation 11. Người đọc không nên hiểu các điều kiện Ready cũ là bằng chứng cho cấu hình mới đã được áp dụng.

Khi controller hoàn tất xử lý generation mới, nó có thể cập nhật observed generation và các condition tương ứng. Cách đặt tên trường và quy tắc cập nhật phụ thuộc API; cần xác định rõ để tránh trạng thái cũ bị hiểu nhầm là trạng thái hiện tại.

## 16. Quan sát độ trễ và tiến triển hội tụ

Để biết hệ thống đang tiến triển hay bị mắc kẹt, cần quan sát cả trạng thái lẫn thời gian.

Các tín hiệu hữu ích:

- Thời điểm desired state được cập nhật.
- Thời điểm controller bắt đầu reconcile và lần reconcile gần nhất.
- Generation hoặc revision đã quan sát.
- Số vòng reconcile và số lần retry.
- Tuổi của condition chưa đạt.
- Số tài nguyên Ready so với số mong muốn.
- Số hành động thành công, thất bại và đang chờ.
- Thời gian hàng đợi, thời gian gọi API và thời gian readiness.
- Lý do phổ biến khiến trạng thái chưa hội tụ.

### Đo thời gian hội tụ

Có thể định nghĩa `time_to_converge` là khoảng thời gian từ lúc một generation được chấp nhận đến lúc tất cả điều kiện hội tụ bắt buộc đạt.

Nên theo dõi các phân vị như p50, p90, p95 và p99 thay vì chỉ trung bình. Một số yêu cầu có thể hoàn tất nhanh, nhưng một nhóm nhỏ bị chậm do tải, phụ thuộc hoặc quota. Phân vị cao giúp phát hiện những trường hợp ảnh hưởng trải nghiệm nhiều nhất.

Khi đo, cần quy định:

- Điểm bắt đầu là lúc API nhận yêu cầu, ghi desired state hay lúc controller bắt đầu xử lý.
- Điểm kết thúc là lúc tài nguyên được tạo, Running hay Ready/Available.
- Có tính thời gian chờ người dùng sửa lỗi vào chỉ số hay không.
- Nếu desired state thay đổi trong lúc reconcile, tính lại từ generation mới hay giữ chung một job.

## 17. SLO và ngân sách độ trễ

Nếu thời gian hội tụ ảnh hưởng trực tiếp đến người dùng, có thể đặt SLO, ví dụ “95% thay đổi cấu hình không có lỗi sẽ đạt Ready trong 5 phút”. SLO cần nêu rõ phạm vi và điều kiện loại trừ.

Không nên cam kết một thời gian chung cho mọi loại tài nguyên. Tạo một config map có thể nhanh hơn nhiều so với cấp phát máy ảo, mở rộng cơ sở dữ liệu hoặc di chuyển dữ liệu lớn.

Ngân sách độ trễ có thể phân bổ cho:

- Tiếp nhận và xếp hàng.
- Controller quan sát và lập kế hoạch.
- API điều khiển hoặc nhà cung cấp hạ tầng.
- Khởi động, readiness và xác nhận cuối.

Nếu một thành phần tiêu thụ phần lớn ngân sách, cần đo sâu hơn ở thành phần đó. Tăng tần suất reconcile không giúp ích nếu thời gian tải image hoặc cấp phát storage mới là nút thắt.

## 18. Thiết kế trạng thái API rõ ràng

API nên phân biệt việc yêu cầu đã được chấp nhận với việc mục tiêu đã đạt. Một bộ trạng thái minh họa:

| Trạng thái | Ý nghĩa |
| --- | --- |
| `Accepted` | Yêu cầu đã qua kiểm tra tiếp nhận và được ghi nhận |
| `Reconciling` | Controller đang cố đưa observed state về desired state |
| `Ready` | Các điều kiện hội tụ bắt buộc đã đạt |
| `Degraded` | Một phần hoạt động được nhưng có điều kiện suy giảm |
| `Blocked` | Có điều kiện đang ngăn tiến triển, cần thay đổi hoặc can thiệp |
| `Failed` | Thao tác hoặc mục tiêu thất bại theo chính sách kết thúc đã định nghĩa |
| `Deleting` | Đang đưa tài nguyên về trạng thái đã xóa |

Các tên này chỉ là ví dụ. Điều quan trọng là mỗi trạng thái phải có định nghĩa chuyển tiếp, điều kiện vào/ra và cách xử lý lỗi.

`Accepted` không nên được hiển thị như `Ready`. `Degraded` cũng không nhất thiết là `Failed`: hệ thống có thể còn phục vụ nhưng chưa đạt mức mong muốn. `Blocked` nên kèm lý do và điều kiện nào cần thay đổi.

## 19. Bảo vệ hệ thống trong quá trình hội tụ

Đưa trạng thái thực tế về desired state có thể gây gián đoạn nếu thực hiện quá nhanh. Ví dụ thay toàn bộ replica cùng lúc có thể làm dịch vụ mất khả năng phục vụ.

Một số chiến lược an toàn:

- **Rolling update:** thay từng phần để duy trì số bản sao sẵn sàng tối thiểu.
- **Canary:** đưa phiên bản mới tới một phần nhỏ lưu lượng trước khi mở rộng.
- **Blue/green:** duy trì hai môi trường và chuyển lưu lượng sau khi môi trường mới sẵn sàng.
- **Rate limit:** giới hạn số thao tác thay đổi đồng thời.
- **Disruption budget:** quy định mức gián đoạn tối đa có thể chấp nhận.
- **Precondition:** kiểm tra điều kiện an toàn trước khi thay đổi tài nguyên quan trọng.

Controller cần biết khi nào dừng rollout, khi nào rollback và khi nào giữ trạng thái để người vận hành quyết định. Không phải mọi thay đổi đều có thể rollback tự động, nhất là thay đổi schema dữ liệu hoặc thao tác phá hủy.

## 20. Xóa tài nguyên cũng là một quá trình hội tụ

Desired state có thể yêu cầu một tài nguyên không còn tồn tại. Khi đó, controller phải đưa observed state về trạng thái vắng mặt theo chính sách.

Quá trình xóa có thể cần:

1. Ngừng nhận lưu lượng hoặc ngăn tạo công việc mới.
2. Chờ tác vụ đang chạy hoàn tất hoặc hết thời gian drain.
3. Xóa tài nguyên phụ thuộc theo thứ tự phù hợp.
4. Giải phóng volume, IP, secret hoặc quyền truy cập theo chính sách.
5. Xác nhận tài nguyên không còn tồn tại.

Xóa một tài nguyên có dữ liệu bền vững cần thận trọng hơn xóa một pod tạm thời. API nên phân biệt yêu cầu xóa đã được chấp nhận với việc tài nguyên đã thực sự được giải phóng.

## 21. Ví dụ: controller đưa dịch vụ về ba replica sẵn sàng

Giả sử desired state yêu cầu ba replica của dịch vụ `checkout`. Một vòng reconcile có thể diễn ra như sau:

1. Controller đọc yêu cầu `desiredReplicas = 3`.
2. Nó quan sát hai replica hiện có, trong đó chỉ một replica Ready.
3. Nó xác định cần tạo thêm replica và kiểm tra quota.
4. API chấp nhận yêu cầu tạo; trạng thái chuyển sang Reconciling.
5. Scheduler tìm node; runtime tải image và khởi động container.
6. Readiness check xác nhận replica mới có thể nhận lưu lượng.
7. Controller quan sát ba replica Ready và cập nhật condition Available.

Nếu image không tải được, trạng thái có thể ở Reconciling hoặc Blocked với reason `ImagePullFailed`. Controller có thể retry nếu lỗi tạm thời; nếu tag không tồn tại, cần sửa cấu hình. Nếu quota hết, cần giải phóng hoặc tăng quota trước khi có thể hội tụ.

### Pseudocode reconcile đơn giản

```text
reconcile(desired):
    observed = observe_resources(desired.name)

    if not authorized_to_manage(desired):
        report_blocked("Forbidden")
        return

    if not dependencies_available(desired):
        report_waiting("DependenciesNotReady")
        schedule_retry()
        return

    plan = diff(desired, observed)
    apply_idempotently(plan)

    latest = observe_resources(desired.name)
    if satisfies_required_conditions(desired, latest):
        report_ready()
    else:
        report_reconciling_or_blocked(latest)
        schedule_next_reconcile()
```

Pseudocode chỉ minh họa ý tưởng. Controller thực tế cần xử lý update conflict, trạng thái stale, hủy, timeout, lỗi từng phần và việc desired state thay đổi trong khi hành động đang chạy.

## 22. Kiểm thử khả năng hội tụ

Kiểm thử một lần gọi API thành công chưa đủ để xác nhận controller hội tụ. Cần kiểm tra cả chuỗi thay đổi và khả năng phục hồi.

### Kiểm thử trạng thái ổn định

- Desired state bằng observed state: controller không tạo thay đổi thừa.
- Thiếu một replica: controller tạo hoặc yêu cầu tạo đúng phần thiếu.
- Dư replica: controller giảm theo chính sách an toàn.
- Trạng thái Ready bị mất: controller phát hiện drift và xử lý.

### Kiểm thử lỗi và retry

- API timeout sau khi đã nhận yêu cầu.
- API trả 429 hoặc 503.
- Controller khởi động lại giữa hai bước.
- Hành động được gửi lặp.
- Phụ thuộc chưa sẵn sàng rồi trở lại bình thường.
- Thiếu quota hoặc quyền.

### Kiểm thử thay đổi đồng thời

- Desired state đổi generation trong lúc reconcile.
- Người vận hành cập nhật cùng trường.
- Hai controller cùng quan sát và sửa một tài nguyên.
- Sự kiện đến trễ hoặc bị gửi trùng.

### Kiểm thử hội tụ có giới hạn

Trong môi trường test, đặt timeout cho quá trình hội tụ. Nếu hết thời gian, kiểm tra trạng thái cuối, condition, số lần retry và nguyên nhân. Không nên chỉ kiểm tra rằng test “không ném exception”; cần xác minh trạng thái mong muốn đã đạt hoặc hệ thống báo đúng lý do chưa đạt.

## 23. Các chỉ số vận hành nên theo dõi

Một dashboard hội tụ có thể bao gồm:

| Chỉ số | Câu hỏi được trả lời |
| --- | --- |
| Reconcile duration | Một vòng reconcile mất bao lâu? |
| Time to Ready | Từ lúc yêu cầu được chấp nhận đến khi sẵn sàng mất bao lâu? |
| Queue depth/age | Công việc đang chờ có bị tồn đọng không? |
| Retry count | Lỗi tạm thời hoặc điều kiện cản trở có lặp lại không? |
| Desired vs observed | Mức chênh lệch hiện tại là bao nhiêu? |
| Ready replicas | Có đủ thành phần sẵn sàng không? |
| Condition age | Một điều kiện chưa đạt đã tồn tại bao lâu? |
| Conflict count | Có nhiều writer hoặc update conflict không? |
| Failure reason | Nguyên nhân phổ biến nào đang ngăn hội tụ? |

Nên gắn log, metric và trace với request ID hoặc resource ID để truy vết từ lúc yêu cầu được nhận đến các hành động bên dưới. Tránh chỉ ghi “reconcile failed” mà không có reason, loại lỗi và bước đang thực hiện.

## 24. Checklist đánh giá một thiết kế desired state

Trước khi đưa controller vào vận hành, hãy trả lời:

1. Desired state được lưu ở đâu và có version/generation không?
2. Trường nào được controller sở hữu; trường nào do tác nhân khác quản lý?
3. Observed state lấy từ nguồn nào và có thể trễ bao lâu?
4. Điều kiện nào định nghĩa hội tụ và Ready?
5. Các phụ thuộc có được mô hình hóa; có chu trình không?
6. Lỗi nào được retry; lỗi nào cần người sửa?
7. Backoff, jitter, rate limit và timeout được cấu hình thế nào?
8. Hành động có idempotent hoặc có cơ chế chống trùng không?
9. Drift và nhiều writer được giải quyết ra sao?
10. Partial success, rollback và deletion được xử lý thế nào?
11. Độ trễ hội tụ được đo bằng điểm đầu/cuối nào?
12. Có cách kiểm thử controller khởi động lại, sự kiện trùng và trạng thái đến muộn không?

## Kết luận

Desired state mô tả mục tiêu; reconciliation liên tục quan sát, so sánh và điều chỉnh trạng thái thực tế. Hội tụ chỉ xảy ra khi controller hoạt động, mục tiêu đủ ổn định, phụ thuộc và quyền sẵn sàng, tài nguyên đủ năng lực, hành động có hiệu lực và các lần thử lại có thể tiếp tục sau lỗi.

Độ trễ hội tụ là kết quả của hàng đợi, quan sát, lập kế hoạch, thực hiện và readiness. Nó cần được đo theo điều kiện rõ ràng thay vì suy ra từ việc API đã chấp nhận yêu cầu. Khi thiết kế idempotency, retry có backoff, quyền sở hữu trường, xử lý drift, trạng thái trung gian và quan sát nguyên nhân, hệ thống desired state sẽ dễ dự đoán và vận hành hơn.
