# Kiểm tra tính năng tùy chọn trước khi gọi hoặc đăng ký handler

Trong **Spring AI MCP** (Spring AI tích hợp **Model Context Protocol**), một ứng dụng có thể giao tiếp với nhiều MCP Server hoặc MCP Client chạy các phiên bản, cấu hình và chính sách khác nhau. Không phải đối tác nào cũng hỗ trợ đầy đủ mọi khả năng của giao thức. Vì vậy, **trước khi gọi một phương thức tùy chọn hoặc đăng ký handler cho phương thức đó, phải kiểm tra khả năng thực tế của phiên giao tiếp và xác định bên nào chịu trách nhiệm cung cấp tính năng**.

Bài học thuộc chương **Hợp đồng giao thức và tương thích phiên bản**. Nội dung nối kiến trúc MCP Server, MCP Client và ChatClient với cách đọc **capabilities**, kiểm tra tool/resource/prompt, chọn phương án dự phòng và kiểm thử trường hợp đối tác không hỗ trợ tính năng. Đây cũng là kỹ năng cần thiết khi đổi transport, nâng cấp Spring AI/MCP SDK hoặc áp chính sách quyền truy cập cho các thao tác AI.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **phiên bản giao thức**, **capability được công bố**, **đối tượng cụ thể được liệt kê**, **quyền được cấp** và **API mà SDK đang cung cấp**.
2. Đọc thông tin năng lực của hai phía trong quá trình **initialize**, đặc biệt các tính năng **tools**, **resources**, **prompts**, **logging**, **completions**, **roots**, **sampling** và **elicitation**.
3. Kiểm tra capability ở đúng phía trước khi gửi yêu cầu MCP hoặc dùng một tính năng con như **resources/subscribe**.
4. Đăng ký handler nhất quán với capability mà ứng dụng chủ động công bố; không quảng cáo một tính năng chưa thể xử lý.
5. Gắn MCP tool vào Spring AI ChatClient mà không giả định mọi server đều có cùng bộ công cụ.
6. Thiết kế fallback và thử các tình huống thiếu capability, đổi phiên bản, mất kết nối, thu hồi quyền hoặc thay đổi danh sách tool.

## 2. Tình huống thực tế: cùng một host, nhiều MCP Server

Một ứng dụng trợ lý vận hành có **ChatClient** và kết nối đến hai MCP Server:

- **Server A – Warehouse MCP**: hỗ trợ **tools** để tra cứu tồn kho; hỗ trợ **resources** nhưng **không** cho đăng ký nhận thông báo cập nhật tài nguyên.
- **Server B – Docs MCP**: hỗ trợ **resources** và **resources/subscribe** để nhận thông báo khi tài liệu thay đổi; **không** cung cấp tool nghiệp vụ.

Người dùng hỏi: “Còn bao nhiêu chiếc SKU-18 và khi nào tài liệu quy trình nhập kho được cập nhật?”

Ứng dụng phải quyết định:

1. Có được gửi **tools/list** đến Warehouse MCP không?
2. Tool **get_stock** có tồn tại trong danh sách hiện tại không?
3. Có được gửi **resources/subscribe** đến Warehouse MCP để theo dõi tài liệu không?
4. Có thể đăng ký nhận cập nhật tài liệu trên Docs MCP không?
5. Nếu người dùng không được phép đọc SKU-18 hoặc tài liệu, capability có cho phép bỏ qua xác thực không?

Đáp án cốt lõi: **khả năng phải được kiểm tra theo từng phiên và từng tính năng**. Warehouse MCP có **tools** mới đủ điều kiện để kiểm tra danh sách tool; chỉ khi tìm thấy **get_stock** và quyền truy cập cho phép, ứng dụng mới gọi tool đó. Docs MCP có **resources.subscribe** thì mới có cơ sở để gửi lời gọi subscribe. Một server có **resources** chưa chắc hỗ trợ **resources/subscribe**.

## 3. Năm lớp cần phân biệt trước khi bật tính năng

| Lớp kiểm tra | Câu hỏi cần trả lời | Vì sao chưa đủ nếu chỉ kiểm tra lớp này? |
|---|---|---|
| **Protocol version** | Hai phía đã chọn phiên bản MCP mà client/server hiểu chưa? | Một phiên bản giao thức định nghĩa được tính năng không đồng nghĩa phiên cụ thể đã bật tính năng đó. |
| **Negotiated/advertised capabilities** | Phía nhận có công bố capability liên quan trong **initialize** không? | Capability nhóm như **tools** không chứng minh tool cụ thể đang tồn tại. |
| **Danh sách và thông tin đối tượng** | Tool, resource URI, prompt có được liệt kê hoặc có thể truy cập qua cơ chế hợp lệ không? | Đối tượng tồn tại chưa chứng minh người dùng hiện tại có quyền thực hiện thao tác. |
| **Chính sách và trạng thái runtime** | Quyền truy cập, cấu hình server, giới hạn tài nguyên, kết nối hiện tại có cho phép không? | Một hoạt động hợp lệ lúc trước có thể bị thu hồi quyền hoặc ngắt phiên. |
| **Hỗ trợ trong SDK/ứng dụng** | Phiên bản Spring AI, MCP Java SDK, transport và handler cục bộ có triển khai phương thức đó không? | Giao thức hỗ trợ nhưng SDK hoặc ứng dụng chưa triển khai thì vẫn không thể gọi an toàn. |

**Không nên chỉ kiểm tra số phiên bản** rồi suy ra “server chắc chắn có sampling” hoặc “client chắc chắn nhận notifications”. Nền tảng để quyết định là **khả năng mà đối tác thực sự công bố**, đi kèm điều kiện của tính năng con, trạng thái hiện tại và chính sách bảo mật.

Ngoài ra cần phân biệt hai nghĩa của từ **hỗ trợ**:

- **Hỗ trợ về hợp đồng**: một phía công bố và có handler phù hợp với phương thức/notification.
- **Được phép sử dụng**: tác vụ và danh tính cụ thể đã qua xác thực, ủy quyền và giới hạn nghiệp vụ.

Capability là tín hiệu về **khả năng kỹ thuật**, không phải giấy phép vượt qua authorization.

## 4. Capability xuất hiện ở đâu trong vòng đời MCP?

### 4.1. Bắt tay initialize và xác nhận phiên

Trên một kết nối mới, MCP Client gửi **initialize**, trong đó có phiên bản giao thức mà nó đề xuất, thông tin client và những khả năng **phía client** cung cấp. MCP Server đáp lại với phiên bản giao thức được lựa chọn, thông tin server và những khả năng **phía server** cung cấp. Sau khi hoàn tất trình tự khởi tạo (bao gồm thông báo **notifications/initialized** theo giao thức), các thao tác bình thường mới được thực hiện.

Sơ đồ:

~~~mermaid
sequenceDiagram
    autonumber
    participant C as MCP Client / Host
    participant S as MCP Server
    C->>S: initialize {protocolVersion, clientInfo, clientCapabilities}
    S-->>C: {protocolVersion, serverInfo, serverCapabilities}
    Note over C,S: Kiểm tra phiên bản và khả năng hỗ trợ
    C->>S: notifications/initialized
    C->>C: Xây capability snapshot của phiên
    alt Có serverCapabilities.tools
        C->>S: tools/list
        S-->>C: Danh sách tools
    else Không có tools
        C->>C: Ẩn chức năng gọi tool từ server này
    end
~~~

Ví dụ thông điệp **initialize** được rút gọn (giá trị **2025-06-18** là một **phiên bản minh họa**, không phải khẳng định phiên bản mới nhất):

~~~json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "initialize",
  "params": {
    "protocolVersion": "2025-06-18",
    "clientInfo": {
      "name": "spring-ai-operations-host",
      "version": "1.0.0"
    },
    "capabilities": {
      "roots": { "listChanged": true },
      "sampling": {}
    }
  }
}
~~~

Ví dụ phản hồi từ MCP Server:

~~~json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "protocolVersion": "2025-06-18",
    "serverInfo": {
      "name": "warehouse-mcp",
      "version": "1.0.0"
    },
    "capabilities": {
      "tools": { "listChanged": true },
      "resources": { "listChanged": true },
      "logging": {}
    }
  }
}
~~~

Có thể suy ra từ phản hồi **minh họa**:

- Server công bố **tools**, vì vậy client có thể dùng **tools/list** và, sau khi xác định tool cụ thể, gửi **tools/call**.
- **tools.listChanged: true** thể hiện server có thể phát thông báo khi danh sách tool thay đổi.
- Server công bố **resources** nhưng **không** công bố **resources.subscribe: true**, nên client không được mặc nhiên sử dụng **resources/subscribe**.
- Server công bố **logging** nên có thể cung cấp tính năng liên quan, chẳng hạn nhận yêu cầu đặt mức log nếu SDK/phiên bản và chính sách tương ứng hỗ trợ.
- Server **không** công bố **prompts** hoặc **completions**; client phải xử lý các khả năng đó là không sẵn có trong phiên này.

**Đừng đảo chiều capabilities:** **sampling** xuất hiện trong **client.capabilities** ở ví dụ vì đó là khả năng client cung cấp để server có thể yêu cầu tạo nội dung với mô hình thông qua host. Ngược lại, **tools** trong **server.capabilities** vì MCP Server công bố công cụ để host sử dụng.

### 4.2. Phiên bản giao thức và capability là hai điều kiện khác nhau

Một client có thể hiểu cấu trúc **resources.subscribe** nhờ dùng SDK mới, nhưng server từ xa có thể không bật hoặc không triển khai thao tác đó. Ngược lại, server có thể quảng cáo capability mới nhưng ứng dụng host dùng phiên bản SDK chưa cung cấp API tương ứng.

Vì vậy, quy tắc chấp nhận thực thi một thao tác nên xem xét:

~~~text
CAN_USE_FEATURE =
    protocolVersionIsSupported
    AND localImplementationSupportsFeature
    AND remoteCapabilityAllowsFeature
    AND resourceOrToolIsAvailableIfApplicable
    AND policyAuthorizesRequest
    AND sessionIsReady
~~~

Biểu thức trên là mô hình tư duy; cách hiện thực phụ thuộc phương thức MCP cụ thể. Với tính năng không cần đối tượng được liệt kê, điều kiện **resourceOrToolIsAvailableIfApplicable** không cần kiểm tra danh sách. Với một số cơ chế tài nguyên, URI có thể được cung cấp qua mẫu URI hoặc từ một nguồn hợp lệ khác; **không có trong một trang danh sách** chưa đủ để kết luận URI không hợp lệ.

Trường hợp server trả về phiên bản mà client không hỗ trợ, client cần **dừng sử dụng phiên như thể đã tương thích**, xử lý lỗi/đàm phán theo giao thức và SDK, hoặc kết nối bằng một cấu hình tương thích được hỗ trợ. Không ép gọi tính năng mới chỉ vì server đã phản hồi initialize.

## 5. Ai công bố gì và phải kiểm tra ở phía nào?

| Tính năng / phương thức | Bên công bố capability | Bên thường khởi tạo lời gọi | Kiểm tra tối thiểu trước khi dùng |
|---|---|---|---|
| **tools/list**, **tools/call** | **Server: tools** | Client → Server | Server có **tools**; khi gọi có tên tool cụ thể hợp lệ và được cấp quyền. |
| **notifications/tools/list_changed** | **Server: tools.listChanged** | Server → Client | Server có công bố **listChanged**; client triển khai xử lý làm mới danh sách. |
| **resources/list**, **resources/read** | **Server: resources** | Client → Server | Server có **resources**; URI phù hợp, người dùng được phép đọc. |
| **resources/subscribe**, **resources/unsubscribe** | **Server: resources.subscribe** | Client → Server | Server có **resources** và **subscribe: true**; URI có thể theo dõi. |
| **notifications/resources/list_changed** | **Server: resources.listChanged** | Server → Client | Server công bố khả năng gửi thay đổi danh sách tài nguyên; client có xử lý notification. |
| **notifications/resources/updated** | Gắn với hỗ trợ subscription của resource | Server → Client | Client đã subscribe thành công; ánh xạ đúng URI/phiên và cập nhật cache phù hợp. |
| **prompts/list**, **prompts/get** | **Server: prompts** | Client → Server | Server có **prompts**; prompt name/arguments hợp lệ. |
| **notifications/prompts/list_changed** | **Server: prompts.listChanged** | Server → Client | Server công bố và client xử lý làm mới prompt. |
| **completion/complete** | **Server: completions** | Client → Server | Server có **completions**, request đúng kiểu nội dung hoàn thành. |
| **logging/setLevel** | **Server: logging** | Client → Server | Server có **logging**, mức log và chính sách phù hợp. |
| **roots/list** | **Client: roots** | Server → Client | Client đã công bố **roots**; chỉ cung cấp phạm vi được phép. |
| **sampling/createMessage** | **Client: sampling** | Server → Client | Client đã công bố **sampling**; host có chính sách phê duyệt và giới hạn nội dung. |
| **elicitation/create** (nếu phiên bản hỗ trợ) | **Client: elicitation** | Server → Client | Client đã công bố **elicitation**; host có tương tác người dùng/handler thích hợp. |

Bảng chỉ mô tả các nhóm thường gặp trong những phiên bản MCP có khả năng tương ứng. Một SDK hoặc phiên bản giao thức cụ thể có thể bổ sung, thay đổi hoặc không triển khai một số tính năng. **Không gửi phương thức chỉ dựa vào bảng**: xác nhận phiên bản, tài liệu của SDK đang sử dụng và capability thực tế từ phiên.

Các thuộc tính con như **listChanged** và **subscribe** là những cam kết **riêng**. Có **resources** không suy ra có **subscribe**; có **tools** không suy ra có **listChanged**. Khi không thấy thuộc tính con, ứng dụng phải coi cam kết tùy chọn đó **chưa được công bố**.

## 6. Quy trình kiểm tra trước khi gửi một lời gọi MCP

Một thao tác đáng tin cậy đi qua các bước sau:

1. **Chọn phiên kết nối** đến đúng MCP Server; xác nhận phiên đã initialize thành công và đang hoạt động.
2. **Đọc capability của bên nhận** từ trạng thái phiên; đừng dùng capability của server A để quyết định gọi server B.
3. **Kiểm tra tính năng con**: nếu định subscribe, kiểm tra thêm **resources.subscribe**; nếu cần thông báo đổi danh sách, kiểm tra **listChanged**.
4. **Tra cứu đối tượng cụ thể** nếu thao tác yêu cầu tool name, prompt name hoặc URI; xử lý danh sách phân trang và thay đổi động theo SDK.
5. **Áp chính sách** trước khi gọi: danh tính, tenant, vai trò, tham số, rate limit, timeout và xác nhận khi thao tác có tác dụng phụ.
6. **Gửi yêu cầu**, nhận kết quả hoặc lỗi có phân loại; nếu phiên bị ngắt hoặc server báo không hỗ trợ, hủy giả định cũ và cập nhật trạng thái.

### Ví dụ: kiểm tra trước khi tools/call

~~~mermaid
flowchart TD
    A["Muốn gọi get_stock"] --> B{"Phiên MCP đã sẵn sàng?"}
    B -- Không --> X["Báo không khả dụng / thử kết nối lại theo chính sách"]
    B -- Có --> C{"Server công bố tools?"}
    C -- Không --> Y["Ẩn đường gọi tool; chọn cách khác"]
    C -- Có --> D["Lấy hoặc làm mới danh sách tool"]
    D --> E{"Có get_stock và schema phù hợp?"}
    E -- Không --> Y
    E -- Có --> F{"Người dùng có quyền tra SKU này?"}
    F -- Không --> Z["Từ chối truy cập"]
    F -- Có --> G["tools/call với đối số đã kiểm tra"]
    G --> H{"Kết quả hợp lệ?"}
    H -- Có --> I["Đưa dữ liệu có kiểm soát cho ChatClient"]
    H -- Không --> J["Phân loại lỗi; fallback an toàn"]
~~~

Một server tuy công bố **tools** vẫn có thể không có **get_stock** tại thời điểm kiểm tra. Đồng thời, vì danh sách tool có thể thay đổi, **kết quả khám phá không đảm bảo lời gọi sau đó sẽ thành công**. Đây là một tình huống thay đổi trạng thái giữa lúc kiểm tra và lúc thực thi (time-of-check/time-of-use). Cần bắt và xử lý lỗi ở lời gọi thực tế.

### Ví dụ: đọc tài nguyên và theo dõi cập nhật

~~~text
if server.capabilities.resources is absent:
    disable_resource_feature()
else:
    content = resources/read(uri)  # còn phải kiểm tra quyền và URI
    if server.capabilities.resources.subscribe is true:
        resources/subscribe(uri)
        register_local_update_handling_for_this_subscription()
    else:
        show_static_content()
        # Có thể làm mới bằng resources/read khi cần nếu chính sách cho phép
~~~

**resources/subscribe** là một thao tác ở phía client gửi đến server. **Handler xử lý notifications/resources/updated** ở phía client chỉ có ích nếu ứng dụng thực sự có luồng subscription và transport/SDK có thể nhận notification. Không nên đăng ký handler rồi giả định rằng server tự động bật subscription.

## 7. Kiểm tra trước khi đăng ký handler: hai chiều khác nhau

Trong MCP, **handler** là mã tiếp nhận request hoặc notification cho một phương thức. Có hai tình huống dễ bị nhầm:

- **Ứng dụng triển khai MCP Server**: đăng ký handler cho các phương thức mà server chủ động cung cấp, chẳng hạn tool, resource, prompt hoặc completion; phải công bố capability tương ứng.
- **Ứng dụng triển khai MCP Client/Host**: đăng ký handler cho các phương thức mà client chủ động cung cấp để server có thể gọi ngược, chẳng hạn roots, sampling hoặc elicitation; phải công bố capability tương ứng từ phía client.

### 7.1. Nếu mình là server: đăng ký handler trước rồi công bố trung thực

Ví dụ đội phát triển dự định hỗ trợ **resources/subscribe**, nhưng backend hiện chưa có sự kiện cập nhật tài nguyên. Nếu server vẫn quảng cáo **resources.subscribe: true**, đối tác sẽ gửi **resources/subscribe** và nhận lỗi. Cách triển khai đúng là:

1. Xác định backend có tạo được sự kiện thay đổi và transport/SDK xử lý được luồng notification hay không.
2. Đăng ký handler **resources/subscribe** và **resources/unsubscribe**, quản lý vòng đời subscription và thông báo cập nhật **nếu** khả năng thực sự tồn tại.
3. Chỉ khi đầy đủ điều kiện, công bố **resources.subscribe: true** trong capabilities trả về initialize.
4. Nếu không hỗ trợ, vẫn có thể công bố **resources** để cho phép đọc tài nguyên nhưng **không** công bố **subscribe**.

Đây là **mã giả Java** biểu diễn nguyên tắc; các kiểu **FeatureFlags**, **Handlers**, **ServerAdvertisement** chỉ là abstraction do ví dụ đặt ra, **không phải tên API của Spring AI/MCP Java SDK**:

~~~java
boolean canReadResources = resourceStore.supportsRead();
boolean canSubscribe =
    canReadResources
    && resourceStore.supportsChangeEvents()
    && localSdk.supportsResourceSubscriptions();

if (canReadResources) {
    handlers.register("resources/read", resourceReadHandler);
    advertisement.resourcesEnabled(true);
}

if (canSubscribe) {
    handlers.register("resources/subscribe", subscriptionHandler);
    handlers.register("resources/unsubscribe", unsubscribeHandler);
    advertisement.resourceSubscribeEnabled(true);
}

// Hoàn thiện handlers và capabilities trước khi phiên initialize
// trả về cho đối tác; cấu hình thực tế phụ thuộc SDK.
~~~

Tính năng **listChanged** cũng vậy: chỉ công bố **tools.listChanged: true** khi server có cơ chế phát **notifications/tools/list_changed** đúng lúc danh sách tool đổi. Nếu danh sách tool cố định thì không nhất thiết phải bật khả năng này.

### 7.2. Nếu mình là client: đăng ký handler cho khả năng gọi ngược

Giả sử một MCP Server muốn sử dụng **sampling/createMessage** để yêu cầu host gọi mô hình trong một quy trình. Request này đi **server → client**, không đi theo luồng **tools/call** thông thường.

Client chỉ nên công bố **sampling** khi thật sự có:

- Handler xử lý **sampling/createMessage**.
- Cơ chế cho phép hoặc từ chối việc server sử dụng mô hình theo chính sách của host.
- Giới hạn chi phí, token, dữ liệu gửi đến mô hình và khả năng đánh giá nội dung không đáng tin.
- Cách ghi nhận/kiểm toán yêu cầu sampling.

Mã giả:

~~~java
boolean samplingReady =
    hostPolicy.allowSampling()
    && modelGateway.isAvailable()
    && localSdk.supportsSamplingHandler();

if (samplingReady) {
    clientHandlers.register("sampling/createMessage", approvedSamplingHandler);
    clientAdvertisement.samplingEnabled(true);
}

// Không công bố sampling nếu chưa có handler/kiểm soát tương ứng.
// MCP Server phía xa phải xem clientCapabilities trước khi gọi ngược.
~~~

Nếu client không công bố **sampling**, MCP Server không được mặc định gửi **sampling/createMessage**. Thay vào đó, quy trình server cần đường đi khác hoặc trả lỗi tính năng không khả dụng theo hợp đồng ứng dụng.

Tương tự, server chỉ có thể hỏi **roots/list** khi client công bố **roots**; mỗi root phải được host giới hạn vào vùng dữ liệu thực sự có thể truy cập. Với **elicitation**, phải kiểm tra client capability và thiết kế tương tác có ý thức của người dùng, nhất là khi yêu cầu dữ liệu nhạy cảm.

### 7.3. Kiểm tra local trước, remote sau

Hai thao tác có thời điểm kiểm tra khác nhau:

| Thời điểm | Mục tiêu | Ví dụ |
|---|---|---|
| **Trước khi initialize / tạo session** | Xác định handler **cục bộ** đã sẵn sàng và **chỉ công bố khả năng mình thực sự cung cấp**. | Server đăng ký resource subscription handler rồi mới quảng cáo **resources.subscribe**. |
| **Sau initialize, trước remote call** | Xác định **đối tác** đã công bố khả năng, đối tượng có tồn tại và chính sách cho phép. | Client kiểm tra **server.resources.subscribe** trước **resources/subscribe**. |
| **Khi đang xử lý request** | Tái kiểm tra quyền/trạng thái, bắt lỗi vì capability hay tài nguyên có thể thay đổi. | Server kiểm tra lại quyền đọc tài liệu trước khi trả nội dung. |
| **Sau reconnect / phiên thay đổi** | Bỏ cache gắn với phiên cũ, cập nhật handler/subscription phù hợp. | Client đọc lại **serverCapabilities** và danh sách tool. |

Không nên quyết định đăng ký handler cục bộ chỉ bằng cách xem capability của một đối tác bất kỳ. Handler cục bộ thể hiện **những gì phía mình có thể phục vụ**, trong khi capability của đối tác trả lời **những gì phía bên kia có thể phục vụ**.

## 8. Liên hệ với Spring AI MCP và ChatClient

Trong hệ sinh thái Spring AI:

- **MCP Server** có thể công bố các tool được bọc từ Java method hoặc **ToolCallbackProvider**; resource/prompt handlers tùy starter và phiên bản SDK.
- **MCP Client** dùng transport thích hợp để kết nối server, khám phá khả năng và tạo các **ToolCallback** từ tool của server khi tích hợp với Spring AI.
- **ChatClient** cung cấp danh sách tool callback cho mô hình để mô hình yêu cầu công cụ phù hợp; ứng dụng chịu trách nhiệm điều phối và thực thi.

Đường đi điển hình:

~~~mermaid
flowchart LR
    A["Người dùng"] --> B["Spring AI ChatClient"]
    B <--> L["LLM"]
    B --> C["MCP ToolCallbackProvider"]
    C --> D["MCP Client"]
    D <-->|"initialize / tools/list / tools/call"| E["MCP Server"]
    E --> F["Business Service"]
    D -.-> G["Capability snapshot"]
    G -.-> C
~~~

**Điểm kiểm soát thực tế:** Host chỉ đưa vào ChatClient những tool đã được khám phá đúng server và đã được phép dùng trong ngữ cảnh hiện tại. Dù model có phát sinh một yêu cầu tool, callback vẫn phải xử lý kết quả lỗi nếu server bị ngắt, tool bị xóa hoặc quyền thay đổi.

### 8.1. Mã giả cho bộ lọc capability ở host

Đoạn sau mô tả **thiết kế ứng dụng**, không cam kết compile với một phiên bản thư viện cụ thể. Các tên **McpConnectionView**, **DiscoveredTool** và **AuthorizedToolCallbackAdapter** là kiểu minh họa để làm rõ điều kiện. Khi triển khai, ánh xạ chúng đến API của MCP Java SDK và Spring AI mà dự án sử dụng.

~~~java
List<ToolCallback> callbacksForUser(
    McpConnectionView session,
    UserIdentity user
) {
    if (!session.isInitialized() || !session.isConnected()) {
        return List.of();
    }
    if (!session.serverCapabilities().supportsTools()) {
        return List.of();
    }

    List<DiscoveredTool> remoteTools = session.listToolsAllPages();
    return remoteTools.stream()
        .filter(tool -> policy.mayExposeTool(user, tool.name()))
        .map(tool -> new AuthorizedToolCallbackAdapter(
            tool,
            arguments -> {
                policy.checkArguments(user, tool.name(), arguments);
                return session.callTool(tool.name(), arguments);
            }
        ))
        .map(adapter -> (ToolCallback) adapter)
        .toList();
}
~~~

Cần lưu ý:

1. **Kiểm tra capability trước khi khám phá**: nếu server không công bố **tools**, đừng gọi **tools/list** chỉ để “thử xem”.
2. **Đọc đủ dữ liệu khi danh sách phân trang**: không hiểu trang đầu là toàn bộ danh sách.
3. **Lọc theo người dùng/tác vụ**: không đưa toàn bộ tool quản trị vào prompt của mọi người dùng.
4. **Kiểm tra lại khi thực thi**: nếu lúc khám phá người dùng có quyền nhưng sau đó bị thu hồi, callback phải từ chối.
5. **Không tin đối số model tự tạo**: userId, tenantId, role hay xác nhận thao tác nhạy cảm cần lấy từ nguồn xác thực tin cậy.

Ở code thực, Spring AI thường cung cấp cơ chế tích hợp tool callback từ MCP client; bạn có thể sử dụng provider này và **bao bọc/lọc các callback theo chính sách**, thay vì viết lại toàn bộ MCP client hoặc thay đổi cách tuần tự hóa giao thức.

### 8.2. Tool discovery không giống capability negotiation

Ngay cả khi server công bố:

~~~json
{
  "capabilities": {
    "tools": { "listChanged": true }
  }
}
~~~

thì chưa thể chắc chắn có tool **get_stock**. Cần kiểm tra kết quả **tools/list**. Ví dụ danh sách giả lập:

~~~json
{
  "tools": [
    {
      "name": "get_stock",
      "description": "Tra cứu tồn kho theo SKU",
      "inputSchema": {
        "type": "object",
        "properties": {
          "sku": { "type": "string" }
        },
        "required": ["sku"]
      }
    }
  ]
}
~~~

Bộ lọc tool của host chỉ cho phép **get_stock** khi đáp ứng chính sách của người dùng. Nếu server gửi **notifications/tools/list_changed**, host đánh dấu cache tool đã cũ, lấy lại danh sách rồi cập nhật các callback được sử dụng cho những lượt chat tiếp theo theo cơ chế lifecycle của ứng dụng.

Không nên giữ một **ToolCallback** cũ mãi và giả định tên tool vẫn hợp lệ. Cũng không nên giả định callback provider tự động cập nhật khi mọi notification xuất hiện: kiểm tra khả năng thực tế và cơ chế refresh của starter/SDK đang dùng.

## 9. Hành vi dự phòng khi thiếu tính năng

Fallback phải giữ đúng mục tiêu và hạn chế rủi ro nghiệp vụ. Một số cách xử lý phù hợp:

| Tính năng mong muốn | Khả năng thực tế | Fallback gợi ý |
|---|---|---|
| Nhận thay đổi resource theo thời gian gần thực | Có **resources**, không có **subscribe** | Đọc bằng **resources/read** khi người dùng yêu cầu, hoặc refresh có giới hạn nếu ứng dụng cho phép. |
| Tự cập nhật danh sách tool | Có **tools**, không có **tools.listChanged** | Khám phá lại khi reconnect hoặc khi có tín hiệu thay đổi cấu hình đáng tin; không chờ notification không được hứa hẹn. |
| Lấy prompt template từ server | Không có **prompts** | Dùng prompt nội bộ đã được quản lý, hoặc thông báo tính năng chưa khả dụng. |
| Tự động gợi ý completion | Không có **completions** | Bỏ tự hoàn thành, hoặc dùng cơ chế nhập liệu cục bộ. |
| Server yêu cầu sampling từ host | Client không có **sampling** | Server bỏ qua bước lấy gợi ý từ model, chuyển quy trình khác hoặc trả lỗi giải thích; không ép gọi ngược. |
| Server cần roots của host | Client không có **roots** | Chỉ dùng tài nguyên mà server có quyền độc lập; không suy đoán đường dẫn hoặc đọc thư mục host. |
| Tool gọi từ ChatClient | Server có **tools** nhưng không có tool mong muốn | Ẩn chức năng hoặc trả câu trả lời minh bạch về giới hạn; không bịa dữ liệu. |

Fallback không đồng nghĩa tự động sử dụng một nguồn khác có cùng dữ liệu. Nếu chuyển từ Server A sang Server B, cần áp lại kiểm tra quyền, bảo mật dữ liệu và tính đúng đắn của nguồn.

### Từ chối thay vì cố thử

Có trường hợp nên dừng ngay: **tool thực hiện thanh toán/hủy đơn**, **yêu cầu sampling có chi phí hoặc rủi ro dữ liệu**, **truy cập root chứa file nội bộ**, **đối tác có phiên bản không tương thích**, hoặc **không xác định được quyền**. Việc thử gọi để xem “có hoạt động không” có thể tạo tác dụng phụ hoặc tiết lộ dữ liệu.

Với chức năng chỉ đọc, client vẫn nên tôn trọng capability; thử gọi phương thức chưa được công bố vừa làm tăng lỗi khó hiểu vừa khiến hành vi phụ thuộc vào ngoại lệ không được bảo đảm.

## 10. Khả năng động, cache và thay đổi phiên

### 10.1. Dùng capability snapshot theo session

**Capabilities trả về khi initialize thuộc ngữ cảnh của kết nối/phiên đã khởi tạo**. Không sao chép snapshot đó thành cấu hình chung cho mọi server hoặc mọi người dùng. Khi kết nối bị mất và thiết lập lại, phải đọc khả năng mới thay vì tiếp tục dùng trạng thái cũ vô thời hạn.

Ví dụ thay đổi:

~~~text
Phiên #1 đến Warehouse MCP:
    server.tools = true
    server.tools.listChanged = true
    tools/list = [get_stock, reserve_stock]

Server nâng cấp/cập nhật chính sách, client reconnect.

Phiên #2:
    server.tools = true
    server.tools.listChanged = false
    tools/list = [get_stock]

Host phải:
    - Cập nhật capability snapshot.
    - Không chờ tools/list_changed nếu không được công bố.
    - Không đưa reserve_stock vào tool callbacks của phiên mới.
    - Xử lý request cũ phù hợp nếu người dùng đang có tác vụ dang dở.
~~~

Nếu danh sách tool thay đổi khi đang hoạt động, **tools.listChanged** cho biết server có thể thông báo danh sách biến động. Client nhận thông báo rồi **truy vấn lại nguồn sự thật**, không suy ra chính xác tool nào đã thêm/xóa từ tên notification. Với **resources.listChanged** và **prompts.listChanged**, nguyên tắc làm mới danh sách tương tự.

### 10.2. Không trộn lẫn capability với thay đổi quyền

Một server có thể công bố **tools** cho cả tổ chức nhưng chỉ cho nhóm kế toán gọi một số tool. Server cũng có thể thay đổi danh sách tool theo danh tính hoặc cấu hình. Khi người dùng đăng xuất, đổi tenant hoặc bị thu hồi quyền, host phải làm mới hoặc lọc lại tập công cụ phù hợp dù **capability** kỹ thuật của server không đổi.

Thông báo **listChanged** không thay thế cơ chế kiểm soát authorization. Phía server vẫn phải kiểm tra quyền ngay trước khi đọc/ghi dữ liệu nghiệp vụ.

### 10.3. Đăng ký nhận notification theo vòng đời

Khi một ứng dụng muốn **resources/subscribe**:

1. Đảm bảo phiên đã sẵn sàng và có **resources.subscribe**.
2. Gửi subscribe cho URI; chỉ ghi nhận subscription thành công nếu server xác nhận đúng.
3. Ánh xạ notification nhận được với URI, phiên và quyền liên quan.
4. Khi không còn cần cập nhật, **unsubscribe** theo giao thức.
5. Khi reconnect, không mặc nhiên xem các subscription của phiên cũ còn hiệu lực; khởi tạo lại khi phù hợp và được phép.

Khi chạy nhiều instance, cần bảo đảm mỗi instance quản lý session/subscription của mình phù hợp với cơ chế transport và kiến trúc kết nối. Không tái sử dụng sai session ID hoặc biến callback toàn cục thành trạng thái không gắn kết với kết nối.

## 11. Vấn đề tương thích phiên bản và transport

**Capability negotiation** là một phần của hợp đồng giao thức nhưng tính khả dụng thực tế còn phụ thuộc bộ thư viện và transport.

| Điểm thay đổi | Tác động đến feature gating | Cách kiểm soát |
|---|---|---|
| Nâng phiên bản **MCP Java SDK** | Có thể thêm API/handler/capability mới hoặc thay đổi cách đăng ký. | Đọc release notes và API đúng phiên bản; kiểm thử handshake và khả năng tùy chọn. |
| Nâng phiên bản **Spring AI starter** | Cách tạo MCP Client, ToolCallbackProvider, đăng ký tool hoặc resource/prompt có thể thay đổi. | Kiểm tra wiring, tool discovery và tích hợp ChatClient. |
| Chuyển **stdio** sang **Streamable HTTP** | Khác cách mở/duy trì kết nối, xác thực, session và nhận notification. | Kiểm thử initialize, reconnect, routing notification và timeout trên transport mới. |
| Sử dụng một **server cũ** | Có thể thiếu capabilities/subfeatures mới. | Dùng tập tính năng thực tế được công bố, có fallback hoặc từ chối an toàn. |
| Dùng **server có extension riêng** | Extension không nhất thiết tương thích với client chuẩn. | Đàm phán qua cơ chế **experimental** khi thích hợp, kiểm tra namespace/extension, cô lập logic phụ thuộc nhà cung cấp. |

**stdio** thường được dùng khi host quản lý tiến trình MCP Server cục bộ; **Streamable HTTP** phù hợp nhiều triển khai server qua mạng. Với các cơ chế HTTP/SSE lịch sử, phải kiểm tra loại giao thức và API của hai phía. Đổi transport **không được suy ra** việc tools/resources/prompts hoặc các subfeature tự động đổi từ tắt sang bật.

Không nên viết:

~~~java
// Sai về mặt tư duy: "server dùng HTTP nên chắc chắn support subscription"
if (transport.equals("HTTP")) {
    callResourceSubscribe(uri);
}
~~~

Tư duy đúng là:

~~~text
if session.isReady
   AND serverCapabilities.resources.subscribe == true
   AND localSdk.canSendSubscriptionRequest
   AND resourcePolicy.allowsSubscribe(user, uri):
       resources/subscribe(uri)
else:
       useSafeFallbackOrReportUnavailable()
~~~

Đây là mô hình điều kiện; phương thức kiểm tra thực tế phải dựa trên các lớp của SDK đang sử dụng.

## 12. Phân biệt lỗi capability, lỗi giao thức và lỗi nghiệp vụ

Nếu bỏ kiểm tra feature trước khi gọi, lỗi phát sinh có thể khó phân loại. Tách lỗi theo lớp giúp xử lý chính xác:

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| **tools/list** không khả dụng | Server không công bố **tools**, session chưa sẵn sàng hoặc client sai phiên bản. | Dừng gọi, xem initialize/capabilities và compatibility. |
| **get_stock** không được tìm thấy | Tool không được liệt kê, tên không khớp, quyền khiến tool bị ẩn hoặc danh sách cũ. | Làm mới danh sách nếu hợp lệ; không tự chế tên thay thế. |
| Server phản hồi lỗi phương thức không tồn tại | Client gọi method không được hỗ trợ hoặc cấu hình handler sai. | So capability, đường dẫn đăng ký handler, phiên bản SDK và method name. |
| Subscription không thành công | Thiếu **resources.subscribe**, URI không hợp lệ, quyền thiếu hoặc không còn session. | Chuyển sang đọc theo yêu cầu nếu được phép; phân loại lỗi. |
| Nhận notification nhưng không cập nhật cache | Client không gắn handler, sai session/URI hoặc bỏ qua cập nhật danh sách. | Kiểm tra notification handler và cơ chế invalidation. |
| Lỗi **permission denied** | Danh tính không có quyền sử dụng tool hoặc tài nguyên. | Từ chối; capability **true** không phải dấu hiệu cho phép. |
| Model tạo đối số tool sai schema | Model suy luận sai hoặc mô tả/schema không phù hợp. | Xác thực đối số, phản hồi lỗi an toàn, chỉnh mô tả tool nếu cần. |
| Sau reconnect, feature “biến mất” | Capability hoặc danh sách đã khác phiên trước. | Xóa snapshot cũ và khám phá lại cho phiên mới. |

Ở lớp MCP, **lỗi giao thức/JSON-RPC** (chẳng hạn method không hợp lệ) khác với **tool result báo lỗi nghiệp vụ** (ví dụ tool tra cứu báo không tìm thấy đơn). Khi thiết kế logging, cần phân loại hai nhóm, gắn trace ID và tuyệt đối tránh đưa nội dung lỗi nhạy cảm vào câu trả lời tự nhiên của ChatClient.

Không retry một thao tác chỉ vì thông báo lỗi chứa “unsupported” hoặc “method not found”. Nếu capability thiếu, retry cùng lời gọi thường chỉ lặp lại lỗi. Nếu server bất ngờ không triển khai một handler mà nó đã công bố, đó là một dấu hiệu cấu hình hoặc triển khai không nhất quán cần được báo và sửa.

## 13. Kiểm thử hợp đồng capability và đăng ký handler

Nên kiểm thử **mặt tích cực** (tính năng có hỗ trợ) lẫn **mặt tiêu cực** (tính năng không hỗ trợ). Dưới đây là bộ tình huống dành cho MCP Server/Client kết nối với ứng dụng Spring AI ChatClient:

| Mã | Điều kiện giả lập | Hành vi đúng kỳ vọng |
|---|---|---|
| **C01** | Server quảng cáo **tools** và liệt kê **get_stock**. | Host có thể tạo callback cho **get_stock** nếu người dùng có quyền; **tools/call** chạy đúng. |
| **C02** | Server không quảng cáo **tools**. | Host không gửi **tools/list/tools/call**, không đưa tool từ server này cho mô hình. |
| **C03** | Server có **tools** nhưng không có **get_stock**. | Host ẩn/không chọn tool đó; không gửi lời gọi theo tên đoán. |
| **C04** | Server có **resources** nhưng không có **subscribe**. | **resources/read** vẫn dùng được nếu có quyền; client không gửi **resources/subscribe**. |
| **C05** | Server công bố **resources.subscribe: true** và URI hợp lệ. | Subscribe thành công; notification được ánh xạ đúng URI/session; unsubscribe khi xong. |
| **C06** | Server có **tools.listChanged: true**, danh sách tool thay đổi. | Client nhận notification, refresh danh sách và cập nhật callback về sau. |
| **C07** | Server không có **tools.listChanged**. | Client không phụ thuộc notification; có kế hoạch làm mới hợp lệ khi cần. |
| **C08** | Client không công bố **sampling**. | Server không gửi **sampling/createMessage**; xử lý đường thay thế có kiểm soát. |
| **C09** | Client công bố **sampling** nhưng mô hình không khả dụng lúc runtime. | Handler từ chối/hồi đáp lỗi có kiểm soát; không chờ vô hạn hoặc tiết lộ dữ liệu. |
| **C10** | Người dùng không có quyền dù server có tool. | Lời gọi bị chặn ở policy/server/service, không lộ dữ liệu. |
| **C11** | Reconnect sang server với capabilities khác. | Host bỏ snapshot cũ và điều chỉnh tool/resource behavior theo phiên mới. |
| **C12** | Server công bố capability nhưng quên đăng ký handler. | Contract test phát hiện lỗi method unsupported, đánh dấu server sai hợp đồng. |
| **C13** | Trộn phiên bản SDK có hỗ trợ API khác nhau. | Chỉ những phương thức tương thích mới được bật; không dùng API không tồn tại. |
| **C14** | Cấu hình đổi từ stdio sang HTTP và có notification. | Gửi/nhận notification đúng phiên, xử lý timeout/reconnect, không dựa vào giả định transport. |

### Tổ chức test theo ba mức

**Unit test**: kiểm tra hàm quyết định capability với snapshot giả, mọi tổ hợp thiếu/present của **tools**, **resources.subscribe**, **sampling**, **listChanged**. Kiểm tra quyết định đăng ký handler cục bộ và capability advertisement nhất quán.

**Integration test**: chạy MCP Client/Server thử nghiệm với cùng transport cấu hình, bắt tay initialize, gửi request thật, xác minh handler được gọi hoặc không được gọi. Cần một bản server chỉ hỗ trợ capability cơ bản và một bản server hỗ trợ subfeature.

**End-to-end test**: dùng Spring AI ChatClient đặt câu hỏi khiến model muốn gọi tool, sau đó xác minh tool được lọc đúng theo danh tính, nhận kết quả và xử lý lỗi an toàn. Các kiểm thử quyết định feature không nên hoàn toàn phụ thuộc vào tính ngẫu nhiên của mô hình; ở lớp thấp hơn, gửi trực tiếp MCP request hoặc dùng fake model có phản hồi tool xác định.

### Ví dụ bảng kiểm điều kiện để test

~~~text
Session ready? | Server tools? | Tool exists? | Authorized? | Expected
---------------+---------------+--------------+-------------+----------------
No             | Any           | Any          | Any         | No tools/call
Yes            | No            | Any          | Any         | No tools/list
Yes            | Yes           | No           | Any         | No tools/call
Yes            | Yes           | Yes          | No          | Access denied
Yes            | Yes           | Yes          | Yes         | tools/call allowed
~~~

Bảng này mô tả **quyết định trước khi gọi**. Nó không bảo đảm **tools/call** sẽ thành công: server có thể mất kết nối, thay đổi dữ liệu hoặc từ chối theo trạng thái runtime tại thời điểm thực thi.

## 14. Bài tập thực hành

Xây dựng một host Spring AI tên **Operations Assistant** sử dụng hai MCP Server:

- **inventory-mcp** trả về capability **tools** và có tool **get_stock**.
- **manual-mcp** trả về capability **resources** nhưng **không** có **resources.subscribe**.

Yêu cầu:

1. Vẽ sơ đồ từ lúc hai phiên initialize đến lúc ChatClient được gắn danh sách tool phù hợp.
2. Viết hàm **canCallGetStock(session, user, sku)** dựa trên trạng thái kết nối, capability, danh sách tool và quyền.
3. Viết hàm **canSubscribeManualUpdates(session, user, uri)**; chỉ trả **true** nếu server công bố subscribe và người dùng được cấp quyền.
4. Viết cơ chế fallback khi server không hỗ trợ **resources.subscribe**: chỉ đọc tài liệu khi có yêu cầu, không chờ notification.
5. Mô phỏng trường hợp server khởi động lại, **get_stock** bị xóa; chứng minh host không cung cấp tool cũ cho lượt chat mới.
6. Mở rộng sang **sampling/createMessage**: mô tả vì sao host phải có handler được bảo vệ và quảng cáo client capability trước khi server có thể gửi request này.

### Gợi ý thiết kế lời giải

~~~java
// Pseudocode Java, tên kiểu đều là abstraction để minh họa logic.
boolean canCallGetStock(SessionView s, User user, String sku) {
    return s.isReady()
        && s.serverCapabilities().supportsTools()
        && s.availableToolNames().contains("get_stock")
        && policy.mayReadStock(user, sku);
}

boolean canSubscribeManualUpdates(
    SessionView s,
    User user,
    String uri
) {
    return s.isReady()
        && s.serverCapabilities().supportsResources()
        && s.serverCapabilities().supportsResourceSubscribe()
        && policy.mayReadResource(user, uri);
}
~~~

Với **get_stock**, quyền truy cập phải tiếp tục được kiểm tra trong MCP Server/dịch vụ nghiệp vụ, kể cả host đã lọc tool. Với **resources/subscribe**, chỉ trả **true** ở bước quyết định cho phép client **gửi lời gọi**; subscription thực sự chỉ được xem là tồn tại sau khi server xác nhận và vẫn phải tuân theo vòng đời phiên.

Tự đánh giá thiết kế bằng ba câu hỏi: **Đối tác có hứa hỗ trợ không? Ứng dụng của mình có xử lý được không? Người dùng có quyền không?** Một trong ba câu trả lời là **không** thì không nên thực thi tính năng tùy chọn đó.

## 15. Những nguyên tắc cần ghi nhớ

1. **Phiên bản MCP chỉ là nền tảng tương thích**; capability công bố trong **initialize** mới cho biết đối tác kích hoạt những khả năng nào trong phiên.
2. **Kiểm tra đúng bên và đúng chiều**: client kiểm tra **serverCapabilities** trước khi gọi tools/resources/prompts; server kiểm tra **clientCapabilities** trước khi yêu cầu sampling, roots hoặc elicitation.
3. **Khả năng nhóm không suy ra khả năng con**: **resources** không tự động bật **resources.subscribe**; **tools** không tự động bật **tools.listChanged**.
4. **Công bố khả năng phải đi cùng handler thật**: đăng ký handler cục bộ và cấu hình chính sách trước khi quảng cáo tính năng; xử lý lỗi runtime ngay cả khi đã công bố.
5. **Kiểm tra sự tồn tại và quyền** đối với tool, prompt, resource cụ thể; capability không thay thế authorization, JSON Schema hay kiểm tra nghiệp vụ.
6. **Làm mới theo vòng đời phiên**: reconnect, đổi server, đổi người dùng hoặc thông báo thay đổi danh sách đều có thể làm snapshot/callback cũ không còn đúng.
7. **Fallback minh bạch**: khi thiếu tính năng, chọn cách đọc đơn giản hơn hoặc thông báo không khả dụng; không gọi thử thao tác có tác dụng phụ và không để mô hình tự suy đoán dữ liệu.

Khi ứng dụng thực hiện đầy đủ những kiểm tra này, **Spring AI MCP** có thể tích hợp MCP Server/Client ở nhiều phiên bản, kết nối các công cụ và tài nguyên qua ChatClient, đồng thời hạn chế lỗi do kỳ vọng sai về tính năng tùy chọn. Đây là tiền đề để thêm handler mới, chọn transport phù hợp và bảo trì hệ thống khi hợp đồng MCP tiếp tục phát triển.
