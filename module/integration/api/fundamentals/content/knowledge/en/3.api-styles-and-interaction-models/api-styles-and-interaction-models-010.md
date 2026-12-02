# SOAP và WSDL ở mức khái niệm về thông điệp và hợp đồng dịch vụ

## 1. SOAP và WSDL giải quyết vấn đề gì trong tích hợp hệ thống?

Giả sử một doanh nghiệp cần cho hệ thống bán hàng tra cứu trạng thái đơn hàng ở hệ thống vận chuyển. Hai bên có thể xây dựng API với một thao tác tên **GetOrder**. Nhưng nếu chỉ thống nhất tên thao tác, còn rất nhiều câu hỏi chưa được giải đáp:

- Client phải gửi thông điệp có cấu trúc nào?
- Tên phần tử, kiểu dữ liệu, trường bắt buộc và thứ tự trường được quy định ở đâu?
- Địa chỉ dịch vụ và cơ chế truyền thông điệp được mô tả thế nào?
- Khi không tìm thấy đơn hàng, hệ thống trả lỗi theo cấu trúc nào?
- Một hệ thống viết bằng Java có thể gọi đúng dịch vụ được viết bằng .NET hay ngược lại không?
- Các bên xác thực, ký thông điệp, bảo vệ dữ liệu, xử lý timeout và tương thích phiên bản ra sao?

Trong nhóm **các kiểu API và mô hình tương tác**, SOAP và WSDL đưa ra một cách tiếp cận thường gặp trong tích hợp doanh nghiệp: **trao đổi thông điệp có cấu trúc XML theo một hợp đồng dịch vụ được mô tả rõ**.

- **SOAP (Simple Object Access Protocol, tên lịch sử)** là một giao thức/khung trao đổi thông điệp dựa trên XML. SOAP định nghĩa cấu trúc thông điệp, cơ chế mở rộng bằng header và cách biểu diễn lỗi ở mức SOAP.
- **WSDL (Web Services Description Language)** là ngôn ngữ mô tả dịch vụ máy có thể đọc được: dịch vụ có thao tác nào, thông điệp đầu vào/đầu ra ra sao, dùng kiểu dữ liệu gì, được liên kết với giao thức nào và có thể gọi ở địa chỉ nào.
- **XML Schema (XSD)** mô tả cấu trúc và ràng buộc dữ liệu XML được dùng trong các thông điệp.

Ba thành phần này có quan hệ nhưng **không đồng nghĩa**. SOAP là một **cách biểu diễn và trao đổi thông điệp**; WSDL là **tài liệu hợp đồng**; XSD là **mô tả dữ liệu** của các phần tử XML. Một SOAP message có thể tồn tại mà không có WSDL; WSDL có thể mô tả binding không phải SOAP. Trong thực tế, SOAP + WSDL + XSD là một tổ hợp phổ biến.

**Mục tiêu bài học:** đọc được một SOAP Envelope, hiểu các thành phần chính của WSDL, theo dõi request-response và SOAP Fault, phân biệt các lựa chọn binding/phong cách thông điệp, và nhận diện các yêu cầu về bảo mật, độ tin cậy, hiệu năng, khả năng tương thích trước khi ký hợp đồng tích hợp.

## 2. Bức tranh tổng thể: từ hợp đồng đến thông điệp

Đường đi ở mức khái niệm:

~~~mermaid
flowchart TD
    A["Yêu cầu nghiệp vụ: tra cứu đơn hàng"] --> B["Hợp đồng WSDL"]
    B --> C["Operations / Messages"]
    B --> D["XML Schema (XSD)"]
    B --> E["Binding + Endpoint"]
    C --> F["Client/SDK tạo SOAP request"]
    D --> F
    E --> F
    F --> G["Gửi XML qua transport được thỏa thuận"]
    G --> H["Server nhận và kiểm tra thông điệp"]
    H --> I{"Xử lý thành công?"}
    I -->|Có| J["SOAP response / dữ liệu kết quả"]
    I -->|Không| K["SOAP Fault hoặc lỗi tầng truyền"]
~~~

**WSDL không phải thông điệp được gửi trong mỗi request.** Một bên thường nhận WSDL/XSD lúc tích hợp, dùng chúng để viết client hoặc sinh proxy/SDK, rồi gửi SOAP message theo cấu trúc đã thỏa thuận.

Cũng cần tách **hợp đồng về cấu trúc** khỏi **hành vi nghiệp vụ và vận hành**. WSDL có thể mô tả một thao tác nhận mã đơn hàng và trả trạng thái, nhưng thường không tự đảm bảo SLA, số request/giây, phương án retry, xử lý trùng lặp, phân quyền từng đơn hoặc cách thức phát hành phiên bản. Các bên phải công bố thêm những điều đó.

## 3. SOAP message có những phần nào?

Một SOAP message được biểu diễn bằng XML. Các phần chính:

| Thành phần | Vai trò | Bắt buộc? |
| --- | --- | --- |
| **Envelope** | Phần tử gốc, xác định đây là SOAP message và phiên bản SOAP thông qua namespace | Có |
| **Header** | Chứa metadata cho xử lý thông điệp, chẳng hạn bảo mật, định tuyến, correlation, giao dịch theo quy ước mở rộng | Không; có thể không xuất hiện |
| **Body** | Chứa nội dung nghiệp vụ hoặc SOAP Fault | Có |
| **Fault** | Phần tử lỗi được định nghĩa bởi SOAP; nằm trong Body theo cấu trúc của phiên bản SOAP | Có khi thông điệp là SOAP Fault |

Cấu trúc ý niệm:

~~~xml
<soap:Envelope xmlns:soap="SOAP_ENVELOPE_NAMESPACE">
  <soap:Header>
    <!-- Các khối header tùy hợp đồng -->
  </soap:Header>
  <soap:Body>
    <!-- Thông điệp nghiệp vụ hoặc SOAP Fault -->
  </soap:Body>
</soap:Envelope>
~~~

Đoạn trên là **sơ đồ cấu trúc**, chưa phải XML SOAP hợp lệ để gửi, vì **SOAP_ENVELOPE_NAMESPACE** chỉ là chỗ giữ chỗ. Một ví dụ đầy đủ với namespace thật sẽ xuất hiện ở phần 5.

### 3.1. Envelope xác định phiên bản SOAP

Hai URI namespace quan trọng:

~~~text
SOAP 1.1 Envelope:
http://schemas.xmlsoap.org/soap/envelope/

SOAP 1.2 Envelope:
http://www.w3.org/2003/05/soap-envelope
~~~

Hai URI **khác nhau**. Không thể chỉ thay Content-Type mà giữ nguyên Envelope và mặc định server sẽ hiểu đúng phiên bản. Nếu client gửi Envelope không phù hợp với phiên bản mà endpoint hỗ trợ, việc xử lý có thể thất bại ngay trước khi đi vào nghiệp vụ.

### 3.2. Header mang ý nghĩa xử lý, không chỉ là “thông tin thêm”

SOAP Header có thể chứa các khối được định danh bằng namespace riêng. Ví dụ:

~~~xml
<soapenv:Header
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:meta="urn:example:common:v1">
  <meta:CorrelationId>req-20261127-001</meta:CorrelationId>
</soapenv:Header>
~~~

**CorrelationId** trong ví dụ là một quy ước ứng dụng giúp đối chiếu request qua nhiều dịch vụ; SOAP không bắt buộc các hệ thống phải dùng tên này.

SOAP có cơ chế như **mustUnderstand** để đánh dấu các khối header mà bên nhận được nhắm tới phải hiểu và xử lý theo quy định của phiên bản SOAP. Nếu một khối bắt buộc không được hiểu, bên nhận có thể cần phản hồi SOAP Fault thay vì bỏ qua. Vì vậy việc thêm một header bắt buộc có thể ảnh hưởng tương thích của client/server cũ.

Không nhầm **SOAP Header** với **HTTP header**. Ví dụ:

- **SOAP Header** là XML nằm **trong Envelope**, có thể được bảo vệ bằng tiêu chuẩn bảo mật mức thông điệp.
- **HTTP Header** nằm ở lớp truyền HTTP, gồm **Content-Type**, **Authorization**, **SOAPAction** với SOAP 1.1 HTTP binding, v.v.

### 3.3. Body chứa nội dung nghiệp vụ

Trong cách dùng SOAP theo phong cách **document/literal**, Body chứa các phần tử XML ứng dụng theo schema được công bố. Ví dụ thao tác **GetOrder** dùng phần tử **GetOrderRequest**:

~~~xml
<soapenv:Body
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:order:v1">
  <ord:GetOrderRequest>
    <ord:orderId>ord_42</ord:orderId>
  </ord:GetOrderRequest>
</soapenv:Body>
~~~

Tên **GetOrderRequest**, namespace **urn:example:order:v1** và cấu trúc trường là **quy ước của dịch vụ ví dụ**, không phải phần tử cố định do SOAP tự định nghĩa. SOAP cung cấp Envelope/Body; XSD và hợp đồng dịch vụ quy định nội dung nghiệp vụ nằm trong Body.

## 4. XML Namespace: tên đầy đủ của phần tử quan trọng hơn tiền tố

XML Namespace giúp phân biệt các phần tử có cùng tên địa phương nhưng thuộc các bộ từ vựng khác nhau.

~~~xml
<ord:GetOrderRequest xmlns:ord="urn:example:order:v1">
  <ord:orderId>ord_42</ord:orderId>
</ord:GetOrderRequest>
~~~

Về ý nghĩa namespace, phần tử gốc được nhận diện bằng cặp:

~~~text
{urn:example:order:v1}GetOrderRequest
~~~

Tiền tố **ord** có thể đổi thành **o** nếu vẫn trỏ đến cùng URI namespace. Vì vậy hai tài liệu chỉ khác tên tiền tố có thể tương đương về tên phần tử.

Ngược lại, đổi URI namespace từ **urn:example:order:v1** sang **urn:example:order:v2** tạo ra tên phần tử khác theo XML Namespace dù tên địa phương vẫn là **GetOrderRequest**. Đây là một lý do phổ biến khiến client SOAP báo **không nhận ra operation** hoặc **không deserialize được request** dù nhìn XML thấy “giống nhau”.

Cần kiểm tra đủ **namespace URI, tên phần tử, cấu trúc lồng nhau và kiểu dữ liệu**, không chỉ nhìn thấy chữ **GetOrderRequest**.

## 5. Ví dụ xuyên suốt: tra cứu một đơn hàng bằng SOAP 1.1

Giả sử hệ thống A cần gọi dịch vụ tra cứu trạng thái đơn hàng của hệ thống B.

**Hợp đồng nghiệp vụ ví dụ:**

| Thuộc tính | Quy ước |
| --- | --- |
| Tên thao tác | **GetOrder** |
| Request | Một trường **orderId** kiểu chuỗi, bắt buộc và không rỗng |
| Response | **orderId**, **status**, **amountMinorUnits** |
| Ý nghĩa **amountMinorUnits** | Số đơn vị tiền nhỏ nhất dạng chuỗi thập phân để tránh mất chính xác số nguyên lớn ở một số nền tảng |
| Lỗi nghiệp vụ | **ORDER_NOT_FOUND** trả dưới dạng SOAP Fault, theo hợp đồng ví dụ |
| Giao thức biểu diễn | **SOAP 1.1**, phong cách **document/literal** |
| Vận chuyển ví dụ | **HTTP POST qua HTTPS** |
| Địa chỉ ví dụ | **https://api.example.com/soap/orders** |

### 5.1. Request: một SOAP Envelope qua HTTP

~~~http
POST /soap/orders HTTP/1.1
Host: api.example.com
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:order:v1/GetOrder"

<?xml version="1.0" encoding="UTF-8"?>
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:order:v1"
    xmlns:meta="urn:example:common:v1">
  <soapenv:Header>
    <meta:CorrelationId>req-20261127-001</meta:CorrelationId>
  </soapenv:Header>
  <soapenv:Body>
    <ord:GetOrderRequest>
      <ord:orderId>ord_42</ord:orderId>
    </ord:GetOrderRequest>
  </soapenv:Body>
</soapenv:Envelope>
~~~

Chú giải theo lớp:

1. **POST /soap/orders** là địa chỉ tiếp nhận của endpoint ví dụ, không phải tên operation. SOAP không bắt buộc mỗi operation phải có một URL riêng.
2. **Content-Type: text/xml** thường dùng với SOAP 1.1 trên HTTP.
3. **SOAPAction** là header của SOAP 1.1 HTTP binding; giá trị được hợp đồng binding thỏa thuận để mô tả ý định của request.
4. **soapenv:Envelope** xác định SOAP 1.1.
5. **meta:CorrelationId** là metadata ứng dụng tùy chọn trong ví dụ; WSDL minh họa ở phần sau mô tả thông điệp nghiệp vụ, chưa khai báo yêu cầu bắt buộc về header này.
6. **ord:GetOrderRequest** và **ord:orderId** là phần tử nghiệp vụ tuân theo XSD.

Mối liên hệ giữa **operation** và nội dung Body phụ thuộc WSDL/binding. Ở ví dụ này, operation tên **GetOrder**, còn phần tử Body được định nghĩa là **GetOrderRequest**. Không nên giả định mọi dịch vụ SOAP đều dùng tên operation làm tên phần tử Body.

Các mẫu HTTP trong bài lược bỏ header xác định độ dài/phân khung thông điệp như **Content-Length** hoặc **Transfer-Encoding** để tập trung vào SOAP. Khi triển khai thật, HTTP client và server vẫn phải tuân theo quy tắc framing của phiên bản HTTP được sử dụng.

### 5.2. Response thành công

~~~http
HTTP/1.1 200 OK
Content-Type: text/xml; charset=utf-8

<?xml version="1.0" encoding="UTF-8"?>
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:order:v1">
  <soapenv:Body>
    <ord:GetOrderResponse>
      <ord:orderId>ord_42</ord:orderId>
      <ord:status>PAID</ord:status>
      <ord:amountMinorUnits>125000</ord:amountMinorUnits>
    </ord:GetOrderResponse>
  </soapenv:Body>
</soapenv:Envelope>
~~~

Ở đây **GetOrderResponse** là phần tử được mô tả trong hợp đồng. Giá trị **125000** là **nội dung văn bản của phần tử XML**, không tự có kiểu integer chỉ vì chứa chữ số. XSD và logic nghiệp vụ mới xác định liệu đây là chuỗi số thập phân, giá trị tiền hay dữ liệu khác.

**SOAP vẫn có response ở tầng HTTP**, nhưng client cần đọc **Body XML** để biết kết quả nghiệp vụ. Không được coi HTTP **200** là bằng chứng rằng mọi trường nghiệp vụ đều hợp lệ; vẫn phải kiểm tra schema, trường bắt buộc và các ràng buộc theo hợp đồng.

## 6. WSDL mô tả dịch vụ như thế nào?

Ở mức khái niệm, một tài liệu **WSDL 1.1** ghép nhiều lớp mô tả:

| Thành phần WSDL 1.1 | Trả lời câu hỏi nào? | Ví dụ |
| --- | --- | --- |
| **types** | Những phần tử/kiểu dữ liệu nào được trao đổi? | **GetOrderRequest**, **GetOrderResponse** trong XSD |
| **message** | Một thông điệp đầu vào/đầu ra gồm các phần nào? | **GetOrderInput**, **GetOrderOutput** |
| **portType** | Dịch vụ cung cấp những operation logic nào? | **GetOrder** |
| **binding** | Operation logic được ánh xạ sang giao thức và cách biểu diễn nào? | SOAP 1.1 document/literal qua HTTP |
| **service** | Nhóm các cổng dịch vụ có thể truy cập | **OrderLookupService** |
| **port** | Một endpoint cụ thể, tham chiếu binding | **OrderLookupPort** |
| **soap:address** | Địa chỉ URL của port khi dùng SOAP HTTP binding | **https://api.example.com/soap/orders** |

Có thể hình dung:

~~~mermaid
flowchart TD
    T["types (XSD): GetOrderRequest / Response"] --> M["message: GetOrderInput / Output"]
    M --> P["portType: GetOrder"]
    P --> B["binding: SOAP 1.1 / document / literal"]
    B --> S["service + port: endpoint HTTPS"]
    S --> C["Client gọi thông điệp đúng cấu trúc"]
~~~

Đây là cách diễn đạt **WSDL 1.1**. Trong **WSDL 2.0**, cấu trúc và thuật ngữ thay đổi, chẳng hạn **interface** và **endpoint** thay vì giữ nguyên toàn bộ tên thành phần WSDL 1.1. Các dự án thực tế vẫn thường gặp WSDL 1.1, nên phải biết **dịch vụ dùng phiên bản WSDL nào** trước khi cấu hình công cụ.

### 6.1. “Hợp đồng trừu tượng” và “cách kết nối cụ thể”

Hai lớp tư duy quan trọng:

- **Abstract contract:** có operation nào, request/response và fault nào, kiểu dữ liệu gì.
- **Concrete binding:** thông điệp được đặt vào SOAP theo cách nào, dùng phiên bản giao thức nào, chuyển qua transport nào, gửi tới địa chỉ nào.

Tách hai lớp này giúp cùng một mô hình nghiệp vụ có thể có cách liên kết khác nhau. Nhưng **đổi binding hoặc endpoint không tự động biến mọi client thành tương thích**; client phải hỗ trợ đúng phiên bản SOAP, transport, chính sách bảo mật và quy định triển khai.

### 6.2. WSDL không thay thế tài liệu nghiệp vụ

Một WSDL có thể định nghĩa **status** là **xsd:string**, nhưng vẫn chưa nói liệu các giá trị hợp lệ là **NEW**, **PAID**, **CANCELLED** hay các trường hợp khác nếu schema chưa giới hạn chúng. Nó cũng không tự mô tả chính sách phân quyền, quota, thời hạn lưu dữ liệu, cơ chế retry hoặc trách nhiệm hỗ trợ.

Vì thế, nên phát hành WSDL/XSD cùng với **mô tả ngữ nghĩa nghiệp vụ, quy tắc lỗi, yêu cầu xác thực, SLO, phiên bản và ví dụ thông điệp**.

## 7. Ví dụ WSDL 1.1: liên kết operation, XSD và endpoint

Ví dụ sau là một hợp đồng **WSDL 1.1 dùng SOAP 1.1 document/literal** cho dịch vụ GetOrder. Đây là minh họa giáo dục với namespace và endpoint giả định; các thành phần cốt lõi được trình bày trong một tài liệu.

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<wsdl:definitions
    name="OrderLookupService"
    targetNamespace="urn:example:order:v1"
    xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
    xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"
    xmlns:xsd="http://www.w3.org/2001/XMLSchema"
    xmlns:tns="urn:example:order:v1">

  <!-- 1. Cấu trúc dữ liệu XML -->
  <wsdl:types>
    <xsd:schema
        targetNamespace="urn:example:order:v1"
        elementFormDefault="qualified">

      <xsd:element name="GetOrderRequest">
        <xsd:complexType>
          <xsd:sequence>
            <xsd:element name="orderId" type="xsd:string"/>
          </xsd:sequence>
        </xsd:complexType>
      </xsd:element>

      <xsd:element name="GetOrderResponse">
        <xsd:complexType>
          <xsd:sequence>
            <xsd:element name="orderId" type="xsd:string"/>
            <xsd:element name="status" type="xsd:string"/>
            <xsd:element name="amountMinorUnits" type="xsd:string"/>
          </xsd:sequence>
        </xsd:complexType>
      </xsd:element>

      <xsd:element name="OrderFault">
        <xsd:complexType>
          <xsd:sequence>
            <xsd:element name="code" type="xsd:string"/>
            <xsd:element name="message" type="xsd:string"/>
          </xsd:sequence>
        </xsd:complexType>
      </xsd:element>
    </xsd:schema>
  </wsdl:types>

  <!-- 2. Những thông điệp được sử dụng -->
  <wsdl:message name="GetOrderInput">
    <wsdl:part name="parameters" element="tns:GetOrderRequest"/>
  </wsdl:message>

  <wsdl:message name="GetOrderOutput">
    <wsdl:part name="parameters" element="tns:GetOrderResponse"/>
  </wsdl:message>

  <wsdl:message name="GetOrderFaultMessage">
    <wsdl:part name="fault" element="tns:OrderFault"/>
  </wsdl:message>

  <!-- 3. Operation ở mức logic -->
  <wsdl:portType name="OrderLookupPortType">
    <wsdl:operation name="GetOrder">
      <wsdl:input message="tns:GetOrderInput"/>
      <wsdl:output message="tns:GetOrderOutput"/>
      <wsdl:fault name="OrderLookupFault"
                  message="tns:GetOrderFaultMessage"/>
    </wsdl:operation>
  </wsdl:portType>

  <!-- 4. Liên kết operation với SOAP 1.1 qua HTTP -->
  <wsdl:binding name="OrderLookupSoap11Binding"
                type="tns:OrderLookupPortType">
    <soap:binding
        style="document"
        transport="http://schemas.xmlsoap.org/soap/http"/>

    <wsdl:operation name="GetOrder">
      <soap:operation soapAction="urn:example:order:v1/GetOrder"/>
      <wsdl:input>
        <soap:body use="literal"/>
      </wsdl:input>
      <wsdl:output>
        <soap:body use="literal"/>
      </wsdl:output>
      <wsdl:fault name="OrderLookupFault">
        <soap:fault name="OrderLookupFault" use="literal"/>
      </wsdl:fault>
    </wsdl:operation>
  </wsdl:binding>

  <!-- 5. Địa chỉ cung cấp dịch vụ -->
  <wsdl:service name="OrderLookupService">
    <wsdl:port name="OrderLookupPort"
               binding="tns:OrderLookupSoap11Binding">
      <soap:address location="https://api.example.com/soap/orders"/>
    </wsdl:port>
  </wsdl:service>
</wsdl:definitions>
~~~

### 7.1. Đọc từng đoạn theo luồng gọi API

1. **types:** XSD khai báo ba phần tử gốc **GetOrderRequest**, **GetOrderResponse**, **OrderFault**.
2. **message:** các thông điệp tham chiếu phần tử XSD. Với cách dùng document/literal ở ví dụ này, mỗi message có một **part** trỏ tới một phần tử.
3. **portType:** operation **GetOrder** nhận **GetOrderInput**, trả **GetOrderOutput**, và có thể trả **OrderLookupFault**.
4. **binding:** SOAP 1.1 sử dụng cách biểu diễn **document/literal**; **soapAction** liên kết với thao tác trong HTTP binding.
5. **service/port:** cho biết endpoint HTTPS và binding mà client dùng để gọi.

Khi client được sinh từ WSDL, một công cụ có thể tạo hàm gần như **getOrder(orderId)** rồi tự tạo XML. Nhưng kiểu ngôn ngữ, tên hàm và cách ánh xạ exception cụ thể **phụ thuộc công cụ và phiên bản**. Không nên xem tên hàm do SDK sinh ra là tiêu chuẩn SOAP.

### 7.2. Những chi tiết cố ý để đơn giản

WSDL mẫu dùng **xsd:string** cho status và amountMinorUnits. Trong sản phẩm thật, nên có XSD restrictions hoặc validation bổ sung về **tập trạng thái hợp lệ**, **định dạng số nguyên thập phân**, **độ dài**, **miền giá trị** và **đơn vị tiền**.

Tương tự, **CorrelationId** trong SOAP Header ở phần 5 chỉ là metadata minh họa và **chưa được mô tả trong WSDL binding bằng phần tử soap:header**; không được giả định mã máy sinh từ WSDL sẽ tự yêu cầu hoặc tự truyền header đó.

WSDL cũng có thể **import nhiều tài liệu XSD/WSDL** thay vì khai báo chung một file. Khi tích hợp, các đường dẫn import phải được phân phối ổn định và truy cập được theo môi trường của client.

## 8. SOAP Fault: hợp đồng lỗi ở mức thông điệp

Khi thao tác thất bại, SOAP cung cấp cấu trúc lỗi riêng gọi là **Fault**. Với **SOAP 1.1**, một lỗi có thể có dạng:

~~~http
HTTP/1.1 500 Internal Server Error
Content-Type: text/xml; charset=utf-8

<?xml version="1.0" encoding="UTF-8"?>
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:order:v1">
  <soapenv:Body>
    <soapenv:Fault>
      <faultcode>soapenv:Client</faultcode>
      <faultstring>Không tìm thấy đơn hàng</faultstring>
      <detail>
        <ord:OrderFault>
          <ord:code>ORDER_NOT_FOUND</ord:code>
          <ord:message>Không tồn tại orderId ord_42.</ord:message>
        </ord:OrderFault>
      </detail>
    </soapenv:Fault>
  </soapenv:Body>
</soapenv:Envelope>
~~~

Các trường chính của **SOAP 1.1 Fault**:

| Trường | Ý nghĩa |
| --- | --- |
| **faultcode** | Phân loại lỗi SOAP ở mức giao thức/xử lý, ví dụ **Client**, **Server**, **MustUnderstand**, **VersionMismatch** |
| **faultstring** | Mô tả lỗi để con người đọc |
| **faultactor** | Thành phần tùy chọn chỉ tác nhân liên quan tới lỗi |
| **detail** | Chi tiết lỗi gắn với quá trình xử lý Body, có thể chứa phần tử lỗi nghiệp vụ theo XSD |

Trong ví dụ, mã **ORDER_NOT_FOUND** là mã nghiệp vụ do dịch vụ định nghĩa, **không phải faultcode tiêu chuẩn của SOAP**. Ở SOAP 1.1 qua HTTP, lỗi xử lý SOAP thường đi với **HTTP 500** và body là SOAP Fault. Tuy nhiên, những lỗi HTTP trước tầng SOAP như lỗi xác thực tại gateway, thiếu tài nguyên endpoint hoặc lỗi transport có thể **không chứa SOAP Envelope**. Hợp đồng phải công bố chính sách xử lý để client không mù quáng parse mọi response lỗi thành SOAP Fault.

### 8.1. SOAP 1.2 có cấu trúc Fault khác

SOAP 1.2 dùng các thành phần như **Code**, **Reason**, **Node**, **Role** và **Detail**. Ví dụ rút gọn:

~~~xml
<env:Envelope xmlns:env="http://www.w3.org/2003/05/soap-envelope">
  <env:Body>
    <env:Fault>
      <env:Code>
        <env:Value>env:Sender</env:Value>
      </env:Code>
      <env:Reason>
        <env:Text xml:lang="vi">Yêu cầu không hợp lệ</env:Text>
      </env:Reason>
    </env:Fault>
  </env:Body>
</env:Envelope>
~~~

Không dùng cấu trúc **faultcode/faultstring** của SOAP 1.1 cho một Envelope SOAP 1.2. Bộ client phải xác định đúng phiên bản SOAP khi xử lý lỗi. Mã **Sender** và **Receiver** trong SOAP 1.2 cũng không trùng tên với **Client** và **Server** của SOAP 1.1.

### 8.2. Nhóm lỗi nào cần được mô tả?

Với một API SOAP tích hợp, ít nhất cần phân biệt:

- **Lỗi cấu trúc/thông điệp:** thiếu phần tử bắt buộc, sai kiểu hoặc namespace, Envelope không phù hợp phiên bản.
- **Lỗi nghiệp vụ:** mã đơn hàng không tồn tại, trạng thái không cho phép thao tác, vượt giới hạn.
- **Lỗi xác thực/phân quyền:** chứng thực không hợp lệ, chữ ký/tiêu đề bắt buộc không hợp lệ, client không có quyền.
- **Lỗi hạ tầng:** timeout, kết nối bị đóng, dịch vụ phụ thuộc ngừng hoạt động, gateway trả lỗi mà không có SOAP Fault.
- **Lỗi do đồng thời:** phiên bản dữ liệu đã thay đổi trước khi cập nhật, cần cơ chế phát hiện xung đột.

**Không xử lý tất cả các lỗi bằng retry.** Retry lại một request thiếu trường bắt buộc thường không giúp gì. Với lệnh ghi, timeout có thể xảy ra sau khi server đã thực hiện thao tác; client cần quy tắc idempotency hoặc tra cứu trạng thái trước khi thử lại.

## 9. Phân biệt SOAP 1.1 và SOAP 1.2 khi làm việc qua HTTP

| Tiêu chí | SOAP 1.1 | SOAP 1.2 |
| --- | --- | --- |
| Envelope namespace | **http://schemas.xmlsoap.org/soap/envelope/** | **http://www.w3.org/2003/05/soap-envelope** |
| HTTP Content-Type thường dùng | **text/xml** | **application/soap+xml** |
| Action trong HTTP binding | Thường qua header **SOAPAction** | Có thể qua tham số **action** của **application/soap+xml** |
| Fault | **faultcode**, **faultstring**, **detail** | **Code**, **Reason**, **Detail** và các thành phần khác |
| Bộ mô tả binding WSDL ví dụ | Extension SOAP 1.1 trong WSDL 1.1 | Cần extension/binding tương ứng SOAP 1.2 |

Ví dụ HTTP với SOAP 1.2:

~~~http
POST /soap/orders HTTP/1.1
Host: api.example.com
Content-Type: application/soap+xml; charset=utf-8; action="urn:example:order:v1/GetOrder"

<?xml version="1.0" encoding="UTF-8"?>
<env:Envelope
    xmlns:env="http://www.w3.org/2003/05/soap-envelope"
    xmlns:ord="urn:example:order:v1">
  <env:Body>
    <ord:GetOrderRequest>
      <ord:orderId>ord_42</ord:orderId>
    </ord:GetOrderRequest>
  </env:Body>
</env:Envelope>
~~~

Ví dụ SOAP 1.2 này **không thuộc binding SOAP 1.1 trong WSDL phần 7**; muốn hỗ trợ cả hai phiên bản, dịch vụ cần thỏa thuận và công bố binding/endpoint phù hợp. Không nên thử đổi header và namespace tùy tiện với một dịch vụ chỉ công bố một phiên bản.

## 10. Document/literal, RPC và ý nghĩa của “kiểu SOAP”

Nói “dịch vụ SOAP” vẫn chưa đủ để biết chính xác Body có dạng gì. Một số lựa chọn trong WSDL/SOAP binding:

| Phong cách | Ý tưởng | Điều cần chú ý |
| --- | --- | --- |
| **Document/literal** | Nội dung Body là phần tử XML ứng dụng được mô tả trực tiếp theo schema | Phổ biến để đạt khả năng tương tác tốt giữa các nền tảng; đọc đúng phần tử gốc và namespace |
| **RPC/literal** | Body thể hiện lời gọi theo quy tắc RPC, các tham số/lệnh được ánh xạ theo binding | Có thể phù hợp dịch vụ cũ; phải tuân thủ quy tắc ánh xạ RPC |
| **RPC/encoded** | Dùng mô hình mã hóa SOAP encoding lịch sử | Dễ gây khác biệt giữa công cụ, ít được khuyến nghị cho tích hợp mới |

**Document/literal** được dùng trong ví dụ để nhấn mạnh thông điệp là **tài liệu XML có schema**, không phải “một lệnh hàm Java được chuyển nguyên xi” trên mạng.

Trong nhiều hệ thống, lập trình viên vẫn gọi SOAP thông qua một proxy trông giống lời gọi hàm. Nhưng **trải nghiệm gọi hàm do SDK tạo** khác với **định dạng thông điệp thật được gửi trên wire**.

SOAP thường được dùng cho kiểu tương tác request-response, nhưng mô hình thông điệp và WSDL còn hỗ trợ các kiểu trao đổi khác tùy phiên bản/binding. Đừng mặc định mọi operation SOAP đều là một HTTP POST đồng bộ trả dữ liệu ngay. Hợp đồng cần nêu cơ chế phản hồi, thời hạn xử lý và điều kiện hoàn tất.

## 11. XSD biểu diễn trường bắt buộc, null và danh sách ra sao?

Vì thông điệp SOAP là XML, cấu trúc dữ liệu thường được ràng buộc bằng XSD thay vì JSON Schema.

Ví dụ một khai báo phần tử **note** cục bộ đặt bên trong **xsd:sequence** của một kiểu phức hợp:

~~~xml
<xsd:element name="note"
             type="xsd:string"
             minOccurs="0"
             nillable="true"
             xmlns:xsd="http://www.w3.org/2001/XMLSchema"/>
~~~

Hai thuộc tính này **khác nhau**:

- **minOccurs="0"**: phần tử có thể **không xuất hiện** trong cấu trúc cha.
- **nillable="true"**: phần tử có thể **xuất hiện với xsi:nil="true"** để thể hiện giá trị nil theo XSD.

Ba trạng thái cần phân biệt:

~~~xml
<!-- A. Không có phần tử note trong phần tử cha -->
<ord:UpdateOrder xmlns:ord="urn:example:order:v1"/>

<!-- B. note xuất hiện với nil -->
<ord:UpdateOrder
    xmlns:ord="urn:example:order:v1"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
  <ord:note xsi:nil="true"/>
</ord:UpdateOrder>

<!-- C. note xuất hiện nhưng là chuỗi rỗng -->
<ord:UpdateOrder xmlns:ord="urn:example:order:v1">
  <ord:note/>
</ord:UpdateOrder>
~~~

Với kiểu **xsd:string**, trường hợp C biểu diễn chuỗi rỗng nếu schema và ứng dụng cho phép. **xsi:nil="true"** không đồng nghĩa với phần tử rỗng. Còn với cập nhật một phần, việc thiếu trường mang nghĩa “giữ nguyên” hay “dùng mặc định” là **quy tắc nghiệp vụ**, không thể suy ra chỉ từ **minOccurs**.

Với danh sách, XSD có thể dùng **maxOccurs="unbounded"** hoặc một số giới hạn cụ thể để mô tả số lần phần tử được lặp. Một tập không có phần tử cần được mô tả rõ bằng **minOccurs="0"** hoặc cấu trúc bao ngoài tương ứng. Khi thiết kế tích hợp, nên ghi ý nghĩa của danh sách rỗng và khả năng gửi từng phần tử nil.

### 11.1. Kiểu dữ liệu giữa nhiều ngôn ngữ

Những trường dễ sai khi ánh xạ XSD sang các runtime:

| Kiểu/ý nghĩa | Rủi ro tích hợp | Cách giảm rủi ro |
| --- | --- | --- |
| **xsd:dateTime** | Khác cách xử lý timezone, phần giây và giá trị thiếu offset | Chốt quy tắc timezone, độ chính xác và định dạng |
| **xsd:decimal** | Client có thể đổi thành số thực nhị phân và mất chính xác | Dùng decimal chính xác, kiểm tra precision/scale |
| **xsd:integer**, **xsd:long** | Tràn kiểu hoặc mất chính xác khi qua JavaScript Number | Xác định miền, chọn kiểu số nguyên chính xác, kiểm thử ranh giới |
| **xsd:boolean** | Parser/SDK có thể quy đổi qua kiểu riêng, không nên dùng chuỗi tự do | Tuân thủ lexical space XSD và schema |
| **xsd:string** cho ID | Tự chuẩn hóa hoặc ép số làm mất số 0 đầu | Xem ID là chuỗi opaque khi hợp đồng định nghĩa vậy |
| Phần tử tùy chọn hoặc nillable | DTO có thể làm mất phân biệt thiếu/nil/rỗng | Sử dụng kiểu bao trạng thái hoặc kiểm tra sự hiện diện |

Nếu dùng **xsd:decimal** cho tiền, cần xác nhận đơn vị, scale, cách làm tròn và mức lớn tối đa. Có schema đúng kiểu chưa đủ nếu một tầng trung gian làm mất độ chính xác khi parse.

## 12. WS-* mở rộng SOAP ở những nhu cầu nào?

Một hệ sinh thái các chuẩn thường được gọi là **WS-\*** được sử dụng với SOAP/WSDL để giải quyết những nhu cầu tích hợp doanh nghiệp như bảo mật thông điệp, định tuyến, bảo đảm gửi nhận, chính sách và giao dịch.

| Nhóm | Mục đích khái niệm | Điều không nên giả định |
| --- | --- | --- |
| **WS-Security** | Đưa thông tin bảo mật vào SOAP Header, có thể hỗ trợ chữ ký số, mã hóa mức thông điệp và token theo cấu hình | Có SOAP không có nghĩa là đã được ký hoặc mã hóa |
| **WS-Addressing** | Mô tả địa chỉ logic, hành động và thông tin định tuyến thông điệp | Không tự có cơ chế tương quan thông điệp nếu các bên chưa thống nhất |
| **WS-ReliableMessaging** | Cơ chế hỗ trợ trao đổi thông điệp tin cậy theo giao thức được triển khai | Không bảo đảm nghiệp vụ không xử lý trùng nếu không thiết kế idempotency |
| **WS-Policy** | Diễn đạt và gắn các yêu cầu/chính sách cho dịch vụ theo cấu hình công bố | WSDL trần không tự trình bày mọi chính sách vận hành |
| **WS-AtomicTransaction** | Phối hợp một số trường hợp giao dịch phân tán | Không nên dùng chỉ vì “cần rollback”; độ phức tạp và hỗ trợ các bên rất quan trọng |

Cần phân biệt **chuẩn có tồn tại** với **đối tác thực sự đã triển khai, bật tính năng và cấu hình tương thích**. Hai dịch vụ đều “dùng SOAP” không có nghĩa chúng hỗ trợ cùng tập WS-*.

### 12.1. Transport security và message security

- **TLS/HTTPS** bảo vệ kênh truyền giữa hai điểm kết nối TLS. Nếu có gateway giải mã TLS rồi chuyển tiếp, cần xem xét điểm chấm dứt TLS và các đoạn tiếp theo.
- **Message-level security** có thể bảo vệ nội dung được ký/mã hóa ngay trong thông điệp SOAP theo những cơ chế như WS-Security, tùy phần được bảo vệ và thiết kế khóa/chứng thư.
- **Xác thực/phân quyền** vẫn là trách nhiệm của hệ thống: xác thực một client không tự chứng minh client đó được xem mọi đơn hàng.

Chữ ký XML, canonicalization, timestamp và chứng thư số là lĩnh vực có nhiều chi tiết dễ sai; nên dùng thư viện/protocol stack đã được kiểm chứng thay vì tự triển khai cơ chế bảo mật SOAP.

## 13. Độ tin cậy, hiệu năng và vận hành dịch vụ SOAP

### 13.1. SOAP có thể dùng HTTP nhưng không chỉ là HTTP

SOAP có thể được liên kết với các transport khác nhau. Tuy nhiên, kịch bản tích hợp phổ biến là **SOAP trên HTTP(S)**. Trong trường hợp này cần xem xét cả hai lớp:

- **HTTP:** kết nối, timeout, status code, header, proxy, kích thước body.
- **SOAP:** Envelope/Body, Header, Fault, operation, namespace, schema và ngữ nghĩa nghiệp vụ.

Một client không nên cố parse SOAP Fault khi gateway đã trả HTML lỗi 502 hay kết nối bị reset giữa chừng. Ngược lại, một response có SOAP Fault phải được xử lý theo quy tắc SOAP ngay cả khi HTTP transport hoàn tất.

### 13.2. Timeout và retry

Một lời gọi SOAP có thể đi qua client → gateway → service → database/đối tác. Cần xác định:

- Timeout kết nối và timeout chờ response của từng lớp.
- Có xử lý đồng bộ hay trả xác nhận rồi xử lý bất đồng bộ?
- Client có retry khi gặp timeout/503 không; giới hạn số lần và backoff thế nào?
- Với thao tác **ghi**, có **requestId, idempotency key** hoặc cách đối chiếu để tránh tạo bản ghi trùng không?
- Khi thông điệp nhận hai lần, server có bảo đảm xử lý theo quy tắc nhất quán không?

Một HTTP timeout **không đủ để kết luận nghiệp vụ chưa hoàn thành**. Nếu client tự retry thao tác tạo đơn hàng mà không có quy tắc chống trùng, có thể tạo hai đơn. Các cơ chế truyền thông điệp tin cậy chỉ là một phần của lời giải, không thay thế kiểm tra idempotency ở nghiệp vụ.

### 13.3. Kích thước XML và chi phí xử lý

XML thường dài hơn biểu diễn JSON tương đương vì có thẻ mở/đóng và namespace, nhưng **chi phí thực tế phải đo trên dữ liệu đại diện**, không lấy một hệ số cố định. Những điểm cần khảo sát:

- Kích thước SOAP Envelope, phần tử lồng nhau, danh sách và phần Header bảo mật.
- Chi phí parse XML, validate XSD, tạo đối tượng SDK và serialize response.
- Chi phí ký/xác minh chữ ký và mã hóa/giải mã nếu dùng WS-Security.
- Kích thước file/tệp đính kèm; nếu truyền dữ liệu nhị phân lớn, có thể cân nhắc **MTOM/XOP** theo hỗ trợ của các bên thay vì nhúng base64 rất lớn vào Body.
- Giới hạn request body, độ sâu XML, số phần tử, timeout, concurrency, quota và khả năng nén nếu các bên hỗ trợ.

**Không tự biến việc gọi SOAP đồng bộ thành kênh truyền file không giới hạn.** Với export nhiều GB, có thể cần job bất đồng bộ và cơ chế tải tệp riêng kèm hợp đồng rõ về kích thước, tính toàn vẹn và phân quyền.

### 13.4. An toàn khi xử lý XML

Các SOAP server cần dùng XML parser an toàn, đặc biệt là cấu hình chặn hoặc kiểm soát **external entities/DTD** không cần thiết để giảm nguy cơ XXE và cạn tài nguyên. Cần áp dụng giới hạn tài nguyên với tài liệu lồng quá sâu, thực thể mở rộng, thông điệp quá dài hoặc cấu trúc bất thường theo khả năng của parser.

Không đưa credential, token hoặc toàn bộ SOAP Header chứa dữ liệu nhạy cảm vào log một cách mặc định. Nên ghi metadata được kiểm soát: operation, correlationId, thời gian, mã Fault và kích thước payload.

## 14. Khả năng tương thích và phiên bản hợp đồng WSDL

### 14.1. Vì sao thay đổi schema có thể làm client cũ lỗi?

Một proxy được sinh từ WSDL/XSD có thể dựa chặt vào **tên phần tử**, **namespace**, **kiểu dữ liệu**, **sự xuất hiện** và **thứ tự phần tử** nếu dùng **xsd:sequence**. Một thay đổi tưởng nhỏ như đổi **orderId** thành **id**, đổi namespace, thay đổi phần tử bắt buộc hoặc chuyển SOAP 1.1 sang SOAP 1.2 có thể làm client cũ không deserialize được.

| Thay đổi | Nguy cơ |
| --- | --- |
| Đổi tên operation hoặc phần tử | Client cũ gửi tên không còn hợp lệ |
| Đổi **targetNamespace** | QName của phần tử/operation không khớp |
| Đổi từ tùy chọn sang bắt buộc | Request cũ thiếu trường và không còn hợp lệ |
| Đổi kiểu chuỗi sang số | Parser/SDK cũ không đọc được hoặc mất chính xác |
| Thêm phần tử vào **xsd:sequence** | Một số client/schema validator cũ có thể từ chối hoặc bỏ qua |
| Đổi SOAP binding hoặc URL | Client cũ có thể gửi Envelope/header tới sai endpoint |
| Thêm header **mustUnderstand** bắt buộc | Bên nhận cũ có thể trả Fault vì không hiểu header |

Đánh giá tương thích phải dựa trên **WSDL/XSD và các client thật**, không kết luận “thêm trường chắc chắn tương thích” cho mọi SOAP stack.

### 14.2. Nguyên tắc quản lý phiên bản

1. **Quản lý WSDL/XSD như artifact hợp đồng có phiên bản.** Xác định nguồn phát hành đáng tin cậy, đường dẫn import và thời gian tồn tại của tài liệu.
2. **Tách thay đổi tương thích và phá vỡ tương thích.** Với thay đổi phá vỡ, cân nhắc namespace/binding/endpoint hoặc phiên bản dịch vụ mới theo chính sách.
3. **Thông báo thay đổi schema và chính sách lỗi.** Client cần thời gian cập nhật proxy, mapping và kiểm thử.
4. **Duy trì ví dụ SOAP request/response/Fault theo phiên bản.** Đừng chỉ cung cấp WSDL mà không có mẫu kiểm tra thực tế.
5. **Kiểm thử với SDK và runtime khác nhau.** Java, .NET, hệ thống cũ và công cụ tích hợp có thể xử lý optional/nillable, namespace, dateTime hoặc fault khác nhau.

WSDL giúp xác định một hợp đồng máy có thể đọc, nhưng **không tự đảm bảo versioning hoặc backward compatibility**.

## 15. SOAP/WSDL và REST/JSON: chọn theo nhu cầu tích hợp

SOAP/WSDL và REST/JSON đại diện cho những cách tổ chức hợp đồng và tương tác thường gặp, nhưng **không nên gộp “REST = HTTP/JSON” thành định nghĩa tuyệt đối**. REST là một phong cách kiến trúc; JSON là một định dạng dữ liệu, còn SOAP là giao thức thông điệp với các quy tắc riêng. Việc lựa chọn phải căn cứ vào đối tác, năng lực hệ thống và yêu cầu vận hành.

| Tiêu chí | SOAP + WSDL | API tài nguyên dùng HTTP/JSON (thường gặp) |
| --- | --- | --- |
| Trọng tâm mô hình | Thao tác dịch vụ và thông điệp có cấu trúc | Tài nguyên và các phương thức HTTP |
| Hợp đồng máy đọc | WSDL/XSD | Thường dùng OpenAPI/JSON Schema |
| Dữ liệu trên wire | XML SOAP Envelope | Thường là JSON, không bắt buộc duy nhất |
| Lỗi | SOAP Fault và lỗi transport | HTTP status và body lỗi do API quy định |
| Bảo mật nâng cao | Có hệ chuẩn WS-* cho message-level security khi được hỗ trợ | Thường dùng TLS, OAuth/OIDC, mTLS và cơ chế phù hợp hệ sinh thái |
| Công cụ | Proxy/SDK sinh từ WSDL, hệ thống enterprise lâu đời | SDK, HTTP client, trình duyệt, hạ tầng web phổ biến |
| Rủi ro tích hợp | Namespace, binding, XSD, WS-* và khả năng tương thích SOAP stack | Versioning schema, HTTP semantics, pagination, error contract, consistency |

**SOAP/WSDL thường là lựa chọn hợp lý** khi phải tích hợp với đối tác đã cung cấp WSDL, cần tuân thủ hợp đồng và cơ chế bảo mật ở mức thông điệp được tiêu chuẩn hóa, hoặc làm việc với hệ sinh thái enterprise có sẵn SOAP stack.

**API HTTP/JSON** thường thuận tiện cho tích hợp web/mobile hoặc dịch vụ mới khi yêu cầu không đòi SOAP/WS-* và các bên muốn mô hình tài nguyên đơn giản. Không có lựa chọn nào tự bảo đảm an toàn, nhanh hoặc đáng tin cậy hơn nếu không được thiết kế và kiểm thử đúng.

Nếu doanh nghiệp cần nối một dịch vụ SOAP hiện hữu với hệ thống dùng REST/JSON, có thể dùng **adapter/gateway**. Adapter phải giữ đúng ý nghĩa dữ liệu và lỗi: ánh xạ SOAP Fault sang lỗi API có mã rõ ràng, bảo toàn ID lớn, phân biệt trường thiếu/nil/rỗng, truyền correlation và áp dụng retry/idempotency thích hợp.

## 16. Checklist đọc một WSDL do đối tác cung cấp

Khi nhận WSDL/XSD của đối tác, người thiết kế tích hợp nên kiểm tra theo thứ tự:

1. **Phiên bản WSDL và SOAP:** WSDL 1.1 hay 2.0, SOAP 1.1 hay 1.2, binding và transport cụ thể?
2. **Service/endpoint:** endpoint thử nghiệm/sản xuất là gì, URL có cần thay theo môi trường, dùng HTTPS hay mTLS?
3. **Operations:** operation nào đáp ứng nghiệp vụ, có input, output, fault nào; request-response hay kiểu trao đổi khác?
4. **XML Schema:** element root, namespace URI, tên trường, thứ tự, loại dữ liệu, minOccurs, maxOccurs, nillable, enum?
5. **HTTP/Binding:** Content-Type, SOAPAction hoặc action, timeout, endpoint routing và giới hạn kích thước?
6. **SOAP Header và chính sách:** Header nào bắt buộc, mustUnderstand, chứng thư, chữ ký, timestamp, token?
7. **Lỗi:** những SOAP Fault nào có schema/mã ổn định; có lỗi HTTP ngoài SOAP; client retry khi nào?
8. **Độ tin cậy:** idempotency của thao tác ghi, retry, xử lý duplicate, thứ tự, phương án đối soát?
9. **Hiệu năng:** tải dự kiến, số request/giây, kích thước XML, batch, quota, p95/p99 latency, SLO?
10. **Phiên bản và bảo trì:** cách thông báo thay đổi, vòng đời WSDL/XSD, kế hoạch chuyển client và kiểm thử tương thích?
11. **Khả năng quan sát:** correlationId, log redaction, mã lỗi, tracing qua gateway và đối tác?
12. **An toàn dữ liệu:** phân quyền theo tài nguyên, XML parser an toàn, kiểm soát thông tin nhạy cảm và tệp đính kèm?

Đừng coi câu “đã có WSDL” là đủ để vận hành tích hợp thành công. WSDL là **nền tảng cấu trúc**, còn các ràng buộc vận hành và dữ liệu phải được chốt cùng hợp đồng.

## 17. Ma trận kiểm thử cơ bản trước khi tích hợp

Giả sử dùng operation **GetOrder** của ví dụ. Những kiểm thử sau nên chạy trên môi trường thử nghiệm có cấu hình giống hợp đồng:

| # | Trường hợp | Điều cần xác nhận |
| --- | --- | --- |
| 1 | SOAP 1.1 request hợp lệ với **orderId** đã tồn tại | Body response khớp **GetOrderResponse**; dữ liệu đúng |
| 2 | **orderId** không tồn tại | Nhận SOAP Fault nghiệp vụ có **ORDER_NOT_FOUND** đúng cấu trúc |
| 3 | Thiếu phần tử **orderId** | Lỗi schema/validation theo hợp đồng |
| 4 | **orderId** rỗng | Hành vi đúng ràng buộc nghiệp vụ đã công bố; schema cơ bản ví dụ cần bổ sung ràng buộc |
| 5 | Namespace request sai **urn:example:order:v1** | Không được lặng lẽ hiểu như phần tử đúng nếu QName khác |
| 6 | Gửi Envelope SOAP 1.2 đến endpoint chỉ hỗ trợ SOAP 1.1 | Lỗi version/binding rõ ràng |
| 7 | Gửi **SOAPAction** không đúng hợp đồng SOAP 1.1 | Định tuyến/xử lý theo chính sách đã công bố |
| 8 | Thiếu hoặc sai credential/chữ ký nếu bắt buộc | Bị từ chối; không tiết lộ dữ liệu |
| 9 | Gửi Header có **mustUnderstand** phù hợp nhưng bên nhận không hỗ trợ | Fault phù hợp quy tắc xử lý header |
| 10 | Response có **amountMinorUnits** rất lớn | Client bảo toàn chữ số/đơn vị, không làm tròn |
| 11 | Response có trường **nillable** / tùy chọn | Client phân biệt absent, nil và rỗng đúng nghiệp vụ |
| 12 | SOAP Fault có trường **detail** | SDK ánh xạ được lỗi nghiệp vụ hoặc cho phép truy xuất Fault nguyên vẹn |
| 13 | Server chậm rồi client timeout | Không giả định nghiệp vụ chưa xử lý; có quy trình retry/đối soát |
| 14 | Tải đỉnh với XML/WS-Security như sản xuất | p95/p99 và CPU/memory phù hợp mục tiêu |
| 15 | Đổi namespace hoặc thêm phần tử trong phiên bản thử | Biết rõ client cũ xử lý ra sao; phát hiện thay đổi phá vỡ tương thích |
| 16 | Gateway trả HTTP 502 không có Envelope | Client nhận biết lỗi transport và không cố parse như SOAP Fault |
| 17 | Request XML quá lớn hoặc chứa external entity | Bị chặn theo giới hạn và chính sách parser an toàn |
| 18 | Hai request ghi cùng nội dung sau retry (nếu có operation ghi) | Không gây tác dụng phụ trùng trái với hợp đồng idempotency |

Không cần biến các trường hợp minh họa thành một bộ thử cố định áp dụng cho mọi dịch vụ. Các kiểm thử thực tế phải được điều chỉnh dựa trên **WSDL, XSD, chính sách bảo mật, lỗi, quota và ý nghĩa nghiệp vụ** cụ thể của đối tác.

## 18. Bài tập: đọc hợp đồng mà không nhầm các lớp

Một nhóm nhận được mô tả sau từ đối tác:

- Có operation **GetOrder**.
- SOAP 1.1 document/literal qua HTTPS.
- Binding yêu cầu **SOAPAction: "urn:example:order:v1/GetOrder"**.
- Request là **GetOrderRequest** với **orderId** kiểu string.
- Khi không tìm thấy dữ liệu, server trả SOAP Fault.
- Client dùng SDK được sinh từ WSDL.

Hãy tự trả lời:

1. Tên **GetOrder** và **GetOrderRequest** có nhất thiết phải giống nhau không?
2. Thay tiền tố XML **ord** thành **order** nhưng giữ nguyên namespace URI có đổi tên phần tử về mặt XML không?
3. Client có thể chỉ nhìn HTTP 200 để kết luận nghiệp vụ đã thành công không?
4. Khi server trả HTTP 502 với body HTML, client có nên parse như SOAP Fault không?
5. Đổi từ SOAP 1.1 sang SOAP 1.2 chỉ bằng cách đổi Content-Type có đủ không?
6. WSDL có tự giải thích mức quota 100 RPS, retry và thời hạn timeout không?
7. Trường **orderId** có nhiều chữ số nhưng là định danh: có nên tự chuyển sang số nguyên 64 bit/Number ở tất cả client không?

**Gợi ý đối chiếu:** (1) Không; tên operation và tên phần tử Body do binding/schema quy định. (2) Không; tên mở rộng theo namespace vẫn giống. (3) Không; còn phải kiểm tra nội dung response và nghiệp vụ. (4) Không; đó có thể là lỗi gateway/transport. (5) Không; cần namespace Envelope và binding tương ứng. (6) Không; phải có tài liệu/chính sách vận hành bổ sung. (7) Không; nếu ID là chuỗi opaque thì phải giữ nguyên.

## 19. Ghi nhớ

- **SOAP** là khung trao đổi thông điệp XML với **Envelope**, **Header** tùy chọn, **Body** và **Fault**. **WSDL** mô tả hợp đồng dịch vụ; **XSD** mô tả kiểu và cấu trúc XML.
- Trong **WSDL 1.1**, hãy đọc theo mối liên hệ **types → message → portType → binding → service/port**. Tên operation, phần tử XML và endpoint là các lớp khác nhau.
- **SOAP 1.1 và SOAP 1.2** khác Envelope namespace, HTTP Content-Type thường dùng và cấu trúc Fault. Client cần phù hợp với phiên bản/binding mà dịch vụ công bố.
- **XML Namespace** là phần quan trọng của danh tính phần tử; thay namespace có thể là thay đổi phá vỡ tương thích.
- **Fault** là lỗi ở mức thông điệp SOAP; lỗi kết nối/gateway hoặc xác thực ở lớp HTTP có thể không chứa SOAP Fault.
- **WSDL/XSD chưa đủ** để định nghĩa ngữ nghĩa nghiệp vụ, bảo mật, quota, timeout, idempotency, SLO và versioning. Các yêu cầu này phải được thỏa thuận và kiểm thử.
- **Tích hợp thành công** là khi mọi nền tảng hiểu nhất quán cả cấu trúc thông điệp lẫn hành vi dịch vụ; việc sinh được một proxy từ WSDL mới là bước khởi đầu.

Khi đọc SOAP và WSDL theo các lớp **thông điệp – hợp đồng – kiểu dữ liệu – binding – endpoint – vận hành**, người thiết kế API có thể thảo luận với bên tích hợp một cách chính xác hơn, phát hiện sớm rủi ro tương thích và chọn đúng mô hình tương tác cho nhu cầu thực tế.
