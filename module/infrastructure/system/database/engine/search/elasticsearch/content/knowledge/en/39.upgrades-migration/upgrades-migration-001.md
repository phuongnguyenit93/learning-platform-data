# Đọc release notes, breaking changes và deprecation

Trước mỗi lần nâng cấp Elasticsearch, cần xác định phiên bản đích thay đổi điều gì, những hành vi nào có thể làm ứng dụng hoặc cluster ngừng hoạt động, và các tính năng nào đang dùng sẽ bị loại bỏ trong tương lai. Release notes cho biết thay đổi theo từng phiên bản; breaking changes mô tả những thay đổi có thể cần hành động từ phía người vận hành hoặc ứng dụng; deprecation cảnh báo một tính năng vẫn còn hoạt động nhưng đã có lộ trình thay thế hoặc loại bỏ.

Đọc ba nguồn thông tin này có hệ thống giúp lập kế hoạch nâng cấp, tạo kiểm thử hồi quy đúng trọng tâm và tránh phát hiện vấn đề lần đầu trên production.

## Mục tiêu

Sau bài học, bạn có thể:

- Tìm đúng release notes và tài liệu migration cho đường nâng cấp đang dự kiến.
- Phân biệt feature, bug fix, breaking change, deprecation và removal.
- Đánh giá một thay đổi dựa trên API, cấu hình, dữ liệu, truy vấn, plugin và client mà hệ thống thực sự sử dụng.
- Thu thập cảnh báo deprecation từ cluster và ứng dụng, rồi chuyển chúng thành công việc migration có thể kiểm chứng.
- Lập bảng tác động và checklist trước khi nâng cấp Elasticsearch.

## 1. Vì sao phải đọc release notes trước khi nâng cấp?

Một cluster Elasticsearch có thể phục vụ nhiều thành phần cùng lúc: ứng dụng ghi và tìm kiếm dữ liệu, ingest pipeline, index template, plugin, công cụ vận hành, snapshot repository và các client như Java API Client hoặc Spring Data Elasticsearch. Một thay đổi nhỏ ở một thành phần có thể ảnh hưởng đến toàn bộ luồng dữ liệu.

Ví dụ, API vẫn trả về HTTP 200 sau khi nâng cấp nhưng một tham số truy vấn đã đổi mặc định. Ứng dụng không lỗi kết nối, tuy nhiên thứ tự kết quả hoặc số lượng document trả về thay đổi. Một trường hợp khác là plugin không tương thích với phiên bản node mới khiến node không khởi động. Các tình huống này khó phát hiện nếu chỉ kiểm tra cluster có chuyển sang trạng thái green hay không.

Release notes là bản ghi thay đổi của một phiên bản. Chúng giúp trả lời:

- Phiên bản này bổ sung, sửa hoặc thay đổi điều gì?
- Có API, setting, định dạng dữ liệu hoặc hành vi nào bị thay đổi không?
- Có cảnh báo deprecation nào cần xử lý trước một lần nâng cấp lớn hơn không?
- Có điều kiện tương thích nào liên quan đến plugin, client, Kibana hoặc các thành phần Elastic Stack khác không?

Release notes không thay thế hướng dẫn nâng cấp. Khi release notes chỉ ra thay đổi ảnh hưởng đến migration, hãy mở tài liệu breaking changes, migration guide và tài liệu của thành phần liên quan để xác định quy trình được hỗ trợ.

## 2. Phân biệt các loại thay đổi

| Loại thay đổi | Ý nghĩa | Cách đánh giá |
| --- | --- | --- |
| Feature | Khả năng mới được bổ sung | Xác định có giúp hệ thống hay cần cấu hình thêm không |
| Enhancement | Cải thiện khả năng hoặc hiệu năng hiện có | Kiểm tra ảnh hưởng đến tài nguyên, kết quả và cách vận hành |
| Bug fix | Sửa hành vi sai đã được xác định | Kiểm tra xem hệ thống có đang phụ thuộc vào hành vi cũ hay không |
| Security fix | Sửa lỗ hổng hoặc tăng cường bảo mật | Xác định mức độ ưu tiên và yêu cầu cấu hình bảo mật mới |
| Breaking change | Thay đổi có thể làm API, cấu hình, dữ liệu hoặc hành vi hiện tại không còn tương thích | Tìm thành phần đang sử dụng và xác định hành động bắt buộc |
| Deprecation | Tính năng vẫn còn dùng được nhưng đã bị đánh dấu không nên tiếp tục sử dụng | Tìm nơi sử dụng, thay thế và hoàn tất migration trước thời điểm bị loại bỏ |
| Removal | Tính năng hoặc hành vi đã bị loại bỏ | Xác nhận hệ thống không còn phụ thuộc trước khi nâng cấp |

Deprecation và removal là hai trạng thái khác nhau. Một API được đánh dấu deprecated vẫn có thể hoạt động trong phiên bản hiện tại, nhưng có thể phát cảnh báo và bị loại bỏ trong phiên bản sau. Khi tính năng đã bị removed, việc tiếp tục gửi request hoặc giữ cấu hình cũ có thể dẫn đến lỗi.

Breaking change và deprecation cũng không đồng nghĩa. Một thay đổi có thể là breaking change ngay trong phiên bản giới thiệu nó. Một deprecation có thể chưa làm hệ thống hỏng ở phiên bản hiện tại nhưng tạo ra công việc bắt buộc cho lần nâng cấp kế tiếp.

Không nên suy luận mức độ an toàn chỉ từ số phiên bản major, minor hoặc patch. Quy tắc tương thích và nội dung thay đổi cụ thể của từng phiên bản mới là căn cứ quyết định. Hãy kiểm tra release notes và upgrade path chính thức cho đúng cặp phiên bản nguồn và đích.

## 3. Xác định phạm vi nâng cấp

Trước khi đọc release notes, hãy ghi lại phiên bản nguồn, phiên bản đích và các thành phần đang tham gia vào hệ thống. Nếu chưa biết chính xác cluster đang chạy phiên bản nào, có thể truy vấn Elasticsearch bằng REST API:

```http
GET /
GET /_cat/nodes?v
GET /_cluster/health
GET /_nodes/plugins
GET /_cluster/settings?include_defaults=true&flat_settings=true
```

Các request trên lần lượt giúp kiểm tra phiên bản cluster, phiên bản từng node, sức khỏe cluster, plugin đã cài và cấu hình cluster cùng giá trị mặc định. Cần lưu kết quả vào hồ sơ nâng cấp để đối chiếu sau khi thay đổi.

Lập danh sách những thành phần có thể chịu ảnh hưởng:

- Elasticsearch node, node role, plugin và extension tự phát triển.
- Kibana, Logstash, Beats, Elastic Agent và các thành phần Elastic Stack đang kết nối.
- Java API Client, Spring Data Elasticsearch hoặc client REST được ứng dụng sử dụng.
- Index template, component template, mapping, analyzer, ingest pipeline và script.
- Query DSL, aggregation, bulk indexing, scroll hoặc point-in-time search.
- Cấu hình bảo mật, TLS, authentication, authorization và snapshot repository.
- Công cụ triển khai, giám sát, backup, restore và các script quản trị.

Ghi lại cả những hành vi mà ứng dụng phụ thuộc vào nhưng không được thể hiện trong cấu hình. Chẳng hạn, một service có thể gọi API trực tiếp bằng HTTP dù phần lớn thao tác khác đi qua thư viện Java. Nếu chỉ kiểm kê dependency trong build file, API call trực tiếp có thể bị bỏ sót.

## 4. Cách đọc release notes theo một quy trình nhất quán

### Bước 1: Xác nhận upgrade path

Đối chiếu phiên bản nguồn và đích với tài liệu nâng cấp chính thức. Một số đường nâng cấp yêu cầu đi qua phiên bản trung gian hoặc hoàn tất một bước chuẩn bị trước khi chuyển major version. Không tự giả định có thể nâng cấp trực tiếp chỉ vì hai phiên bản có thể giao tiếp trong một số tình huống.

Nếu nâng cấp qua nhiều phiên bản, hãy đọc release notes của các phiên bản nằm giữa nguồn và đích, đặc biệt là các phiên bản minor và major. Một thay đổi được giới thiệu ở phiên bản trung gian có thể trở thành removal ở phiên bản đích.

### Bước 2: Đọc release notes của từng phiên bản

Tập trung vào các mục sau:

1. Breaking changes: xác định thay đổi có thể yêu cầu sửa ứng dụng, cấu hình hoặc dữ liệu.
2. Deprecations: tìm những tính năng hệ thống đang dùng và thời điểm chúng có thể bị loại bỏ.
3. Security: kiểm tra thay đổi liên quan đến TLS, authentication, authorization và quyền truy cập.
4. Bug fixes: xem các lỗi đã được sửa có liên quan đến truy vấn, indexing, replication hoặc vận hành không.
5. Features và enhancements: xác định thay đổi mặc định, yêu cầu tài nguyên hoặc cơ hội thay thế giải pháp cũ.
6. Known issues và upgrade notes: ghi lại giới hạn đã biết, điều kiện tiên quyết và thao tác sau nâng cấp.

Đừng chỉ đọc tiêu đề. Mở chi tiết của từng mục có khả năng liên quan để biết phạm vi ảnh hưởng, phiên bản bắt đầu thay đổi, điều kiện kích hoạt và cách thay thế.

### Bước 3: Đối chiếu với cách hệ thống đang sử dụng Elasticsearch

Với mỗi mục đáng chú ý, hãy trả lời bốn câu hỏi:

- Hệ thống có sử dụng API, setting, loại dữ liệu hoặc hành vi này không?
- Việc sử dụng nằm ở ứng dụng, cluster configuration, index, plugin hay công cụ vận hành?
- Thay đổi chỉ tạo cảnh báo, làm đổi kết quả hay khiến thao tác thất bại?
- Cần thay đổi gì và bằng cách nào để chứng minh thay đổi đã hoàn tất?

Nếu chưa tìm thấy bằng chứng hệ thống có sử dụng tính năng, hãy ghi trạng thái là chưa xác minh. Không đánh dấu an toàn chỉ vì chưa thấy nó trong một file cấu hình.

### Bước 4: Đọc tài liệu migration liên quan

Khi release notes đề cập đến một API, setting hoặc định dạng dữ liệu bị thay đổi, mở tài liệu migration của đúng phiên bản. Tài liệu này thường giải thích điều kiện tương thích, bước chuẩn bị, thao tác chuyển đổi và giới hạn cần biết. Với thay đổi thuộc client hoặc plugin, đọc thêm tài liệu tương thích của thư viện hoặc nhà cung cấp tương ứng.

### Bước 5: Lưu bằng chứng và hành động

Mỗi phát hiện cần có liên kết tới mục release notes hoặc migration guide, thành phần bị ảnh hưởng, mức độ rủi ro, người phụ trách, hành động và kiểm thử xác nhận. Bản ghi này trở thành checklist nâng cấp và là cơ sở review trước khi triển khai.

## 5. Phân tích breaking changes theo lớp

Breaking changes có thể xuất hiện ở nhiều lớp. Khi đọc một mục, hãy phân loại nó để tìm đúng nơi cần kiểm tra.

| Lớp | Nội dung cần rà soát | Dấu hiệu ảnh hưởng |
| --- | --- | --- |
| REST API | Endpoint, HTTP method, request parameter, response field, error code | Request cũ bị từ chối hoặc client parse response sai |
| Cấu hình | Node setting, cluster setting, index setting, giá trị mặc định | Node không khởi động, setting bị từ chối hoặc hành vi thay đổi |
| Mapping và dữ liệu | Field type, index format, mapping parameter, yêu cầu reindex | Index cũ không đáp ứng điều kiện hoặc dữ liệu cần chuyển đổi |
| Query và aggregation | Query DSL, sort, script, analyzer, aggregation | Kết quả, scoring, thứ tự hoặc chi phí truy vấn thay đổi |
| Bảo mật | TLS, authentication, authorization, role và privilege | Kết nối bị từ chối hoặc quyền truy cập thay đổi |
| Plugin và tích hợp | Plugin API, phiên bản plugin, client library, framework | Plugin không tải được hoặc ứng dụng không tương thích |
| Vận hành | Rolling upgrade, snapshot, restore, node role và cluster coordination | Quy trình triển khai hoặc khôi phục không còn hợp lệ |

Một breaking change không nhất thiết làm ứng dụng compile thất bại. Thay đổi mặc định của một setting có thể khiến hệ thống vẫn chạy nhưng tạo ra kết quả tìm kiếm khác, tăng tải hoặc thay đổi hành vi bảo mật. Vì vậy, kiểm thử cần bao gồm cả tính đúng đắn và đặc tính vận hành.

### Đánh giá mức độ tác động

Có thể dùng ba mức để phân loại ban đầu:

- Cao: thao tác hiện tại sẽ thất bại, dữ liệu có nguy cơ không truy cập được, quyền bảo mật thay đổi hoặc cluster không thể khởi động.
- Trung bình: hệ thống vẫn chạy nhưng cần đổi client, cấu hình, query hoặc quy trình; kết quả hoặc hiệu năng có thể thay đổi.
- Thấp: không có thành phần sử dụng trực tiếp hoặc thay đổi không tác động đến cấu hình hiện tại; vẫn cần ghi lại bằng chứng xác minh.

Mức phân loại này giúp ưu tiên công việc, không thay thế đánh giá rủi ro theo môi trường. Một thay đổi nhỏ trong môi trường thử nghiệm có thể trở thành rủi ro cao nếu nó ảnh hưởng đến luồng ghi dữ liệu quan trọng trong production.

## 6. Theo dõi deprecation trước khi nâng cấp

Deprecation là tín hiệu cho biết một API, setting hoặc hành vi đã cũ và nên được thay thế. Việc xử lý sớm giúp chia migration thành các thay đổi nhỏ, có thể kiểm thử riêng, thay vì phải sửa nhiều thành phần cùng lúc khi tính năng bị loại bỏ.

### Nguồn phát hiện deprecation

**Deprecation warning trong HTTP response**

Một số API có thể trả về cảnh báo deprecation trong HTTP response header. Khi kiểm tra request, hãy xem cả header thay vì chỉ đọc body và status code:

```bash
curl -i "$ES_URL/_search"
```

Tìm các header cảnh báo và ghi lại API, tham số hoặc hành vi được nhắc tới. Một request thành công vẫn có thể chứa cảnh báo cần xử lý.

**Deprecation logs**

Elasticsearch có thể ghi các lần sử dụng tính năng deprecated vào deprecation log. Kiểm tra log của các node trong khoảng thời gian có tải thực tế, bao gồm cả batch job, tác vụ định kỳ và luồng quản trị. Một lần quan sát ngắn có thể bỏ sót API chỉ chạy vào cuối ngày hoặc cuối tháng.

**Migration API và Kibana Upgrade Assistant**

Trên các phiên bản hỗ trợ, có thể dùng Migration API để xem các deprecation mà cluster phát hiện:

```http
GET /_migration/deprecations
```

Kibana Upgrade Assistant cũng có thể tổng hợp một số vấn đề cần xử lý trước nâng cấp. Phạm vi kiểm tra và giao diện phụ thuộc phiên bản đang sử dụng; hãy đối chiếu kết quả với release notes và log thực tế.

**Tìm trong mã nguồn và cấu hình ứng dụng**

Cảnh báo runtime chỉ phát hiện đường đi đã được thực thi. Hãy tìm thêm endpoint, tham số, setting và thư viện được khai báo trong source code, file cấu hình, pipeline triển khai và script vận hành. Với ứng dụng Java, kiểm tra cả dependency version lẫn các REST request tự xây dựng.

### Quy trình xử lý một deprecation

1. Thu thập cảnh báo, thời điểm, node hoặc service phát sinh và nội dung API/setting liên quan.
2. Xác định caller bằng request log, trace, source code hoặc lịch chạy tác vụ.
3. Đọc tài liệu deprecation để xác định phương án thay thế và phiên bản dự kiến loại bỏ.
4. Sửa caller hoặc cấu hình; cập nhật client nếu thay đổi thuộc thư viện.
5. Viết kiểm thử chứng minh luồng mới cho kết quả tương đương hoặc đúng theo yêu cầu mới.
6. Triển khai lên môi trường thử nghiệm và theo dõi deprecation log trong một khoảng thời gian bao phủ các tác vụ định kỳ.
7. Xác nhận cảnh báo đã hết, hoặc ghi rõ cảnh báo còn lại cùng lý do và kế hoạch xử lý.

Không nên tắt deprecation logging chỉ để làm sạch log. Việc đó che mất tín hiệu cần thiết cho migration. Nếu cảnh báo bị lặp nhiều lần, hãy nhóm theo API và caller để xử lý nguyên nhân thay vì chỉ xóa từng dòng log.

### Deprecation không chỉ nằm trong Elasticsearch

Ứng dụng có thể không gọi API deprecated trực tiếp nhưng vẫn bị ảnh hưởng thông qua client library, framework hoặc plugin. Ví dụ, một phiên bản thư viện có thể tạo request chứa tham số cũ. Vì vậy, hãy kiểm tra cả code do nhóm phát triển và request do thư viện tạo ra.

REST API compatibility mode, nếu được phiên bản và client hỗ trợ, có thể giúp duy trì khả năng tương thích trong một giai đoạn chuyển tiếp. Đây là biện pháp hỗ trợ migration cho API; nó không tự giải quyết thay đổi về plugin, setting, index format, dữ liệu hoặc hành vi nghiệp vụ. Cần đọc giới hạn của chế độ tương thích trong tài liệu phiên bản cụ thể.

## 7. Ví dụ phân tích một thay đổi

Giả sử release notes của phiên bản đích ghi rằng một endpoint tìm kiếm cũ đã bị deprecated và có endpoint thay thế. Đây là ví dụ minh họa quy trình, không phải thông báo về một endpoint cụ thể của Elasticsearch.

| Nội dung | Kết quả phân tích |
| --- | --- |
| Thay đổi | Endpoint cũ tiếp tục hoạt động nhưng phát cảnh báo deprecation |
| Thành phần có thể bị ảnh hưởng | Backend service, batch job, script vận hành và client tự xây dựng request |
| Cách xác minh | Tìm endpoint trong source code và cấu hình; kiểm tra deprecation log và HTTP response header |
| Rủi ro | Request có thể thất bại sau khi endpoint bị loại bỏ ở phiên bản tương lai |
| Hành động | Chuyển caller sang endpoint thay thế và cập nhật client nếu cần |
| Kiểm thử | So sánh response, số lượng kết quả, sort, filter, aggregation và lỗi ở hai luồng |
| Điều kiện hoàn tất | Không còn caller sử dụng endpoint cũ; kiểm thử và log xác nhận luồng mới |

Ví dụ này cho thấy một dòng release notes cần được chuyển thành một công việc có thể thực hiện và nghiệm thu. Chỉ ghi chú rằng endpoint đã deprecated chưa đủ để chứng minh hệ thống đã sẵn sàng nâng cấp.

## 8. Lập bảng tác động cho kế hoạch nâng cấp

Nên duy trì một bảng theo dõi thống nhất cho tất cả thay đổi có liên quan. Có thể dùng cấu trúc sau:

| Phiên bản | Thay đổi | Loại | Thành phần sử dụng | Mức tác động | Hành động | Kiểm thử/bằng chứng | Trạng thái |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Nguồn → đích | Tóm tắt mục release notes | Breaking/deprecation/security/... | Service, index, plugin hoặc setting | Cao/trung bình/thấp | Việc cần làm | Test, log hoặc kết quả đối chiếu | Open/Done/Blocked |

Mỗi dòng cần trỏ tới nguồn chính thức và nêu rõ cách xác minh. Nếu chưa biết thành phần nào sử dụng một API, hãy tạo một nhiệm vụ điều tra riêng thay vì để mục đó ở trạng thái hoàn tất.

Bảng này cũng giúp phân biệt ba trạng thái:

- Chưa xác minh: chưa đủ bằng chứng về việc hệ thống có sử dụng thay đổi hay không.
- Không ảnh hưởng: đã kiểm tra các caller và cấu hình liên quan, có bằng chứng cho thấy thay đổi không áp dụng.
- Cần xử lý: đã xác định tác động và có hành động migration cụ thể.

## 9. Kết nối kết quả phân tích với kiểm thử

Sau khi phân loại thay đổi, xây dựng kiểm thử theo đúng lớp bị ảnh hưởng:

- API và client: kiểm tra request, response, error handling, timeout và retry.
- Search: so sánh document trả về, sort, scoring, filter, aggregation và phân trang.
- Indexing: kiểm tra mapping, analyzer, ingest pipeline, bulk request và xử lý document lỗi.
- Dữ liệu: kiểm tra index cũ, yêu cầu reindex, snapshot và khả năng restore theo phiên bản được hỗ trợ.
- Bảo mật: kiểm tra TLS, xác thực, role, privilege và truy cập giữa các service.
- Plugin và tích hợp: xác nhận phiên bản tương thích, node khởi động được và chức năng hoạt động.
- Vận hành: kiểm tra rolling upgrade hoặc quy trình nâng cấp được chọn, cluster health, log và khả năng khôi phục.

Đối với các thay đổi có thể làm kết quả tìm kiếm thay đổi, nên dùng tập dữ liệu đại diện và truy vấn chuẩn đã lưu từ trước. So sánh kết quả theo tiêu chí nghiệp vụ như document được chọn, thứ tự, tổng số kết quả và độ trễ. Không chỉ so sánh HTTP status.

Trước khi thực hiện nâng cấp thật, xác nhận snapshot đã hoàn tất và có thể khôi phục theo quy trình đã thử. Kiểm tra điều kiện tương thích của snapshot repository, plugin, index và client theo tài liệu của phiên bản đích. Không xem downgrade cluster là phương án rollback mặc định; hãy lập kế hoạch khôi phục dựa trên snapshot và quy trình được hỗ trợ.

## 10. Những sai lầm thường gặp

**Chỉ đọc release notes của phiên bản đích.** Thay đổi có thể được giới thiệu ở phiên bản trung gian và bị loại bỏ ở phiên bản sau. Hãy đọc toàn bộ các phiên bản trên upgrade path.

**Cho rằng mọi minor hoặc patch đều không có rủi ro.** Cần kiểm tra nội dung thay đổi và upgrade notes của đúng phiên bản. Không quyết định chỉ dựa trên số phiên bản.

**Bỏ qua deprecation vì request vẫn thành công.** Cảnh báo cho biết hệ thống đang phụ thuộc vào hành vi có thể biến mất. Hãy xử lý trước khi chuyển sang phiên bản loại bỏ tính năng.

**Chỉ kiểm tra cấu hình cluster.** Caller có thể nằm trong ứng dụng, thư viện, batch job hoặc script. Kết hợp log runtime với tìm kiếm source code và inventory dependency.

**Coi cluster green là nâng cấp thành công hoàn toàn.** Cluster health không chứng minh query trả về đúng, ứng dụng tương thích, quyền truy cập chính xác hoặc hiệu năng đạt yêu cầu.

**Nâng cấp plugin và client theo cảm tính.** Xác minh phiên bản tương thích từ tài liệu chính thức của từng thành phần và kiểm tra trong môi trường thử nghiệm.

## 11. Checklist trước khi bắt đầu nâng cấp

- [ ] Đã ghi nhận phiên bản nguồn, phiên bản đích và upgrade path được hỗ trợ.
- [ ] Đã kiểm tra release notes của các phiên bản nằm trên đường nâng cấp.
- [ ] Đã đọc breaking changes, deprecations, migration guide và known issues liên quan.
- [ ] Đã kiểm kê node, plugin, client, framework, index template, pipeline và script vận hành.
- [ ] Đã đối chiếu từng thay đổi với source code, cấu hình và log thực tế.
- [ ] Đã xử lý hoặc có kế hoạch được chấp nhận cho các deprecation còn tồn tại.
- [ ] Đã cập nhật client và plugin theo ma trận tương thích.
- [ ] Đã chuẩn bị kiểm thử API, search, indexing, security, performance và restore.
- [ ] Đã tạo snapshot và kiểm chứng quy trình khôi phục.
- [ ] Đã ghi rõ tiêu chí hoàn tất, người phụ trách và phương án xử lý khi kiểm thử thất bại.

## 12. Tài liệu tham khảo

Luôn chọn tài liệu khớp với phiên bản nguồn và phiên bản đích. Các trang `current` có thể thay đổi theo bản phát hành mới; khi lập kế hoạch cho một cluster cụ thể, hãy chuyển sang tài liệu của đúng phiên bản đó.

- [Elasticsearch release notes](https://www.elastic.co/guide/en/elasticsearch/reference/current/es-release-notes.html)
- [Elasticsearch breaking changes](https://www.elastic.co/guide/en/elasticsearch/reference/current/breaking-changes.html)
- [Elasticsearch upgrade documentation](https://www.elastic.co/guide/en/elasticsearch/reference/current/setup-upgrade.html)
- [Elasticsearch Migration API](https://www.elastic.co/guide/en/elasticsearch/reference/current/migration-api.html)
- [Kibana Upgrade Assistant](https://www.elastic.co/guide/en/kibana/current/upgrade-assistant.html)

Việc đọc release notes chỉ có giá trị khi mỗi thay đổi liên quan được nối với một thành phần cụ thể, một hành động migration và một bằng chứng kiểm thử. Hãy dùng quy trình này cho mỗi lần nâng cấp để giảm rủi ro tương thích và giữ cho hệ thống Elasticsearch vận hành ổn định.
