# Đánh đổi về mức kiểm soát, khả năng quan sát và phụ thuộc công cụ

Lập trình khai báo cho phép mô tả **kết quả cần đạt, dữ liệu cần lấy hoặc các quy tắc phải thỏa mãn**. Engine tiếp nhận mô tả đó rồi chọn cách thực thi. Cách làm này giúp người viết tập trung vào ý định và thường để engine tối ưu những bước kỹ thuật. Đổi lại, người viết ít quyết định trực tiếp thứ tự thao tác, khó nhìn thấy toàn bộ quá trình thực thi và phụ thuộc nhiều hơn vào engine hoặc công cụ hiểu ngôn ngữ khai báo.

Đây là ba đánh đổi có liên hệ với nhau:

1. **Mức kiểm soát:** ta quyết định kết quả đến đâu và giao cho engine quyết định cách thực hiện đến đâu?
2. **Khả năng quan sát:** ta có thể giải thích, theo dõi và chẩn đoán quá trình thực thi bằng những bằng chứng nào?
3. **Phụ thuộc công cụ:** chương trình dựa vào chuẩn chung hay vào hành vi riêng của một engine, framework hoặc DSL?

Không có lựa chọn nào luôn tốt hơn. Một truy vấn dữ liệu, một pipeline xử lý và một hệ thống đồng bộ trạng thái có yêu cầu khác nhau. Cần đánh giá cả ba chiều theo yêu cầu về hiệu năng, độ tin cậy, khả năng vận hành và tuổi thọ của hệ thống.

## 1. Mức kiểm soát: mô tả ý định và giao quyền thực thi

Trong cách lập trình mệnh lệnh, người viết thường chỉ rõ các bước và thứ tự thực hiện. Trong cách khai báo, người viết nêu điều kiện hoặc trạng thái mong muốn; engine có quyền chọn kế hoạch phù hợp trong phạm vi ngữ nghĩa của mô tả.

Ví dụ, một truy vấn SQL mô tả tập kết quả cần lấy:

```sql
SELECT customer_id, SUM(amount) AS total
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id
HAVING SUM(amount) > 1000000
ORDER BY total DESC;
```

Truy vấn nêu điều kiện lọc, cách nhóm và thứ tự kết quả. Nó không bắt buộc cơ sở dữ liệu phải đọc bảng theo thứ tự nào, dùng chỉ mục nào, thực hiện phép lọc trước hay sau một bước vật lý cụ thể, hoặc phân phối công việc ra sao. Bộ tối ưu truy vấn có thể chọn kế hoạch dựa trên thống kê, chỉ mục, cấu hình và phiên bản engine.

Quyền lựa chọn này có lợi khi engine có đủ thông tin để tối ưu. Khi thống kê dữ liệu thay đổi, engine có thể chọn một kế hoạch khác mà không cần sửa câu SQL. Người viết cũng tránh phải tự quản lý nhiều chi tiết như thứ tự truy cập dữ liệu hay cơ chế thực thi song song.

Tuy nhiên, quyền quyết định được chuyển giao cũng tạo ra giới hạn. Nếu một kế hoạch cụ thể có độ trễ không phù hợp, người viết có thể cần xem kế hoạch thực thi, cập nhật thống kê, điều chỉnh chỉ mục hoặc dùng tính năng đặc thù của hệ quản trị cơ sở dữ liệu. Những lựa chọn này có thể tăng khả năng kiểm soát nhưng cũng làm chương trình gắn chặt hơn với một engine.

### Kiểm soát không chỉ có hai trạng thái

Có thể hình dung mức kiểm soát như một phổ:

| Cách tiếp cận | Người viết quyết định | Engine quyết định |
|---|---|---|
| Mệnh lệnh chi tiết | Thứ tự bước, nhánh xử lý, nhiều thao tác cụ thể | Các chi tiết thấp hơn như lập lịch luồng hoặc quản lý bộ nhớ |
| Khai báo có chỉ dẫn | Kết quả, quy tắc và một số gợi ý thực thi | Kế hoạch và phần lớn chi tiết vận hành |
| Khai báo thuần theo mục tiêu | Điều kiện, ràng buộc hoặc trạng thái mong muốn | Cách tìm lời giải, kế hoạch và cách hội tụ tới trạng thái đó |

Ranh giới này không tuyệt đối. SQL có gợi ý tối ưu ở một số hệ quản trị; một DSL có thể cho phép chỉ định thứ tự hoặc chiến lược; chương trình mệnh lệnh vẫn dựa vào runtime để quản lý tài nguyên. Điểm khác biệt nằm ở **phần quyết định nào được biểu đạt trực tiếp trong mã và phần nào được giao cho engine**.

### Khi nào cần kiểm soát nhiều hơn?

Kiểm soát chi tiết có giá trị khi:

- Thứ tự thao tác là một phần của yêu cầu, chẳng hạn cập nhật nhiều hệ thống theo một quy trình có điều kiện rõ ràng.
- Hệ thống có giới hạn tài nguyên nghiêm ngặt và cần điều phối bộ nhớ, luồng, I/O hoặc số lần gọi dịch vụ.
- Cần xử lý lỗi theo từng bước, thực hiện bù trừ hoặc bảo đảm một thứ tự tác dụng phụ cụ thể.
- Engine không cung cấp đủ khả năng điều chỉnh cho trường hợp hiệu năng đã được đo đạc và xác định rõ.

Ngược lại, nếu yêu cầu chủ yếu là lọc, biến đổi, truy vấn, kiểm tra ràng buộc hoặc duy trì trạng thái đích, khai báo thường giúp mã ngắn gọn và để engine tận dụng khả năng tối ưu sẵn có.

## 2. Khả năng quan sát: biết điều gì đã được yêu cầu và điều gì thực sự xảy ra

Khi đọc chương trình mệnh lệnh, ta thường lần theo các câu lệnh để hình dung luồng xử lý. Điều đó không bảo đảm hệ thống dễ quan sát: nhánh lỗi, tác dụng phụ, xử lý bất đồng bộ và tương tác với dịch vụ bên ngoài vẫn có thể khó theo dõi. Nhưng chương trình khai báo tạo thêm một khoảng cách: mô tả đầu vào thường không cho biết engine đã chọn kế hoạch nào hoặc trạng thái thực tế đang ở đâu.

Vì vậy, cần phân biệt bốn câu hỏi:

1. **Đã yêu cầu điều gì?** Nội dung truy vấn, biểu thức, quy tắc hoặc cấu hình khai báo là bằng chứng về ý định.
2. **Engine dự định làm gì?** Kế hoạch truy vấn, đồ thị thực thi hoặc kế hoạch áp dụng cho biết engine diễn giải mô tả như thế nào.
3. **Điều gì đã xảy ra?** Log, event, trace, số liệu runtime và thông tin lỗi cho thấy hoạt động thực tế.
4. **Kết quả hiện tại là gì?** Dữ liệu trả về, trạng thái tài nguyên và các chỉ số đầu ra cho biết hệ thống đã đạt yêu cầu đến đâu.

Không nên dùng một loại bằng chứng để trả lời tất cả câu hỏi. Một file cấu hình có thể cho biết số bản sao mong muốn, nhưng không chứng minh rằng từng bản sao đã sẵn sàng. Một kế hoạch truy vấn cho biết chiến lược dự kiến, nhưng không tự giải thích đầy đủ độ trễ của một lần chạy cụ thể.

### Ví dụ với SQL

Với truy vấn ở phần trước, có thể dùng công cụ giải thích kế hoạch để xem engine dự kiến truy cập dữ liệu và kết hợp các bước ra sao. PostgreSQL hỗ trợ `EXPLAIN` và `EXPLAIN ANALYZE`:

```sql
EXPLAIN
SELECT customer_id, SUM(amount) AS total
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id
HAVING SUM(amount) > 1000000
ORDER BY total DESC;
```

`EXPLAIN` hiển thị kế hoạch mà planner lựa chọn. `EXPLAIN ANALYZE` thực thi câu lệnh rồi bổ sung số liệu thực tế như thời gian và số dòng ở các nút kế hoạch. Vì `EXPLAIN ANALYZE` thực sự chạy truy vấn, cần cân nhắc tác dụng phụ nếu áp dụng với câu lệnh ghi dữ liệu; có thể dùng transaction và rollback khi phù hợp.

Khi phân tích hiệu năng, nên đối chiếu kế hoạch với dữ liệu đo được. Một kế hoạch có vẻ hợp lý vẫn có thể chạy chậm do dữ liệu lệch phân bố, I/O, khóa, tải đồng thời hoặc cấu hình môi trường. Kế hoạch cũng có thể thay đổi khi thống kê, chỉ mục, dữ liệu hoặc phiên bản cơ sở dữ liệu thay đổi.

### Ví dụ với trạng thái mong muốn

Trong hệ thống điều phối, một cấu hình khai báo có thể yêu cầu chạy ba bản sao của một ứng dụng:

```yaml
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
          image: example/web:1.0
          ports:
            - containerPort: 8080
```

Trường `replicas: 3` mô tả số bản sao mong muốn. Controller quan sát trạng thái hiện tại, so sánh với trạng thái mong muốn và thực hiện các thay đổi cần thiết. Quá trình này có thể mất thời gian hoặc gặp lỗi; vì thế cấu hình chỉ trả lời câu hỏi “đã yêu cầu gì?”. Cần quan sát trạng thái tài nguyên, điều kiện sẵn sàng, event và log của ứng dụng để biết hệ thống đang hội tụ hay bị mắc kẹt.

Mô hình này cho thấy một yêu cầu khai báo có thể tiếp tục được áp dụng sau lần gửi đầu tiên. Trạng thái thực tế có thể lệch khỏi trạng thái mong muốn do thiếu tài nguyên, lỗi tải image, cấu hình sai hoặc sự cố phụ thuộc. Người vận hành cần nhìn được cả độ lệch lẫn lý do khiến controller chưa khắc phục được nó.

### Xây khả năng quan sát ngay từ thiết kế

Với một giải pháp khai báo, nên chuẩn bị các điểm quan sát sau:

- Lưu lại đầu vào đã được áp dụng, gồm phiên bản cấu hình hoặc truy vấn và các tham số quan trọng.
- Xác định cách xem kế hoạch hoặc cách engine diễn giải quy tắc.
- Thu thập log, event, trace và metric có liên hệ với cùng một lần thực thi hoặc một đối tượng tài nguyên.
- Theo dõi kết quả và các bất biến cần giữ, chẳng hạn số dòng đầu ra, thời gian xử lý, số bản sao sẵn sàng hoặc tỷ lệ lỗi.
- Giữ thông tin phiên bản của engine, DSL, schema và cấu hình liên quan để có thể tái hiện sự cố.

Khả năng quan sát tốt không có nghĩa là ghi log mọi thứ. Mục tiêu là có đủ bằng chứng để trả lời câu hỏi vận hành, đồng thời tránh log quá nhiều dữ liệu nhạy cảm hoặc tạo chi phí không cần thiết.

## 3. Phụ thuộc công cụ: ngữ nghĩa chung và hành vi riêng của engine

Một chương trình khai báo không tự thực thi. Nó cần một thành phần hiểu mô tả và chuyển mô tả thành hành động: hệ quản trị cơ sở dữ liệu, runtime xử lý stream, bộ giải ràng buộc, engine quy tắc, compiler, framework hoặc controller.

Sự phụ thuộc này có hai mặt. Engine chuyên biệt có thể cung cấp tối ưu hóa, quản lý tài nguyên, cơ chế thử lại và khả năng vận hành mà nhóm phát triển khó tự xây dựng. Nhưng khi chương trình dựa vào cú pháp mở rộng, hàm riêng, quy tắc lập lịch hoặc hành vi đặc thù của engine, việc chuyển sang công cụ khác có thể tốn kém.

### Chuẩn hóa giúp giảm phụ thuộc, nhưng không xóa bỏ khác biệt

SQL có một chuẩn chung, nhưng các hệ quản trị vẫn khác nhau về kiểu dữ liệu, hàm, cú pháp mở rộng, cách xử lý đồng thời, tối ưu hóa và hành vi ở một số trường hợp biên. Một truy vấn dùng tính năng riêng của một hệ quản trị có thể cần sửa khi chuyển sang hệ khác.

Java Stream API là một ví dụ khác. Pipeline có thể mô tả các phép biến đổi theo phong cách khai báo:

```java
Map<String, Long> totals = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .collect(Collectors.groupingBy(
        Order::customerId,
        Collectors.summingLong(Order::amount)
    ));
```

Đoạn mã nêu điều kiện lọc và phép nhóm, còn Stream API quản lý cách chạy pipeline. Tuy vậy, hành vi vẫn gắn với ngữ nghĩa của Java và thư viện Stream. Nếu chuyển sang `parallelStream()`, runtime có thể chia công việc giữa nhiều luồng; thứ tự thực thi và cách xử lý tác dụng phụ cần được xem xét cẩn thận. Một lambda có tác dụng phụ có thể làm chương trình khó dự đoán, đặc biệt khi chạy song song.

Vì vậy, “khai báo” không đồng nghĩa với “chạy giống nhau ở mọi công cụ”. Cần kiểm tra cả phần được chuẩn hóa lẫn phần phụ thuộc vào triển khai.

### Những dạng phụ thuộc thường gặp

| Dạng phụ thuộc | Ví dụ | Rủi ro khi thay công cụ |
|---|---|---|
| Cú pháp và tính năng riêng | Hàm SQL mở rộng, toán tử riêng trong DSL | Phải viết lại biểu thức hoặc truy vấn |
| Ngữ nghĩa thực thi | Cách xử lý `null`, thứ tự, tính đồng thời, retry | Kết quả hoặc tác dụng phụ có thể khác |
| Bộ tối ưu và runtime | Query planner, stream runtime, solver | Hiệu năng và mức sử dụng tài nguyên thay đổi |
| Vòng đời và vận hành | Controller, hệ thống event, cơ chế reconcile | Cần thay quy trình triển khai và giám sát |
| Công cụ phát triển | Debugger, profiler, validator, formatter | Chi phí đào tạo và bảo trì tăng |

Đánh giá phụ thuộc công cụ không chỉ là kiểm tra mã có tuân theo chuẩn hay không. Cần xem cả dữ liệu, quy trình triển khai, công cụ kiểm thử, cách giám sát và kỹ năng vận hành có thể chuyển đổi được hay không.

### Cách giảm chi phí phụ thuộc

- Ưu tiên cú pháp và tính năng phổ biến khi chúng đáp ứng yêu cầu.
- Đặt phần mở rộng riêng sau một lớp giao tiếp hoặc adapter có phạm vi nhỏ.
- Tránh để logic nghiệp vụ quan trọng phụ thuộc rải rác vào hàm riêng của nhiều công cụ.
- Ghi rõ phiên bản engine, DSL, schema và các giả định về ngữ nghĩa.
- Dùng kiểm thử hợp đồng để xác nhận hành vi cần giữ khi nâng cấp hoặc chuyển nền tảng.
- Đánh giá chi phí chuyển đổi từ sớm nếu hệ thống có vòng đời dài hoặc có khả năng thay nhà cung cấp.

Không phải lúc nào cũng nên tránh tính năng riêng. Nếu tính năng đó giải quyết một yêu cầu quan trọng và lợi ích lớn hơn chi phí phụ thuộc, có thể sử dụng có chủ đích. Điều cần tránh là tạo ra phụ thuộc mà nhóm không nhận biết hoặc không thể kiểm soát.

## 4. Ba đánh đổi tác động lẫn nhau

Ba chiều trên thường kéo theo nhau:

- **Giao nhiều quyền cho engine** giúp tận dụng tối ưu hóa, nhưng muốn biết engine đã làm gì thì cần công cụ giải thích kế hoạch và số liệu runtime.
- **Tăng khả năng kiểm soát bằng tính năng riêng** có thể giúp xử lý một trường hợp cụ thể, nhưng làm tăng phụ thuộc vào công cụ và có thể khiến hành vi khó chuyển đổi.
- **Dùng nhiều lớp trừu tượng** có thể giảm mã điều phối, nhưng tạo thêm lớp cần quan sát khi có lỗi giữa mô tả, engine và trạng thái thực tế.

Có thể dùng bảng sau để bắt đầu đánh giá:

| Ưu tiên của hệ thống | Hướng lựa chọn phù hợp | Điều cần kiểm chứng |
|---|---|---|
| Quy tắc ổn định, truy vấn và biến đổi dữ liệu rõ ràng | Khai báo nhiều hơn | Engine có kế hoạch tốt và có cách giải thích kết quả thực thi |
| Thứ tự tác dụng phụ hoặc quy trình bù trừ rất quan trọng | Điều khiển mệnh lệnh ở phần điều phối | Các bước, điểm lỗi và hành vi phục hồi được kiểm thử |
| Cần chạy trên nhiều nền tảng | Ưu tiên chuẩn và giới hạn phần mở rộng riêng | Kiểm thử tương thích trên các engine mục tiêu |
| Tải lớn, hiệu năng nhạy cảm | Khai báo kết hợp khả năng điều chỉnh có đo đạc | Benchmark đại diện, kế hoạch thực thi và metric thực tế |
| Hệ thống duy trì trạng thái trong thời gian dài | Khai báo trạng thái đích kết hợp cơ chế reconcile | Độ lệch trạng thái, số lần thử lại, event và điều kiện hội tụ được quan sát |

## 5. Chọn cách tiếp cận theo yêu cầu

Khi thiết kế một phần mềm hoặc chọn DSL, hãy lần lượt trả lời các câu hỏi sau:

**Thứ nhất, yêu cầu nằm ở kết quả hay ở trình tự?** Nếu yêu cầu có thể diễn đạt bằng tập kết quả, quy tắc hoặc bất biến, khai báo là ứng viên tốt. Nếu thứ tự thao tác tạo ra ý nghĩa nghiệp vụ, phần đó cần được biểu đạt và kiểm soát rõ.

**Thứ hai, engine có đủ khả năng giải quyết bài toán không?** Kiểm tra khả năng tối ưu, xử lý lỗi, giới hạn tài nguyên và mức độ trưởng thành của công cụ. Đừng giả định rằng engine luôn chọn được kế hoạch tốt nhất cho mọi dữ liệu và tải.

**Thứ ba, khi có sự cố, nhóm sẽ tìm bằng chứng ở đâu?** Xác định trước cách xem kế hoạch, log, trace, metric, event và trạng thái đầu ra. Nếu không thể giải thích vì sao kết quả sai hoặc chậm, mức trừu tượng hiện tại có thể quá cao so với năng lực quan sát của nhóm.

**Thứ tư, chi phí đổi công cụ là bao nhiêu?** Ước lượng phần mã dùng tính năng riêng, dữ liệu và cấu hình cần chuyển đổi, công cụ kiểm thử cần thay thế và kỹ năng vận hành cần đào tạo.

**Cuối cùng, có thể chia ranh giới không?** Nhiều hệ thống phù hợp với cách tiếp cận kết hợp: dùng khai báo cho truy vấn, biến đổi, quy tắc và trạng thái đích; dùng mã mệnh lệnh cho điều phối, tích hợp, quản lý tác dụng phụ và quy trình phục hồi. Ranh giới rõ giúp mỗi phần có cách kiểm thử và quan sát phù hợp.

## 6. Kiểm thử để xác nhận cả kết quả lẫn hành vi vận hành

Với lập trình khai báo, kiểm thử đầu ra đúng là cần thiết nhưng chưa đủ. Một truy vấn có thể trả đúng kết quả trên bộ dữ liệu nhỏ nhưng chậm khi dữ liệu tăng. Một cấu hình có thể hợp lệ về cú pháp nhưng controller không thể đưa hệ thống đến trạng thái mong muốn.

Nên kết hợp các lớp kiểm thử:

1. **Kiểm thử ngữ nghĩa:** với đầu vào xác định, xác nhận kết quả và các trường hợp biên; kiểm tra ràng buộc hoặc bất biến quan trọng.
2. **Kiểm thử tích hợp engine:** chạy trên đúng loại engine và phiên bản dự kiến triển khai; xác nhận cú pháp, kiểu dữ liệu, hành vi lỗi và tính tương thích.
3. **Kiểm thử hiệu năng:** dùng dữ liệu và tải gần thực tế; đo thời gian, bộ nhớ, I/O và các chỉ số liên quan. Không suy ra hiệu năng chỉ từ độ ngắn của câu lệnh hay cấu hình.
4. **Kiểm thử vận hành và phục hồi:** tạo tình huống thiếu tài nguyên, lỗi phụ thuộc hoặc trạng thái lệch; xác nhận hệ thống phát hiện, báo cáo và phục hồi đúng cách.
5. **Kiểm thử nâng cấp:** kiểm tra lại kết quả và hiệu năng khi thay engine, runtime, DSL hoặc phiên bản thư viện.

Các kiểm thử này giúp phân biệt ba loại vấn đề: mô tả sai yêu cầu, engine thực thi không như kỳ vọng, và công cụ hoặc môi trường không đáp ứng giả định của chương trình.

## 7. Những ngộ nhận cần tránh

- **“Khai báo thì không cần hiểu cách chạy.”** Vẫn cần hiểu kế hoạch và đặc tính runtime để chẩn đoán hiệu năng, lỗi và giới hạn tài nguyên.
- **“Mô tả ngắn hơn thì chắc chắn nhanh hơn.”** Độ ngắn của mã không quyết định chất lượng kế hoạch thực thi.
- **“Cấu hình đã đúng nghĩa là hệ thống đã đúng.”** Cấu hình thường mô tả trạng thái mong muốn; trạng thái thực tế cần được kiểm tra riêng.
- **“Theo chuẩn thì chuyển engine sẽ không tốn công.”** Chuẩn giúp giảm khác biệt, nhưng tính năng mở rộng, dữ liệu, công cụ và vận hành vẫn có thể tạo chi phí chuyển đổi.
- **“Muốn quan sát tốt thì phải viết lại bằng mệnh lệnh.”** Có thể tăng khả năng quan sát bằng explain plan, log có cấu trúc, trace, metric, event và kiểm tra trạng thái mà vẫn giữ mô hình khai báo.
- **“Có thể thêm mọi chi tiết thực thi vào cấu hình.”** Khai báo quá nhiều chi tiết thấp cấp làm mất lợi ích trừu tượng và có thể khóa chương trình vào một triển khai cụ thể.

## Kết luận

Lập trình khai báo chuyển một phần quyền quyết định từ người viết sang engine. Đổi lại, nhóm phát triển cần đầu tư vào khả năng giải thích quá trình thực thi, theo dõi trạng thái thực tế và hiểu các giả định của công cụ. Mức trừu tượng phù hợp là mức giúp mô tả yêu cầu rõ ràng mà vẫn giữ đủ quyền kiểm soát, bằng chứng vận hành và khả năng thay đổi nền tảng cho vòng đời của hệ thống.
