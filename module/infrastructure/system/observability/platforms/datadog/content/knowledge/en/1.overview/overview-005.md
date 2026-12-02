# Quan hệ giữa Agent, SDK, integration và nền tảng SaaS

Khi triển khai Datadog, câu hỏi “đã cài Datadog chưa?” thường chưa đủ rõ. Một hệ thống có thể đã cài Agent nhưng chưa thu traces ứng dụng; đã thêm SDK nhưng cấu hình sai nơi gửi; hoặc đã kết nối tài khoản cloud nhưng chưa có log của dịch vụ nghiệp vụ.

Để cấu hình và xử lý lỗi đúng, cần phân biệt bốn thành phần: **SDK tạo hoặc ghi nhận tín hiệu trong ứng dụng**, **Agent thu thập và chuyển tiếp tín hiệu trong môi trường chạy**, **integration kết nối với một công nghệ hoặc dịch vụ cụ thể**, còn **nền tảng SaaS tiếp nhận, xử lý và cung cấp khả năng phân tích**. Đây là các vai trò có liên hệ với nhau, không phải bốn tên gọi của cùng một phần mềm.

Bài học này trình bày cách phối hợp bốn thành phần để quan sát hạ tầng và ứng dụng bằng metrics, logs và APM traces, đồng thời xác định nơi cấu hình tag, xử lý lỗi thu thập và kiểm soát lượng dữ liệu.

## 1. Bốn câu hỏi để nhận diện đúng thành phần

Với bất kỳ đường dữ liệu nào, hãy hỏi:

1. **Ai tạo hoặc ghi nhận dữ liệu?**
2. **Ai đọc, nhận và chuyển tiếp dữ liệu?**
3. **Ai hiểu cách lấy dữ liệu từ công nghệ nguồn?**
4. **Ai xử lý, lưu và cho phép người dùng phân tích?**

Các câu trả lời tương ứng thường là ứng dụng và SDK, Agent hoặc bộ thu thập, integration, và Datadog SaaS. Tuy nhiên, không phải mọi tuyến dữ liệu đều cần có cả bốn thành phần.

| Thành phần | Vai trò chính | Vị trí thường gặp | Ví dụ về trách nhiệm |
|---|---|---|---|
| SDK hoặc thư viện instrumentation | Ghi nhận hành vi ứng dụng và tạo dữ liệu theo cơ chế của thư viện | Trong tiến trình ứng dụng | Tạo span, ghi nhận phép đo nghiệp vụ, truyền ngữ cảnh trace |
| Datadog Agent | Thu dữ liệu ở môi trường chạy và nhận telemetry theo cấu hình | Máy chủ, node hoặc mô hình triển khai phù hợp | Thu metrics host, đọc log được cấu hình, nhận traces từ ứng dụng |
| Integration | Kết nối hoặc bổ sung hiểu biết về một công nghệ cụ thể | Có thể gắn với Agent, dịch vụ cloud hoặc nền tảng | Đọc tín hiệu PostgreSQL, kết nối tài khoản cloud, cung cấp nội dung quan sát liên quan |
| Datadog SaaS | Tiếp nhận và cung cấp khả năng xử lý, phân tích, cảnh báo | Dịch vụ Datadog ngoài môi trường ứng dụng | Tìm logs, xem traces, xây dựng dashboard, đánh giá monitor |

Bảng này mô tả trách nhiệm, không khẳng định rằng mỗi thành phần luôn là một tiến trình riêng. Ví dụ, một integration chạy dưới Agent có thể được cấu hình và thực thi ngay trong môi trường của Agent.

## 2. SDK: đưa ý nghĩa ứng dụng vào dữ liệu

### 2.1. SDK làm việc gần mã ứng dụng

SDK là một bộ công cụ dành cho nhà phát triển. Trong quan sát ứng dụng, thuật ngữ này có thể chỉ thư viện tracing, thư viện ghi nhận metrics hoặc thư viện dành cho một nguồn dữ liệu cụ thể.

Không nên hiểu rằng có một SDK duy nhất mà khi cài vào sẽ tự cung cấp mọi loại telemetry. Chức năng và cách cấu hình phụ thuộc ngôn ngữ, runtime và loại dữ liệu cần thu.

Một thư viện tracing có thể:

- Ghi nhận một yêu cầu đi vào framework.
- Tạo span cho cuộc gọi HTTP hoặc truy vấn cơ sở dữ liệu được hỗ trợ.
- Cho phép tạo span thủ công quanh một thao tác nghiệp vụ.
- Truyền hoặc nhận ngữ cảnh trace tại ranh giới giữa các thành phần.

Một thư viện metrics có thể ghi nhận số lần thanh toán thất bại hoặc thời gian xử lý một công việc. Logger của ứng dụng có thể phát logs dưới dạng văn bản hoặc JSON; việc đọc và chuyển logs ra ngoài thường là một phần cấu hình khác.

### 2.2. SDK không thay ứng dụng quyết định ý nghĩa nghiệp vụ

Instrumentation tự động có thể phát hiện cuộc gọi HTTP hoặc SQL, nhưng không nhất thiết biết giao dịch đó là “đăng ký khóa học” hay “gia hạn gói dịch vụ”.

Ví dụ, ứng dụng có luồng:

```text
Nhận yêu cầu đăng ký
  -> Kiểm tra điều kiện học viên
  -> Kiểm tra chỗ trống
  -> Ghi đăng ký
  -> Phát sự kiện
```

Tracing tự động có thể hiển thị các cuộc gọi dữ liệu và HTTP bên trong. Để người vận hành thấy ranh giới “kiểm tra điều kiện học viên”, nhà phát triển có thể cần bổ sung một span nghiệp vụ có tên ổn định, nếu thông tin đó có ích cho điều tra.

Tên span nên mô tả loại thao tác. Không dùng mã học viên hoặc mã đăng ký riêng lẻ làm tên thao tác, vì điều đó vừa làm dữ liệu khó nhóm vừa có thể đưa dữ liệu không cần thiết vào hệ thống quan sát.

### 2.3. SDK là một phần của ứng dụng đang chạy

SDK dùng tài nguyên trong tiến trình, tương tác với vòng đời ứng dụng và cần được triển khai cùng phiên bản mã hoặc cấu hình phù hợp.

Vì vậy:

- Cài gói thư viện chưa đủ; phải bảo đảm thư viện được khởi tạo đúng thời điểm và trong đúng tiến trình.
- Cấu hình thư viện ở máy phát triển không tự xuất hiện trong môi trường production.
- Thay đổi cấu hình có thể cần khởi động lại ứng dụng tùy cơ chế sử dụng.
- Cần biết hành vi xuất dữ liệu khi ứng dụng dừng hoặc khi hàng đợi gửi dữ liệu đầy.

Một SDK không phải phần mềm “không có chi phí tài nguyên”. Mức tác động phải được đánh giá phù hợp với ứng dụng và tải thực tế.

## 3. Agent: đầu mối thu thập trong môi trường chạy

### 3.1. Agent nhìn thấy môi trường mà SDK không bao quát hết

Agent hoạt động gần tài nguyên cần quan sát. Nó có thể thu dữ liệu hệ thống, chạy các kiểm tra của integration, đọc nguồn log đã chỉ định và nhận telemetry từ ứng dụng khi được cấu hình.

Agent giúp trả lời những câu hỏi như:

- Máy hoặc node có đang chịu áp lực CPU hay bộ nhớ không?
- Những container nào đang chạy trong phạm vi quan sát?
- Log ở nguồn đã cấu hình có được đọc không?
- Bộ thu thập có nhận dữ liệu ứng dụng và gửi ra ngoài thành công không?

SDK nằm trong một dịch vụ cụ thể nên không tự thay thế góc nhìn này. Ngược lại, Agent không thể suy ra toàn bộ logic nghiệp vụ chỉ từ tài nguyên của máy chủ.

### 3.2. Agent không tự hiểu mọi ứng dụng

Một máy chủ có Agent khỏe mạnh không đồng nghĩa rằng APM của ứng dụng đã hoạt động.

Để có traces theo tuyến ứng dụng gửi qua Agent, cần ít nhất các điều kiện phù hợp:

1. Ứng dụng có instrumentation hoạt động.
2. Thư viện tracing xuất được dữ liệu đến địa chỉ nhận đã cấu hình.
3. Agent có thành phần nhận tương ứng hoạt động và có thể tiếp cận từ ứng dụng.
4. Agent chuyển dữ liệu đến đúng đích tiếp nhận của Datadog.
5. Dữ liệu được tìm bằng đúng ngữ cảnh và khoảng thời gian.

Nếu ứng dụng chạy trong container, “localhost” từ bên trong container không mặc định là node hoặc container Agent. Địa chỉ kết nối phải phù hợp với mô hình mạng thực tế.

### 3.3. Agent cũng cần giới hạn và quyền truy cập

Agent cần quyền vừa đủ để đọc những nguồn được cho phép. Chẳng hạn, thu log từ tệp yêu cầu đường dẫn đúng và quyền đọc phù hợp. Thu dữ liệu từ một dịch vụ cục bộ có thể cần thông tin xác thực hoặc quyền truy vấn riêng.

Mức quyền cần thiết phụ thuộc loại thu thập. Không nên cấp toàn bộ quyền quản trị chỉ để xử lý một lỗi đọc log.

Agent cũng cần tài nguyên để phân tích và gửi dữ liệu. Khi lượng log tăng đột biến, bộ thu thập có thể trở thành điểm chịu áp lực dù ứng dụng vẫn còn tài nguyên. Vì thế, nên theo dõi cả sức khỏe và giới hạn của đường thu thập.

## 4. Integration: kết nối theo công nghệ, không phải một tuyến cố định

### 4.1. Integration gắn với Agent

Với một số công nghệ, integration hướng dẫn Agent lấy dữ liệu từ nguồn: truy cập một endpoint metrics, truy vấn trạng thái hoặc đọc thông tin qua cơ chế được công nghệ đó cung cấp.

Ví dụ khái niệm:

```text
PostgreSQL
  -> cơ chế đọc tín hiệu được cấp quyền
  -> integration chạy cùng Agent
  -> dữ liệu quan sát gửi đến Datadog
```

Integration có thể cần:

- Địa chỉ hoặc tên dịch vụ nguồn.
- Thông tin xác thực có phạm vi phù hợp.
- Tùy chọn về dữ liệu cần thu.
- Tag để gắn tín hiệu với môi trường và chủ sở hữu.

Đây là cấu hình cho việc quan sát dịch vụ nguồn. Nó khác với việc instrument mã ứng dụng đang gọi PostgreSQL.

### 4.2. Integration với dịch vụ cloud

Không phải integration nào cũng chạy qua một Agent trên máy chủ của người dùng. Một tích hợp cloud có thể sử dụng quyền đọc được cấp cho Datadog để lấy dữ liệu từ giao diện của nhà cung cấp, hoặc sử dụng một tuyến chuyển tiếp do kiến trúc triển khai quy định.

Ví dụ khái niệm:

```text
Dịch vụ được quản lý
  -> cơ chế giám sát của nhà cung cấp
  -> tích hợp cloud
  -> Datadog SaaS
```

Trong tuyến này, người dùng không nhất thiết cài Agent vào máy chủ của dịch vụ được quản lý. Tuy nhiên, vẫn phải cấu hình kết nối, quyền truy cập và phạm vi tài nguyên đúng.

### 4.3. Integration còn có thể cung cấp nội dung quan sát

Một integration có thể đi kèm ánh xạ dữ liệu, dashboard hoặc những cấu phần khác giúp sử dụng tín hiệu. Phạm vi cụ thể khác nhau giữa các integration.

Không nên suy ra rằng:

- Bật một integration sẽ tự thu mọi metrics, logs và traces của công nghệ đó.
- Có dashboard nghĩa là đã có dữ liệu.
- Nhìn thấy tên tài nguyên nghĩa là đã quan sát đủ hiệu năng bên trong.
- Tích hợp cloud có thể thay thế instrumentation của ứng dụng.

Dashboard chỉ có thể hiển thị những dữ liệu thực sự đi qua tuyến thu thập đã thiết lập.

## 5. Nền tảng SaaS: nơi dữ liệu được đưa vào bối cảnh vận hành

SaaS là phần dịch vụ Datadog mà tổ chức sử dụng để làm việc với telemetry sau khi dữ liệu được tiếp nhận.

Các chức năng ở lớp này bao gồm tìm và phân tích dữ liệu, liên kết các tín hiệu có ngữ cảnh phù hợp, xây dựng dashboard và đánh giá điều kiện cảnh báo. Các khả năng cụ thể còn phụ thuộc sản phẩm được sử dụng và cấu hình của tổ chức.

SaaS không tự nhìn xuyên vào mạng riêng nếu chưa có tuyến lấy dữ liệu và quyền truy cập thích hợp. Nó cũng không thể khôi phục một trường thông tin mà ứng dụng chưa bao giờ phát ra.

Ví dụ:

- Không thể tìm nội dung lỗi chi tiết nếu ứng dụng không ghi log đó và không có nguồn dữ liệu khác chứa thông tin tương đương.
- Không thể phân tích một span chưa được tạo hoặc đã bị loại trước khi gửi.
- Không thể phân nhóm theo phiên bản triển khai nếu dữ liệu liên quan không có ngữ cảnh phiên bản cần thiết.

Do đó, chất lượng dashboard bắt đầu từ nguồn phát và tuyến thu thập, không chỉ từ cách sắp xếp biểu đồ.

## 6. Bốn đường dữ liệu thường gặp

```mermaid
flowchart LR
    APP[Ứng dụng và tracing SDK] -->|traces| AGENT[Datadog Agent]
    HOST[Máy chủ hoặc node] -->|metrics hệ thống| AGENT
    APPLOG[Log của ứng dụng] -->|nguồn log đã cấu hình| AGENT
    DB[Cơ sở dữ liệu] -->|tín hiệu qua integration| AGENT
    AGENT -->|telemetry| SAAS[Datadog SaaS]
    CLOUD[Dịch vụ cloud được quản lý] -->|tích hợp cloud| SAAS
    SAAS --> USE[Điều tra, dashboard và cảnh báo]
```

Đây là một nhóm tuyến minh họa, không phải sơ đồ bắt buộc cho mọi môi trường. Một số nguồn sử dụng bộ thu thập hoặc cơ chế gửi khác phù hợp với nền tảng chạy.

### Tuyến A: metrics hạ tầng

```text
Tài nguyên máy hoặc node -> Agent -> Datadog SaaS
```

Không cần thêm SDK vào từng ứng dụng chỉ để thu một số tín hiệu cơ bản của máy chủ. Tuy vậy, các metrics nghiệp vụ như số đăng ký bị từ chối cần nguồn phát hiểu nghiệp vụ; Agent không tự suy ra chúng từ CPU.

### Tuyến B: APM traces của ứng dụng

```text
Yêu cầu -> ứng dụng có instrumentation -> Agent -> Datadog SaaS
```

SDK ghi nhận thao tác và quan hệ span. Agent nhận và chuyển tiếp theo cấu hình. SaaS cung cấp nơi phân tích trace và liên hệ với những tín hiệu khác.

Tuyến này cần kiểm tra cả cấu hình trong ứng dụng và cấu hình ngoài ứng dụng. Một phía hoạt động không chứng minh phía còn lại đã sẵn sàng.

### Tuyến C: logs ứng dụng

```text
Ứng dụng ghi log -> nguồn log -> Agent hoặc tuyến chuyển tiếp -> Datadog SaaS
```

Việc ứng dụng có tracing SDK không mặc định khiến mọi log tự được thu. Ngược lại, có log trong SaaS không chứng minh APM đã hoạt động.

Muốn liên kết logs với traces, cần đưa thông tin tương quan phù hợp vào log và giữ thông tin đó qua tuyến xử lý. Đây là một cấu hình bổ sung, không chỉ là đặt hai biểu đồ cạnh nhau.

### Tuyến D: metrics của dịch vụ được quản lý

```text
Dịch vụ được quản lý -> tích hợp với nhà cung cấp -> Datadog SaaS
```

Dữ liệu từ tuyến này trả lời câu hỏi về trạng thái dịch vụ phụ thuộc. Traces trong ứng dụng lại cho biết cuộc gọi đến dịch vụ đó đã diễn ra thế nào từ phía ứng dụng. Hai góc nhìn bổ sung cho nhau.

## 7. Phân biệt bằng một tình huống cụ thể

Một dịch vụ `enrollment-api` nhận yêu cầu đăng ký khóa học và truy vấn cơ sở dữ liệu. Người dùng phản ánh thời gian phản hồi tăng.

### Chỉ có Agent và metrics host

Nhóm vận hành thấy CPU và bộ nhớ của máy. Nếu hai giá trị này bình thường, chưa thể kết luận ứng dụng không có vấn đề.

Có thể ứng dụng đang chờ lấy kết nối cơ sở dữ liệu, gọi dịch vụ bên ngoài chậm hoặc giữ khóa trong tiến trình. Các hiện tượng này không nhất thiết làm CPU tăng rõ rệt.

### Có thêm integration của cơ sở dữ liệu

Nhóm vận hành nhìn được một số trạng thái của cơ sở dữ liệu theo cấu hình integration. Điều này hỗ trợ đánh giá liệu dịch vụ dữ liệu có đang chịu áp lực.

Tuy nhiên, metrics của cơ sở dữ liệu chưa tự xác định được yêu cầu HTTP nào bị ảnh hưởng, hoặc thời gian chờ xảy ra trước hay sau khi truy vấn thực sự bắt đầu.

### Có thêm tracing SDK trong ứng dụng

Trace cho thấy đường đi của một yêu cầu được thu và bước nào chiếm thời gian. Nếu một span nghiệp vụ hoặc span truy vấn thể hiện rõ phần chậm, nhóm có thể khoanh vùng điều tra tốt hơn.

Trace vẫn chịu giới hạn của instrumentation và dữ liệu được thu. Một khoảng trống trong trace có thể là thao tác chưa được instrument, không phải bằng chứng rằng không có công việc nào diễn ra.

### Có logs và ngữ cảnh liên kết

Logs ghi thông báo rằng ứng dụng hết kết nối khả dụng trong pool. Nếu log mang ngữ cảnh phù hợp, người điều tra có thể chuyển từ yêu cầu chậm sang thông báo liên quan.

SaaS là nơi nhóm tập hợp những bằng chứng này. Nhưng từng bằng chứng vẫn do những thành phần khác nhau tạo và đưa đến.

## 8. Nơi cấu hình danh tính và tag

Một vấn đề phổ biến là mỗi thành phần biết một phần ngữ cảnh:

- SDK biết tên dịch vụ và phiên bản ứng dụng.
- Agent biết thông tin host, container hoặc node trong phạm vi thu thập.
- Integration biết danh tính tài nguyên nguồn.
- SaaS dùng ngữ cảnh nhận được để hỗ trợ tìm kiếm và đối chiếu.

Cần thiết kế cách các thông tin này hội tụ mà không mâu thuẫn.

| Ngữ cảnh | Nguồn cấu hình thường phù hợp | Mục đích |
|---|---|---|
| Tên dịch vụ | Cấu hình ứng dụng và instrumentation | Nhận diện ranh giới ứng dụng |
| Môi trường | Cấu hình triển khai nhất quán | Phân biệt production, staging và môi trường khác |
| Phiên bản | Quy trình phát hành ứng dụng | So sánh trước và sau triển khai |
| Host hoặc node | Agent và metadata hạ tầng | Điều tra tài nguyên cụ thể |
| Tài nguyên dịch vụ được quản lý | Integration và metadata nhà cung cấp | Nối tín hiệu với đúng tài nguyên |
| Chủ sở hữu | Quy ước tổ chức và cấu hình tương ứng | Phân công vận hành và quản lý dữ liệu |

Trong Datadog, `env`, `service` và `version` là những tag quan trọng để thống nhất nhận diện dịch vụ. Việc khai báo chúng ở một nguồn không có nghĩa tất cả nguồn khác tự động nhận cùng giá trị.

Ví dụ, SDK gắn dịch vụ là `enrollment-api` nhưng cấu hình log gắn thành `course-registration`. Cả hai có thể vẫn gửi dữ liệu thành công, song người dùng khó tìm đủ dữ liệu khi lọc theo một tên dịch vụ.

Cần thống nhất quy ước trước, rồi kiểm tra trên dữ liệu thực tế của từng tín hiệu.

## 9. Ranh giới trách nhiệm và cách phối hợp

Trong một tổ chức, bốn thành phần có thể thuộc nhiều nhóm:

| Nhóm | Trách nhiệm điển hình |
|---|---|
| Nhóm phát triển | Instrumentation, log có cấu trúc, ngữ cảnh nghiệp vụ, truyền trace context |
| Nhóm nền tảng | Triển khai Agent, cấu hình mạng và tài nguyên cho bộ thu thập |
| Nhóm quản trị dịch vụ hoặc cloud | Quyền của integration, phạm vi tài khoản và tài nguyên |
| Nhóm vận hành hoặc chủ dịch vụ | Dashboard, monitor, runbook và tiêu chí phản ứng |
| Nhóm phụ trách dữ liệu quan sát | Quy ước tag, giới hạn thu thập, quyền truy cập và chính sách lưu giữ |

Đây là cách phân công minh họa, không bắt buộc mỗi dòng phải là một nhóm riêng. Trong một nhóm nhỏ, một người có thể đảm nhiệm nhiều vai trò.

Điều cần tránh là khoảng trống trách nhiệm. Nếu “không thấy traces”, phải xác định ai kiểm tra SDK, ai kiểm tra kết nối đến Agent và ai xác minh dữ liệu ở SaaS. Cài đặt thành công từng thành phần riêng lẻ chưa chứng minh tuyến dữ liệu hoạt động từ đầu đến cuối.

Một hợp đồng vận hành hữu ích cho một tuyến telemetry nên ghi rõ nguồn phát, đích gửi, ngữ cảnh bắt buộc, chủ sở hữu và cách phát hiện mất tín hiệu.

## 10. Chẩn đoán lỗi theo từng ranh giới

### 10.1. Có metrics host nhưng không có traces

Điều đã biết: ít nhất một phần đường Agent đến SaaS đang đưa được dữ liệu host vào hệ thống.

Điều chưa biết: ứng dụng có tạo traces không, có gửi được đến Agent không và dữ liệu có mang đúng ngữ cảnh không.

Hướng kiểm tra:

1. Xác nhận đúng tiến trình ứng dụng đã có instrumentation.
2. Kiểm tra cấu hình khởi tạo và trạng thái thư viện.
3. Kiểm tra đích mà thư viện gửi traces đến.
4. Kiểm tra khả năng kết nối từ môi trường ứng dụng.
5. Kiểm tra thành phần nhận của Agent và thông báo lỗi liên quan.
6. Kiểm tra bộ lọc thời gian, tên dịch vụ và môi trường ở nơi phân tích.

Không cần bắt đầu bằng việc cài lại toàn bộ Agent nếu chưa xác định được ranh giới hỏng.

### 10.2. Có traces nhưng không tìm thấy log liên quan

Có thể đường thu log chưa được thiết lập, nguồn log không được đọc, hoặc log thiếu thông tin tương quan.

Cần tách hai câu hỏi:

- Log đã xuất hiện trong Datadog chưa?
- Nếu có, nó có mang đúng ngữ cảnh để nối với trace không?

Nếu không có log nào từ ứng dụng, kiểm tra đường thu trước. Nếu có log nhưng không liên kết, xem cấu trúc và thông tin tương quan trong log.

Không phải log nào cũng cần hoặc có thể gắn với trace. Log của công việc nền ngoài một ngữ cảnh xử lý cụ thể có thể đứng độc lập.

### 10.3. Integration đã bật nhưng dashboard trống

“Đã bật” là trạng thái cấu hình, không phải bằng chứng dữ liệu đã được lấy.

Kiểm tra theo thứ tự phù hợp:

- Tài nguyên nguồn có thực sự nằm trong phạm vi được chọn không?
- Cơ chế tích hợp có quyền đọc cần thiết không?
- Nguồn có phát loại dữ liệu được mong đợi không?
- Có thông báo lỗi xác thực hoặc truy cập không?
- Tag và bộ lọc của dashboard có khớp dữ liệu không?
- Khoảng thời gian được chọn có phù hợp với nguồn phát không?

Không tự mở rộng quyền đến toàn bộ tài khoản cloud để thử khắc phục khi chưa hiểu quyền còn thiếu.

### 10.4. Chỉ một môi trường không có dữ liệu

So sánh cấu hình thực tế của môi trường đó với một môi trường hoạt động, tập trung vào các ranh giới:

- Gói thư viện và cách khởi chạy ứng dụng.
- Tên dịch vụ, môi trường và phiên bản.
- Địa chỉ bộ thu thập.
- Chính sách mạng.
- Thông tin xác thực và đích tiếp nhận.
- Nguồn log và quyền truy cập.

Sự khác nhau về môi trường là một đầu mối để điều tra, không phải lý do sao chép toàn bộ bí mật hay cấp quyền rộng hơn.

## 11. Chi phí và dữ liệu cần được kiểm soát ở nhiều lớp

Mỗi thành phần có một cơ hội khác nhau để điều chỉnh dữ liệu:

| Lớp | Quyết định điển hình | Tác động cần cân nhắc |
|---|---|---|
| Ứng dụng và SDK | Ghi gì, mức log nào, tạo span nào, lấy mẫu theo cơ chế hỗ trợ | Tài nguyên ứng dụng và mức chi tiết điều tra |
| Agent hoặc bộ thu thập | Nguồn nào được đọc, dữ liệu nào được lọc theo cấu hình | Tài nguyên thu thập, lưu lượng gửi và dữ liệu còn lại |
| Integration | Tài khoản, tài nguyên, loại dữ liệu được thu | Phạm vi quan sát, quyền truy cập và khối lượng |
| SaaS | Xử lý, tìm kiếm, lưu giữ theo sản phẩm và cấu hình | Khả năng điều tra, quyền truy cập và chi phí sử dụng |

Lọc dữ liệu ở SaaS không tự loại bỏ công việc đã xảy ra tại ứng dụng hoặc băng thông đã dùng để gửi dữ liệu đó. Ngược lại, loại dữ liệu ở nguồn có thể làm mất cơ hội điều tra về sau.

Vì vậy, cần chọn điểm kiểm soát dựa trên mục tiêu:

- Bí mật không cần thiết nên tránh phát sinh trong telemetry ngay từ đầu.
- Log debug có thể chỉ cần bật có giới hạn cho một đợt điều tra.
- Metrics nên dùng nhãn phục vụ phân nhóm thay vì định danh riêng cho từng yêu cầu.
- Traces cần mức bao phủ phù hợp với nhu cầu quan sát và cơ chế lấy mẫu.
- Integration nên thu đúng tài nguyên cần vận hành, đồng thời có quy trình cập nhật khi kiến trúc thay đổi.

Không nên coi lấy mẫu traces, lọc logs và giới hạn tag metrics là một cơ chế duy nhất. Chúng tác động đến các loại dữ liệu và khả năng điều tra khác nhau.

## 12. Bảo mật tại các kết nối

Mỗi mũi tên trên sơ đồ thu thập là một ranh giới cần kiểm soát.

### Ứng dụng đến Agent

Nếu Agent nhận dữ liệu qua mạng, phải giới hạn phạm vi tiếp cận theo mô hình triển khai. Không mở một đầu nhận ra mạng không cần thiết chỉ vì ứng dụng đang gặp lỗi kết nối.

Nếu ứng dụng và Agent dùng cơ chế giao tiếp cục bộ, cần kiểm tra quyền truy cập tương ứng. “Cùng một máy” không đồng nghĩa mọi tiến trình đều nên được phép sử dụng mọi giao diện.

### Agent hoặc integration đến Datadog

Thông tin xác thực cần được quản lý qua cơ chế bí mật của môi trường, tránh ghi vào mã nguồn hoặc log chẩn đoán. Đích gửi phải đúng với cấu hình tổ chức sử dụng.

Thay đổi thông tin xác thực cần có quy trình cập nhật và kiểm tra tuyến dữ liệu để tránh khoảng trống quan sát.

### Integration đến nguồn dữ liệu

Cần cấp quyền theo dữ liệu thực sự phải đọc. Tài khoản dùng cho quan sát không nên có quyền thay đổi nghiệp vụ chỉ để lấy metrics.

### Người dùng đến SaaS

Quyền xem logs có thể đồng nghĩa quyền xem dữ liệu nhạy cảm xuất hiện trong logs. Cần phân quyền theo trách nhiệm, đồng thời kiểm soát dữ liệu từ nguồn. Chỉ phân quyền ở màn hình không bù được một quy trình phát log quá rộng.

## 13. Bài tập: thiết kế một tuyến thu thập hoàn chỉnh

### Bối cảnh

Một hệ thống có:

- `enrollment-api` chạy trong container.
- Một cơ sở dữ liệu PostgreSQL do đội nền tảng quản lý.
- Log ứng dụng được ghi ra nguồn log của môi trường container.
- Nhu cầu xem độ trễ API, điều tra lỗi và theo dõi trạng thái hạ tầng.

### Yêu cầu 1: Gắn vai trò cho từng thành phần

Viết một bảng gồm bốn dòng SDK, Agent, integration và SaaS. Với mỗi dòng, ghi thành phần sẽ tạo, nhận hoặc xử lý dữ liệu gì.

Một phương án hợp lý có thể là:

| Vai trò | Phương án minh họa |
|---|---|
| SDK | Instrument API để ghi nhận request và các cuộc gọi được hỗ trợ; bổ sung span nghiệp vụ khi cần |
| Agent | Thu metrics môi trường container, nhận traces, đọc log theo cấu hình |
| Integration | Thu tín hiệu PostgreSQL bằng cơ chế và quyền phù hợp |
| SaaS | Đối chiếu metrics, logs, traces; xây dashboard và monitor |

Phương án cần phù hợp môi trường thực tế. Không dùng bảng minh họa như một cấu hình có thể sao chép nguyên xi.

### Yêu cầu 2: Vẽ các đường dữ liệu riêng

Vẽ ít nhất ba tuyến: traces ứng dụng, logs ứng dụng và tín hiệu cơ sở dữ liệu. Ghi nguồn, thành phần trung gian và đích.

Giải thích tuyến nào không cần SDK trong ứng dụng và tuyến nào cần instrumentation ứng dụng.

### Yêu cầu 3: Chọn ngữ cảnh chung

Thống nhất tên dịch vụ, môi trường, phiên bản và chủ sở hữu. Chỉ ra nơi mỗi giá trị được cấu hình và cách xác nhận trên dữ liệu nhận được.

Giải thích vì sao mã đăng ký của từng học viên không phù hợp làm tag cho một metric tổng hợp về số yêu cầu.

### Yêu cầu 4: Mô tả kiểm chứng

Tạo một yêu cầu thử có kiểm soát và xác nhận:

1. Ứng dụng thực sự xử lý yêu cầu.
2. Tín hiệu mong đợi được tạo tại nguồn.
3. Bộ thu thập nhận được dữ liệu nếu tuyến có bộ thu thập.
4. Dữ liệu xuất hiện ở đích với tên dịch vụ và môi trường đúng.
5. Các tín hiệu được liên kết khi có đầy đủ ngữ cảnh tương quan.

Việc nhìn thấy một điểm CPU không thay thế cho kiểm chứng traces hoặc logs.

### Yêu cầu 5: Xử lý một sự cố giả định

Giả sử có metrics node nhưng không có traces API. Liệt kê các ranh giới cần kiểm tra và bằng chứng cần lấy ở từng ranh giới.

Câu trả lời tốt cần tận dụng điều đã biết, đồng thời không suy ra quá mức: tuyến metrics hoạt động chỉ chứng minh tuyến đó hoạt động, chưa chứng minh SDK tạo và gửi traces thành công.

## 14. Tự kiểm tra kiến thức

1. Vì sao cài Agent không đồng nghĩa ứng dụng đã có APM?
2. Một integration cloud có bắt buộc chạy qua Agent trên máy chủ của bạn không?
3. SDK tracing và logger ứng dụng khác nhau ở trách nhiệm nào?
4. Nếu log đã đến SaaS nhưng không liên kết được với trace, cần kiểm tra điều gì?
5. Vì sao dashboard được cài sẵn vẫn có thể không có dữ liệu?
6. Thông tin phiên bản ứng dụng và danh tính node thường đến từ những lớp nào?
7. Nếu loại log ở SaaS, tài nguyên đã dùng để phát và gửi log có tự được thu hồi không?
8. Đối với một lỗi “không thấy dữ liệu”, làm thế nào xác định ranh giới đầu tiên cần điều tra?

Khi đọc một sơ đồ Datadog, hãy luôn xác định nguồn phát, bộ thu thập, cơ chế tích hợp và nơi phân tích. Làm rõ bốn vai trò này giúp triển khai đúng thành phần, tìm lỗi theo bằng chứng và kiểm soát dữ liệu từ nơi nó được tạo ra.