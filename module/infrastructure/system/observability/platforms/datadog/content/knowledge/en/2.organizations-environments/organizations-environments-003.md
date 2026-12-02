# Tổ chức tài khoản cho phát triển, kiểm thử và production

Một nhóm bắt đầu dùng Datadog thường đưa dữ liệu từ vài máy phát triển vào cùng nơi rồi mở rộng sang kiểm thử và production. Khi số service tăng, các vấn đề bắt đầu xuất hiện: dashboard trộn traffic thử với traffic thật, cảnh báo kiểm thử gửi đến người trực production, người dùng có quyền rộng hơn nhu cầu hoặc một cấu hình triển khai gửi dữ liệu sang nhầm tổ chức.

Thiết kế tài khoản cần giải quyết đồng thời hai việc: tạo ranh giới quản trị phù hợp và giữ đủ khả năng quan sát xuyên suốt vòng đời ứng dụng. Trong Datadog, lựa chọn quan trọng là dùng một organization với nhiều môi trường, tách production khỏi các môi trường khác hoặc tổ chức nhiều organization theo các ranh giới có chủ đích.

Không có một cấu trúc tối ưu cho mọi nhóm. Quyết định nên dựa trên quyền truy cập, mức độ nhạy cảm của dữ liệu, trách nhiệm vận hành, phạm vi tích hợp và khả năng quản lý cấu hình. Chi phí và khả năng sử dụng các tính năng tổ chức cũng cần được kiểm tra theo tài khoản thực tế.

## 1. Phân biệt các ranh giới trước khi thiết kế

### 1.1. Organization, người dùng, môi trường và cloud account

| Khái niệm | Vai trò | Ví dụ |
| --- | --- | --- |
| Datadog organization | Ranh giới tài khoản để quản lý dữ liệu, người dùng, cấu hình và tích hợp trong Datadog | Một organization cho production và một organization cho môi trường còn lại |
| Danh tính người dùng hoặc tự động hóa | Chủ thể được cấp quyền thực hiện hành động | Kỹ sư, nhóm vận hành, danh tính cho pipeline |
| Môi trường ứng dụng | Giai đoạn và mục đích chạy workload | `dev`, `test`, `staging`, `prod` |
| Cloud account/project/subscription | Ranh giới tài nguyên và quản trị của nhà cung cấp cloud | Một account chạy production, một account cho kiểm thử |
| Cluster, namespace hoặc host | Phạm vi triển khai kỹ thuật | Cluster production, namespace staging |
| Datadog site | Khu vực hoặc hệ thống Datadog mà tổ chức sử dụng | Site được chọn trong cấu hình gửi dữ liệu |

Các khái niệm này không có quan hệ một đối một bắt buộc. Một organization có thể quan sát nhiều cloud account. Một môi trường có thể trải trên nhiều cluster và region. Một người dùng có thể được cấp quyền ở nhiều organization nếu cấu hình tài khoản cho phép.

Tên organization không thay cho tag môi trường. Namespace cũng không tự trở thành `env` trong mọi tín hiệu nếu chưa có cơ chế ánh xạ phù hợp.

### 1.2. Tag môi trường và ranh giới truy cập có vai trò khác nhau

Tag `env:prod` giúp lọc, phân nhóm và tương quan dữ liệu. Nó có ích cho dashboard, truy vấn APM, logs và monitor khi được thu thập nhất quán.

Một bộ lọc hiển thị chỉ production không tự tạo ra ranh giới bảo mật cho người dùng. Khả năng hạn chế xem hoặc sửa dữ liệu, đối tượng và hành động phụ thuộc vào cơ chế quyền được hỗ trợ, phạm vi áp dụng cùng cấu hình cụ thể.

Vì vậy, khi yêu cầu là “nhóm này chỉ được truy cập dữ liệu kiểm thử”, phải kiểm tra và thực thi bằng cơ chế phân quyền phù hợp. Không dùng một dashboard đã lọc `env:test` làm bằng chứng rằng người dùng không thể truy vấn production ở nơi khác.

### 1.3. Site và organization phải được cấu hình đồng bộ

Nguồn gửi dữ liệu cần đúng điểm đến theo site và organization. Thông tin xác thực đúng loại nhưng dùng với site hoặc cấu hình đích sai có thể dẫn đến lỗi gửi hoặc khiến dữ liệu không xuất hiện ở nơi nhóm đang quan sát.

Lựa chọn site liên quan đến yêu cầu triển khai và nơi sử dụng dịch vụ. Một tag region hay một tên organization không tự thay đổi nơi dữ liệu được tiếp nhận và xử lý. Các yêu cầu cụ thể về vị trí dữ liệu cần được xác nhận trên cấu hình cùng phạm vi dịch vụ đang dùng.

## 2. Xác định rõ vai trò của từng môi trường

Trước khi tạo tổ chức hoặc cấp khóa, thống nhất mục đích của các môi trường.

| Môi trường | Mục đích chính | Đặc điểm dữ liệu và vận hành |
| --- | --- | --- |
| Development (`dev`) | Phát triển và chẩn đoán trong quá trình viết mã | Thay đổi nhanh, tài nguyên ngắn hạn, có thể cần log chi tiết trong phạm vi kiểm soát |
| Test (`test`) | Kiểm thử tự động hoặc tích hợp | Có dữ liệu thử, traffic theo đợt, lỗi có chủ đích và tài nguyên thường xuyên tạo/xóa |
| Staging (`staging`) | Diễn tập triển khai và kiểm tra gần điều kiện production | Cần đủ tương đồng về cấu hình và instrumentation để phát hiện khác biệt trước phát hành |
| Production (`prod`) | Phục vụ công việc hoặc người dùng thực tế | Cần ổn định, truy cập đúng trách nhiệm, cảnh báo có thể dẫn đến phản ứng trực vận hành |

Đây là quy ước ví dụ. Một tổ chức có thể dùng ít hoặc nhiều môi trường hơn, nhưng cần tập giá trị thống nhất. Tránh đồng thời dùng `prod`, `production`, `prd` và `live` cho cùng một ý nghĩa nếu không có lý do và ánh xạ rõ ràng.

Một môi trường có traffic thật không nên được gắn `test` chỉ để tránh cảnh báo hoặc giảm mức độ quản lý. Nhãn phải phản ánh mục đích thực tế của workload.

### Chính sách cho môi trường ngắn hạn

Các nhánh tính năng hoặc preview có thể được tạo liên tục. Có thể giữ `env` trong một tập giá trị ổn định như `dev` hoặc `test`, rồi dùng một thuộc tính riêng có chủ đích để nhận diện nhóm thử khi cần.

Không tự động đưa toàn bộ tên nhánh, mã commit hoặc ID mỗi lần chạy vào mọi tag metric. Cardinality có thể tăng nhanh. Cần xác định loại tín hiệu nào cần mức chi tiết đó, khả năng tìm kiếm cần thiết và thời gian giữ dữ liệu.

## 3. Ba mô hình tổ chức thường gặp

### 3.1. Một organization cho tất cả môi trường

```text
Datadog organization: platform-observability
├─ env:dev
├─ env:test
├─ env:staging
└─ env:prod
```

Mô hình này thuận tiện khi nhóm cần quản lý tập trung và so sánh dữ liệu giữa môi trường. Cấu hình dùng chung, quy ước tag và việc khám phá service có thể đơn giản hơn so với duy trì nhiều tổ chức độc lập.

Điều kiện để vận hành tốt gồm:

- Tag môi trường được gắn ổn định ở mọi nguồn quan trọng.
- Truy vấn, dashboard và monitor thể hiện phạm vi rõ ràng.
- Phân quyền đáp ứng nhu cầu thực tế; không dựa vào bộ lọc hiển thị để hạn chế truy cập.
- Thông báo thử nghiệm và production được định tuyến đúng.
- Ngân sách và khối lượng dữ liệu được theo dõi theo môi trường hoặc chủ sở hữu bằng cách phù hợp.

Rủi ro vận hành điển hình là người dùng quên bộ lọc `env`, chia sẻ đối tượng quá rộng hoặc cấu hình một monitor toàn bộ môi trường. Nếu yêu cầu ranh giới dữ liệu không thể đáp ứng bằng quyền và cấu hình có sẵn, cần xem xét cách tách khác.

### 3.2. Tách production và các môi trường còn lại

```text
Datadog organization: company-nonprod
├─ env:dev
├─ env:test
└─ env:staging

Datadog organization: company-prod
└─ env:prod
```

Mô hình này tạo ra ranh giới quản trị rõ hơn giữa thử nghiệm và vận hành thực tế. Nó phù hợp khi nhóm muốn kiểm soát người dùng, khóa tích hợp và thay đổi cấu hình production theo một phạm vi riêng.

Đổi lại, cần quản lý cấu hình ở nhiều nơi: dashboard, monitor, tích hợp, quyền, danh tính tự động hóa và quy tắc dữ liệu. Việc so sánh giữa môi trường cũng cần cách làm có chủ đích; không giả định mọi truy vấn hoặc liên kết sẽ tự động chạy xuyên tổ chức.

Một quyết định quan trọng là đặt staging ở đâu. Nếu staging là nơi thử các cấu hình quan sát có rủi ro, tổ chức ngoài production thường phù hợp. Nếu staging có yêu cầu truy cập hoặc dữ liệu gần production, phải xem xét yêu cầu đó riêng. Tên “staging” tự nó không giải quyết vấn đề nhạy cảm dữ liệu.

### 3.3. Tách riêng theo từng môi trường hoặc đơn vị

```text
Datadog organization: company-dev
Datadog organization: company-test
Datadog organization: company-staging
Datadog organization: company-prod
```

Hoặc tổ chức có thể tách theo đơn vị kinh doanh, sản phẩm hay một ranh giới quản trị khác. Mô hình nhiều tổ chức hữu ích khi cần quyền và trách nhiệm quản lý độc lập rõ ràng.

Độ phức tạp tăng theo số tổ chức: nhiều cấu hình cần đồng bộ, nhiều nơi phải kiểm tra quyền và nhiều đường gửi dữ liệu phải được xác nhận. Cần có quy trình tạo, cập nhật và loại bỏ cấu hình thay vì sao chép thủ công không kiểm soát.

Khả năng nhiều tổ chức và các tính năng quản lý liên quan phụ thuộc tài khoản cùng dịch vụ được sử dụng. Cần xác nhận khả năng thực tế trước khi lấy mô hình này làm điều kiện bắt buộc cho một thiết kế.

## 4. Chọn mô hình bằng các tiêu chí cụ thể

| Tiêu chí | Một organization, phân biệt bằng môi trường | Production riêng | Nhiều organization theo môi trường hoặc đơn vị |
| --- | --- | --- | --- |
| Quản lý cấu hình | Ít nơi cần duy trì | Có hai phạm vi chính | Nhiều phạm vi cần tự động hóa và kiểm soát lệch cấu hình |
| Phân tách quản trị | Phụ thuộc cơ chế quyền trong cùng tổ chức | Rõ hơn ở ranh giới production | Rõ theo ranh giới đã thiết kế |
| So sánh dữ liệu | Thường thuận tiện trong cùng phạm vi tổ chức | Cần thao tác hoặc công cụ phù hợp giữa hai phạm vi | Cần kế hoạch rõ cho nhiều phạm vi |
| Thử thay đổi cấu hình | Cần kiểm soát ảnh hưởng lên đối tượng dùng chung | Có nơi ngoài production để thử | Có thể thử độc lập nhưng phải quản lý việc đưa thay đổi sang nơi khác |
| Quản lý khóa và tích hợp | Cần phân loại kỹ trong cùng tổ chức | Dễ chia theo production và phần còn lại | Số lượng cấu hình và khóa tăng |
| Theo dõi sử dụng | Cần phân nhóm dữ liệu đáng tin cậy | Tách được hai phạm vi vận hành chính | Có thể tách theo thiết kế nhưng vẫn cần hiểu cách ghi nhận sử dụng |

Quy trình ra quyết định nên đi từ yêu cầu:

1. Ai cần xem và ai cần sửa dữ liệu, dashboard, monitor, tích hợp?
2. Có ranh giới nào bắt buộc phải quản lý độc lập không?
3. Dữ liệu production có khác biệt đáng kể về mức nhạy cảm hoặc trách nhiệm vận hành không?
4. Có cần so sánh trực tiếp các môi trường thường xuyên không?
5. Nhóm có đủ khả năng duy trì nhiều tổ chức mà không lệch cấu hình không?
6. Mô hình dự kiến có được hỗ trợ trong tài khoản thực tế không?
7. Khi thay đổi tổ chức, đường gửi dữ liệu và quy trình người dùng sẽ được chuyển đổi như thế nào?

Số lượng organization lớn hơn không tự làm hệ thống quan sát tốt hơn. Nó chỉ có ích khi ranh giới bổ sung giải quyết một nhu cầu cụ thể và có người vận hành ranh giới đó.

## 5. Xây dựng hợp đồng nhận diện môi trường

Dù chọn mô hình nào, dữ liệu vẫn cần có ngữ cảnh nhất quán. Một hợp đồng nhận diện mô tả nguồn được phép gửi đến đâu và phải mang những thuộc tính nào.

Ví dụ dưới đây là tài liệu thiết kế, không phải cấu hình Datadog dùng trực tiếp:

```yaml
workload:
  service: checkout-api
  environment: staging
  version: 2026.11.29.1
  owner: checkout-team

observability_destination:
  organization_alias: company-nonprod
  site_alias: approved-site
  credential_reference: secret-reference-for-staging

required_context:
  service: checkout-api
  env: staging
  version: 2026.11.29.1
```

Các điểm cần thống nhất:

- `service` định danh ứng dụng theo quy ước ổn định, không tùy tiện thay đổi theo môi trường.
- `env` là một giá trị được cho phép cho lần triển khai đó.
- `version` nhận diện phiên bản triển khai để đối chiếu thay đổi.
- Điểm đến và tham chiếu khóa được lấy từ cấu hình triển khai phù hợp.
- Chủ sở hữu có thể được xác định từ tag hoặc cơ chế quản lý được chọn.

Datadog sử dụng các tag `service`, `env` và `version` trong cách gắn tag thống nhất để hỗ trợ tương quan dữ liệu. Cách cung cấp các tag này phụ thuộc Agent, thư viện, loại workload và tích hợp. Cần kiểm chứng trên dữ liệu nhận được thay vì chỉ nhìn cấu hình nguồn.

### 5.1. Giữ tên service ổn định giữa các môi trường

Ví dụ `checkout-api` có thể tồn tại ở cả `test` và `prod`, được phân biệt bằng `env`. Nếu đặt tên thành `checkout-test`, `test-checkout-api` và `checkout-production` không có quy ước nhất quán, việc tái sử dụng truy vấn và so sánh phiên bản sẽ khó hơn.

Có thể tồn tại lý do hợp lệ để dùng tên khác, nhưng cần hiểu hệ quả lên tương quan, nhóm service và các cấu hình phụ thuộc tên đó.

### 5.2. Tránh giá trị môi trường mâu thuẫn

Một workload không nên bị gắn đồng thời hai giá trị môi trường mâu thuẫn do nhiều lớp cấu hình. Ví dụ biến môi trường ứng dụng nói `staging` nhưng tag ở cấu hình thu thập lại nói `prod`.

Khi có nhiều nơi có thể cấp tag, xác định nguồn cấu hình chuẩn, quy tắc ưu tiên theo tích hợp và cách phát hiện xung đột. Một truy vấn thấy cả hai giá trị không chứng minh rằng workload thật sự chạy ở hai môi trường.

### 5.3. Nhận diện đúng hạ tầng dùng chung

Một cluster hoặc host có thể phục vụ nhiều workload ở nhiều phạm vi. Không gắn toàn bộ tài nguyên là `prod` chỉ vì có một ứng dụng production chạy trên đó nếu điều đó làm sai nghĩa các dữ liệu khác.

Tách góc nhìn hạ tầng dùng chung với góc nhìn workload. Chỉ gán service và môi trường khi có quan hệ rõ ràng, rồi dùng các thuộc tính cluster, namespace hoặc tài nguyên để nối ngữ cảnh phù hợp.

## 6. Quản lý người dùng và quyền theo nhiệm vụ

### 6.1. Bắt đầu bằng ma trận hành động

Đừng chỉ hỏi ai có tài khoản. Hãy xác định họ cần thực hiện hành động nào.

| Nhóm công việc | Nhu cầu điển hình | Phạm vi cần cân nhắc |
| --- | --- | --- |
| Lập trình viên | Xem telemetry, chẩn đoán ứng dụng, chỉnh đối tượng thử nghiệm | Môi trường và service phụ trách; quyền sửa production theo quy trình |
| Người trực vận hành | Điều tra production, xử lý monitor và thông báo | Service hoặc phạm vi trực; khả năng đọc đủ dữ liệu để xử lý |
| Nhóm nền tảng | Quản lý chuẩn thu thập, tích hợp, cấu hình dùng chung | Phạm vi quản trị cần thiết và khả năng kiểm tra thay đổi |
| Người xem nghiệp vụ hoặc báo cáo | Xem thông tin đã được lựa chọn | Dữ liệu và đối tượng phù hợp với trách nhiệm |
| Pipeline tự động hóa | Tạo/cập nhật một tập cấu hình cụ thể | Các quyền hành động tối thiểu và organization đích |

Cơ chế thực thi phải dựa trên quyền, vai trò và các khả năng hạn chế được tài khoản hỗ trợ. Có quyền xem một dashboard không đồng nghĩa đã có đủ hoặc chỉ có đúng quyền cần thiết với mọi nguồn dữ liệu liên quan.

### 6.2. Tách nhu cầu đọc và thay đổi

Người cần điều tra sự cố có thể cần đọc nhiều loại tín hiệu nhưng không cần sửa tích hợp hoặc quản lý khóa. Một pipeline cập nhật dashboard cũng không nhất thiết cần quyền thay đổi mọi cấu hình tổ chức.

Cấp quyền theo nhiệm vụ giúp giảm thay đổi ngoài ý muốn và làm rõ trách nhiệm. Với production, cần xác định ai có thể sửa monitor, tắt thông báo, thay đổi pipeline xử lý hoặc chính sách dữ liệu, vì các hành động này có thể ảnh hưởng khả năng phát hiện sự cố.

### 6.3. Vòng đời danh tính phải được quản lý

Khi một người chuyển nhóm hoặc rời tổ chức, quyền truy cập cần được cập nhật. Nếu có nhiều organization, rà soát từng phạm vi liên quan thay vì giả định một thay đổi ở nơi này đã có hiệu lực ở mọi nơi khác.

Với SSO, nhóm và danh tính tự động hóa, kiểm tra khả năng ánh xạ cùng hành vi cấp hoặc thu hồi quyền theo cấu hình thực tế. Các hành động tự động nên dùng danh tính và cơ chế được thiết kế cho mục đích đó khi được hỗ trợ, để giảm phụ thuộc vào tài khoản cá nhân.

## 7. Quản lý khóa và cấu hình tích hợp theo môi trường

### 7.1. Phân biệt chức năng xác thực

Datadog có các cơ chế khóa và xác thực phục vụ những nhu cầu khác nhau. API key thường tham gia xác thực dữ liệu gửi vào organization. Các hành động API quản trị hoặc truy vấn có thể cần thêm application key, phạm vi quyền hoặc cơ chế xác thực tương ứng với endpoint.

Không sử dụng một loại khóa cho mọi mục đích theo suy đoán. Cần xác định endpoint, thao tác và quyền thực sự cần dùng.

Trong cùng một organization, đặt tên API key theo môi trường có thể giúp quản lý, luân chuyển và truy tìm nguồn sử dụng. Tên đó không tự tạo ra giới hạn rằng khóa chỉ có thể gửi dữ liệu với một giá trị `env` nhất định. Nếu cần ràng buộc chặt việc gửi vào một phạm vi, thiết kế phải xem xét ranh giới tổ chức và các cơ chế kiểm soát được hỗ trợ.

### 7.2. Tách tham chiếu bí mật cho production

Một cấu trúc tham chiếu hợp lý có thể như sau:

```text
Cấu hình triển khai test
  → tham chiếu bí mật test
  → điểm đến đã duyệt cho test

Cấu hình triển khai production
  → tham chiếu bí mật production
  → điểm đến đã duyệt cho production
```

Không cần đưa giá trị khóa thật vào tài liệu hoặc repository để mô tả thiết kế. Pipeline lấy khóa qua hệ thống quản lý bí mật và chỉ cấp cho thành phần cần sử dụng.

Việc tách khóa giúp luân chuyển một phạm vi mà ít ảnh hưởng đến phạm vi khác, nhưng hiệu quả phụ thuộc cách phân phối và kiểm soát cấu hình. Nếu mọi pipeline đều đọc được mọi bí mật, tên khóa khác nhau chưa đủ tạo ra ranh giới mong muốn.

### 7.3. Tích hợp cloud phải có phạm vi rõ

Khi thêm cloud account, cluster hoặc dịch vụ bên ngoài, ghi lại:

- Nguồn tài nguyên và môi trường thực tế.
- Organization nhận dữ liệu.
- Site và đường vận chuyển nếu có.
- Quyền mà tích hợp sử dụng.
- Loại dữ liệu được thu thập.
- Chủ sở hữu cùng cách xử lý khi tích hợp lỗi.

Cần tránh cùng một nguồn bị thu thập nhiều lần ngoài ý muốn qua các tích hợp khác nhau. Dữ liệu lặp có thể làm sai cách đọc và tăng khối lượng sử dụng.

### 7.4. Kiểm chứng sau mỗi lần thay đổi khóa hoặc điểm đến

Sau khi luân chuyển khóa hoặc đổi cấu hình, kiểm tra dữ liệu mới từ nguồn đã chọn. Chỉ xác nhận thành phần đã khởi động lại hoặc không báo lỗi chưa đủ chứng minh dữ liệu đến đúng nơi.

Có thể dùng một dấu vết thử được phép trong log hoặc trace, rồi xác nhận organization, service, môi trường và timestamp. Với metrics, dùng một phép thử có tên và tag ổn định để tránh tạo chuỗi mới liên tục.

## 8. Tổ chức dashboard, monitor và thông báo

### 8.1. Đặt phạm vi trong tên và truy vấn

Một tên monitor như `[prod][checkout-api] Tỷ lệ lỗi tăng` giúp người nhận nhận diện nhanh phạm vi. Tuy nhiên, truy vấn bên trong vẫn phải lọc đúng môi trường và service; tên hiển thị không ràng buộc nội dung truy vấn.

Dashboard có biến môi trường hỗ trợ chuyển góc nhìn, nhưng cần giá trị mặc định và cách trình bày rõ ràng. Với góc nhìn dùng khi trực vận hành production, hạn chế khả năng vô tình đọc dữ liệu tổng hợp từ môi trường thử nghiệm bằng thiết kế đối tượng phù hợp.

### 8.2. Tách đường thông báo thử nghiệm

| Loại thông báo | Đích phù hợp theo thiết kế |
| --- | --- |
| Lỗi có chủ đích trong bài thử | Nơi nhận dành cho thử nghiệm |
| Monitor test chưa sẵn sàng | Người hoặc nhóm đang xây dựng, theo quy trình thử |
| Sự cố production cần hành động | Nhóm chịu trách nhiệm và đường trực vận hành |
| Thông tin phát triển ít khẩn cấp | Nơi nhận phục vụ công việc phát triển |

Đích thực tế phụ thuộc tổ chức. Điều cần bảo đảm là một bài thử thông báo không vô tình tạo báo động production và một sự cố production không bị gửi vào nơi không có người theo dõi.

Các cấu hình im lặng, bảo trì hoặc suppression cũng cần đúng phạm vi. Một điều kiện quá rộng có thể làm mất thông báo của những service hoặc môi trường không liên quan.

### 8.3. Tái sử dụng cấu hình có tham số

Khi nhiều organization cùng cần dashboard hoặc monitor tương tự, có thể quản lý cấu hình bằng mã hoặc một quy trình tự động hóa được hỗ trợ. Cần tách phần dùng chung và phần phụ thuộc môi trường:

```text
Phần dùng chung
  - ý nghĩa metric
  - cấu trúc dashboard
  - mẫu thông báo
  - truy vấn nền theo service

Tham số môi trường
  - organization và site đích
  - env, region hoặc cluster
  - ngưỡng phù hợp tải thực tế
  - nơi nhận và người chịu trách nhiệm
  - tham chiếu bí mật cho tự động hóa
```

Không sao chép nguyên một monitor test sang production rồi giả định mọi tham số đã phù hợp. Lưu lượng, dữ liệu đến muộn, yêu cầu phản ứng và hành vi dữ liệu thiếu có thể khác nhau.

## 9. Theo dõi chi phí theo môi trường và chủ sở hữu

Tách organization không tự làm giảm lượng dữ liệu được tạo hoặc tổng chi phí. Giá trị của việc tách là tạo ranh giới quản lý rõ hơn khi mô hình sử dụng hỗ trợ điều đó.

Các nguồn cần theo dõi gồm:

- Số chuỗi metric và những chiều tag tạo nhiều tổ hợp.
- Khối lượng log từ môi trường phát triển và kiểm thử tải.
- Phạm vi instrumentation cùng lựa chọn lấy mẫu traces.
- Các lựa chọn lập chỉ mục, tìm kiếm và lưu giữ theo loại dữ liệu.
- Tài nguyên ngắn hạn tiếp tục gửi dữ liệu ngoài nhu cầu.
- Dữ liệu lặp do cấu hình thu thập chồng nhau.

Development có thể cần log chi tiết hơn để chẩn đoán, nhưng điều đó nên có phạm vi và thời gian rõ. Production có thể cần dữ liệu đủ đại diện và đủ bằng chứng cho sự cố hiếm. Không áp dụng cùng một chính sách khối lượng cho mọi môi trường chỉ vì dùng chung một organization.

Nên có người chịu trách nhiệm cho từng nguồn lớn hoặc service. Khi chi phí tăng, nhóm cần biết điều đó đến từ lưu lượng hợp lệ, thay đổi logging, tag mới hay cấu hình thu thập lặp.

## 10. Ví dụ thiết kế cho một nhóm có ba giai đoạn triển khai

Giả sử một nhóm có `checkout-api` chạy ở development, staging và production. Production phục vụ người dùng thật; development thường xuyên tạo/xóa workload; staging dùng để diễn tập phát hành.

Nhóm chọn hai organization sau khi xác nhận khả năng tài khoản và yêu cầu quyền:

```mermaid
flowchart LR
    D[Development workloads] --> N[Organization ngoài production]
    S[Staging workloads] --> N
    P[Production workloads] --> O[Organization production]
    N --> NT[Dashboard và nơi nhận ngoài production]
    O --> PT[Dashboard và đường trực production]
```

### 10.1. Quy ước dữ liệu

| Mục | Development | Staging | Production |
| --- | --- | --- | --- |
| `service` | `checkout-api` | `checkout-api` | `checkout-api` |
| `env` | `dev` | `staging` | `prod` |
| `version` | Phiên bản build thử | Phiên bản chuẩn bị phát hành | Phiên bản đã phát hành |
| Organization đích | Ngoài production | Ngoài production | Production |
| Nơi nhận thông báo | Nhóm phát triển/thử nghiệm | Nhóm diễn tập | Nhóm chịu trách nhiệm production |
| Bí mật triển khai | Tham chiếu dev | Tham chiếu staging | Tham chiếu production |

### 10.2. Kiểm chứng đường đi

Nhóm thực hiện một request thử trong mỗi môi trường rồi xác nhận:

1. Dữ liệu đến đúng organization.
2. `service`, `env` và `version` có giá trị dự kiến.
3. Các nguồn metric, log và trace chính không mâu thuẫn về môi trường.
4. Người dùng thử có đúng khả năng đọc và sửa theo vai trò đã thiết kế.
5. Một monitor thử có truy vấn đúng môi trường và gửi đúng nơi nhận.
6. Thay đổi cấu hình dùng chung có thể được đưa sang production theo quy trình kiểm soát.

### 10.3. Tình huống gửi nhầm môi trường

Sau một thay đổi pipeline triển khai, staging bị cấu hình dùng điểm đến production. Dashboard production xuất hiện thêm traffic có `env:staging`.

Bộ lọc production chặt chẽ có thể giảm ảnh hưởng đến một số biểu đồ hoặc monitor, nhưng dữ liệu vẫn đã được gửi sai ranh giới. Cần xử lý nguồn cấu hình và bí mật, xác định phạm vi dữ liệu đã gửi, kiểm tra các đối tượng truy vấn rộng và đánh giá tác động theo quy trình quản lý dữ liệu của tổ chức.

Sau khi sửa, kiểm tra bằng dữ liệu mới và xác nhận cả organization lẫn tag. Không chỉ sửa `env` thành `prod` để dữ liệu vừa gửi khớp với nơi nhận, vì điều đó làm sai danh tính workload.

## 11. Chuyển từ mô hình dùng chung sang tách production

Nếu tổ chức phát triển và cần thay đổi cấu trúc, nên chuyển theo kế hoạch có thể kiểm chứng.

1. **Lập danh mục nguồn và đối tượng:** service, integration, khóa, dashboard, monitor, pipeline, người dùng và danh tính tự động hóa liên quan.
2. **Xác định nơi đích:** organization, site, quyền và người chịu trách nhiệm cho production.
3. **Chuẩn bị cấu hình đích:** giữ ngữ nghĩa service/env/version, điều chỉnh truy vấn, nơi nhận và tham chiếu bí mật.
4. **Kiểm tra một phạm vi nhỏ:** dùng workload hoặc nguồn được phép để xác nhận dữ liệu và thông báo.
5. **Chuyển nguồn theo nhóm:** ghi lại thời điểm để phân biệt dữ liệu trước và sau chuyển đổi.
6. **Kiểm tra khả năng điều tra:** dữ liệu mới có thể truy vấn, liên kết chính hoạt động và monitor có trạng thái hợp lý.
7. **Ngừng đường cũ theo kế hoạch:** tránh dữ liệu lặp và khóa không còn cần nhưng vẫn được dùng.
8. **Cập nhật tài liệu vận hành:** người dùng biết tìm dữ liệu mới ở đâu và lịch sử cũ còn ở phạm vi nào.

Không mặc định rằng lịch sử telemetry và mọi đối tượng sẽ tự chuyển sang tổ chức mới. Khả năng chuyển, xuất hoặc truy cập phụ thuộc từng loại dữ liệu và công cụ hỗ trợ. Kế hoạch cần ghi rõ khoảng thời gian nào được tra cứu ở đâu.

Nếu cần chạy hai đường gửi tạm thời để kiểm chứng, phải hiểu hỗ trợ kỹ thuật và tác động khối lượng trước khi thực hiện. Phạm vi chồng lấn cần có thời hạn cùng tiêu chí kết thúc.

## 12. Các lỗi tổ chức thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Dùng dashboard lọc môi trường như ranh giới quyền | Người dùng có thể vẫn truy cập dữ liệu ngoài phạm vi mong muốn | Xác nhận cơ chế phân quyền thực tế, chọn ranh giới tổ chức khi phù hợp |
| Một giá trị `env` có nhiều cách viết | Truy vấn và monitor bỏ sót hoặc chia nhỏ dữ liệu | Áp dụng tập giá trị chuẩn và kiểm tra tại nguồn |
| Dùng chung bí mật ở mọi pipeline | Khó luân chuyển, khó kiểm soát điểm đến | Tách tham chiếu theo phạm vi và giới hạn bên được đọc |
| Chỉ dựa vào tên khóa để giới hạn môi trường | Hiểu sai khả năng của khóa | Kiểm tra quyền và ràng buộc được hỗ trợ thực sự |
| Sao chép monitor mà không thay người nhận | Thử nghiệm làm nhiễu production hoặc sự cố không đến đúng người | Tham số hóa môi trường, nơi nhận và kiểm chứng đầu cuối |
| Tách nhiều organization nhưng không quản lý cấu hình | Dashboard, quyền và monitor lệch nhau | Có chủ sở hữu, quy trình đồng bộ và xác minh thay đổi |
| Gắn mọi dữ liệu hạ tầng dùng chung là production | Phạm vi dữ liệu bị hiểu sai | Phân biệt tài nguyên dùng chung với ngữ cảnh workload |
| Quên nguồn cloud hoặc collector trung gian | Dữ liệu tiếp tục đến sai nơi sau chuyển đổi | Lập bản đồ mọi tuyến thu thập và xác minh từng tuyến |
| Tách organization để kỳ vọng tự giảm chi phí | Khối lượng dữ liệu không giảm như dự kiến | Theo dõi nguồn sử dụng và điều chỉnh chính sách thu thập thực tế |

## 13. Bài thực hành thiết kế

Chọn một hệ thống có ít nhất hai môi trường. Không cần thay đổi tài khoản thật để hoàn thành phần thiết kế.

1. Vẽ quan hệ giữa môi trường, cloud account/cluster, Datadog organization và site.
2. Chọn một trong các mô hình tổ chức và nêu những yêu cầu mà mô hình giải quyết.
3. Tạo bảng quy ước `service`, `env`, `version`, chủ sở hữu và nơi nhận thông báo.
4. Viết ma trận ai cần đọc, ai cần sửa dashboard/monitor và ai quản lý tích hợp.
5. Mô tả tham chiếu bí mật cho từng đường triển khai, không ghi giá trị khóa.
6. Chọn một nguồn metric, log và trace rồi xác định cách chứng minh dữ liệu đến đúng nơi.
7. Thiết kế một phép thử phát hiện cấu hình gửi nhầm môi trường hoặc thiếu tag.
8. Nêu một nguồn chi phí dễ tăng ở môi trường thử và cách giới hạn mà vẫn giữ khả năng chẩn đoán.
9. Mô tả cách chuyển một monitor từ môi trường thử sang production, gồm truy vấn, ngưỡng, dữ liệu thiếu, nơi nhận và phục hồi.
10. Nếu có nhiều organization, ghi rõ cách người vận hành tìm lịch sử và so sánh các môi trường.

Thiết kế đạt yêu cầu khi có thể trả lời rõ ba câu: dữ liệu này thuộc workload và môi trường nào, nó được gửi vào đâu, ai có thể dùng hoặc thay đổi những cấu hình liên quan. Khi ba câu trả lời được thể hiện bằng cấu hình có thể kiểm chứng, Datadog mới có nền tảng tổ chức đủ rõ để mở rộng quan sát từ phát triển đến production.