# Trạng thái hiện tại, trạng thái mong muốn và quá trình đối soát

Trong **Declarative Programming (lập trình khai báo)**, ta mô tả kết quả hoặc trạng thái hệ thống cần đạt, còn engine quyết định những hành động cần thực hiện để đạt trạng thái đó. Mô hình này xuất hiện rõ trong cấu hình hạ tầng, điều phối container, quản lý dịch vụ và các hệ thống tự động vận hành. Thay vì viết một chuỗi lệnh kiểu “tạo máy chủ, cài gói, khởi động tiến trình”, người vận hành khai báo cấu hình đích; controller quan sát hệ thống, so sánh trạng thái thực tế với trạng thái đích và thực hiện các thay đổi cần thiết.

Ba khái niệm cốt lõi là:

- **Desired state (trạng thái mong muốn):** trạng thái mà hệ thống hoặc người vận hành yêu cầu, được biểu diễn trong cấu hình hay tài nguyên khai báo.
- **Current state (trạng thái hiện tại):** trạng thái hệ thống đang có tại thời điểm quan sát, được thu thập từ tài nguyên và dịch vụ thực tế.
- **Reconciliation (đối soát):** quá trình phát hiện khác biệt giữa hai trạng thái và thực hiện hành động để đưa hệ thống tiến gần đến trạng thái mong muốn.

Ví dụ, cấu hình mong muốn một dịch vụ có ba bản sao (replica). Hiện tại chỉ có hai bản sao đang chạy. Controller nhận ra thiếu một bản sao và yêu cầu tạo thêm. Khi bản sao mới sẵn sàng, trạng thái quan sát được hội tụ về ba. Nếu một bản sao bị lỗi sau đó, controller lại phát hiện sai lệch và tiếp tục khôi phục.

~~~mermaid
flowchart TD
    A[Desired state<br/>Trạng thái mong muốn] --> C[Reconciliation controller]
    B[Current state<br/>Trạng thái quan sát] --> C
    C --> D[So sánh và xác định sai lệch]
    D --> E[Thực hiện hành động điều chỉnh]
    E --> F[Hệ thống thay đổi]
    F --> B
~~~

Quá trình này thường chạy lặp lại. Một lần đối soát có thể chưa đưa hệ thống đến đích vì thao tác cần thời gian, phụ thuộc tài nguyên khác hoặc gặp lỗi tạm thời. Điều quan trọng là mỗi vòng quan sát và điều chỉnh đều hướng đến cùng một trạng thái mong muốn.

## 1. Desired state: mô tả trạng thái cần đạt

Desired state là bản mô tả có thẩm quyền về điều mà hệ thống cần duy trì. Nó có thể được lưu trong:

- Tệp cấu hình hoặc manifest.
- Cơ sở dữ liệu cấu hình.
- API của một nền tảng điều phối.
- Kho Git được dùng làm nguồn cấu hình.
- Một hệ thống quản lý chính sách hoặc tài nguyên.

Ví dụ, cấu hình một dịch vụ web cần ba replica, dùng image phiên bản cụ thể và mở cổng 8080:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
spec:
  replicas: 3
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: web
          image: example/web:2.4.1
          ports:
            - containerPort: 8080
~~~

Đoạn cấu hình trên mô tả những thuộc tính mong muốn của Deployment. Nó không liệt kê từng thao tác tạo Pod, gắn mạng, khởi động container hay thay thế bản sao lỗi. Những thao tác đó thuộc trách nhiệm của các controller và thành phần thực thi trong nền tảng.

Một desired state tốt cần:

1. **Rõ ràng:** mỗi trường có ý nghĩa và kiểu dữ liệu xác định.
2. **Có thể xác thực:** giá trị phải tuân thủ schema và các ràng buộc miền.
3. **Có nguồn gốc:** biết ai hoặc hệ thống nào đã tạo/cập nhật cấu hình.
4. **Có phiên bản:** có thể xác định cấu hình đang được áp dụng và lần thay đổi gần nhất.
5. **Có phạm vi sở hữu:** biết controller hoặc người dùng nào chịu trách nhiệm quản lý từng phần trạng thái.

Desired state có thể thay đổi theo thời gian. Khi người vận hành đổi số replica từ ba thành năm, controller cần nhận diện phiên bản mong muốn mới và điều chỉnh hệ thống theo yêu cầu mới.

## 2. Current state: trạng thái đang được quan sát

Current state mô tả những gì hệ thống đang có, chứ không phải những gì cấu hình nói rằng hệ thống nên có. Tùy loại tài nguyên, current state có thể bao gồm:

- Số lượng replica thực tế đang tồn tại và đang sẵn sàng.
- Phiên bản image đang chạy.
- Trạng thái kết nối của dịch vụ.
- Số lượng worker đang hoạt động.
- Dung lượng đĩa, CPU hoặc bộ nhớ đã cấp phát.
- Các điều kiện sức khỏe (health conditions) và lỗi đang xảy ra.

Ví dụ với Deployment:

| Thuộc tính | Desired state | Current state quan sát |
|---|---:|---:|
| Replica mong muốn/đang tồn tại | 3 | 2 |
| Replica sẵn sàng | 3 | 1 |
| Image | `example/web:2.4.1` | `example/web:2.4.1` |
| Trạng thái rollout | Hoàn tất | Đang tiến hành |

Bảng này cho thấy current state không nhất thiết chỉ là một giá trị. Một tài nguyên có thể đã tạo đủ ba Pod nhưng mới có một Pod sẵn sàng. Controller cần biết cả trạng thái tồn tại lẫn trạng thái sẵn sàng để xác định có hội tụ hay chưa.

### Current state khác với observed state

Trong hệ thống phân tán, controller thường không đọc trực tiếp mọi thành phần cùng một lúc. Nó quan sát qua API, cache, event hoặc telemetry. Vì vậy, cần phân biệt:

- **Actual state:** trạng thái thực tế đang tồn tại trong hệ thống tại một thời điểm.
- **Observed state:** trạng thái mà controller đã quan sát được qua nguồn dữ liệu của nó.
- **Reported status:** trạng thái được controller công bố để người dùng hoặc hệ thống khác theo dõi.

Observed state có thể trễ so với actual state do cache, độ trễ mạng, chu kỳ đồng bộ hoặc event bị mất. Reported status cũng có thể chậm hơn một vòng đối soát. Vì vậy, trạng thái hiển thị không phải lúc nào cũng phản ánh tức thời mọi thay đổi vừa xảy ra.

Khi phân tích sự cố, cần biết timestamp hoặc resource version của dữ liệu quan sát, nguồn dữ liệu được đọc và lần reconcile gần nhất. Một kết luận dựa trên snapshot cũ có thể khiến controller đưa ra hành động không còn cần thiết.

## 3. Reconciliation: so sánh và điều chỉnh

**Reconciliation** là vòng lặp điều khiển liên tục nhằm giảm sai lệch giữa desired state và current state. Một vòng phổ biến gồm bốn bước:

1. **Observe:** đọc trạng thái hiện tại và các thông tin liên quan.
2. **Compare:** so sánh trạng thái quan sát với trạng thái mong muốn.
3. **Act:** tạo, cập nhật, xóa hoặc yêu cầu một thao tác cần thiết.
4. **Re-observe:** quan sát lại ở vòng tiếp theo để xác nhận tác động.

Controller không cần thực hiện mọi hành động trong một lần chạy. Ví dụ, để cập nhật một dịch vụ từ hai lên năm replica, controller có thể yêu cầu tạo thêm ba replica. Hệ thống tạo chúng bất đồng bộ; các vòng sau kiểm tra replica nào đã sẵn sàng và tiếp tục nếu còn thiếu.

### Mục tiêu là hội tụ

Gọi desired state là `D`, observed current state là `C`, và hàm đối soát là `R`. Một cách mô tả khái quát:

\[
C_{t+1} = R(C_t, D)
\]

Trong đó `C_t` là trạng thái quan sát ở vòng hiện tại; `R` tính toán hành động hoặc trạng thái kế tiếp dựa trên current state và desired state. Nếu môi trường ổn định, tài nguyên sẵn có và thao tác thành công, các lần lặp sẽ đưa `C` tiến gần `D`.

Khi đã hội tụ, hệ thống đạt điều kiện:

\[
Converged(C, D) = true
\]

Điều kiện hội tụ không nhất thiết là mọi byte của current state giống cấu hình mong muốn. Một số trường là trạng thái quan sát do hệ thống tự tạo, chẳng hạn IP được cấp động, thời điểm khởi tạo hoặc số lần restart. Chúng không phải trường cần controller ép bằng với desired state. Việc so sánh cần tập trung vào các thuộc tính do controller quản lý và các invariant nghiệp vụ.

### Reconciliation không phải một lần chạy script

Một script imperative thường thực hiện một chuỗi thao tác theo thứ tự rồi kết thúc. Nếu script bị ngắt giữa chừng, người vận hành phải biết bước nào đã hoàn tất để chạy tiếp an toàn.

Controller reconciliation hoạt động khác:

- Mỗi vòng đọc lại trạng thái hiện có, kể cả khi một vòng trước đã thất bại.
- Hành động được chọn dựa trên sai lệch hiện tại, không chỉ dựa trên giả định về bước trước.
- Có thể chạy lại nhiều lần để tiếp tục đưa hệ thống về cùng một đích.
- Khi desired state thay đổi, controller chuyển sang đối soát theo mục tiêu mới.

Điều này làm hệ thống có khả năng tự phục hồi trước drift và lỗi tạm thời, với điều kiện controller được thiết kế đúng và có thể quan sát đủ trạng thái.

## 4. Ví dụ từng vòng đối soát replica

Giả sử cấu hình yêu cầu ba replica. Ban đầu có hai replica đang chạy:

| Vòng | Desired | Current quan sát | Hành động |
|---|---:|---:|---|
| 1 | 3 | 2 | Yêu cầu tạo 1 replica |
| 2 | 3 | 2 | Replica mới đang khởi động; chưa tạo thêm |
| 3 | 3 | 3, trong đó 2 sẵn sàng | Chờ replica còn lại sẵn sàng |
| 4 | 3 | 3, cả 3 sẵn sàng | Đánh dấu hội tụ |

Nếu ở vòng 3 controller chỉ thấy hai replica do cache trễ, nó không nên lập tức tạo thêm một replica mới nếu đã có yêu cầu tạo replica đang chờ. Nếu không theo dõi thao tác đang diễn ra hoặc không dùng API có ngữ nghĩa phù hợp, controller có thể tạo thừa tài nguyên.

Ví dụ này cho thấy controller cần biết không chỉ số lượng hiện tại mà cả trạng thái của các thao tác đang thực hiện. Reconciliation tốt phải xử lý được trạng thái trung gian, độ trễ quan sát và thao tác chưa hoàn tất.

### Khi tài nguyên bị mất sau khi đã hội tụ

Giả sử cả ba replica đã sẵn sàng, sau đó một máy chủ bị lỗi làm một replica biến mất. Desired state vẫn là ba; current state quan sát giảm còn hai. Ở vòng tiếp theo, controller nhận ra sai lệch và yêu cầu tạo replica thay thế.

Đây là cơ chế self-healing (tự phục hồi) dựa trên desired state. Controller không cần biết chính xác người dùng nào đã xóa replica hay máy chủ nào bị lỗi để khôi phục số lượng cần thiết; nó chỉ cần quan sát được điều kiện hiện tại và biết quy tắc điều chỉnh.

## 5. Drift: khi trạng thái thực tế lệch khỏi cấu hình

**Configuration drift (trôi lệch cấu hình)** xảy ra khi current state thay đổi mà không có thay đổi tương ứng trong desired state. Nguyên nhân thường gặp:

- Quản trị viên sửa thủ công tài nguyên qua giao diện hoặc lệnh.
- Một hệ thống tự động khác thay đổi cấu hình.
- Tiến trình gặp lỗi và tự khởi động với tham số mặc định.
- Tài nguyên bị xóa hoặc thay đổi ngoài ý muốn.
- Một thay đổi hợp lệ ở môi trường khác không được cập nhật vào nguồn cấu hình chuẩn.

Ví dụ, desired state quy định ba replica nhưng một người vận hành sửa trực tiếp thành một. Nếu controller có quyền quản lý trường replica, vòng đối soát tiếp theo sẽ phát hiện sai lệch và đưa số lượng trở về ba.

Drift không phải lúc nào cũng là lỗi. Một thay đổi thủ công có thể là thao tác khẩn cấp hợp lệ. Nhưng nếu không cập nhật nguồn desired state, controller có thể đảo ngược thay đổi đó. Vì vậy, quy trình vận hành cần quy định cách thực hiện emergency change, cách ghi lại thay đổi và cách cập nhật nguồn sự thật sau đó.

### Drift detection và drift correction

- **Drift detection:** phát hiện khác biệt giữa trạng thái mong muốn và trạng thái quan sát.
- **Drift correction:** thực hiện hành động để loại bỏ hoặc xử lý khác biệt.

Một hệ thống có thể chỉ cảnh báo drift để người vận hành phê duyệt thay đổi, hoặc tự động sửa drift. Mức tự động hóa phụ thuộc độ rủi ro của tài nguyên. Ví dụ, tự động khôi phục số replica thường ít rủi ro hơn việc tự động ghi đè chính sách mạng hoặc xóa dữ liệu lưu trữ.

## 6. Idempotence: chạy lại không làm thay đổi kết quả cuối

Một controller có thể được gọi nhiều lần cho cùng một desired state do event trùng lặp, retry, restart hoặc lịch reconcile định kỳ. Vì vậy, thao tác điều chỉnh nên có tính **idempotent (lũy đẳng)**.

Một thao tác `f` là idempotent nếu:

\[
f(f(x)) = f(x)
\]

Nghĩa là áp dụng thao tác một lần hay nhiều lần đều đưa hệ thống về cùng một kết quả cuối.

Ví dụ:

- “Đảm bảo replica count bằng 3” có thể idempotent: nếu đã là 3 thì không cần thay đổi.
- “Tăng replica count thêm 1” không idempotent: gọi lặp ba lần có thể tăng từ 2 lên 5.
- “Đảm bảo cấu hình có key `timeout=30`” có thể idempotent nếu cập nhật theo giá trị đích.
- “Thêm một dòng cấu hình mới” có thể không idempotent nếu mỗi lần retry lại tạo thêm dòng trùng.

Một controller nên mô tả hành động theo trạng thái đích, ví dụ “ensure resource exists with these attributes”, thay vì “create resource” không kiểm tra trạng thái. Nếu API tạo tài nguyên có thể trả về conflict vì tài nguyên đã tồn tại, controller cần đọc lại và so sánh thay vì mặc định coi đó là lỗi không thể xử lý.

### Idempotence không đồng nghĩa với không có side effect

Một thao tác có thể đưa tài nguyên về cùng trạng thái nhưng vẫn tạo tác dụng phụ lặp lại. Ví dụ, mỗi lần reconcile đều gửi email “đã cập nhật thành công” dù cấu hình không thay đổi. Trạng thái cuối không đổi, nhưng người nhận có thể nhận hàng trăm thông báo.

Để kiểm soát:

- Chỉ phát thông báo khi có chuyển đổi trạng thái có ý nghĩa.
- Dùng event ID hoặc idempotency key cho thao tác bên ngoài.
- Ghi nhận kết quả đã xử lý khi cần chống gửi lặp.
- Tách hành động duy trì trạng thái khỏi tác vụ một lần như gửi thư, tính phí hoặc phát hành hóa đơn.

Các thao tác có side effect không thể hoàn tác cần được thiết kế riêng, có cơ chế chống lặp và xử lý kết quả không chắc chắn.

## 7. Eventual consistency: trạng thái có thể hội tụ theo thời gian

Trong hệ thống phân tán, việc thay đổi desired state không làm mọi thành phần chuyển trạng thái ngay lập tức. Một yêu cầu tạo tài nguyên có thể được chấp nhận trước, rồi scheduler mới phân bổ máy, container mới tải image và health check mới xác nhận dịch vụ sẵn sàng.

**Eventual consistency (nhất quán cuối cùng)** mô tả tình huống các thành phần có thể tạm thời quan sát giá trị khác nhau nhưng sẽ hội tụ nếu không có thay đổi mới và quá trình truyền/cập nhật tiếp tục thành công.

Một số trạng thái trung gian có thể xuất hiện:

- Desired state đã cập nhật, controller chưa nhận event.
- Controller đã nhận yêu cầu, tài nguyên chưa được tạo.
- Tài nguyên đã tạo nhưng chưa sẵn sàng.
- API trả về thành công nhưng hệ thống phía sau chưa hoàn tất.
- Controller đã cập nhật status nhưng cache quan sát chưa làm mới.

Do đó, API nhận cấu hình thành công không nhất thiết có nghĩa hệ thống đã hội tụ. Cần phân biệt **accepted**, **applied**, **ready** và **converged** theo hợp đồng của nền tảng.

### Điều kiện để có thể hội tụ

Hội tụ thường cần các điều kiện:

1. Desired state ổn định đủ lâu để controller xử lý.
2. Controller tiếp tục được kích hoạt hoặc có chu kỳ reconcile.
3. Các phụ thuộc cuối cùng trở nên sẵn sàng.
4. Hành động điều chỉnh có thể retry an toàn.
5. Không có controller hoặc tác nhân khác liên tục ghi đè theo hướng đối nghịch.
6. Có đủ quyền để thực hiện thay đổi cần thiết.

Nếu một điều kiện không được đáp ứng, hệ thống có thể không bao giờ hội tụ. Ví dụ, cấu hình yêu cầu năm replica nhưng quota chỉ cho phép tối đa ba. Controller cần công bố điều kiện lỗi rõ ràng thay vì báo thành công giả.

## 8. Vòng lặp reconcile và event

Controller có thể được kích hoạt theo hai cách chính:

- **Periodic reconciliation:** định kỳ đọc lại trạng thái để phát hiện drift, kể cả khi không có event.
- **Event-driven reconciliation:** nhận thông báo khi desired state hoặc tài nguyên liên quan thay đổi.

Nhiều hệ thống kết hợp cả hai. Event giúp phản ứng nhanh; vòng định kỳ giúp phục hồi khi event bị mất hoặc cache lệch.

Một controller đơn giản có thể được mô tả bằng pseudo-code:

~~~text
reconcile(resourceId):
    desired = readDesiredState(resourceId)
    observed = observeCurrentState(resourceId)

    if desired is missing:
        applyDeletionPolicy(observed)
        return

    diff = compare(desired, observed)

    if diff is empty:
        reportConverged(resourceId)
        return

    actions = planCorrections(diff)
    executeSafely(actions)
    reportProgress(resourceId)
~~~

Đây là mô hình khái niệm. Một triển khai thực tế cần xử lý lỗi đọc dữ liệu, quyền truy cập, conflict khi ghi, trạng thái thao tác đang chạy, timeout, retry và cạnh tranh giữa nhiều lần reconcile.

### Không giữ khóa trong suốt vòng đời hội tụ

Một thao tác có thể mất vài giây hoặc vài phút. Controller thường không nên giữ một khóa độc quyền trong toàn bộ thời gian chờ tài nguyên sẵn sàng. Thay vào đó, nó ghi nhận yêu cầu, kết thúc vòng hiện tại và được kích hoạt lại khi có event hoặc đến chu kỳ tiếp theo.

Điều này giúp controller mở rộng tốt hơn và tránh khóa lâu. Tuy nhiên, nó cũng yêu cầu thiết kế sao cho hai lần reconcile đồng thời không tạo ra hành động mâu thuẫn. Có thể dùng optimistic concurrency, compare-and-set, lease ngắn hạn hoặc cơ chế hàng đợi theo khóa tài nguyên tùy nền tảng.

## 9. Diff: so sánh đúng những trường cần quản lý

So sánh desired và current state có vẻ đơn giản, nhưng không phải mọi trường đều nên được so sánh theo phép bằng tuyệt đối.

Ví dụ:

- Replica mong muốn là 3, quan sát được 2: sai lệch có ý nghĩa.
- IP được cấp động là `10.0.0.8`, cấu hình không chỉ định IP: không phải drift.
- Timestamp tạo tài nguyên khác nhau: thường không cần sửa.
- Thứ tự phần tử trong danh sách có thể không có ý nghĩa nếu danh sách được xem như tập hợp.
- Giá trị mặc định được server điền vào có thể tương đương với việc không khai báo trường.

Một hàm compare cần biết:

- Trường nào do controller sở hữu.
- Trường nào do người dùng hoặc controller khác quản lý.
- Giá trị mặc định có được xem là tương đương không.
- So sánh theo giá trị, tập hợp hay thứ tự.
- Trường nào là trạng thái quan sát chỉ đọc.

Nếu không xác định rõ ownership, controller có thể ghi đè thay đổi hợp lệ do hệ thống khác quản lý. Trong một số nền tảng, field ownership hoặc server-side apply giúp theo dõi ai quản lý trường nào và phát hiện xung đột.

### Defaulting và normalization

Giả sử desired state bỏ trống trường `protocol`, API server mặc định thành `TCP`. Khi đọc current state, controller thấy `protocol=TCP`. Nếu compare đơn giản coi “không có giá trị” khác “TCP”, nó có thể liên tục cập nhật cùng một tài nguyên mà không tạo thay đổi có ý nghĩa.

Để tránh vòng lặp vô ích, cần chuẩn hóa (normalize) hoặc áp dụng defaulting nhất quán trước khi so sánh. Tuy nhiên, normalization không được làm mất khác biệt có ý nghĩa nghiệp vụ, chẳng hạn phân biệt “không cấu hình” với “cấu hình rõ ràng giá trị mặc định” nếu hệ thống cần phân biệt hai trường hợp đó.

## 10. Retry, backoff và xử lý lỗi

Không phải hành động điều chỉnh nào cũng thành công ngay lần đầu. Lỗi có thể là:

- **Transient error:** lỗi tạm thời như timeout, mạng gián đoạn, service phụ thuộc đang khởi động.
- **Conflict:** tài nguyên đã bị thay đổi bởi một tác nhân khác trong lúc controller đang xử lý.
- **Permanent/configuration error:** cấu hình không hợp lệ, thiếu quyền hoặc quota không đủ.
- **Dependency error:** một tài nguyên khác chưa tồn tại hoặc không đáp ứng điều kiện.

Chính sách xử lý nên khác nhau:

| Loại lỗi | Hành vi thường phù hợp |
|---|---|
| Timeout/lỗi mạng tạm thời | Retry với exponential backoff |
| Rate limit | Tôn trọng thời gian chờ do dịch vụ trả về; retry có giới hạn |
| Conflict do cập nhật đồng thời | Đọc lại phiên bản mới và tính lại diff |
| Cấu hình sai | Báo lỗi rõ ràng; chờ desired state được sửa |
| Thiếu quota/quyền | Công bố điều kiện chưa đạt; không retry dồn dập |
| Phụ thuộc chưa sẵn sàng | Chờ event hoặc retry theo backoff |

**Exponential backoff** tăng khoảng chờ giữa các lần thử, ví dụ 1 giây, 2 giây, 4 giây, 8 giây, với giới hạn tối đa. Có thể thêm jitter để nhiều controller không cùng retry vào một thời điểm và gây tải đột biến.

Retry cần có giới hạn hoặc chính sách tiếp tục có kiểm soát. Một controller không nên lặp vô hạn với tốc độ cao khi lỗi là vĩnh viễn. Đồng thời, cần tránh đánh dấu tài nguyên là hội tụ chỉ vì đã gửi request; phải quan sát kết quả hoặc có hợp đồng API xác nhận rõ trạng thái hoàn tất.

## 11. Thay đổi desired state trong khi đang reconcile

Giả sử controller đang mở rộng dịch vụ từ hai lên năm replica. Trong lúc thao tác đang chạy, người vận hành đổi desired state thành ba. Controller cần xử lý mục tiêu mới mà không cố hoàn thành mù quáng mục tiêu cũ.

Một cách thiết kế là mỗi bản desired state có generation hoặc revision. Controller ghi nhận revision đang xử lý và kiểm tra lại trước khi thực hiện các bước tiếp theo. Nếu revision đã thay đổi, nó có thể dừng kế hoạch cũ và tính lại từ observed state hiện tại.

Trong Kubernetes, `metadata.generation` thường đại diện phiên bản spec do người dùng thay đổi; status có thể công bố `observedGeneration` để cho biết controller đã xử lý tới generation nào. Đây là ví dụ cụ thể của một kỹ thuật theo dõi tiến độ, không phải mọi nền tảng đều dùng cùng tên trường hoặc cùng ngữ nghĩa.

Khi xử lý cập nhật đồng thời, controller cần:

- Đọc revision hoặc resource version hiện tại.
- Tính diff từ snapshot đã đọc.
- Khi ghi, dùng điều kiện phiên bản nếu API hỗ trợ.
- Nếu nhận conflict, đọc lại và tính lại.
- Không ghi status “đã hội tụ” cho một generation cũ nếu desired state đã đổi.

## 12. Nhiều controller và quyền sở hữu trạng thái

Trong hệ thống lớn, nhiều controller có thể cùng tác động lên một tài nguyên hoặc các phần khác nhau của tài nguyên. Nếu không có ranh giới ownership, chúng có thể tạo vòng lặp:

1. Controller A đặt một trường thành giá trị `x`.
2. Controller B cho rằng giá trị phải là `y` và sửa lại.
3. Controller A quan sát `y`, sửa về `x`.
4. Hai controller tiếp tục ghi đè nhau.

Hiện tượng này được gọi là **reconciliation conflict** hoặc oscillation (dao động). Cách giảm rủi ro:

- Chỉ định rõ controller sở hữu từng trường hoặc từng tài nguyên.
- Tránh để nhiều nguồn desired state cùng có quyền ghi một thuộc tính.
- Dùng API ownership/field manager hoặc cơ chế lock/version nếu nền tảng hỗ trợ.
- Xác định quy tắc ưu tiên khi nhiều chính sách cùng áp dụng.
- Theo dõi số lần cập nhật lặp bất thường.

Một controller có thể đọc nhiều thuộc tính để đưa ra quyết định nhưng chỉ nên ghi các thuộc tính thuộc phạm vi sở hữu của nó.

## 13. Xóa tài nguyên và ý nghĩa của absence

Một trường hợp quan trọng là desired state không còn chứa tài nguyên. Điều đó có nghĩa gì?

- Xóa tài nguyên thật sự.
- Ngừng quản lý nhưng giữ lại tài nguyên (orphan).
- Chuyển tài nguyên sang trạng thái lưu trữ hoặc tạm ngưng.
- Đợi một điều kiện hoặc phê duyệt trước khi xóa.

Không nên giả định “không có trong cấu hình” luôn đồng nghĩa “phải xóa ngay”. Với dữ liệu có giá trị, thao tác xóa có thể không thể đảo ngược. Hệ thống cần có deletion policy rõ ràng, bảo vệ tài nguyên quan trọng và quy trình phê duyệt phù hợp.

Một số nền tảng dùng finalizer hoặc deletion protection để trì hoãn xóa cho đến khi dọn dẹp tài nguyên phụ thuộc. Controller cần phân biệt trạng thái “đang yêu cầu xóa” với “đã xóa hoàn toàn”.

## 14. Desired state và GitOps

**GitOps** là một cách vận hành trong đó repository Git chứa cấu hình mong muốn và controller liên tục đồng bộ môi trường với phiên bản cấu hình đã được phê duyệt.

Một luồng điển hình:

1. Người phát triển thay đổi manifest trong Git.
2. Pull request được review và merge.
3. Controller phát hiện revision mới.
4. Controller lấy cấu hình và đối soát với cluster hoặc môi trường đích.
5. Controller công bố trạng thái sync, tiến độ và lỗi.
6. Nếu có drift, controller có thể tự sửa theo chính sách đã cấu hình.

Git cung cấp lịch sử, review và khả năng rollback cấu hình. Controller đảm nhiệm việc áp dụng và duy trì trạng thái. Tuy nhiên, GitOps không tự giải quyết mọi xung đột: thay đổi ngoài Git có thể bị ghi đè nếu auto-correction bật; bí mật và dữ liệu nhạy cảm cần được quản lý riêng; quyền ghi vào repository và môi trường phải được kiểm soát.

## 15. Declarative desired state và imperative commands

| Khía cạnh | Imperative command | Declarative desired state |
|---|---|---|
| Mô tả | Bước cần thực hiện | Kết quả cần đạt |
| Ví dụ | Tăng số replica thêm 1 | Đảm bảo có 3 replica |
| Trạng thái ban đầu | Người viết thường phải biết hoặc kiểm tra | Controller quan sát trạng thái hiện tại |
| Chạy lại | Có thể gây tác động lặp | Có thể an toàn nếu reconcile idempotent |
| Phục hồi drift | Cần script hoặc người vận hành phát hiện | Controller có thể tự phát hiện và sửa |
| Thay đổi mục tiêu | Viết/chạy chuỗi lệnh mới | Cập nhật desired state |
| Kiểm soát side effect | Gắn với từng lệnh | Cần thiết kế riêng cho hành động do controller thực hiện |

Hai cách không loại trừ nhau. Một controller khai báo có thể gọi các API imperative để tạo, cập nhật hoặc xóa tài nguyên. Sự khác biệt nằm ở cách quyết định hành động: hành động được suy ra từ so sánh trạng thái thay vì chỉ chạy theo một chuỗi lệnh đã định trước.

## 16. Kiểm thử quá trình đối soát

Kiểm thử controller không chỉ xác nhận một API call được gọi. Cần kiểm tra cả quy tắc hội tụ và khả năng xử lý trạng thái trung gian.

### Unit test cho diff và planner

- Desired và current giống nhau: không tạo hành động.
- Thiếu tài nguyên: lập kế hoạch tạo.
- Thuộc tính cần quản lý sai giá trị: lập kế hoạch cập nhật.
- Trường không thuộc ownership: không ghi đè.
- Trạng thái chỉ đọc khác nhau: không cố ép thành desired state.
- Desired state vắng mặt: áp dụng đúng deletion policy.

### Test vòng lặp và lỗi

- Hành động thành công: vòng tiếp theo quan sát thấy trạng thái mới.
- API timeout sau khi server đã xử lý: retry không tạo tài nguyên trùng.
- Conflict: controller đọc lại và tính lại diff.
- Desired state đổi trong lúc reconcile: không tiếp tục ghi đè mục tiêu mới.
- Dependency chưa sẵn sàng: trạng thái báo tiến độ hoặc lỗi phù hợp.
- Cache trễ: controller không tạo hành động thừa.
- Controller restart: có thể tiếp tục từ observed state mà không cần trạng thái bộ nhớ cũ.

### Property-based test

Có thể kiểm tra một số thuộc tính tổng quát:

- Khi desired state không đổi và hệ thống đã hội tụ, reconcile tiếp không tạo thay đổi ngoài ý muốn.
- Áp dụng cùng một thao tác điều chỉnh nhiều lần không làm tăng sai lệch.
- Khi các phụ thuộc cuối cùng ổn định và hành động thành công, trạng thái có thể hội tụ.
- Một trường không thuộc quyền sở hữu không bị thay đổi bởi controller.

### Integration test

Chạy controller với API giả lập hoặc môi trường thử nghiệm để kiểm tra event, retry, concurrency, status và thao tác thực tế. Cần có dữ liệu thử cho cả đường đi thành công và tình huống lỗi.

## 17. Quan sát và vận hành controller

Một hệ thống reconcile cần cung cấp đủ tín hiệu để biết nó đang tiến triển hay mắc kẹt:

- **Last reconcile time:** thời điểm chạy gần nhất.
- **Observed generation/revision:** phiên bản desired state đã được xử lý.
- **Conditions:** các trạng thái như Ready, Progressing, Degraded hoặc Blocked.
- **Retry count và error reason:** số lần thử lại và nguyên nhân.
- **Drift metrics:** số lượng và loại sai lệch đang tồn tại.
- **Action metrics:** số lần create/update/delete, thời gian xử lý và tỷ lệ lỗi.
- **Events/logs/traces:** dấu vết của một lần reconcile và các phụ thuộc liên quan.

Trạng thái nên phân biệt “chưa bắt đầu”, “đang tiến hành”, “đã hội tụ” và “không thể hội tụ do lỗi”. Một cờ boolean `ready=false` không đủ giải thích vì sao hệ thống chưa sẵn sàng.

Khi một tài nguyên bị kẹt, người vận hành cần trả lời được:

1. Desired state hiện tại là revision nào?
2. Controller đã quan sát revision đó chưa?
3. Current state đang khác ở trường nào?
4. Hành động nào đã được thử và kết quả ra sao?
5. Lỗi là tạm thời hay cần sửa cấu hình/quyền/quota?
6. Có tác nhân nào khác đang ghi đè trạng thái không?

## 18. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Desired state chính là current state | Desired state là mục tiêu; current state là trạng thái đang tồn tại/được quan sát. |
| Gửi cấu hình thành công nghĩa là hệ thống đã sẵn sàng | API có thể chỉ xác nhận đã nhận yêu cầu; quá trình hội tụ diễn ra sau đó. |
| Reconcile là chạy lại một script cố định | Controller đọc lại trạng thái rồi tính hành động từ sai lệch hiện tại. |
| Idempotent nghĩa là không có side effect | Trạng thái có thể lũy đẳng trong khi thông báo hoặc thao tác bên ngoài vẫn bị lặp. |
| Current state luôn là actual state mới nhất | Controller có thể chỉ thấy snapshot trễ hoặc cache chưa cập nhật. |
| Drift luôn là lỗi | Drift có thể là thay đổi khẩn cấp hợp lệ nhưng cần được ghi nhận và xử lý theo chính sách. |
| Mọi trường trong tài nguyên đều do một controller quản lý | Nhiều trường có thể thuộc người dùng, API server hoặc controller khác. |
| Không có tài nguyên trong desired state luôn phải xóa | Cần deletion policy để phân biệt xóa, orphan, archive hoặc giữ lại. |
| Retry liên tục sẽ tự giải quyết mọi lỗi | Lỗi cấu hình, quyền hoặc quota cần được xử lý; retry dồn dập còn có thể làm hệ thống tệ hơn. |
| Event-driven controller không cần reconcile định kỳ | Event có thể bị mất hoặc trễ; nhiều hệ thống vẫn cần chu kỳ đối soát để tự phục hồi. |

## 19. Câu hỏi tự kiểm tra

Một dịch vụ có desired state gồm bốn replica, image `web:3.2` và cổng 8080. Current state đang có ba replica sẵn sàng, một replica đang khởi động và image của một replica cũ vẫn là `web:3.1`.

Hãy phân tích:

- Những sai lệch nào cần được controller xử lý?
- Vì sao không nên tạo thêm replica chỉ dựa trên số replica sẵn sàng?
- Nếu một lần cập nhật image timeout nhưng server đã áp dụng, retry cần được thiết kế thế nào?
- Nếu người vận hành đổi desired state thành ba replica khi rollout đang chạy, controller nên nhận diện mục tiêu mới ra sao?
- Nếu một trường do controller khác quản lý, controller hiện tại nên làm gì khi quan sát thấy giá trị khác?
- Khi desired state bỏ tài nguyên khỏi manifest, cần xác định những deletion policy nào?
- Những metric, condition hoặc event nào giúp người vận hành biết quá trình đã hội tụ?

Khi phân biệt được desired state là mục tiêu, current state là dữ liệu quan sát và reconciliation là vòng lặp so sánh/điều chỉnh, ta có thể hiểu cách một hệ thống khai báo tự duy trì cấu hình theo thời gian. Hiệu quả của mô hình phụ thuộc vào chất lượng quan sát, quy tắc so sánh, tính idempotent của hành động, quyền sở hữu trạng thái và khả năng xử lý lỗi trong môi trường phân tán.
