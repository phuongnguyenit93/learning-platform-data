# Datadog site, organization và cách chọn endpoint tương ứng

Một Agent có API key hợp lệ nhưng dữ liệu vẫn không xuất hiện ở màn hình bạn đang xem. Một script gọi API được cấp quyền nhưng lại gửi request tới sai miền. Hai nhóm cùng dùng Datadog nhưng không nhìn thấy dữ liệu của nhau dù tên dịch vụ giống nhau. Những tình huống này thường cần kiểm tra ba khái niệm: **site**, **organization** và **endpoint**.

Trong module Datadog, việc kết nối metrics, logs và APM traces chỉ có ý nghĩa khi dữ liệu đi vào đúng nơi và đúng phạm vi tổ chức. Chọn endpoint là một quyết định cấu hình nền tảng: nó ảnh hưởng đến đường thu thập, xác thực, khả năng tìm dữ liệu và cách quản trị hệ thống quan sát.

Bài học giải thích cách xác định đích kết nối trước khi triển khai. Các ví dụ chỉ dùng một số site quen thuộc để minh họa; không phải danh sách đầy đủ các site hoặc endpoint của mọi sản phẩm Datadog.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt Datadog site với organization và môi trường ứng dụng.
- Phân biệt URL giao diện, API endpoint và endpoint tiếp nhận telemetry.
- Chọn giá trị site dựa trên organization thực tế thay vì suy đoán từ vùng chạy ứng dụng.
- Giải thích vai trò của API key và các thông tin xác thực API khác.
- Nhận diện cấu hình sai site, sai organization và sai loại endpoint.
- Kiểm tra kết nối theo từng lớp mà không làm lộ thông tin xác thực.

Bạn nên biết URL gồm giao thức, hostname và đường dẫn. Chưa cần cài đặt Agent để hoàn thành các bài tập trong bài.

## 2. Site: triển khai Datadog mà organization thuộc về

Datadog có nhiều site. Có thể hiểu site là một triển khai Datadog có các miền truy cập và đích kết nối tương ứng. Site liên quan đến nơi organization được tạo và nơi dữ liệu của organization được tiếp nhận theo cấu hình sản phẩm.

Một site không phải là tên môi trường `production` hoặc `staging` của ứng dụng. Nó cũng không phải chính là vùng cloud mà ứng dụng đang chạy.

Ví dụ, một ứng dụng đặt tại một vùng cloud ở châu Á không tự động suy ra rằng organization của đội vận hành thuộc một site châu Á. Organization có thể đã được tạo ở một site khác theo quyết định của tổ chức. Khi kết nối vào organization đó, cần sử dụng site của organization.

### Site và yêu cầu về dữ liệu

Lựa chọn site có thể liên quan đến độ trễ đường truyền, yêu cầu hợp đồng, quản trị dữ liệu và chính sách của tổ chức. Tuy nhiên, không được suy luận rằng chỉ chọn một site là đã đáp ứng mọi yêu cầu pháp lý hoặc mọi quy định về vị trí dữ liệu.

Cần xác định yêu cầu cụ thể với đội phụ trách và kiểm tra phạm vi dịch vụ, loại dữ liệu cùng điều khoản liên quan. Bài học này tập trung vào lựa chọn đích kỹ thuật đúng, không đánh giá tuân thủ cho một tổ chức cụ thể.

## 3. Organization: phạm vi tài khoản, dữ liệu và quản trị

Organization là phạm vi tổ chức trong Datadog, gắn với dữ liệu, người dùng, thông tin xác thực và các cấu hình của phạm vi đó. Khi mở dashboard hoặc tìm logs, bạn đang thao tác trong một organization cụ thể.

Một site có thể chứa nhiều organization. Vì vậy:

```text
Cùng site không đồng nghĩa cùng organization.
Cùng tên service không đồng nghĩa cùng tập dữ liệu.
Đăng nhập đúng miền chưa đủ để xác nhận đang xem đúng organization.
```

Ví dụ, organization `commerce-prod` và `commerce-lab` có thể nằm trên cùng site. Chúng có thể đều có dữ liệu mang tag `service:order-api`. Khi tìm dữ liệu, cần xác nhận organization trước khi kiểm tra tag.

Tên organization trong bài là tên minh họa. Không nên suy ra tên hoặc cấu trúc organization thực tế chỉ từ tên thư mục, tên dự án hay tên ứng dụng.

### Organization không đồng nghĩa môi trường ứng dụng

Một organization có thể chứa dữ liệu của nhiều môi trường, được phân biệt bằng tag như `env:production` và `env:staging`. Một tổ chức cũng có thể lựa chọn tách một số môi trường sang các organization khác nhau theo yêu cầu quản trị.

Hai cách tổ chức này có đánh đổi về quyền truy cập, quản lý, liên kết dữ liệu và vận hành. Không có quy tắc rằng mỗi môi trường bắt buộc phải có một organization riêng.

Đặc biệt, tag `env:production` chỉ mô tả dữ liệu. Nó không thay đổi site và không tự chuyển dữ liệu sang một organization production.

## 4. Endpoint: địa chỉ cho một chức năng kết nối

Endpoint là địa chỉ mà trình duyệt hoặc chương trình kết nối đến để thực hiện một chức năng. Trong thực hành Datadog, cần phân biệt ít nhất ba nhóm.

| Nhóm địa chỉ | Mục đích | Thành phần sử dụng |
| --- | --- | --- |
| URL giao diện | Đăng nhập và thao tác trên ứng dụng web | Trình duyệt |
| API endpoint | Thực hiện các thao tác API theo đường dẫn và quyền tương ứng | Script, công cụ tự động hóa, ứng dụng tích hợp |
| Endpoint tiếp nhận dữ liệu | Nhận metrics, logs, traces hoặc dữ liệu sản phẩm liên quan | Agent, thư viện hoặc bộ chuyển tiếp phù hợp |

Không lấy URL đang mở trên trình duyệt rồi dùng nguyên URL đó làm đích gửi logs hoặc gọi mọi API. Cùng thuộc một site nhưng các chức năng có thể dùng hostname, đường dẫn và cơ chế xác thực khác nhau.

### Ví dụ phân biệt US1 và EU

| Site minh họa | Giá trị site thường dùng trong cấu hình | URL giao diện | API base URL |
| --- | --- | --- | --- |
| US1 | `datadoghq.com` | `https://app.datadoghq.com` | `https://api.datadoghq.com` |
| EU | `datadoghq.eu` | `https://app.datadoghq.eu` | `https://api.datadoghq.eu` |

Bảng này minh họa rằng giá trị site, hostname giao diện và API base URL là ba giá trị khác nhau. Nó không liệt kê toàn bộ site và không mô tả các endpoint tiếp nhận của từng sản phẩm.

Khi triển khai thực tế, đối chiếu site của organization với hướng dẫn cấu hình cho đúng Agent, thư viện hoặc API đang dùng. Không tạo hostname của một site khác bằng cách thay hậu tố theo phỏng đoán.

### Base URL chưa phải endpoint đầy đủ

Một API request thường gồm base URL, đường dẫn tài nguyên, phương thức HTTP, tham số và thông tin xác thực.

```text
Base URL minh họa:
https://api.datadoghq.eu

Đường dẫn kiểm tra API key:
/api/v1/validate

URL đầy đủ:
https://api.datadoghq.eu/api/v1/validate
```

Một API khác có thể có đường dẫn, phiên bản và quyền khác. Việc một request kiểm tra key thành công không xác nhận mọi API khác sẽ được phép thực hiện.

## 5. Mối quan hệ giữa site, organization và thông tin xác thực

Có thể hình dung mô hình như sau:

```mermaid
flowchart TD
    S[Datadog site] --> A[Organization A]
    S --> B[Organization B]
    A --> K[Thông tin xác thực của A]
    A --> D[Dữ liệu và cấu hình của A]
    B --> J[Thông tin xác thực của B]
    B --> E[Dữ liệu và cấu hình của B]
    C[Agent hoặc chương trình] --> T[Endpoint phù hợp với site và chức năng]
    K --> C
    T --> A
```

Sơ đồ là mô hình tư duy, không biểu diễn toàn bộ kiến trúc nội bộ Datadog. Nó nhấn mạnh rằng cần khớp cả nơi kết nối lẫn phạm vi thông tin xác thực.

### API key

API key của organization thường được sử dụng để xác thực việc gửi dữ liệu và trong những API yêu cầu loại key này. Key không phải một giá trị dùng chung cho mọi organization hoặc mọi site.

Khi kiểm tra cấu hình, cần biết key được cấp cho organization nào và được dùng cho luồng nào. Không chép key vào tài liệu, log, ticket hoặc ảnh chụp để người khác nhận diện. Có thể dùng tên hoặc mã tham chiếu của secret trong hệ thống quản lý bí mật.

### Các loại xác thực khác

Một số thao tác API còn cần application key hoặc cơ chế xác thực khác theo API và cách tích hợp. Quyền thực hiện có thể phụ thuộc người dùng, service account, scope hoặc vai trò liên quan.

Do đó, cần kiểm tra hướng dẫn của đúng endpoint:

- Loại xác thực nào được yêu cầu?
- Thuộc organization nào?
- Có quyền cần thiết cho thao tác không?
- Đang gọi endpoint của đúng site không?

Không coi lỗi quyền là bằng chứng duy nhất của sai site. Một request có thể tới đúng site nhưng thiếu quyền cho chức năng đang gọi.

## 6. Quy trình chọn endpoint trước khi triển khai

### Bước 1: xác định organization đích

Ghi lại organization dự kiến nhận dữ liệu hoặc được quản lý bằng API. Xác nhận với người phụ trách rằng đây là đích của dự án và môi trường đang triển khai.

Nếu tài khoản có thể truy cập nhiều organization, kiểm tra organization đang được chọn. Cùng một trình duyệt đăng nhập thành công không đảm bảo mọi tab đang thể hiện cùng ngữ cảnh.

### Bước 2: xác định site của organization

Dùng thông tin organization và miền giao diện tương ứng để xác nhận site. Trong trường hợp đi qua SSO hoặc đường dẫn đăng nhập trung gian, không dùng hostname của nhà cung cấp danh tính làm site Datadog.

Nếu đã có hệ thống thu thập hoạt động, cấu hình của hệ thống đó có thể là một đầu mối để đối chiếu. Tuy nhiên, không sao chép mù quáng vì nó có thể thuộc organization hoặc môi trường khác.

### Bước 3: xác định chức năng của kết nối

Bạn đang cần:

- Đăng nhập giao diện?
- Gọi API quản lý hoặc truy vấn?
- Gửi metrics qua Agent?
- Chuyển logs?
- Gửi traces qua một Agent hoặc gửi trực tiếp bằng một cơ chế được hỗ trợ?

Câu trả lời quyết định loại endpoint và thành phần cần cấu hình. Đường gửi dữ liệu có thể gồm nhiều chặng, không chỉ một URL.

### Bước 4: chọn giá trị cấu hình cho đúng thành phần

Ví dụ với Datadog Agent, site có thể được chỉ định bằng cấu hình `site` hoặc biến môi trường `DD_SITE` theo cách triển khai.

```yaml
# Đoạn cấu hình minh họa cho Agent kết nối tới site EU.
# Đây không phải một file cấu hình Agent hoàn chỉnh.
site: datadoghq.eu
```

Hoặc minh họa cách đặt biến trong một phiên PowerShell:

```powershell
$env:DD_SITE = 'datadoghq.eu'
```

Đặt biến trong phiên shell chỉ ảnh hưởng tới các tiến trình nhận môi trường từ phiên đó. Nó không tự sửa cấu hình của một Windows service đang chạy, một container đã khởi động hoặc một workload ở hệ thống khác.

Không thêm `https://` vào giá trị `DD_SITE` khi thành phần yêu cầu tên site. Ngược lại, tham số yêu cầu URL đầy đủ cần có giao thức theo hướng dẫn của thành phần đó.

### Bước 5: kiểm tra cấu hình ghi đè

Một thành phần có thể có cấu hình endpoint riêng hoặc nhận giá trị từ nhiều nơi, chẳng hạn biến môi trường, file cấu hình và công cụ triển khai. Thứ tự ưu tiên tùy thành phần.

Nếu đã có endpoint được ghi đè trực tiếp, thay `DD_SITE` chưa chắc thay đổi đích thực tế của mọi luồng dữ liệu. Cần kiểm tra cấu hình có hiệu lực, thay vì chỉ nhìn một dòng trong file.

Đặc biệt, không áp dụng tên tham số endpoint của Agent cho mọi thư viện và integration. Tên cấu hình và cách chọn đích có thể khác nhau.

### Bước 6: kiểm tra với phạm vi nhỏ

Thực hiện một kiểm tra kết nối phù hợp, xác nhận dữ liệu hoặc phản hồi ở đúng organization, rồi mới mở rộng triển khai. Kiểm tra theo thứ tự: đích kết nối, mạng, xác thực, quyền hoặc khả năng tiếp nhận, cuối cùng là khả năng tìm dữ liệu.

Không thử lần lượt gửi secret tới nhiều site để “xem site nào nhận”. Xác định đích trước, sau đó kiểm tra đích đã được chọn.

## 7. Ví dụ kiểm tra API key cho site EU

Ví dụ sau minh họa một request đọc để kiểm tra API key. Giả định biến môi trường `DD_API_KEY` đã được cung cấp qua cơ chế quản lý secret phù hợp. Không nhập key thật vào tài liệu hoặc đoạn lệnh được chia sẻ.

```powershell
if ([string]::IsNullOrWhiteSpace($env:DD_API_KEY)) {
    throw 'Chưa có API key trong môi trường của tiến trình hiện tại.'
}

$apiBaseUrl = 'https://api.datadoghq.eu'
$headers = @{ 'DD-API-KEY' = $env:DD_API_KEY }

$result = Invoke-RestMethod `
    -Method Get `
    -Uri ($apiBaseUrl + '/api/v1/validate') `
    -Headers $headers `
    -ErrorAction Stop

$result.valid
```

Chỉ dùng ví dụ EU khi organization đích thực sự thuộc site EU. Với site khác, cần chọn base URL tương ứng đã được xác nhận.

### Kết quả kiểm tra chứng minh được gì?

Nếu phản hồi cho biết key hợp lệ, bạn đã kiểm tra được khả năng sử dụng key tại endpoint đó trong điều kiện request hiện tại. Bạn chưa chứng minh rằng:

- Key thuộc đúng organization mà dự án muốn dùng, nếu đã chọn nhầm secret của một organization khác trên cùng site.
- Agent đang chạy với cùng cấu hình hoặc cùng key.
- Logs, metrics và traces đều được tiếp nhận.
- Tài khoản người dùng có quyền xem mọi dữ liệu liên quan.
- Các API quản lý khác đều được cấp quyền.

Không in toàn bộ header hoặc secret khi xử lý lỗi. Khi chia sẻ bằng chứng, ưu tiên loại lỗi, thời gian, hostname và tên tham chiếu secret đã được che thông tin nhạy cảm.

## 8. Đường gửi traces có thể khác với đường từ ứng dụng ra Datadog

Một nhầm lẫn thường gặp là đặt site cho ứng dụng rồi giả định mọi trace sẽ đi đúng nơi. Cần hiểu thành phần nào thực sự gửi dữ liệu ra ngoài.

Ví dụ một mô hình phổ biến:

```text
Ứng dụng có instrumentation
        ↓
Agent hoặc bộ thu nhận trong môi trường
        ↓
Endpoint tiếp nhận của site Datadog
```

Trong mô hình này, ứng dụng cần tìm đúng Agent hoặc bộ thu nhận; thành phần chuyển tiếp cần biết site và thông tin xác thực để gửi dữ liệu tới Datadog.

Nếu ứng dụng không kết nối được tới Agent, đổi site ở phía Agent không sửa được chặng đầu. Nếu Agent chuyển dữ liệu tới sai site, việc ứng dụng gửi thành công tới Agent cũng chưa đảm bảo dữ liệu xuất hiện ở organization mong muốn.

Một integration hoặc thư viện gửi trực tiếp có thể có cách cấu hình khác. Hãy vẽ đường đi thực tế cho từng luồng trước khi sửa endpoint.

## 9. Bảng kiểm tra các tình huống dễ nhầm

| Tình huống | Nguyên nhân cần xem xét | Bước kiểm tra tiếp theo |
| --- | --- | --- |
| Đăng nhập được nhưng không thấy dữ liệu dự kiến | Sai organization, quyền xem, bộ lọc hoặc dữ liệu chưa đến | Xác nhận organization, site, thời gian và bộ lọc |
| API key bị từ chối | Sai key, sai site, key đã bị thu hồi hoặc request không đúng | Đối chiếu secret tham chiếu, site và yêu cầu endpoint |
| API kiểm tra key thành công nhưng Agent không gửi được | Agent dùng cấu hình khác, proxy hoặc kết nối khác | Kiểm tra cấu hình có hiệu lực và đường mạng của Agent |
| Metrics có nhưng logs không có | Hai luồng có cấu hình hoặc endpoint khác nhau | Kiểm tra riêng pipeline logs và cấu hình ghi đè |
| Traces tới Agent nhưng không xuất hiện trong APM | Chặng gửi tiếp, cấu hình sản phẩm, sampling hoặc phạm vi tìm kiếm | Kiểm tra từng chặng và dữ liệu được thu thập |
| Có dữ liệu cùng tên service nhưng không phải dữ liệu mong muốn | Nhầm organization, môi trường hoặc cách đặt tag | Kiểm tra `env`, `service`, `version` và nguồn phát |
| Request timeout hoặc lỗi TLS | DNS, proxy, firewall, chứng chỉ hoặc endpoint sai | Kiểm tra hostname và kết nối; giữ xác thực TLS |

Không vô hiệu hóa xác thực chứng chỉ chỉ để vượt qua lỗi kết nối. Lỗi mạng cần được điều tra theo đường kết nối thực tế; nó không nên được che bằng cấu hình làm mất khả năng xác minh máy chủ đích.

Cũng không khẳng định một mã HTTP cụ thể luôn tương đương một nguyên nhân. Cần đọc loại endpoint, nội dung lỗi và ngữ cảnh request, đồng thời tránh đưa secret vào báo cáo.

## 10. Ví dụ cấu hình theo môi trường

Giả sử organization `commerce-main` thuộc site EU và nhận dữ liệu của cả staging lẫn production.

| Thuộc tính | Staging | Production |
| --- | --- | --- |
| Organization đích | `commerce-main` | `commerce-main` |
| Site | `datadoghq.eu` | `datadoghq.eu` |
| Tag môi trường | `env:staging` | `env:production` |
| Tên dịch vụ | `service:order-api` | `service:order-api` |
| Nguồn secret | Tham chiếu được quản lý cho staging | Tham chiếu được quản lý cho production |

Hai môi trường cùng site không làm chúng mất khả năng phân biệt, miễn là tag và cấu hình truy vấn đúng. Việc dùng key riêng hay chia organization cần theo thiết kế quản trị; không suy ra chỉ từ tên môi trường.

Bây giờ giả sử một phòng lab thuộc organization khác trên US1. Cấu hình lab cần được xác định như một đích riêng. Không đổi riêng `env:lab` trên cấu hình production rồi coi đó là đã chuyển organization.

### Cấu hình nên được quản lý cùng nhau

Một bộ cấu hình triển khai có thể cần ghi nhận:

```text
Organization đích đã xác nhận:
Site:
Loại luồng: metrics / logs / traces / API quản lý
Thành phần thực sự gửi ra ngoài:
Nguồn cấu hình có hiệu lực:
Tham chiếu secret:
Các endpoint ghi đè nếu có:
Tag môi trường và dịch vụ:
Người phụ trách:
Bằng chứng kiểm tra sau triển khai:
```

Đây là mẫu thông tin vận hành, không phải định dạng cấu hình Datadog. Không đưa giá trị secret vào biểu mẫu.

## 11. Đổi site không phải chỉ đổi hostname

Nếu một tổ chức có nhu cầu chuyển sang site khác, không nên coi đó là thao tác sửa một biến môi trường duy nhất. Cần lập kế hoạch cho organization đích, thông tin xác thực, nguồn thu thập, cấu hình, quyền truy cập và cách xác nhận dữ liệu.

Dữ liệu lịch sử, dashboard, monitor, integration và quy trình tự động hóa có thể cần các phương án xử lý riêng. Không giả định rằng dữ liệu cũ hoặc cấu hình sẽ tự xuất hiện ở site mới sau khi thay endpoint.

Trong một chuyển đổi, có thể phát sinh giai đoạn một phần nguồn gửi tới đích cũ và một phần gửi tới đích mới. Điều này làm các dashboard tổng hợp và cảnh báo thiếu dữ liệu nếu không được chuẩn bị.

Một kế hoạch cần xác định rõ tiêu chí hoàn tất, cách xử lý khi kiểm tra không đạt và ảnh hưởng của việc gửi trùng dữ liệu nếu có. Gửi trùng còn có thể tác động tới chi phí; cần hiểu hành vi của từng luồng trước khi sử dụng.

## 12. Những lỗi cần tránh

- **Chọn site theo vị trí máy chủ ứng dụng:** phải căn cứ organization đích và quyết định quản trị đã được xác nhận.
- **Dùng `app.*` làm API base URL:** giao diện web và API có mục đích khác nhau.
- **Gắn `env:production` để chuyển organization:** tag không phải cơ chế định tuyến tài khoản.
- **Đổi `DD_SITE` rồi bỏ qua endpoint ghi đè:** cấu hình có hiệu lực có thể vẫn trỏ tới nơi khác.
- **Thấy key hợp lệ là coi mọi thứ đã đúng:** cần kiểm tra organization, luồng gửi và dữ liệu thực nhận.
- **Dùng một kiểm tra thành công cho mọi pipeline:** metrics, logs và traces có thể đi qua các cấu hình khác nhau.
- **Đưa key vào log để debug:** sử dụng tham chiếu secret và bằng chứng đã che thông tin nhạy cảm.
- **Thử mọi site bằng cùng secret:** xác định đích được phép trước khi thực hiện request.

## 13. Bài tập thực hành tư duy

Bạn được giao kết nối `inventory-api` ở staging. Người phụ trách cho biết organization đích là `warehouse-observability`, thuộc site EU. Ứng dụng gửi traces tới một Agent trong môi trường, còn Agent gửi dữ liệu ra Datadog.

Hãy trả lời:

1. Giá trị site cần cấu hình cho thành phần chuyển tiếp là gì?
2. Vì sao `env:staging` vẫn cần thiết dù đã chọn đúng organization?
3. Có những chặng kết nối nào cần kiểm tra riêng?
4. Nếu kiểm tra API key thành công nhưng không thấy traces, bạn sẽ kiểm tra gì tiếp theo?
5. Nếu secret thực ra thuộc một organization khác cùng site, vì sao kiểm tra key đơn lẻ có thể không phát hiện được nhầm lẫn nghiệp vụ này?
6. Bạn sẽ ghi những bằng chứng nào để người khác xác nhận triển khai mà không cần xem key thật?

Bài làm đạt yêu cầu khi chỉ ra đúng site, phân biệt chặng ứng dụng tới Agent với chặng Agent tới Datadog, xác nhận organization của secret và giữ được tag môi trường trong dữ liệu.

## 14. Tự kiểm tra

1. Site, organization và môi trường ứng dụng khác nhau như thế nào?
2. Một site có thể chứa nhiều organization có cùng tên service không?
3. Vì sao không dùng URL giao diện cho mọi request API hoặc luồng tiếp nhận telemetry?
4. `DD_SITE` thường nhận tên site hay URL đầy đủ?
5. Thay một biến môi trường trong shell có tự sửa một service đang chạy không?
6. Kiểm tra API key thành công chứng minh được điều gì và còn bỏ ngỏ điều gì?
7. Vì sao thay site cần được xem như một thay đổi vận hành có kế hoạch?

Khi trả lời, hãy mô tả đích, thông tin xác thực và từng chặng dữ liệu. Cách lập luận đó giúp xác định đúng nơi cần sửa thay vì thay endpoint theo phỏng đoán.
