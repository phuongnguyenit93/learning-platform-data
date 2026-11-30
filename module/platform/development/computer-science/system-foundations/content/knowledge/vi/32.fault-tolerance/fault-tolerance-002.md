# Phát hiện lỗi bằng timeout và các khả năng nghi ngờ sai

Trong hệ thống phân tán, một máy chủ có thể ngừng hoạt động, một tiến trình có thể bị treo, hoặc mạng có thể làm chậm thông điệp. Khi một dịch vụ gửi yêu cầu nhưng không nhận được phản hồi đúng hạn, nó phải quyết định có nên xem thành phần ở đầu bên kia là không hoạt động hay tiếp tục chờ.

Hệ thống thường dùng **timeout** (thời hạn chờ) để phát hiện tình huống không có phản hồi trong một khoảng thời gian. Tuy nhiên, timeout không chứng minh tiến trình từ xa đã hỏng. Nó chỉ cho biết hệ thống chưa quan sát được phản hồi trước thời hạn đã đặt. Một máy chủ vẫn có thể đang chạy nhưng bị quá tải, tạm dừng do garbage collection, mất gói tin hoặc bị phân vùng mạng. Vì vậy, phát hiện lỗi trong hệ thống phân tán thường là quá trình **đưa ra nghi ngờ dựa trên bằng chứng không đầy đủ**, rồi điều chỉnh quyết định khi có thông tin mới.

Chủ đề này giúp phân biệt lỗi thực sự với độ trễ, hiểu cách chọn timeout và cách giảm tác động của nghi ngờ sai. Đây là nền tảng để xây dựng dịch vụ chịu lỗi, bộ điều phối cụm, cơ chế health check và giao thức phối hợp giữa các nút.

## 1. Timeout cho biết điều gì?

**Timeout** là giới hạn thời gian mà một thao tác được phép chờ trước khi hệ thống kết luận thao tác không hoàn tất đúng hạn. Ví dụ, dịch vụ A gửi yêu cầu đến dịch vụ B và đặt timeout 2 giây. Nếu sau 2 giây A chưa nhận được phản hồi, lời gọi có thể trả về lỗi timeout.

Timeout cho biết:

- Phản hồi chưa đến nơi gọi trong thời hạn quy định.
- Yêu cầu có thể đã bị mất, bị trì hoãn, hoặc đang được xử lý lâu hơn dự kiến.
- Thành phần từ xa có thể đã dừng, bị treo, quá tải hoặc không thể truy cập.

Timeout **không tự chứng minh**:

- Tiến trình từ xa đã kết thúc.
- Máy chủ từ xa đã mất điện.
- Yêu cầu chưa được thực thi.
- Dữ liệu chưa được ghi hoặc giao dịch chưa được commit.

Điểm cuối cùng đặc biệt quan trọng. Một yêu cầu có thể đã được dịch vụ B xử lý và ghi dữ liệu thành công, nhưng phản hồi bị mất trên đường về. A hết thời gian chờ nên không biết thao tác đã thành công hay chưa. Nếu A gửi lại một yêu cầu tạo đơn hàng mà không có cơ chế chống trùng lặp, B có thể tạo hai đơn hàng.

Do đó, timeout là một quan sát về thời gian và khả năng liên lạc. Nó là tín hiệu để kích hoạt chính sách xử lý lỗi, không phải bằng chứng tuyệt đối về trạng thái nội bộ của thành phần từ xa.

## 2. Vì sao hệ thống phân tán khó xác định một nút đã hỏng?

Trong một chương trình chạy trên một máy, hệ điều hành có thể cung cấp thông tin về tiến trình và trạng thái tài nguyên. Trong hệ thống phân tán, các nút chỉ trao đổi thông điệp qua mạng. Một nút thường không thể trực tiếp quan sát CPU, bộ nhớ hoặc trạng thái tiến trình của nút khác.

Giả sử nút A gửi thông điệp đến nút B nhưng không nhận được phản hồi. Có nhiều khả năng:

1. B đã dừng hoặc bị lỗi phần cứng.
2. B còn chạy nhưng quá tải nên chưa xử lý được yêu cầu.
3. B đã gửi phản hồi nhưng gói tin bị mất.
4. Mạng giữa A và B bị gián đoạn hoặc phân vùng.
5. B đang tạm dừng lâu do garbage collection, swapping, snapshot máy ảo hoặc cơ chế điều phối.
6. A bị chậm hoặc bị tạm dừng, khiến nó không xử lý được phản hồi đúng hạn.
7. Đường truyền hoặc một thành phần trung gian như proxy, load balancer đang gặp sự cố.

Từ góc nhìn của A, một số tình huống trên tạo ra cùng một biểu hiện: không có phản hồi trước timeout. Nếu hệ thống không có giới hạn trên đáng tin cậy cho độ trễ mạng và thời gian xử lý, A không thể luôn phân biệt một B đã chết với một B chỉ đang chậm.

Trong mô hình hệ thống bất đồng bộ (*asynchronous system*), thông điệp có thể bị trì hoãn không giới hạn và tiến trình có thể chạy chậm tùy ý. Khi đó, không có timeout hữu hạn nào có thể vừa bảo đảm luôn phát hiện mọi lỗi trong thời gian hữu hạn, vừa bảo đảm không bao giờ nghi ngờ nhầm một nút còn sống. Các hệ thống thực tế phải chọn mức đánh đổi dựa trên giả định vận hành và mục tiêu dịch vụ.

## 3. Phát hiện lỗi bằng timeout

Một bộ phát hiện lỗi đơn giản có thể hoạt động theo trình tự:

1. Nút A gửi yêu cầu hoặc thông điệp kiểm tra đến nút B.
2. A ghi nhận thời điểm bắt đầu và chờ phản hồi.
3. Nếu phản hồi đến trước thời hạn, A xem B đang có khả năng giao tiếp tại thời điểm đó.
4. Nếu thời hạn hết mà chưa có phản hồi, A đánh dấu B là nghi ngờ không hoạt động (*suspected*).
5. Hệ thống áp dụng chính sách phù hợp, chẳng hạn gửi lại yêu cầu, chuyển lưu lượng sang nút khác hoặc thu thập thêm bằng chứng.
6. Nếu B phản hồi lại, hệ thống có thể xóa trạng thái nghi ngờ hoặc điều chỉnh đánh giá.

    Nút A                                      Nút B
      |                                          |
      |---------- Probe / Request -------------->|
      |                                          |
      |             chờ phản hồi                 |
      |                                          |
      |<------------- Response ------------------|
      |
      | Nếu phản hồi đến trước deadline: reachable
      | Nếu hết deadline: suspected

Phản hồi thành công chỉ chứng minh B có thể giao tiếp tại thời điểm phản hồi; nó không bảo đảm B sẽ tiếp tục hoạt động trong tương lai. Ngược lại, timeout chỉ tạo nghi ngờ, và nghi ngờ đó có thể cần được cập nhật khi có thông điệp mới.

### Timeout trong yêu cầu và phản hồi

Với giao tiếp request-response, timeout thường bao gồm nhiều thành phần:

- Thời gian chờ kết nối hoặc thiết lập phiên.
- Thời gian gửi yêu cầu.
- Thời gian yêu cầu nằm trong hàng đợi.
- Thời gian dịch vụ xử lý.
- Thời gian gửi phản hồi về.
- Thời gian phía gọi nhận và xử lý phản hồi.

Nếu một ứng dụng chỉ đặt timeout cho một phần của thao tác, tổng thời gian chờ thực tế có thể dài hơn dự kiến. Vì vậy cần phân biệt timeout theo từng giai đoạn với deadline tổng thể của yêu cầu.

### Heartbeat

**Heartbeat** là thông điệp định kỳ để một nút báo rằng nó vẫn đang hoạt động hoặc vẫn có thể liên lạc. Ví dụ, nút B gửi heartbeat cho nút giám sát A mỗi giây. Nếu A không nhận được heartbeat trong một khoảng thời gian, A có thể đánh dấu B là nghi ngờ.

Heartbeat có thể là thông điệp riêng hoặc được gộp vào lưu lượng trao đổi bình thường. Nó giúp phát hiện sự im lặng của một nút, nhưng cũng có hạn chế:

- Heartbeat có thể bị mất hoặc trì hoãn dù B vẫn hoạt động.
- B có thể gửi heartbeat thành công nhưng dịch vụ ứng dụng bên trong B đã bị treo.
- Một heartbeat nhỏ có thể đi qua trong khi đường truyền dữ liệu lớn hoặc một phụ thuộc khác đang lỗi.
- Nếu hệ thống gửi heartbeat quá thường xuyên, chính lưu lượng kiểm tra có thể làm tăng tải.

Vì vậy, heartbeat nên phản ánh đúng thành phần cần giám sát. Nếu mục tiêu là kiểm tra toàn bộ khả năng phục vụ, chỉ kiểm tra tiến trình còn sống là chưa đủ; cần health check ở mức ứng dụng hoặc kiểm tra một thao tác đại diện.

## 4. Chọn timeout: nhanh hay ít nghi ngờ sai?

Timeout ngắn giúp hệ thống phản ứng nhanh khi nút thật sự hỏng, nhưng dễ nghi ngờ nhầm khi mạng hoặc dịch vụ chỉ chậm tạm thời. Timeout dài giảm số lần nghi ngờ sai nhưng làm chậm việc phát hiện lỗi và chuyển hướng công việc.

| Cách chọn | Lợi ích | Rủi ro |
|---|---|---|
| Timeout rất ngắn | Phát hiện nhanh tình huống không phản hồi | Nhạy với jitter, tải tăng đột biến và độ trễ mạng |
| Timeout dài | Ít nghi ngờ nhầm hơn khi có độ trễ thông thường | Phát hiện lỗi và phục hồi chậm |
| Timeout thích nghi | Có thể theo kịp thay đổi của độ trễ | Cần thống kê tốt, giới hạn an toàn và tránh học theo trạng thái quá tải kéo dài |

Không có một giá trị timeout phù hợp cho mọi hệ thống. Khi chọn cần xem xét:

- Phân bố thời gian phản hồi thực tế, không chỉ giá trị trung bình.
- Độ trễ mạng giữa các vùng hoặc trung tâm dữ liệu.
- Mức tải và thời gian xử lý cực đại hợp lý của dịch vụ.
- Mục tiêu thời gian phục hồi (*recovery time objective*).
- Tần suất có thể chấp nhận của nghi ngờ sai.
- Số lượng yêu cầu đồng thời và chi phí của việc gửi lại.

Một cách khởi đầu là đo độ trễ trong điều kiện bình thường và khi tải cao, sau đó chọn timeout có khoảng đệm so với phân vị độ trễ phù hợp (chẳng hạn p99 hoặc p99.9 tùy mục tiêu). Tuy nhiên, phân vị quá khứ không bảo đảm độ trễ tương lai; hệ thống vẫn cần giám sát và điều chỉnh.

Timeout phải được xem cùng ngân sách thời gian của toàn bộ yêu cầu. Nếu client chờ tối đa 3 giây, việc mỗi tầng dịch vụ lại chờ 3 giây có thể khiến tổng thời gian vượt xa deadline của client.

## 5. Nghi ngờ sai (false suspicion)

**Nghi ngờ sai** xảy ra khi bộ phát hiện lỗi đánh dấu một nút là không hoạt động hoặc không đáng tin cậy trong khi nút đó vẫn còn sống và có thể tiếp tục phục vụ. Đây là hệ quả tự nhiên khi quyết định được đưa ra từ timeout trong môi trường có độ trễ không chắc chắn.

Ví dụ:

1. B vẫn hoạt động nhưng CPU đang quá tải.
2. Heartbeat từ B bị trì hoãn trong hàng đợi mạng.
3. A không nhận heartbeat trước timeout và đánh dấu B là suspected.
4. Bộ điều phối loại B khỏi danh sách nút phục vụ.
5. Một lúc sau heartbeat hoặc phản hồi của B đến nơi; B thực tế chưa từng dừng.

Nghi ngờ sai có thể gây hậu quả đáng kể:

- Lưu lượng bị chuyển sang các nút khác, khiến chúng quá tải theo.
- Một nút bị loại khỏi cụm rồi được thêm lại liên tục, gây dao động membership.
- Hệ thống tạo bản sao hoặc thực hiện failover không cần thiết.
- Nếu quyết định ghi dữ liệu hoặc bầu leader không được bảo vệ, có thể xuất hiện hai thành phần cùng nghĩ mình có quyền điều phối (*split brain*).
- Việc retry đồng loạt có thể tạo thêm tải đúng lúc hệ thống đang suy giảm.

Nghi ngờ sai không chỉ là vấn đề hiển thị trạng thái. Nó có thể biến một chậm trễ tạm thời thành sự cố lan rộng nếu hệ thống phản ứng quá mạnh.

### Phân biệt trạng thái nghi ngờ và trạng thái đã xác nhận lỗi

Một thiết kế thận trọng có thể dùng nhiều trạng thái:

| Trạng thái | Ý nghĩa | Hành động thường gặp |
|---|---|---|
| Healthy / Alive | Có bằng chứng gần đây cho thấy nút đang đáp ứng | Tiếp tục sử dụng theo chính sách |
| Suspected | Không nhận được tín hiệu đúng hạn hoặc có dấu hiệu bất thường | Tăng giám sát, hạn chế giao việc mới tùy mức rủi ro |
| Unreachable | Không thể liên lạc qua đường kiểm tra hiện tại | Chuyển lưu lượng có kiểm soát, thử đường thay thế |
| Failed / Removed | Chính sách cụm đã quyết định loại nút khỏi membership | Thực hiện phục hồi hoặc tái phân bổ có kiểm soát |

Tên và số lượng trạng thái khác nhau giữa các hệ thống. Điều quan trọng là không biến một timeout đơn lẻ thành quyết định không thể đảo ngược nếu thao tác có thể gây mất dữ liệu hoặc chia đôi quyền điều phối.

## 6. Các cách giảm nghi ngờ sai

### 6.1. Dùng timeout có khoảng đệm và dựa trên số liệu

Đo thời gian phản hồi ở nhiều mức tải, nhiều vùng mạng và trong các tình huống có độ trễ cao. Chọn timeout dựa trên phân bố thay vì chỉ dùng một giá trị trung bình. Cần cập nhật số liệu định kỳ nhưng không để một đợt quá tải kéo dài khiến timeout tự tăng vô hạn.

### 6.2. Xác nhận qua nhiều lần kiểm tra

Thay vì loại nút ngay sau một lần timeout, hệ thống có thể yêu cầu nhiều lần kiểm tra liên tiếp thất bại hoặc đợi thêm một khoảng xác nhận. Cách này giảm tác động của mất gói đơn lẻ nhưng làm chậm phát hiện lỗi thật.

Có thể kết hợp các tín hiệu:

- Heartbeat định kỳ.
- Probe chủ động từ một hoặc nhiều nút khác.
- Health check ở mức ứng dụng.
- Quan sát lỗi kết nối và thời gian phản hồi của yêu cầu thật.
- Thông tin từ bộ điều phối hoặc hệ thống giám sát hạ tầng.

Nhiều lần kiểm tra không hoàn toàn độc lập nếu tất cả đi qua cùng một liên kết mạng hoặc cùng một thành phần trung gian. Vì vậy, tăng số lần probe không tự động loại bỏ mọi nghi ngờ sai.

### 6.3. Dùng nhiều người quan sát

Nếu chỉ một nút A không liên lạc được với B, có thể đường mạng A–B gặp lỗi riêng. Nếu nhiều nút độc lập cùng không liên lạc được với B, bằng chứng B gặp sự cố mạnh hơn.

Một hệ thống membership có thể trao đổi thông tin nghi ngờ theo kiểu gossip. Nút A thông báo rằng nó nghi ngờ B; các nút khác có thể kiểm tra B từ đường mạng của chúng và gửi kết quả. Cách này giúp giảm phụ thuộc vào một người quan sát duy nhất, nhưng cũng cần xử lý thông tin cũ, thông điệp đến trễ và các quan sát mâu thuẫn.

### 6.4. Cho phép trạng thái nghi ngờ được đảo ngược

Nếu một nút bị nghi ngờ nhưng sau đó gửi được heartbeat hợp lệ, hệ thống có thể phục hồi trạng thái của nó. Cần xác định rõ thứ tự sự kiện và phiên bản membership để một thông điệp cũ không vô tình ghi đè quyết định mới.

Một số hệ thống dùng epoch, generation number hoặc incarnation number. Khi nút khởi động lại hay làm mới trạng thái, số thế hệ tăng lên. Thông tin gắn với thế hệ cũ có thể bị bỏ qua để tránh nhầm thông điệp cũ với trạng thái hiện tại.

### 6.5. Giới hạn hành động sau timeout

Khi timeout xảy ra, hành động đầu tiên có thể chỉ là ngừng gửi yêu cầu mới đến nút đó trong thời gian ngắn, đồng thời tiếp tục kiểm tra. Với thao tác ghi hoặc thay đổi membership, cần thêm cơ chế đồng thuận, lease, fencing token hoặc kiểm tra phiên bản để tránh hai nút cùng hành động như leader.

Việc chuyển lưu lượng cũng cần tránh dồn tất cả yêu cầu sang một nút còn lại. Cần có giới hạn tải, cân bằng tải và cơ chế từ chối có kiểm soát khi hệ thống không còn đủ năng lực.

## 7. Timeout thích nghi và bộ phát hiện lỗi phi tích lũy

Một timeout cố định có thể không phù hợp khi độ trễ thay đổi theo tải hoặc thời gian trong ngày. Một số hệ thống dùng bộ phát hiện lỗi thích nghi (*adaptive failure detector*) để đánh giá mức độ bất thường của khoảng thời gian không nhận được heartbeat.

Một ví dụ là **phi accrual failure detector**. Thay vì chỉ trả về alive hoặc failed, bộ phát hiện tính một giá trị phi biểu thị mức độ nghi ngờ tăng theo thời gian không nhận heartbeat.

Giả sử bộ phát hiện thu thập khoảng thời gian giữa các heartbeat trước đó và ước lượng hàm phân phối tích lũy F(t). Nếu đã trôi qua khoảng thời gian Δ kể từ heartbeat gần nhất, giá trị nghi ngờ có thể được tính khái quát:

    phi(Δ) = -log10(1 - F(Δ))

Trong đó F(Δ) biểu thị xác suất một khoảng thời gian heartbeat bình thường không vượt quá Δ theo mô hình đã ước lượng. Khi Δ càng lớn so với phân bố quan sát, xác suất đuôi 1 - F(Δ) càng nhỏ và phi càng tăng.

Hệ thống có thể chọn ngưỡng phi để quyết định khi nào chuyển sang trạng thái suspected. Ngưỡng cao làm bộ phát hiện ít nhạy hơn với độ trễ nhưng phát hiện lỗi chậm hơn; ngưỡng thấp phản ứng nhanh hơn nhưng dễ nghi ngờ sai.

Phi accrual không biến phát hiện lỗi thành phép đo chắc chắn. Nó chỉ cung cấp mức nghi ngờ có điều kiện theo mô hình thống kê và dữ liệu đã quan sát. Nếu mạng thay đổi đột ngột hoặc dữ liệu lịch sử không đại diện cho điều kiện hiện tại, đánh giá vẫn có thể sai.

## 8. Retry, backoff và tính an toàn của yêu cầu

Sau timeout, client thường cân nhắc gửi lại yêu cầu. Retry có thể giúp vượt qua mất gói hoặc lỗi tạm thời, nhưng gửi lại không đúng cách có thể làm hệ thống quá tải hoặc thực hiện một thao tác nhiều lần.

### 8.1. Không phải timeout nào cũng có nghĩa yêu cầu chưa chạy

Giả sử client gửi yêu cầu chuyển 100.000 đồng:

1. Server nhận yêu cầu và ghi giao dịch thành công.
2. Server gửi phản hồi thành công.
3. Phản hồi bị mất trên mạng.
4. Client hết timeout và không biết giao dịch đã được ghi hay chưa.

Nếu client gửi lại một yêu cầu mới, server có thể ghi giao dịch lần thứ hai. Đây là lý do các thao tác có tác động phụ cần được thiết kế để xử lý retry an toàn.

### 8.2. Idempotency key

Một cách phổ biến là client gửi một **idempotency key** duy nhất cho một ý định nghiệp vụ. Server lưu kết quả gắn với key đó. Khi nhận lại yêu cầu có cùng key, server trả kết quả đã lưu hoặc xác định yêu cầu đã được xử lý, thay vì thực hiện tác động phụ lần nữa.

Ví dụ:

    POST /payments
    Idempotency-Key: order-2026-00042

    { "amount": 100000, "currency": "VND" }

Khóa phải được tạo và lưu theo phạm vi phù hợp, có thời hạn lưu trữ và quy tắc xử lý khi hai yêu cầu cùng key đến đồng thời. Chỉ gửi cùng một chuỗi key mà server không lưu hoặc không kiểm tra thì chưa tạo được tính idempotent.

### 8.3. Exponential backoff và jitter

Nếu nhiều client cùng retry ngay sau một sự cố, chúng có thể tạo một đợt tải mới lên dịch vụ vừa phục hồi. **Exponential backoff** tăng khoảng chờ sau mỗi lần thất bại, thường theo cấp số nhân và có giới hạn tối đa.

Ví dụ, thời gian chờ cơ sở có thể tăng từ 200 ms lên 400 ms, 800 ms rồi 1.600 ms, nhưng dừng ở một giới hạn cấu hình. **Jitter** thêm yếu tố ngẫu nhiên vào thời gian chờ để các client không đồng loạt gửi lại ở cùng thời điểm.

Một dạng full jitter thường dùng:

    delay = random(0, min(cap, base * 2^attempt))

Retry cần có giới hạn số lần, deadline tổng thể và phân loại lỗi. Không nên retry vô hạn hoặc retry mọi lỗi, chẳng hạn lỗi xác thực hay yêu cầu không hợp lệ. Với lỗi quá tải, retry dày đặc có thể làm tình hình nặng hơn.

## 9. Deadline và timeout ở nhiều tầng

Trong kiến trúc nhiều dịch vụ, một yêu cầu có thể đi qua API gateway, dịch vụ A, dịch vụ B và cơ sở dữ liệu. Nếu mỗi tầng tự đặt timeout độc lập mà không biết deadline của yêu cầu ban đầu, tổng thời gian xử lý có thể vượt giới hạn mà người dùng chấp nhận.

**Deadline** là thời điểm cuối cùng mà toàn bộ thao tác cần hoàn tất. Mỗi tầng nên dùng thời gian còn lại đến deadline để quyết định có tiếp tục công việc, chờ phụ thuộc hoặc retry hay không.

Ví dụ, nếu yêu cầu ban đầu có deadline 3 giây và A đã dùng 1 giây để xử lý, A chỉ còn khoảng 2 giây cho B và các bước tiếp theo. Nếu B đặt timeout 3 giây riêng, B có thể tiếp tục chạy sau khi client đã bỏ cuộc.

Nên phân biệt:

- **Connection timeout:** thời gian tối đa để thiết lập kết nối.
- **Read/response timeout:** thời gian tối đa chờ dữ liệu hoặc phản hồi.
- **Idle timeout:** thời gian kết nối không có hoạt động.
- **Request timeout:** thời gian tối đa cho một yêu cầu.
- **Overall deadline:** giới hạn thời gian cho toàn bộ chuỗi công việc.

Không phải thư viện nào cũng định nghĩa các timeout này giống nhau. Cần đọc đúng ngữ nghĩa của API và truyền deadline qua các dịch vụ nếu giao thức hỗ trợ.

Đo thời gian nên dựa trên đồng hồ đơn điệu (*monotonic clock*) khi tính khoảng thời gian trong một tiến trình. Đồng hồ lịch (*wall clock*) có thể bị chỉnh bởi đồng bộ NTP hoặc thao tác quản trị, khiến phép trừ thời điểm bị sai lệch. Deadline truyền qua mạng cần được biểu diễn và diễn giải theo giao thức thống nhất; không nên mặc định đồng hồ các máy được đồng bộ tuyệt đối.

## 10. Network partition và nguy cơ split brain

**Network partition** là tình huống mạng bị chia thành các nhóm nút không thể trao đổi thông điệp với nhau, dù các nút trong mỗi nhóm vẫn có thể hoạt động. Khi đó, hai phía có thể đưa ra quan sát khác nhau về trạng thái của cùng một nút.

Ví dụ, cụm có ba nút A, B và C. A không liên lạc được với B nhưng B vẫn liên lạc được với C. A có thể nghi ngờ B đã hỏng, trong khi C vẫn nhận heartbeat từ B. Đây là khác biệt về khả năng quan sát, không nhất thiết là lỗi tiến trình B.

Nếu cả hai phía đều tự bầu leader mới và cho phép ghi dữ liệu độc lập, hệ thống có thể rơi vào **split brain**. Khi kết nối được khôi phục, hai nhánh có thể có lịch sử ghi mâu thuẫn.

Để giảm rủi ro:

- Dùng quorum hoặc giao thức đồng thuận để chỉ phía có đủ phiếu mới được thực hiện quyết định quan trọng.
- Dùng epoch, term hoặc fencing token để ngăn leader cũ tiếp tục ghi sau khi quyền điều phối đã chuyển.
- Phân biệt nút không thể liên lạc với nút đã được xác nhận loại khỏi membership.
- Xác định rõ chính sách nhất quán và khả năng phục vụ khi mạng bị phân vùng.

Quorum không phải lúc nào cũng đồng nghĩa với đa số đơn giản; cách tính phiếu, cấu hình thành viên và cơ chế xử lý thay đổi membership phụ thuộc giao thức. Điều cốt yếu là không để một timeout cục bộ tự trao quyền ghi độc quyền cho hai phía cùng lúc.

## 11. Ví dụ tổng hợp: giám sát một dịch vụ trong cụm

Giả sử cụm có ba nút chạy cùng một dịch vụ. Mỗi nút gửi heartbeat định kỳ đến các nút còn lại. Nếu một nút không nhận heartbeat từ B trong thời gian cấu hình, nó chuyển B sang trạng thái suspected.

Một quy trình thận trọng có thể diễn ra như sau:

1. A không nhận heartbeat từ B trước deadline và ghi nhận nghi ngờ.
2. A gửi probe bổ sung hoặc hỏi một nút khác xem họ có liên lạc được với B không.
3. Nếu C vẫn nhận heartbeat từ B, hệ thống xem xét khả năng lỗi đường mạng riêng giữa A và B.
4. Nếu nhiều nút cùng không liên lạc được với B, mức nghi ngờ tăng lên.
5. Membership protocol hoặc bộ điều phối quyết định có loại B khỏi nhóm phục vụ hay không, theo chính sách đã định.
6. Nếu cần bầu leader hoặc chuyển quyền ghi, hệ thống dùng quorum và epoch để ngăn hai leader cùng hoạt động.
7. Nếu B kết nối lại, hệ thống kiểm tra incarnation/epoch và đồng bộ dữ liệu trước khi đưa B trở lại phục vụ.

Quy trình này tách việc **phát hiện dấu hiệu bất thường** khỏi việc **quyết định hành động có ảnh hưởng đến dữ liệu và quyền điều phối**. Tách hai việc giúp hệ thống có cơ hội xác minh thêm trước khi thực hiện hành động khó đảo ngược.

## 12. Những nhầm lẫn thường gặp

- **Timeout không chứng minh tiến trình đã chết.** Nó chỉ cho biết phản hồi chưa đến trước thời hạn.
- **Không nhận heartbeat không đồng nghĩa dịch vụ ứng dụng đã hỏng.** Heartbeat có thể đi qua trong khi chức năng nghiệp vụ lỗi, hoặc heartbeat bị mất trong khi dịch vụ vẫn hoạt động.
- **Tăng số lần probe không loại bỏ hoàn toàn nghi ngờ sai.** Các probe có thể cùng chịu ảnh hưởng của một lỗi mạng hoặc một thành phần trung gian.
- **Retry không bảo đảm yêu cầu chỉ được thực hiện một lần.** Phản hồi có thể bị mất sau khi tác động phụ đã hoàn tất.
- **Timeout ở mỗi tầng không thay thế deadline tổng thể.** Các tầng cần phối hợp ngân sách thời gian của cùng một yêu cầu.
- **Nhiều nút cùng nghi ngờ chưa chắc chứng minh nút đích đã chết.** Các nút có thể cùng nằm sau một đường mạng hoặc hạ tầng bị lỗi.
- **Nghi ngờ sai có thể gây sự cố thứ cấp.** Loại nút nhầm, retry đồng loạt hoặc bầu leader không an toàn có thể làm hệ thống suy giảm nghiêm trọng hơn.

## 13. Tự kiểm tra

1. Timeout chứng minh được điều gì và không chứng minh được điều gì về nút từ xa?
2. Hãy nêu ba nguyên nhân khiến một nút còn sống nhưng không gửi được phản hồi trước timeout.
3. Vì sao timeout ngắn có thể tăng tốc phát hiện lỗi nhưng cũng làm tăng false suspicion?
4. Heartbeat khác health check ở mức ứng dụng như thế nào?
5. Phi accrual failure detector dùng thông tin nào để tăng mức nghi ngờ?
6. Vì sao retry một yêu cầu thanh toán sau timeout có thể tạo giao dịch trùng?
7. Idempotency key, exponential backoff và jitter giải quyết những vấn đề nào?
8. Network partition có thể dẫn đến split brain ra sao, và quorum hoặc fencing token giúp giảm rủi ro như thế nào?
9. Vì sao các dịch vụ trong một chuỗi xử lý nên chia sẻ deadline tổng thể?

Khi trả lời được các câu hỏi này, người học có thể giải thích timeout như một tín hiệu nghi ngờ thay vì bằng chứng tuyệt đối, lựa chọn chính sách phát hiện lỗi phù hợp, nhận diện nguyên nhân nghi ngờ sai và thiết kế retry, membership cùng cơ chế điều phối an toàn hơn trong hệ thống phân tán.
