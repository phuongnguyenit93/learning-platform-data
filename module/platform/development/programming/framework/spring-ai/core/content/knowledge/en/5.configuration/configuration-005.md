# Phân biệt tên mô hình, bí danh và tên triển khai của nhà cung cấp

Khi cấu hình Spring AI, một chuỗi như `gpt-4o`, `latest` hoặc `support-chat-prod` có thể xuất hiện ở vị trí chọn mô hình. Tuy nhiên, các chuỗi này không nhất thiết nói đến cùng một thứ. Một tên có thể chỉ họ mô hình, một mã khác là định danh mà API của nhà cung cấp chấp nhận, một bí danh có thể trỏ đến đích thay đổi theo thời gian, còn tên triển khai thường là tài nguyên được tạo trong tài khoản hoặc vùng dịch vụ của nhà cung cấp.

Phân biệt đúng các khái niệm này giúp tránh lỗi cấu hình, hiểu rõ mô hình nào đang xử lý request và kiểm soát thay đổi khi triển khai ứng dụng. Spring AI cung cấp abstraction như `ChatModel` và `ChatClient`, nhưng tên model, alias và deployment vẫn tuân theo hợp đồng của provider cụ thể.

## 1. Bốn khái niệm thường gặp

| Khái niệm | Ý nghĩa | Ví dụ minh họa |
| --- | --- | --- |
| Họ hoặc tên mô hình (model family/name) | Tên để con người nhận diện dòng mô hình và khả năng của nó | GPT-4o, Claude Sonnet, Llama |
| Model ID | Định danh mà API của provider dùng để chọn một model hoặc phiên bản cụ thể | `gpt-4o-2024-08-06` hoặc một ID theo quy ước của provider |
| Alias (bí danh) | Tên tượng trưng được một bên ánh xạ đến model hoặc deployment đích | `latest`, `production-chat`, `support-assistant` |
| Deployment name (tên triển khai) | Tên tài nguyên triển khai model trong một dịch vụ, project hoặc region của provider | `support-chat-prod` |

Các ví dụ trên nhằm minh họa cách đặt tên, không khẳng định mọi provider đều chấp nhận các chuỗi đó. Một provider có thể dùng thuật ngữ hoặc định dạng khác; cần đọc cấu hình và tài liệu API tương ứng.

### Họ mô hình và model ID

Họ mô hình là cách gọi ở mức sản phẩm hoặc dòng model. Một họ có thể có nhiều biến thể, phiên bản, kích thước hoặc cấu hình. Model ID là giá trị kỹ thuật được API chấp nhận để định tuyến request đến một đích cụ thể.

Ví dụ, tài liệu sản phẩm có thể giới thiệu một model dưới tên dễ nhớ, trong khi API yêu cầu một chuỗi ID có thêm hậu tố phiên bản. Không nên tự ghép hoặc đoán ID từ tên hiển thị. Hãy dùng đúng giá trị provider công bố cho endpoint và tài khoản đang sử dụng.

Một ID có phiên bản cố định thường giúp kiểm soát thay đổi tốt hơn một tên chung, nhưng mức độ cố định phụ thuộc cam kết của provider. Không phải provider nào cũng cung cấp ID bất biến hoặc cho phép chọn mọi snapshot cũ.

### Alias có thể được quản lý ở hai cấp

Alias là tên thay thế cho một đích khác. Cần phân biệt:

- **Alias do provider quản lý:** tên do API hoặc dịch vụ của nhà cung cấp định nghĩa. Provider quyết định alias hiện trỏ đến model hay phiên bản nào. Alias dạng `latest` có thể được cập nhật khi provider thay đổi sản phẩm.
- **Alias do ứng dụng quản lý:** tên logic do đội phát triển đặt, ví dụ `support-assistant`. Ứng dụng ánh xạ tên đó sang provider, model ID hoặc deployment theo môi trường.

Alias cấp ứng dụng hữu ích khi muốn mã nghiệp vụ không phụ thuộc vào tên model cụ thể. Tuy nhiên, ánh xạ của alias cần được quản lý như cấu hình triển khai và có lịch sử thay đổi. Nếu alias được chuyển sang model khác, chất lượng, chi phí, độ trễ hoặc hành vi của ứng dụng có thể đổi dù mã nguồn không đổi.

### Deployment name là tên tài nguyên của provider

Một số nền tảng yêu cầu người dùng tạo deployment trước khi gọi model. Khi đó, ứng dụng gửi tên deployment thay vì tên họ model. Deployment thường gắn với một model và phiên bản, cùng cấu hình triển khai như vùng, quota, năng lực phục vụ hoặc chính sách mạng.

Ví dụ, trong một dịch vụ quản lý deployment, model nền có thể là một phiên bản GPT cụ thể, còn deployment do đội vận hành đặt tên là `support-chat-prod`. Tên deployment có ý nghĩa trong phạm vi tài nguyên và endpoint của tài khoản đó; một tài khoản khác có thể dùng tên khác cho cùng model.

Deployment name có thể trông giống alias, nhưng hai khái niệm khác nhau về quyền sở hữu và vòng đời. Alias là một ánh xạ tên logic; deployment là tài nguyên mà provider quản lý. Một deployment vẫn có thể được cập nhật hoặc cấu hình lại, nên giữ nguyên deployment name không tự động chứng minh model bên dưới không đổi.

## 2. Quan hệ giữa các tên trong một request

Có thể hình dung chuỗi định danh như sau:

```mermaid
flowchart LR
    A[Ứng dụng\nlogical alias: support-assistant] --> B[Ánh xạ theo môi trường]
    B --> C[Provider và endpoint]
    C --> D{Cách chọn đích}
    D --> E[Model ID]
    D --> F[Deployment name]
    E --> G[Model hoặc phiên bản được phục vụ]
    F --> G
```

Trong một số API, alias được phân giải trước khi request đến model. Ở nền tảng khác, ứng dụng gửi thẳng model ID hoặc deployment name. Không có một quy tắc chung áp dụng cho mọi provider.

Khi điều tra một request, cần xác định ít nhất ba điều: request đi đến provider/endpoint nào, trường chọn đích của API mang giá trị gì, và provider ánh xạ giá trị đó đến model hoặc deployment nào tại thời điểm gọi.

## 3. Cấu hình trong Spring AI phụ thuộc provider

Spring AI cung cấp các abstraction chung, nhưng cấu hình chọn model nằm trong starter và implementation của provider. Vì vậy, tên thuộc tính cũng có thể khác nhau.

### Ví dụ với OpenAI

Với starter OpenAI, cấu hình chat thường chọn model qua thuộc tính `model`:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL:gpt-4o}
          temperature: 0.2
```

Ở ví dụ này, `gpt-4o` là giá trị mặc định minh họa cho trường model. Trong môi trường triển khai, có thể đặt `OPENAI_CHAT_MODEL` thành model ID mà tài khoản và API đang dùng hỗ trợ. API key được lấy từ biến môi trường thay vì ghi trực tiếp vào file cấu hình.

### Ví dụ với Azure OpenAI

Với Azure OpenAI, ứng dụng thường kết nối đến endpoint của tài nguyên và chọn deployment bằng thuộc tính `deployment-name`:

```yaml
spring:
  ai:
    azure:
      openai:
        endpoint: ${AZURE_OPENAI_ENDPOINT}
        api-key: ${AZURE_OPENAI_API_KEY}
        chat:
          options:
            deployment-name: ${AZURE_OPENAI_DEPLOYMENT}
```

Ở đây, `AZURE_OPENAI_DEPLOYMENT` là tên deployment đã được tạo trong tài nguyên Azure tương ứng. Nó không nhất thiết giống tên model nền. Endpoint, thông tin xác thực và deployment phải thuộc cùng tài nguyên hoặc cấu hình mà provider yêu cầu.

Hai ví dụ minh họa hai cách chọn đích khác nhau. Tên thuộc tính và cấu trúc cấu hình có thể thay đổi theo phiên bản Spring AI và starter. Khi nâng cấp thư viện, cần đối chiếu lại property reference của đúng phiên bản đang dùng.

## 4. Giữ tên provider ở ranh giới cấu hình

Trong ứng dụng lớn, tránh rải model ID hoặc deployment name trong nhiều service. Có thể dùng một tên logic của ứng dụng làm điểm cấu hình:

| Môi trường | Alias ứng dụng | Provider | Đích provider |
| --- | --- | --- | --- |
| local | `support-assistant` | Provider thử nghiệm | Model ID phù hợp cho phát triển |
| staging | `support-assistant` | Provider kiểm thử | Model ID hoặc deployment staging |
| production | `support-assistant` | Provider production | Model ID đã phê duyệt hoặc deployment production |

Service nghiệp vụ chỉ cần biết nó đang dùng chức năng `support-assistant`. Lớp cấu hình quyết định provider và đích cụ thể. Nếu ứng dụng có nhiều model cho các tác vụ khác nhau, nên đặt alias theo mục đích như `support-assistant`, `document-summary` hoặc `classification` thay vì dùng một tên chung cho mọi tác vụ.

Ví dụ, một service có thể nhận `ChatClient` đã được cấu hình cho tác vụ hỗ trợ. Khi chuyển môi trường hoặc thay provider, thay đổi được thực hiện tại cấu hình và wiring của client. Nếu cần nhiều provider cùng tồn tại, hãy tạo các client/model bean có tên rõ ràng và inject đúng bean bằng qualifier; không dựa vào thứ tự khởi tạo hoặc giả định một bean mặc định sẽ luôn là đích mong muốn.

## 5. Chọn model hay deployment theo tiêu chí nào?

Trước khi cấu hình, hãy kiểm tra các thuộc tính sau:

- **Khả năng:** model có hỗ trợ chat, structured output, tool calling, streaming, hình ảnh hoặc âm thanh cần thiết không?
- **Giới hạn:** context window, giới hạn token đầu ra, tốc độ request và quota có phù hợp không?
- **Chất lượng:** model có đáp ứng ngôn ngữ, độ chính xác và dạng tác vụ của ứng dụng không?
- **Chi phí và độ trễ:** giá đầu vào/đầu ra, thời gian phản hồi và mức tải có phù hợp với ngân sách không?
- **Khu vực và dữ liệu:** endpoint, region và chính sách lưu trữ/xử lý dữ liệu có đáp ứng yêu cầu hệ thống không?
- **Vòng đời:** model ID có phiên bản cố định không, alias có thể thay đổi không, deployment do ai quản lý và quy trình cập nhật là gì?

Không nên chọn model chỉ dựa vào tên hoặc thế hệ. Một model mới hơn không tự động tốt hơn cho mọi tác vụ, và một deployment có tên ổn định không đồng nghĩa cấu hình phía sau luôn ổn định.

## 6. Quản lý thay đổi và tránh trôi cấu hình

Một cấu hình có thể thay đổi hành vi mà không cần sửa mã nguồn. Các trường hợp thường gặp gồm alias provider được cập nhật, deployment được trỏ sang phiên bản khác, model ID thay đổi chính sách hỗ trợ hoặc endpoint chuyển vùng.

Đối với production, nên:

1. Ghi rõ provider, endpoint/region và model ID hoặc deployment name được dùng.
2. Nếu provider cho phép, ưu tiên phiên bản model đã được kiểm tra và ghi lại chính sách nâng cấp.
3. Quản lý alias ứng dụng trong cấu hình có kiểm soát phiên bản; ghi nhận ai thay đổi, thời điểm và lý do.
4. Kiểm thử lại chất lượng, schema, tool calling, streaming, độ trễ và chi phí trước khi chuyển đích.
5. Có kế hoạch quay lui về cấu hình đã biết khi model hoặc deployment mới gây suy giảm.

Không nên log bí mật như API key. Có thể ghi provider, model ID, deployment name, phiên bản cấu hình và correlation ID để truy vết. Nếu provider trả metadata model thực tế, hãy lưu metadata cần thiết đó cùng request; đừng giả định mọi provider đều trả về cùng mức thông tin.

## 7. Fallback và định tuyến nhiều model

Một ứng dụng có thể định tuyến các tác vụ khác nhau đến các model khác nhau, hoặc dùng model dự phòng khi provider chính gặp sự cố. Khi thiết kế fallback, cần xác định rõ:

- Lỗi nào được phép chuyển sang đích dự phòng: lỗi tạm thời, hết quota, timeout hay cả lỗi chất lượng?
- Model dự phòng có đáp ứng cùng schema, ngôn ngữ, khả năng tool và giới hạn dữ liệu không?
- Hệ thống có ghi lại đích thực tế đã xử lý request để điều tra chi phí và chất lượng không?
- Việc chuyển model có làm thay đổi cam kết dữ liệu, region hoặc chính sách bảo mật không?

Fallback không nên diễn ra âm thầm nếu nó làm thay đổi đáng kể chất lượng, chi phí hoặc vị trí xử lý dữ liệu. Với tác vụ quan trọng, có thể trả lỗi rõ ràng hoặc yêu cầu quy trình phê duyệt thay vì tự chuyển sang một model có đặc tính khác.

## 8. Các lỗi cấu hình thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Provider báo không tìm thấy model | Gửi tên hiển thị thay vì model ID API yêu cầu | Đối chiếu model ID trong tài liệu/API của provider |
| Deployment không tồn tại | Dùng tên model nền thay cho deployment name hoặc chọn sai tài nguyên | Kiểm tra deployment trong project/resource và endpoint tương ứng |
| Request đến sai model | Alias trỏ đến đích khác dự kiến hoặc biến môi trường ghi đè cấu hình | Kiểm tra giá trị cấu hình cuối cùng và ánh xạ alias |
| Local chạy được nhưng production lỗi | Secret, endpoint, region hoặc deployment khác nhau | So sánh metadata cấu hình không nhạy cảm giữa các môi trường |
| Kết quả thay đổi sau khi triển khai | Alias/deployment/model version hoặc tham số đã thay đổi | Đối chiếu model thực tế, phiên bản cấu hình và prompt version |
| Không dùng được tính năng mong muốn | Model hoặc deployment không hỗ trợ capability đó | Kiểm tra ma trận khả năng của đúng model và provider |

Khi nhận lỗi, cần giữ nguyên thông tin chẩn đoán hữu ích từ provider trong log nội bộ có kiểm soát, đồng thời chuyển thông báo an toàn và dễ hiểu đến người dùng. Không trả API key, endpoint nội bộ hoặc chi tiết xác thực trong response công khai.

## 9. Tự kiểm tra

1. Họ mô hình và model ID khác nhau như thế nào?
2. Alias do provider quản lý khác alias do ứng dụng quản lý ở quyền kiểm soát và vòng đời ra sao?
3. Vì sao deployment name có thể khác tên model nền?
4. Trong ví dụ cấu hình Azure OpenAI, giá trị nào xác định tài nguyên endpoint và giá trị nào chọn deployment?
5. Vì sao giữ nguyên alias hoặc deployment name không bảo đảm model được phục vụ không thay đổi?
6. Khi chuyển model production, cần kiểm tra những khía cạnh nào ngoài việc request có trả về thành công?

Khi đọc một cấu hình Spring AI, hãy xác định provider trước, sau đó xem trường chọn đích đang yêu cầu model ID, alias hay deployment name. Tiếp theo, truy vết ánh xạ đến model thực tế và ghi nhận phiên bản cấu hình. Cách đọc này giúp lựa chọn model có chủ đích và vận hành ứng dụng ổn định hơn.
