# Phạm vi dữ liệu giữa site, organization và môi trường ứng dụng

Khi mở một dashboard trong Datadog, bạn không nhìn vào toàn bộ dữ liệu của mọi hệ thống mà tổ chức từng triển khai. Dữ liệu xuất hiện phụ thuộc vào nơi dữ liệu được gửi đến, organization đang sử dụng, quyền của người xem và phạm vi truy vấn.

Ba khái niệm dễ bị trộn lẫn là **site**, **organization** và **môi trường ứng dụng**. Site xác định cụm dịch vụ Datadog mà bạn kết nối. Organization là không gian tài khoản và quản trị dữ liệu trong Datadog. Môi trường ứng dụng mô tả bối cảnh chạy như production, staging hoặc development, thường được thể hiện bằng tag.

Hiểu ba phạm vi này giúp định tuyến telemetry đúng nơi, tránh dashboard thiếu dữ liệu và không nhầm bộ lọc môi trường với một ranh giới kiểm soát truy cập.

## 1. Ba lớp phạm vi khác nhau

| Khái niệm | Câu hỏi nó trả lời | Ví dụ khái niệm |
|---|---|---|
| Site | Dữ liệu đang được gửi đến và truy vấn ở cụm dịch vụ Datadog nào? | Site A, Site B |
| Organization | Dữ liệu thuộc không gian quản trị Datadog nào? | Organization của công ty hoặc một đơn vị |
| Môi trường ứng dụng | Dữ liệu mô tả workload đang chạy trong bối cảnh nào? | production, staging, development |

Các ví dụ Site A và Site B trong bài là tên minh họa, không phải giá trị cấu hình hợp lệ.

Một tổ chức kinh doanh có thể dùng nhiều organization Datadog. Một organization Datadog có thể nhận dữ liệu từ nhiều tài khoản cloud và nhiều môi trường ứng dụng. Ngược lại, việc hai dịch vụ cùng nằm trong một tài khoản cloud không tự khiến dữ liệu của chúng đi vào cùng một organization Datadog.

Cần phân biệt rõ:

- Công ty hoặc đơn vị kinh doanh là khái niệm quản lý con người.
- Tài khoản cloud là phạm vi của nhà cung cấp hạ tầng.
- Organization Datadog là phạm vi của nền tảng quan sát.
- Môi trường ứng dụng là bối cảnh triển khai workload.

Chúng có thể được thiết kế để tương ứng với nhau, nhưng không có quan hệ một đối một bắt buộc.

## 2. Site: nơi kết nối tới dịch vụ Datadog

### 2.1. Site là một lựa chọn ở lớp nền tảng

Datadog có các site phục vụ những vùng triển khai khác nhau của dịch vụ. Khi cấu hình nguồn gửi, tích hợp hoặc công cụ gọi API, cần chọn đích phù hợp với site mà organization sử dụng.

Không nên coi site chỉ là một nhãn hiển thị trên giao diện. Nó liên quan đến địa chỉ tiếp nhận dữ liệu, địa chỉ API và điểm truy cập dịch vụ phù hợp.

Một organization được sử dụng tại một site cụ thể không mặc định trở thành cùng một organization tại site khác chỉ vì người dùng đăng nhập bằng cùng địa chỉ email.

### 2.2. Site ảnh hưởng đường đi của dữ liệu

Một đường gửi khái niệm:

```text
Ứng dụng hoặc Agent
  -> đích tiếp nhận thuộc Site A
  -> organization được xác định bởi cơ chế xác thực tương ứng
  -> dữ liệu có thể được phân tích trong phạm vi đó
```

Để đường gửi hoạt động, đích tiếp nhận và thông tin xác thực phải phù hợp với nhau. Một khóa không nên được xem là thông tin có thể sử dụng tùy ý tại mọi site.

Nếu dữ liệu không xuất hiện, một trong những câu hỏi đầu tiên là: “Nguồn này đang gửi đến đúng site chưa?”

### 2.3. Không suy ra yêu cầu dữ liệu chỉ từ tên site

Lựa chọn site có liên quan đến kiến trúc dữ liệu và nơi tiếp nhận, xử lý của dịch vụ. Tuy nhiên, đáp ứng một yêu cầu cụ thể về dữ liệu cần xem xét đầy đủ sản phẩm, loại dữ liệu, cấu hình và điều kiện sử dụng liên quan.

Không nên dùng câu “đã chọn site phù hợp” để thay thế toàn bộ đánh giá yêu cầu của tổ chức.

Trong bài thực hành, chỉ cần nắm nguyên tắc kỹ thuật: xác định site chính xác, dùng đích gửi đúng và không giả định dữ liệu tự xuất hiện ở một site khác.

## 3. Organization: không gian quản trị và dữ liệu

### 3.1. Organization đặt telemetry vào một phạm vi cụ thể

Organization là nơi dữ liệu và nhiều cấu hình sử dụng Datadog được quản trị: người dùng, quyền, nguồn kết nối, dashboard, monitor và các thiết lập liên quan theo khả năng được sử dụng.

Khi nguồn dữ liệu dùng thông tin xác thực của một organization để gửi dữ liệu, telemetry được tiếp nhận theo phạm vi tương ứng. Tên dịch vụ hay tag môi trường không thay thế cơ chế chọn organization.

Ví dụ, cả hai nguồn cùng gửi tag `env:production`:

```text
Nguồn 1 -> thông tin xác thực Organization A -> dữ liệu production ở A
Nguồn 2 -> thông tin xác thực Organization B -> dữ liệu production ở B
```

Tag giống nhau không làm hai bộ dữ liệu tự gộp lại.

### 3.2. Người dùng không đồng nhất với organization

Một người có thể được cấp quyền vào nhiều organization. Việc chuyển organization trong giao diện thay đổi phạm vi làm việc của người đó; nó không tự cập nhật cấu hình của Agent đang chạy trên máy chủ.

Tương tự, một người thấy được dashboard ở Organization A không có nghĩa người đó có quyền xem dữ liệu ở Organization B.

Cần xác nhận riêng:

1. Người dùng đang ở site nào?
2. Organization nào đang được chọn?
3. Người dùng có quyền gì trong phạm vi đó?
4. Nguồn dữ liệu đang gửi đến đâu?

Những câu hỏi này thường giải thích được trường hợp hai kỹ sư mở “cùng một dashboard” nhưng nhìn thấy kết quả khác nhau.

### 3.3. Quan hệ quản trị không mặc định đồng nghĩa chia sẻ dữ liệu

Một mô hình nhiều organization có thể có các khả năng quản trị hoặc phối hợp theo cấu hình của tổ chức. Không nên vì có cùng người quản trị, cùng công ty hoặc cùng cơ chế đăng nhập mà mặc định mọi dữ liệu đã có thể được truy vấn chung.

Nếu có nhu cầu xem xuyên organization, phải xác định cơ chế được hỗ trợ và đã cấu hình, quyền truy cập và phạm vi thực sự của từng loại dữ liệu. Một truy vấn bình thường trong một organization không nên được hiểu là tự tìm khắp mọi organization liên quan.

## 4. Môi trường ứng dụng: ngữ cảnh của workload

### 4.1. Môi trường thường được thể hiện bằng tag

Một dịch vụ có thể được triển khai trong:

- `development`: phục vụ phát triển.
- `staging`: kiểm thử trước khi phát hành.
- `production`: phục vụ hoạt động thật.

Trong Datadog, tag `env` thường được dùng để mô tả môi trường. Cùng với `service` và `version`, nó giúp thống nhất danh tính dịch vụ qua nhiều nguồn telemetry.

Ví dụ:

```text
env:production
service:learning-api
version:2026.11.29.1
```

Đây là các giá trị minh họa. Tổ chức cần chọn quy ước nhất quán với cách triển khai thực tế.

### 4.2. Tag không tạo một organization mới

Nếu production và staging cùng gửi vào một organization, hai bộ dữ liệu vẫn nằm trong organization đó. Tag giúp phân biệt và truy vấn, nhưng tự nó không tạo ra hai không gian quản trị độc lập.

Một dashboard có thể lọc `env:production`. Nếu bộ lọc bị bỏ, truy vấn có thể bao gồm dữ liệu từ các môi trường khác trong phạm vi mà người dùng được phép truy cập.

Do đó, bộ lọc dashboard là công cụ phân tích. Nó không nên được dùng như bằng chứng duy nhất rằng người dùng không thể xem dữ liệu của môi trường khác.

### 4.3. Tag và kiểm soát truy cập cần được phân biệt

Một chính sách truy cập có thể sử dụng thuộc tính dữ liệu trong những cơ chế được nền tảng hỗ trợ. Tuy nhiên, điều đó đòi hỏi cấu hình kiểm soát truy cập thực tế và kiểm chứng theo loại dữ liệu.

Sự tồn tại của tag `env:production` không tự áp dụng chính sách bảo vệ nào.

Khi có yêu cầu tách quyền, cần mô tả:

- Ai được xem loại dữ liệu nào?
- Ai được thay đổi cấu hình thu thập hoặc monitor?
- Phạm vi hạn chế được thực thi ở đâu?
- Cách xác minh bằng một tài khoản có quyền tương ứng?

Không dựa vào một biến dashboard được đặt sẵn là staging để bảo vệ production.

## 5. Mô hình tổng thể của phạm vi dữ liệu

```mermaid
flowchart TB
    subgraph SITEA[Site A]
        subgraph ORGA[Organization A]
            PROD[Telemetry production]
            STAGE[Telemetry staging]
            DEV[Telemetry development]
        end
        subgraph ORGB[Organization B]
            OTHER[Telemetry của B]
        end
    end
    subgraph SITEB[Site B]
        ORGC[Organization C]
    end
    AP[Ứng dụng production] -->|đích và xác thực của A| PROD
    AS[Ứng dụng staging] -->|đích và xác thực của A| STAGE
    AB[Workload khác] -->|đích và xác thực của B| OTHER
```

Sơ đồ cho thấy:

- Nhiều môi trường có thể cùng tồn tại trong một organization.
- Cùng một site có thể có nhiều organization.
- Một site khác không tự chứa dữ liệu đã gửi vào Site A.
- Đường đi của dữ liệu do cấu hình gửi và cơ chế xác thực quyết định.
- Tag mô tả dữ liệu bên trong phạm vi nhận, không quyết định thay cho toàn bộ đường định tuyến.

Đây là sơ đồ để hiểu phạm vi, không mô tả chi tiết mọi khả năng chia sẻ hoặc quản trị nhiều organization.

## 6. Bốn điều kiện để thấy đúng dữ liệu

Một truy vấn hữu ích cần thỏa mãn ít nhất bốn nhóm điều kiện:

| Nhóm điều kiện | Cần xác nhận |
|---|---|
| Đích tiếp nhận | Dữ liệu thực sự được gửi đến đúng site và organization |
| Quyền và phạm vi làm việc | Người xem ở đúng organization và được phép xem dữ liệu |
| Ngữ cảnh truy vấn | Chọn đúng dịch vụ, môi trường và các bộ lọc liên quan |
| Thời gian và trạng thái dữ liệu | Chọn khoảng thời gian phù hợp; dữ liệu đã được tiếp nhận và còn khả dụng |

Nếu một trong các điều kiện sai, dashboard có thể trống dù ứng dụng vẫn chạy.

Cũng có thể gặp tình huống ngược lại: dashboard có dữ liệu nhưng phạm vi rộng hơn dự định. Ví dụ, biểu đồ lỗi không lọc môi trường đã tổng hợp cả lỗi thử nghiệm trong staging và lỗi của production.

Vì vậy, “có dữ liệu” và “đúng dữ liệu cần xem” là hai tiêu chí riêng.

## 7. Ví dụ: một nền tảng học trực tuyến

Giả sử công ty có:

- Một tài khoản cloud chạy production.
- Một tài khoản cloud khác chạy staging.
- Hai dịch vụ `learning-api` và `notification-worker`.
- Một organization Datadog dùng cho nhóm sản phẩm.

Cả hai tài khoản cloud có thể được cấu hình gửi telemetry vào organization này, nhưng cần giữ ngữ cảnh môi trường khác nhau.

| Workload | Organization nhận | env | service |
|---|---|---|---|
| API production | Organization Learning | production | learning-api |
| Worker production | Organization Learning | production | notification-worker |
| API staging | Organization Learning | staging | learning-api |
| Worker staging | Organization Learning | staging | notification-worker |

Nhờ đó, cùng một tên dịch vụ có thể được so sánh giữa môi trường, còn một truy vấn production có thể bao gồm nhiều dịch vụ.

Tài khoản cloud giúp quản trị tài nguyên hạ tầng. Tag môi trường giúp mô tả bối cảnh triển khai trong Datadog. Organization quyết định phạm vi nhận và quản trị dữ liệu quan sát. Không nên hoán đổi ba vai trò này trong tài liệu thiết kế.

### Một lỗi cấu hình có thể xảy ra

API production gửi traces với `env:production`, nhưng tuyến thu log lại gắn `env:staging`.

Kết quả có thể là:

- Traces xuất hiện khi lọc production.
- Logs bị thiếu trong cùng bộ lọc.
- Logs lại xuất hiện dưới staging.
- Người điều tra kết luận sai rằng production không ghi log.

Dữ liệu đã đến đúng organization nhưng ngữ cảnh môi trường không nhất quán. Cách xử lý cần tập trung vào cấu hình tag của các tuyến liên quan, không mặc định thay khóa hay chuyển site.

## 8. Định tuyến telemetry và những gì không thay đổi đích gửi

### 8.1. Đích và thông tin xác thực cần được xem cùng nhau

Một cấu hình định tuyến khái niệm gồm:

```yaml
# Mô hình minh họa, không phải cấu hình triển khai Datadog.
destination:
  site: "<site mà organization sử dụng>"
  credentials_reference: "<tham chiếu bí mật cho organization nhận>"
context:
  env: "production"
  service: "learning-api"
  version: "2026.11.29.1"
```

Không sao chép đoạn trên vào Agent hoặc SDK như cấu hình thật. Nó chỉ tách rõ hai trách nhiệm:

- `destination` trả lời dữ liệu đi đâu và dùng danh tính gửi nào.
- `context` mô tả dữ liệu thuộc workload nào.

### 8.2. Thay tag không di chuyển dữ liệu

Đổi `env:staging` thành `env:production` trong nguồn phát thay đổi ngữ cảnh của dữ liệu mới được phát theo cấu hình mới. Nó không phải thao tác di chuyển organization và không tự sửa toàn bộ dữ liệu lịch sử.

Tương tự, đổi tên dịch vụ không chuyển dữ liệu sang một site khác.

### 8.3. Chuyển giao diện không đổi cấu hình nguồn

Một kỹ sư chuyển từ Organization A sang Organization B trong trình duyệt. Agent vẫn dùng cấu hình đang chạy cho đến khi có thay đổi được triển khai thực tế.

Giao diện điều khiển phạm vi làm việc của người dùng; đường gửi của nguồn dữ liệu có cấu hình riêng.

### 8.4. Thay đích gửi không tự sao chép lịch sử

Nếu một workload chuyển sang gửi dữ liệu vào organization hoặc site mới, dữ liệu mới đi theo cấu hình đã triển khai. Không nên giả định lịch sử, dashboard, monitor, integration và quyền truy cập tự được chuyển theo.

Một dự án chuyển phạm vi cần có kế hoạch riêng cho từng loại dữ liệu và cấu hình. Khả năng chuyển hoặc tái tạo cụ thể cần được xác định theo công cụ và chức năng được sử dụng.

## 9. Chọn chung hay tách organization

Đây là quyết định về kiến trúc quản trị, không chỉ là quyết định đặt tên tag.

### Dùng chung organization có thể thuận lợi khi

- Các nhóm cần điều tra chung một chuỗi dịch vụ.
- Quy ước danh tính và tag được thống nhất.
- Mô hình quyền có thể đáp ứng phạm vi truy cập cần thiết.
- Có cơ chế phối hợp quản trị, monitor và chi phí dữ liệu.
- Các nguồn có thể sử dụng cùng site theo yêu cầu của tổ chức.

### Tách organization có thể cần được xem xét khi

- Có yêu cầu quản trị và phạm vi dữ liệu độc lập.
- Các đơn vị có trách nhiệm vận hành và cơ chế cấp quyền khác nhau.
- Nhu cầu tách biệt không thể giải quyết phù hợp bằng cơ chế quyền đang được sử dụng.
- Có kế hoạch chuyển giao, tách đơn vị hoặc yêu cầu triển khai riêng.

Không nên quyết định chỉ dựa vào tên môi trường. Production và staging không bắt buộc phải là hai organization; nhưng một yêu cầu cách ly cụ thể cũng không thể được đáp ứng chỉ bằng cách thêm tag.

### Đánh đổi cần ghi nhận

| Lựa chọn | Điểm thuận lợi | Công việc cần quản lý |
|---|---|---|
| Chung organization | Dễ xây góc nhìn chung trong cùng phạm vi | Quyền truy cập, chuẩn tag, nhiễu giữa môi trường, trách nhiệm chi phí |
| Nhiều organization | Tách phạm vi quản trị rõ hơn | Cấu hình lặp, phân quyền từng nơi, điều tra qua ranh giới, duy trì chuẩn chung |
| Nhiều site | Phù hợp một số nhu cầu triển khai theo vùng của dịch vụ | Đích gửi, khả năng truy cập, cấu hình và kế hoạch dữ liệu tại từng nơi |

Không có một lựa chọn đúng cho mọi hệ thống. Cần bắt đầu bằng yêu cầu dữ liệu và vận hành, rồi xác nhận cơ chế thực thi đáp ứng được yêu cầu đó.

## 10. Xử lý trường hợp không thấy dữ liệu

### Trường hợp A: đồng nghiệp thấy, bạn không thấy

Kiểm tra:

1. Có đang truy cập cùng site không?
2. Có chọn cùng organization không?
3. Quyền truy cập có tương đương với nhu cầu xem không?
4. Có cùng bộ lọc thời gian, dịch vụ và môi trường không?
5. Có bộ lọc cá nhân hoặc biến dashboard nào khác không?

Không cần thay cấu hình Agent trước khi xác nhận phạm vi xem của hai người.

### Trường hợp B: có metrics nhưng thiếu logs hoặc traces

Các loại tín hiệu có thể dùng cấu hình và đường thu thập khác nhau. Một tuyến hoạt động không chứng minh tất cả tuyến còn lại dùng cùng đích và cùng ngữ cảnh.

Cần xác nhận riêng cho mỗi tín hiệu:

- Có phát dữ liệu không?
- Có đến đúng đích không?
- Có mang đúng `env` và `service` không?
- Có bị lọc hoặc giảm tại một chặng nào không?
- Người xem có quyền và bộ lọc phù hợp không?

### Trường hợp C: tất cả nguồn mới đều không có dữ liệu

Kiểm tra cấu hình dùng chung như site, tham chiếu bí mật, mạng và cách triển khai cấu hình. Nếu dữ liệu cũ vẫn xuất hiện, cần phân biệt lịch sử còn hiển thị với việc điểm dữ liệu mới đang được tiếp nhận.

Không in bí mật ra terminal hoặc log chỉ để chứng minh nguồn dùng cùng thông tin xác thực. Có thể kiểm tra tham chiếu cấu hình và trạng thái xác thực bằng cơ chế chẩn đoán thích hợp.

### Trường hợp D: dữ liệu xuất hiện ở môi trường sai

Kiểm tra nơi gắn tag tại ứng dụng, Agent, integration và tuyến log. Cần xác định nguồn nào đang gán hoặc ghi đè giá trị.

Đừng chỉ sửa bộ lọc dashboard để che vấn đề. Nếu ngữ cảnh nguồn sai, monitor và các truy vấn khác vẫn có thể chịu ảnh hưởng.

## 11. Môi trường ảnh hưởng trực tiếp tới cảnh báo

Giả sử một monitor đếm lỗi của `learning-api` nhưng không giới hạn môi trường. Một bài kiểm thử lỗi ở staging có thể làm số lỗi tăng và gây cảnh báo cho nhóm production.

Một monitor production cần thể hiện rõ phạm vi:

- Loại dữ liệu và dịch vụ.
- Môi trường hoặc phạm vi workload.
- Khoảng thời gian đánh giá.
- Điều kiện và cách xử lý khi không có dữ liệu.
- Chủ sở hữu và người nhận.

Bộ lọc môi trường cũng có thể quá hẹp. Nếu một phần workload production gắn nhầm tag, monitor không nhìn thấy phần đó.

Do vậy, chuẩn tag và kiểm chứng độ bao phủ là điều kiện để cảnh báo đáng tin cậy. Cấu hình monitor đúng về cú pháp chưa đủ nếu dữ liệu nguồn bị phân loại sai.

## 12. Chi phí cũng có phạm vi

Organization nhận dữ liệu là một phạm vi quan trọng khi quản trị việc sử dụng Datadog. Bên trong phạm vi đó, tag giúp phân tích theo nhóm, dịch vụ hoặc môi trường khi nguồn dữ liệu và công cụ liên quan hỗ trợ.

Tuy nhiên:

- Thêm tag không tự tạo ngân sách riêng.
- Đặt dashboard theo môi trường không tự ngăn nguồn khác tiếp tục gửi dữ liệu.
- Không thấy dữ liệu do bộ lọc không đồng nghĩa dữ liệu đó không được thu.
- Đổi organization nhận có thể thay đổi nơi cần theo dõi việc sử dụng, nhưng không tự làm khối lượng dữ liệu giảm.

Ví dụ, staging ghi log debug liên tục có thể tạo lượng lớn dữ liệu trong cùng organization với production. Nếu mục tiêu là giảm khối lượng, cần điều chỉnh nguồn phát hoặc tuyến thu thập thích hợp; chỉ loại staging khỏi dashboard không giải quyết công việc thu và gửi đã xảy ra.

Các điều kiện tính phí cụ thể cần được xem theo sản phẩm và thỏa thuận sử dụng. Trong thiết kế, cần xác định chủ sở hữu dữ liệu và cách theo dõi phạm vi phát sinh.

## 13. Thực hành thiết kế phạm vi

### Bối cảnh

Một nhóm có production và staging cho `learning-api`. Hai môi trường chạy ở hai tài khoản cloud. Nhóm phát triển cần so sánh hiệu năng, nhóm trực cần cảnh báo riêng cho production, và một số người chỉ được xem dữ liệu theo phạm vi được giao.

### Bước 1: Vẽ các ranh giới

Vẽ tài khoản cloud, site, organization và hai môi trường trên cùng sơ đồ. Không dùng một hộp “production” để đại diện đồng thời cho cả tài khoản cloud lẫn organization.

### Bước 2: Ghi đường gửi

Với metrics, logs và traces, ghi rõ:

| Tín hiệu | Nguồn | Thành phần thu thập | Site nhận | Organization nhận | env |
|---|---|---|---|---|---|
| Metrics | Workload hoặc hạ tầng | Theo thiết kế | Cần xác định | Cần xác định | Cần xác định |
| Logs | Ứng dụng | Theo thiết kế | Cần xác định | Cần xác định | Cần xác định |
| Traces | Instrumentation ứng dụng | Theo thiết kế | Cần xác định | Cần xác định | Cần xác định |

Nếu một loại dữ liệu đi theo tuyến khác, cần ghi riêng. Không mặc định rằng tất cả nguồn kế thừa cấu hình của cùng một Agent.

### Bước 3: Xác định quyền xem

Ghi yêu cầu quyền thành câu cụ thể, ví dụ: “Vai trò X được xem loại dữ liệu Y trong phạm vi Z”.

Sau đó xác định cơ chế kiểm soát thực tế đáp ứng yêu cầu. Một dashboard có sẵn bộ lọc không phải là mô tả cơ chế quyền.

### Bước 4: Kiểm chứng bằng dữ liệu thử

Trong môi trường được giao, tạo một hoạt động thử và xác nhận:

1. Dữ liệu mới đến đúng site và organization.
2. `env`, `service` và `version` có giá trị mong đợi.
3. Metrics, logs và traces dùng ngữ cảnh nhất quán theo thiết kế.
4. Dashboard production không gộp hoạt động thử của staging.
5. Vai trò cần hạn chế được kiểm chứng bằng quyền thực tế.
6. Monitor và người nhận phản ánh đúng phạm vi vận hành.

### Bước 5: Mô tả tình huống chuyển phạm vi

Giả sử workload cần chuyển sang Organization B. Liệt kê các thành phần phải xem xét: đích gửi, bí mật, integration, dashboard, monitor, quyền, quy ước tag và lịch sử dữ liệu.

Phân biệt rõ điều gì áp dụng cho dữ liệu mới và điều gì cần một kế hoạch riêng. Không xem việc đổi khóa gửi là một phương án chuyển toàn bộ hệ thống quan sát.

## 14. Tự kiểm tra kiến thức

1. Site, organization và `env` khác nhau ở trách nhiệm nào?
2. Hai nguồn có cùng `env:production` nhưng gửi vào hai organization có tự trở thành một bộ dữ liệu chung không?
3. Chuyển organization trong trình duyệt có thay đổi đích gửi của Agent không?
4. Vì sao cùng một người dùng có thể thấy dữ liệu khác nhau khi đổi organization?
5. Tài khoản cloud có bắt buộc tương ứng một đối một với organization Datadog không?
6. Vì sao biến môi trường trên dashboard không đủ để chứng minh việc tách quyền?
7. Đổi đích gửi mới có tự chuyển lịch sử, monitor và integration không?
8. Nếu traces là production còn logs là staging, cần điều tra những cấu hình nào?
9. Tại sao bỏ staging khỏi dashboard không tự giảm lượng log staging được thu?
10. Những bằng chứng nào đủ để xác nhận một tuyến telemetry đã vào đúng phạm vi?

Khi thiết kế hoặc điều tra Datadog, hãy luôn ghi rõ ba thông tin: dữ liệu đi vào site nào, thuộc organization nào và được mô tả bằng ngữ cảnh môi trường nào. Từ đó mới đánh giá quyền truy cập, truy vấn, cảnh báo và chi phí trên đúng phạm vi.