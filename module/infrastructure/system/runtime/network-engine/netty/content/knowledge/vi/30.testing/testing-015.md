# Đặt tiêu chí đo và giới hạn cho kiểm thử tải

## Mục tiêu

Kiểm thử tải trả lời một câu hỏi vận hành cụ thể: **dịch vụ Netty có thể xử lý loại lưu lượng nào, ở mức nào, trong bao lâu, với độ trễ và tỷ lệ lỗi chấp nhận được?** Một kết quả như “đạt 8.000 request/giây” chưa đủ để kết luận hệ thống đáp ứng yêu cầu. Cần biết đó là lưu lượng được gửi vào hay request hoàn tất thành công, độ trễ ở p95 và p99 ra sao, số kết nối đồng thời bao nhiêu, tài nguyên đã gần bão hòa chưa và hệ thống có giữ được mức phục vụ đó trong suốt thời gian chạy hay không.

Bài học này hướng dẫn cách chuyển yêu cầu hiệu năng thành mô hình tải, chỉ số đo, ngưỡng chấp nhận và giới hạn an toàn cho client/server xây dựng bằng Netty. Các con số trong ví dụ chỉ để minh họa cách viết tiêu chí; khi áp dụng cần thay bằng SLO, cấu hình triển khai và đặc điểm lưu lượng thực tế của hệ thống.

## 1. Phân biệt mục tiêu kiểm thử và giới hạn kiểm thử

Mục tiêu kiểm thử mô tả điều hệ thống cần đạt. Giới hạn kiểm thử mô tả mức tải tối đa được phép tạo ra và điều kiện phải dừng để bảo vệ môi trường.

Ví dụ:

- **Mục tiêu:** xử lý ổn định 4.000 request/giây trong 30 phút, p99 không quá 250 ms và tỷ lệ lỗi không quá 0,1%.
- **Giới hạn:** không tạo quá 6.000 request/giây, 2.000 kết nối đồng thời hoặc vượt ngân sách băng thông đã thống nhất; dừng khi tỷ lệ lỗi vượt 5% trong một phút hoặc bộ nhớ tiến sát giới hạn container.

Hai loại tiêu chí này phục vụ hai mục đích khác nhau. Một hệ thống có thể chưa đạt mục tiêu nhưng bài kiểm thử vẫn phải dừng vì đã chạm giới hạn an toàn. Ngược lại, không chạm giới hạn an toàn cũng không có nghĩa hệ thống đã đạt SLO.

Trước khi chạy, hãy xác định rõ:

1. **Phạm vi:** server, client hay cả hai; TCP hay UDP; có TLS hay không; các dependency nào nằm trong đường đi của request.
2. **Đơn vị tải:** request/giây, message/giây, kết nối mới/giây, số kết nối đồng thời hay byte/giây.
3. **Điều kiện đạt:** các ngưỡng về thông lượng, độ trễ, lỗi và tài nguyên phải đồng thời thỏa mãn.
4. **Điều kiện dừng:** các ngưỡng bảo vệ hệ thống, môi trường kiểm thử và máy phát tải.
5. **Thời gian:** thời gian khởi động, tăng tải, giữ tải ổn định, chạy tải đỉnh và kết thúc.

Không nên gộp các đơn vị tải thành một con số duy nhất. Một server có thể xử lý tốt nhiều request nhỏ trên các kết nối đã mở nhưng gặp vấn đề khi phải thiết lập nhiều kết nối mới hoặc truyền các message lớn.

## 2. Xây dựng mô hình tải có thể tái lập

Mô hình tải phải phản ánh cách client thật sử dụng dịch vụ. Tối thiểu cần mô tả các yếu tố sau:

| Yếu tố | Câu hỏi cần trả lời |
|---|---|
| Tốc độ gửi | Có bao nhiêu request hoặc message được phát ra mỗi giây? |
| Mức đồng thời | Có bao nhiêu request đang chờ xử lý và bao nhiêu Channel đang hoạt động? |
| Kích thước dữ liệu | Payload trung bình, p95 và kích thước tối đa là bao nhiêu byte? |
| Cơ cấu request | Tỷ lệ giữa các loại message, thao tác đọc/ghi và đường xử lý khác nhau ra sao? |
| Vòng đời kết nối | Kết nối được giữ lâu hay tạo mới liên tục? Có bao nhiêu lần reconnect? |
| Thời gian chạy | Tải tăng trong bao lâu và được giữ ổn định trong bao lâu? |
| Giao thức | TCP, UDP, TLS, framing và codec nào được sử dụng? |

### Tốc độ phát và số request đồng thời

Theo định luật Little, trong trạng thái ổn định:

\[
L = \lambda W
\]

Trong đó:

- \(L\) là số request trung bình đang ở trong hệ thống.
- \(\lambda\) là tốc độ request hoàn tất trung bình, tính bằng request/giây.
- \(W\) là thời gian trung bình một request ở trong hệ thống, tính bằng giây.

Ví dụ, nếu hệ thống hoàn tất 2.000 request/giây và thời gian xử lý trung bình là 0,05 giây thì số request trung bình đang được xử lý hoặc chờ xử lý vào khoảng 100. Đây là quan hệ để kiểm tra tính hợp lý của mô hình, không phải công thức thay thế cho việc đo mức đồng thời thực tế.

Cần phân biệt **tốc độ được lên lịch gửi (offered load)** với **tốc độ server hoàn tất (completed throughput)**. Khi server chậm lại, một công cụ phát tải kiểu đóng vòng lặp có thể tự giảm tốc độ gửi vì nó chờ response trước khi gửi request tiếp theo. Điều này khiến bài kiểm thử vô tình giảm tải đúng lúc hệ thống bắt đầu quá tải. Với mục tiêu xác minh một tốc độ gửi cố định, nên dùng lịch phát tải độc lập với thời gian phản hồi (open-loop) hoặc một công cụ có khả năng kiểm soát tốc độ gửi và ghi nhận độ trễ từ thời điểm request được lên lịch.

Nếu dùng mô hình đóng vòng lặp (closed-loop), hãy ghi rõ số client đồng thời và thời gian chờ giữa các request. Không so sánh trực tiếp kết quả open-loop với closed-loop nếu chưa quy đổi và giải thích khác biệt.

### Các giai đoạn tải

Một kịch bản thường có các giai đoạn:

1. **Smoke:** gửi một lượng nhỏ request để xác nhận endpoint, dữ liệu và đường đo hoạt động.
2. **Warm-up:** tăng tải từ từ để JVM JIT, connection pool, allocator và cache đi vào trạng thái ổn định.
3. **Ramp-up:** tăng tải theo các nấc đã định, ví dụ 25%, 50%, 75% rồi 100% mục tiêu.
4. **Steady state:** giữ tải mục tiêu đủ lâu để đo thông lượng, độ trễ và xu hướng tài nguyên.
5. **Peak hoặc spike:** mô phỏng tải đỉnh hoặc một đợt tăng tải nhanh nếu đây là hành vi cần kiểm chứng.
6. **Cool-down:** giảm tải, chờ hàng đợi và kết nối thoát dần, sau đó kiểm tra tài nguyên có trở về mức bình thường không.

Các loại kiểm thử cũng có mục tiêu khác nhau:

| Loại kiểm thử | Mục đích |
|---|---|
| Load test | Xác minh SLO tại tải dự kiến |
| Stress test | Tăng tải vượt mức dự kiến để tìm điểm bão hòa và cách hệ thống suy giảm |
| Spike test | Kiểm tra phản ứng với thay đổi tải đột ngột |
| Soak test | Phát hiện tăng bộ nhớ, rò rỉ tài nguyên hoặc suy giảm theo thời gian |
| Capacity test | Xác định mức tải cao nhất vẫn đáp ứng đầy đủ tiêu chí |

## 3. Chọn các chỉ số cần đo

Chỉ số cần được đo từ phía client và phía server. Đo riêng server có thể bỏ sót thời gian chờ ở mạng hoặc hàng đợi phía client; đo riêng client lại khó xác định thành phần nào gây ra độ trễ.

### Thông lượng và mức tải

- **Offered rate:** số request được lên lịch hoặc gửi vào mỗi giây.
- **Completed throughput:** số response hoàn tất mỗi giây.
- **Successful throughput:** số request hoàn tất đúng kết quả mong đợi mỗi giây.
- **Active connections:** số Channel đang hoạt động tại từng thời điểm.
- **Connection churn:** tốc độ mở mới, đóng và reconnect kết nối; nên ghi riêng từng loại sự kiện.
- **Bytes in/out:** lưu lượng byte vào và ra mỗi giây.

Ghi riêng request thành công, request thất bại và request hết thời gian chờ. Không lấy tổng số lần gọi làm thông lượng thành công. Với UDP, cần đo thêm datagram mất, trùng lặp, sai thứ tự và độ trễ/jitter nếu ứng dụng quan tâm đến các đặc tính đó.

### Độ trễ

Đo histogram độ trễ và báo cáo ít nhất:

- p50: mức điển hình của một nửa request.
- p95: mức mà 95% request hoàn tất không vượt quá.
- p99: thể hiện phần đuôi độ trễ, thường quan trọng với hệ thống có nhiều request đồng thời.
- p99.9: hữu ích khi hệ thống có yêu cầu nghiêm ngặt với các trường hợp chậm hiếm gặp.

Có thể ghi thêm min, max và trung bình để tham khảo, nhưng không dùng trung bình làm tiêu chí duy nhất. Một số ít request rất chậm có thể bị che khuất khi chỉ nhìn giá trị trung bình.

Định nghĩa rõ điểm bắt đầu và kết thúc phép đo. Với độ trễ phía client, nên tính từ thời điểm request được lên lịch phát đến khi nhận được response hợp lệ. Cách đo này giúp thể hiện cả thời gian chờ do công cụ phát tải bị chậm. Nếu chỉ đo từ lúc request thực sự được gửi, hàng đợi trước khi gửi có thể bị bỏ qua.

### Tỷ lệ lỗi và chất lượng response

Phân loại lỗi để có thể tìm nguyên nhân:

- Timeout ở client hoặc server.
- Kết nối bị từ chối, reset hoặc đóng ngoài dự kiến.
- Lỗi giải mã, sai framing hoặc protocol violation.
- Response sai nội dung hoặc không đúng kết quả nghiệp vụ.
- Request bị từ chối có chủ đích do giới hạn tải hoặc backpressure.
- Lỗi từ dependency phía sau.

Một cách tính phổ biến:

\[
\text{Error rate} =
\frac{\text{Số request lỗi}}{\text{Tổng request đã thử}}
\times 100\%
\]

Cần thống nhất cách tính request bị hủy, timeout và response sai. Không loại timeout khỏi tổng số request đã thử chỉ vì client không nhận được response. Nếu hệ thống có cơ chế từ chối tải có chủ đích, hãy báo riêng số lần từ chối để phân biệt overload được kiểm soát với lỗi ngoài dự kiến.

### Tài nguyên máy chủ và máy phát tải

Theo dõi tối thiểu:

- CPU của process và container; mức sử dụng theo từng core nếu có thể.
- Heap, direct memory, tốc độ cấp phát và xu hướng sử dụng bộ nhớ.
- Thời gian và tần suất GC, đặc biệt là các khoảng dừng dài.
- Số thread, file descriptor/socket và số kết nối.
- Băng thông, retransmission, packet drop và lỗi giao diện mạng.
- Tài nguyên của dependency như database, broker hoặc dịch vụ gọi đi.
- CPU, mạng và số socket của máy phát tải.

Máy phát tải cũng có thể trở thành nút thắt. Nếu CPU hoặc NIC của máy phát tải đã bão hòa, kết quả không còn đại diện cho năng lực của server. Có thể cần phân tán tải trên nhiều máy phát và xác minh tổng tải thực sự được phát ra.

## 4. Bổ sung chỉ số đặc thù cho Netty

Netty xử lý I/O thông qua EventLoop và Channel. Vì vậy, cùng một mức CPU tổng thể có thể che giấu một EventLoop bị quá tải trong khi các EventLoop khác còn nhàn rỗi. Khi thiết kế bài kiểm thử, nên quan sát các tín hiệu sau.

| Thành phần | Chỉ số nên theo dõi | Dấu hiệu cần điều tra |
|---|---|---|
| EventLoop | CPU theo thread, độ trễ chờ thực thi task, số task đang chờ nếu triển khai cho phép quan sát | Một EventLoop bận kéo dài, task xếp hàng hoặc thời gian xử lý handler tăng |
| Channel | Số Channel active, số lần mở/đóng, lỗi connect và disconnect | Số kết nối tăng ngoài dự kiến, reconnect liên tục hoặc đóng kết nối bất thường |
| Outbound buffer | Số lần Channel chuyển sang trạng thái không writable, lượng dữ liệu chờ ghi và thời gian ở trạng thái đó | Hàng đợi ghi tăng liên tục hoặc không giảm sau khi hạ tải |
| ByteBuf | Heap/direct memory, tốc độ cấp phát, số lần retain/release không cân bằng và cảnh báo leak | Direct memory tăng không trở về mức nền hoặc xuất hiện cảnh báo rò rỉ |
| TLS | Thời gian handshake, số handshake/giây và CPU dùng cho mã hóa/giải mã | Handshake hoặc mã hóa trở thành nút thắt |
| Codec/handler | Thời gian decode, encode và xử lý từng nhóm message | Một handler chiếm phần lớn thời gian xử lý hoặc làm nghẽn EventLoop |

Một số chỉ số nội bộ không được Netty cung cấp thành metric sẵn trong mọi phiên bản hoặc mọi loại EventLoop. Khi cần, hãy bổ sung instrumentation tại executor, handler hoặc điểm đưa task vào hàng đợi. Đừng giả định rằng một API đo queue depth tồn tại trên mọi implementation.

### EventLoop không được bị chặn

Handler chạy trên EventLoop cần kết thúc nhanh để EventLoop tiếp tục phục vụ các Channel khác. Trong bài kiểm thử, hãy quan sát:

- Độ trễ từ lúc task được đưa vào EventLoop đến lúc bắt đầu thực thi.
- Thời gian chạy của handler.
- Số task chờ và xu hướng tăng của hàng đợi.
- Mức độ phân bố tải giữa các EventLoop.

Nếu một handler thực hiện truy vấn đồng bộ, chờ I/O blocking hoặc xử lý CPU nặng, một EventLoop có thể bị chiếm dụng. Khi đó độ trễ của nhiều Channel cùng tăng dù thông lượng tổng thể chưa đạt mức tối đa của máy. Không dùng riêng CPU tổng để kết luận EventLoop đang khỏe.

### Backpressure và outbound buffer

Netty có trạng thái writable của Channel để ứng dụng nhận biết áp lực ở outbound buffer. Có thể cấu hình watermark và theo dõi trạng thái này. Với client dùng `Bootstrap`, đặt tùy chọn bằng `option`; với server dùng `ServerBootstrap`, đặt tùy chọn cho các kết nối được chấp nhận bằng `childOption`:

~~~java
WriteBufferWaterMark watermark =
    new WriteBufferWaterMark(32 * 1024, 64 * 1024);

clientBootstrap.option(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    watermark
);

serverBootstrap.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    watermark
);
~~~

Hai giá trị low/high trong ví dụ lần lượt là 32 KiB và 64 KiB; hãy chọn theo kích thước message, số Channel và ngân sách bộ nhớ thực tế. Khi lượng dữ liệu chờ ghi vượt high watermark, Channel có thể chuyển sang không writable; khi giảm xuống dưới low watermark, nó có thể trở lại writable.

Ứng dụng cần có chính sách khi Channel không writable: tạm dừng nhận thêm công việc, giới hạn hàng đợi ứng dụng, giảm tốc độ gửi hoặc từ chối request theo hợp đồng. Không tiếp tục tích lũy ByteBuf không giới hạn chỉ vì writeAndFlush đã được gọi. Hãy đo số lần chuyển trạng thái writable, thời gian không writable, kích thước hàng đợi và số request bị trì hoãn hoặc từ chối.

~~~java
if (!channel.isWritable()) {
    // Áp dụng chính sách backpressure có giới hạn:
    // tạm dừng nhận thêm, xếp hàng trong ngân sách,
    // hoặc từ chối công việc theo hợp đồng dịch vụ.
    recordBackpressure();
    return;
}

channel.writeAndFlush(message);
~~~

Đây là đoạn minh họa vị trí kiểm tra; ứng dụng thực tế phải bảo đảm message được xử lý theo chính sách đã chọn và giải phóng ByteBuf đúng vòng đời. Không được bỏ message hoặc bỏ qua release() chỉ vì Channel đang bận.

### ByteBuf và direct memory

Đo cả heap lẫn direct memory. Một ứng dụng có heap ổn định vẫn có thể gặp áp lực direct memory do cấp phát ByteBuf. Theo dõi mức sử dụng theo thời gian và sau khi tải giảm, đồng thời quan sát cảnh báo từ leak detector.

Có thể bật mức phát hiện rò rỉ nghiêm ngặt trong một lượt chẩn đoán riêng để tìm lỗi retain/release. Mức phát hiện này có thể tạo thêm overhead, vì vậy phải ghi rõ cấu hình khi so sánh kết quả hiệu năng. Đừng so sánh trực tiếp throughput của lượt bật chẩn đoán nặng với lượt đo chuẩn.

### EmbeddedChannel có vai trò gì?

EmbeddedChannel hữu ích để kiểm tra handler, codec, xử lý inbound/outbound và các trường hợp lỗi trong môi trường kiểm thử cô lập. Nó giúp xác minh logic trước khi đưa thành phần vào bài kiểm thử tải mạng thực tế. Tuy nhiên, nó không tái tạo đầy đủ socket của hệ điều hành, TCP congestion control, TLS handshake thực, NIC, packet loss hay tải đồng thời trên mạng. Vì vậy, kết quả từ EmbeddedChannel là bằng chứng kiểm thử thành phần; nó không thay thế phép đo tải end-to-end trên môi trường gần với triển khai thật.

## 5. Đặt ngưỡng chấp nhận và ngưỡng dừng

Một bộ tiêu chí tốt có ba lớp:

- **Ngưỡng dịch vụ:** thông lượng, độ trễ, tỷ lệ lỗi và chất lượng response mà người dùng hoặc hệ thống gọi phụ thuộc cần nhận được.
- **Ngưỡng tài nguyên:** mức CPU, memory, network, EventLoop và hàng đợi mà hệ thống được phép sử dụng.
- **Ngưỡng an toàn:** mức tối đa mà bài kiểm thử được phép tạo ra trước khi phải giảm tải hoặc dừng.

Các ngưỡng phải được đánh giá trong cùng một cửa sổ đo. Ví dụ, throughput đạt nhưng p99 vượt SLO thì bài kiểm thử vẫn không đạt. CPU thấp nhưng số request chờ trong EventLoop tăng liên tục cũng là tín hiệu không ổn định.

### Cách chọn ngưỡng

1. Lấy SLO hoặc yêu cầu nghiệp vụ làm nguồn cho thông lượng, độ trễ và tỷ lệ lỗi.
2. Lấy cấu hình triển khai thật làm cơ sở cho CPU, heap, direct memory, số kết nối và băng thông.
3. Dùng baseline để hiểu mức tài nguyên ở tải thấp và tải thông thường.
4. Tăng tải có kiểm soát để tìm điểm mà độ trễ, lỗi hoặc hàng đợi bắt đầu tăng nhanh.
5. Chừa headroom cho biến động lưu lượng, tác vụ nền, node không khỏe và sai khác giữa môi trường kiểm thử với production.
6. Ghi rõ cửa sổ đo, thời gian duy trì và số lần lặp trước khi tuyên bố đạt.

Nên xác định năng lực theo **mức tải cao nhất mà tất cả tiêu chí vẫn đạt trong thời gian duy trì đã định**. Điểm mà throughput không tăng thêm nhưng p99 và error rate tăng nhanh là dấu hiệu hệ thống đã gần hoặc vượt vùng bão hòa.

Nếu năng lực đo được là \(C\), tải đỉnh dự kiến là \(P\), mức sử dụng năng lực dự kiến là:

\[
\text{Capacity utilization} = \frac{P}{C} \times 100\%
\]

Ví dụ, nếu năng lực đạt chuẩn là 5.000 request/giây và tải đỉnh dự kiến là 3.500 request/giây thì mức sử dụng là 70%. Headroom còn lại là phần dự phòng cho tăng trưởng và biến động. Tổ chức cần chọn tỷ lệ headroom phù hợp với mức độ quan trọng của dịch vụ; không có một tỷ lệ chung đúng cho mọi hệ thống.

### Ví dụ bộ tiêu chí

Giả sử một Netty TCP server nhận request ngắn, duy trì kết nối và chạy trên một cấu hình container cố định. Bộ tiêu chí minh họa:

| Nhóm | Tiêu chí đạt trong steady state |
|---|---|
| Offered load | 4.000 request/giây trong 30 phút |
| Kết nối | 2.000 kết nối TCP đồng thời |
| Successful throughput | Ít nhất 3.996 request/giây |
| Độ trễ | p95 không quá 120 ms; p99 không quá 250 ms |
| Lỗi | Error rate không quá 0,1%; không có lỗi protocol hoặc response sai chưa giải thích |
| CPU | Trung bình không quá 75% ngân sách CPU được cấp và không có một EventLoop bị bão hòa kéo dài |
| Bộ nhớ | Heap và direct memory duy trì trong ngân sách; không có xu hướng tăng liên tục |
| EventLoop | Task delay p99 không quá 10 ms; hàng đợi không tăng liên tục |
| Backpressure | Outbound queue có giới hạn, không tăng liên tục; số lần không writable nằm trong mức đã xác định |
| Ổn định | Sau khi hạ tải, kết nối và tài nguyên dần trở về vùng nền |

Các giá trị CPU, task delay và thông lượng trong bảng là ví dụ để minh họa cách viết tiêu chí. Cần xác nhận lại với cấu hình máy, workload và SLO thực tế. Nếu không thể đo một chỉ số, hãy ghi rõ giới hạn quan sát và chọn tín hiệu thay thế có thể kiểm chứng.

### Ngưỡng dừng minh họa

| Điều kiện | Hành động |
|---|---|
| Error rate vượt 5% trong 1 phút | Dừng tăng tải, giảm về mức an toàn và kiểm tra lỗi |
| p99 vượt 1 giây trong 3 cửa sổ đo liên tiếp | Dừng giai đoạn tải hiện tại để tránh tiếp tục gây quá tải |
| CPU duy trì trên 95% ngân sách được cấp | Giảm tải hoặc dừng theo kế hoạch |
| Heap/direct memory tiến sát giới hạn container hoặc có nguy cơ OOM | Dừng ngay và lưu lại số liệu |
| Outbound queue hoặc hàng đợi ứng dụng vượt ngân sách | Dừng tăng tải; xác minh backpressure và chính sách từ chối |
| Máy phát tải bão hòa | Không dùng kết quả hiện tại để kết luận năng lực server; giảm tải hoặc bổ sung máy phát |

Cần xác định trước thời gian cửa sổ, số cửa sổ liên tiếp và người chịu trách nhiệm kích hoạt dừng. Với nguy cơ OOM, mất dữ liệu hoặc ảnh hưởng hệ thống dùng chung, không cần chờ hết cửa sổ đo mới dừng.

## 6. Quy trình thực hiện một bài kiểm thử tải

### Bước 1: Viết giả thuyết và tiêu chí

Ví dụ: “Với 4.000 request/giây, 2.000 kết nối đang mở và cơ cấu message đã xác định, server duy trì p99 dưới 250 ms, error rate dưới 0,1% trong 30 phút.”

Câu này xác định tải, kết nối, độ trễ, lỗi và thời gian. Nếu thiếu một trong các yếu tố đó, kết quả sẽ khó tái lập hoặc khó dùng để ra quyết định.

### Bước 2: Chuẩn bị môi trường

Ghi lại phiên bản ứng dụng, phiên bản Netty/JDK, cấu hình EventLoop, số vCPU, memory limit, hệ điều hành, cấu hình socket, TLS, codec và dependency. Dùng dữ liệu kiểm thử có kích thước và phân bố gần với dữ liệu thật; tránh để một payload duy nhất đại diện cho mọi request nếu production có nhiều loại message.

Cô lập môi trường và đặt giới hạn cho số kết nối, tốc độ gửi, băng thông, thời gian chạy và lượng dữ liệu ghi. Không chạy bài kiểm thử tải trên hệ thống dùng chung hoặc production nếu chưa có kế hoạch vận hành và giới hạn được thống nhất.

### Bước 3: Xác minh công cụ đo

Trước khi tăng tải, kiểm tra đồng hồ giữa máy phát và server, histogram, nhãn metric, log và dashboard. Xác nhận máy phát có thể tạo tải cao hơn mục tiêu mà không tự bão hòa. Gửi thử một tải nhỏ để kiểm tra số request gửi, số response nhận và số lỗi có khớp nhau không.

### Bước 4: Chạy baseline và tăng tải

Chạy ở tải thấp để lấy mức nền. Sau đó tăng tải theo các nấc đã định. Mỗi nấc cần có thời gian ổn định trước khi lấy số liệu. Nếu độ trễ hoặc hàng đợi tăng nhanh, dừng ở nấc đó và điều tra trước khi tiếp tục.

Không thay nhiều cấu hình cùng lúc giữa hai lượt chạy. Nếu thay số EventLoop, watermark, allocator hoặc kích thước pool, hãy ghi lại thay đổi và chạy lại cùng một workload để có phép so sánh hợp lệ.

### Bước 5: Giữ tải và kiểm tra suy giảm theo thời gian

Trong steady state, ghi số liệu theo các cửa sổ nhất quán, chẳng hạn mỗi phút. So sánh đầu, giữa và cuối giai đoạn. Nếu throughput giữ nguyên nhưng direct memory, GC pause, p99 hoặc hàng đợi tăng dần, hệ thống có thể đang suy giảm dù kết quả trung bình của cả lượt chạy trông có vẻ đạt.

Với soak test, chọn thời gian đủ dài để quan sát vòng đời kết nối, cache, allocator và tác vụ nền. Ghi nhận cả trạng thái sau khi hạ tải.

### Bước 6: Lặp lại và đối chiếu

Lặp lại cùng kịch bản để đánh giá độ ổn định. Nếu kết quả chênh lệch đáng kể, kiểm tra nhiễu từ máy chủ, máy phát tải, dependency, tác vụ nền và cấu hình môi trường. Không chọn riêng lượt chạy tốt nhất để báo cáo.

### Bước 7: Kết luận theo từng tiêu chí

Đánh dấu từng tiêu chí là đạt, không đạt hoặc chưa đo được. Đính kèm cửa sổ thời gian, cấu hình, biểu đồ và lỗi đại diện. Kết luận cần nêu rõ mức tải đã được chứng minh, giới hạn chưa kiểm chứng và điều kiện môi trường áp dụng.

## 7. Ví dụ cấu hình kịch bản và cách đọc kết quả

Một bản mô tả kịch bản có thể lưu theo cấu trúc sau. Đây là mẫu tài liệu, không phải cấu hình được Netty tự động đọc:

~~~yaml
scenario: netty-tcp-steady
protocol: tcp
tls: true

workload:
  offered_rate_per_second: 4000
  concurrent_connections: 2000
  payload_bytes:
    typical: 512
    p95: 2048
    maximum: 8192
  warmup: 5m
  steady_duration: 30m
  ramp_steps:
    - 25%
    - 50%
    - 75%
    - 100%

acceptance:
  successful_throughput_per_second: ">= 3996"
  latency_p95_ms: "<= 120"
  latency_p99_ms: "<= 250"
  error_rate_percent: "<= 0.1"
  cpu_percent_of_allocated: "<= 75"
  event_loop_task_delay_p99_ms: "<= 10"
  memory_trend: "stable"

abort:
  error_rate_percent: "> 5 for 1m"
  latency_p99_ms: "> 1000 for 3 consecutive windows"
  cpu_percent_of_allocated: "> 95 sustained"
  memory: "approaching container limit"
  outbound_queue: "exceeds configured budget"
~~~

Giả sử kết quả cho thấy offered rate đạt 4.000 request/giây, successful throughput chỉ 3.900 request/giây, p99 là 480 ms và số lần Channel không writable tăng liên tục. Dù CPU trung bình chỉ 60%, kịch bản vẫn không đạt. Cần điều tra đường ghi, tốc độ tiêu thụ dữ liệu ở peer, outbound queue và chính sách backpressure. CPU thấp không chứng minh server còn khả năng xử lý nếu nút thắt nằm ở mạng, dependency hoặc một EventLoop cụ thể.

Nếu throughput đạt 4.000 request/giây và p99 dưới 250 ms nhưng direct memory tăng đều trong suốt 30 phút, kết quả cũng chưa đủ để xác nhận khả năng vận hành lâu dài. Hãy kéo dài soak test, kiểm tra vòng đời ByteBuf và xem memory có trở về vùng nền sau khi hạ tải hay không.

## 8. Những sai lầm thường gặp

- **Chỉ báo cáo request/giây:** không cho biết request có thành công, response có đúng hay độ trễ có đạt yêu cầu.
- **Chỉ đo trung bình:** bỏ qua tail latency và các nhóm request chậm.
- **Không ghi offered load:** không phân biệt được server xử lý kém hay công cụ phát tải không gửi đủ.
- **Dùng payload quá nhỏ hoặc một loại request:** không phản ánh chi phí codec, cấp phát ByteBuf và đường xử lý thật.
- **Bỏ qua kết nối mới và TLS handshake:** có thể đánh giá sai một server vốn chỉ khỏe khi kết nối đã được giữ lâu.
- **Chỉ nhìn CPU tổng:** bỏ sót EventLoop riêng lẻ bị nghẽn, hàng đợi ghi hoặc dependency bị bão hòa.
- **Không đo direct memory:** có thể bỏ qua áp lực do ByteBuf dù heap vẫn ổn định.
- **Để hàng đợi không giới hạn:** throughput có thể tạm thời trông tốt trong khi độ trễ và bộ nhớ tăng cho đến khi hệ thống sụp đổ.
- **Dùng EmbeddedChannel để kết luận tải mạng:** kiểm thử handler không mô phỏng đầy đủ socket và hạ tầng mạng thật.
- **Không ghi lại môi trường và cấu hình:** khiến kết quả không thể so sánh hoặc tái lập.

## 9. Mẫu báo cáo kết quả

Mỗi lượt chạy nên lưu các thông tin sau:

| Trường | Nội dung cần ghi |
|---|---|
| Mã kịch bản và thời điểm | Tên kịch bản, ngày giờ, mã phiên bản ứng dụng |
| Môi trường | CPU, memory, JDK, Netty, hệ điều hành, cấu hình container |
| Workload | Protocol, TLS, payload, cơ cấu request, offered rate, kết nối đồng thời |
| Thời gian | Warm-up, ramp-up, steady state, soak/peak và cool-down |
| Kết quả tải | Offered rate, completed throughput, successful throughput |
| Độ trễ và lỗi | p50, p95, p99, p99.9, error rate và phân loại lỗi |
| Netty | EventLoop, Channel, outbound buffer, backpressure, ByteBuf/direct memory |
| Tài nguyên | CPU, heap, direct memory, GC, network và dependency |
| Kết luận | Đạt/không đạt/chưa đo cho từng tiêu chí; tải cao nhất đã chứng minh |
| Hành động tiếp theo | Nguyên nhân cần điều tra, thay đổi cần thử và lượt kiểm thử cần chạy lại |

Một kết luận hữu ích có dạng: “Ở 4.000 request/giây và 2.000 kết nối TCP có TLS, server giữ được p99 230 ms và error rate 0,05% trong 30 phút. Kết quả đạt tiêu chí dịch vụ; tuy nhiên outbound queue tăng ở nấc 4.500 request/giây nên chưa xác nhận được headroom trên 12,5%. Lượt kiểm thử áp dụng cho cấu hình 4 vCPU/8 GiB và workload đã mô tả.”

## 10. Tự kiểm tra trước khi chạy

Trước khi bắt đầu, hãy tự trả lời:

1. Tốc độ phát tải và thông lượng thành công được đo riêng chưa?
2. Đã xác định p95/p99, error rate và cách tính từng chỉ số chưa?
3. Payload, cơ cấu request, số kết nối và vòng đời kết nối có gần thực tế không?
4. Máy phát tải có đủ năng lực và đã được đo tài nguyên chưa?
5. Đã quan sát EventLoop, Channel writability, outbound queue và direct memory chưa?
6. Ngưỡng đạt và ngưỡng dừng có số đo, cửa sổ thời gian và hành động tương ứng chưa?
7. Có thể tái lập lượt chạy từ cấu hình, phiên bản và báo cáo đã lưu không?

Khi các câu trả lời rõ ràng, bài kiểm thử sẽ tạo ra bằng chứng có thể dùng để xác định năng lực, lập kế hoạch headroom và ưu tiên tối ưu cho ứng dụng Netty.

