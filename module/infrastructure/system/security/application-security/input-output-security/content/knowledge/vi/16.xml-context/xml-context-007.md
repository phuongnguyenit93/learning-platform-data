# Tách validation schema khỏi business authorization

XML Schema có thể xác nhận một tài liệu XML có đúng cấu trúc, kiểu dữ liệu và các ràng buộc được khai báo hay không. Tuy nhiên, một tài liệu hợp lệ theo schema không chứng minh người gửi là ai, người gửi có quyền thực hiện thao tác hay có quyền truy cập tài nguyên được nêu trong tài liệu. Nếu ứng dụng dùng kết quả schema validation như bằng chứng phân quyền, người dùng có thể gửi một tài liệu hoàn toàn hợp lệ nhưng yêu cầu hành động trên tài khoản, tenant hoặc bản ghi không thuộc quyền của họ.

**Schema validation và business authorization là hai bước có mục tiêu khác nhau.** Schema validation kiểm tra hình dạng và kiểu của dữ liệu theo hợp đồng XML. Business authorization kiểm tra danh tính đã xác thực, hành động được yêu cầu, tài nguyên đích và chính sách nghiệp vụ hiện hành. Cả hai đều cần thiết, và phải được thực hiện ở phía máy chủ trước khi thực hiện tác động.

Bài học này đặt hai bước đó trong luồng xử lý XML an toàn: parse bằng parser được cấu hình chống XXE, validate bằng schema đáng tin cậy, ánh xạ sang command nội bộ có kiểu, rồi kiểm tra quyền trên principal và resource do máy chủ xác định. Mục tiêu là tránh nhầm dữ liệu hợp lệ với dữ liệu được phép thực hiện.

## 1. Schema validation chứng minh điều gì?

Một XML document có thể được kiểm tra ở nhiều tầng:

| Tầng | Câu hỏi được trả lời | Ví dụ |
|---|---|---|
| Well-formedness | Tài liệu có đúng cú pháp XML hay không? | Thẻ mở/đóng cân bằng, attribute được quote, có một root element |
| Schema validation | Tài liệu có khớp cấu trúc, namespace, kiểu và constraint trong XSD hay không? | `amount` là decimal, `orderId` bắt buộc, `status` thuộc enum |
| Business validation | Tổ hợp dữ liệu có hợp lệ theo quy tắc nghiệp vụ hiện tại hay không? | Đơn hàng chưa bị hủy, số lượng còn đủ, trạng thái cho phép chuyển tiếp |
| Authentication | Request được gửi bởi principal nào? | Session hoặc token đã được xác minh xác định người dùng/dịch vụ |
| Authorization | Principal đó có được phép thực hiện action trên resource này không? | Người dùng có quyền `approve` đơn hàng trong tenant của họ |

Well-formed XML không nhất thiết hợp lệ theo XSD. XML hợp lệ theo XSD cũng có thể vi phạm quy tắc nghiệp vụ. Và ngay cả khi dữ liệu hợp lệ về mặt nghiệp vụ, principal gửi request vẫn có thể không có quyền thực hiện thao tác.

Ví dụ, schema có thể cho phép phần tử `ownerId` chứa một UUID hợp lệ. Điều đó chỉ xác nhận định dạng UUID. Nó không chứng minh người gửi sở hữu tài nguyên có ID đó, hoặc có quyền chuyển quyền sở hữu sang người khác. Tương tự, trường `role` có thể thuộc enum `reader`, `editor`, `admin`, nhưng client không được tự chọn `admin` để nâng quyền.

## 2. Không biến dữ liệu XML thành bằng chứng về quyền

XML là định dạng biểu diễn dữ liệu. Tên phần tử, attribute, namespace và giá trị trong tài liệu đều do nguồn gửi cung cấp, trừ khi có cơ chế xác thực độc lập chứng minh nguồn và tính toàn vẹn của chúng.

Không được suy ra danh tính hoặc quyền hạn chỉ từ:

- Phần tử như `<User role="admin">` hoặc `<isAdmin>true</isAdmin>`.
- Giá trị `tenantId`, `ownerId`, `accountId`, `subject` hoặc `requestedBy` trong XML.
- Namespace có tên giống một hệ thống nội bộ hoặc tổ chức đáng tin cậy.
- Tên file, hostname, IP nội bộ hoặc vị trí XML được lưu.
- Việc tài liệu đã vượt qua XSD validation.

Các trường này có thể là dữ liệu cần xử lý, nhưng không phải nguồn có thẩm quyền để xác định principal. Principal phải được lấy từ cơ chế authentication của request, chẳng hạn session, access token, mTLS identity hoặc credential dịch vụ đã được xác minh. Máy chủ phải kiểm tra quyền trên tài nguyên thực tế bằng dữ liệu và chính sách hiện hành.

Nếu XML chứa thông tin người tạo hoặc người phê duyệt để phục vụ audit, hãy ghi nhận chúng như dữ liệu khai báo và đối chiếu với danh tính đã xác thực. Không ghi nhận một trường `approvedBy` do client gửi như bằng chứng rằng thao tác phê duyệt đã được người đó thực hiện.

## 3. Luồng xử lý XML an toàn

Một pipeline rõ ràng giúp ngăn các tầng diễn giải dữ liệu theo cách khác nhau:

```mermaid
flowchart TD
    A[Request XML không tin cậy] --> B[Giới hạn request và xác thực principal]
    B --> C[Parse an toàn, kiểm tra well-formedness]
    C --> D[Validate bằng XSD đáng tin cậy]
    D --> E[Ánh xạ sang command nội bộ]
    E --> F[Business validation]
    F --> G[Authorization trên principal và resource]
    G --> H[Transaction và thực thi action]
    H --> I[Audit và response XML/JSON an toàn]
```

Các bước cần được tách rõ:

1. **Giới hạn đầu vào:** giới hạn byte, thời gian parse, độ sâu, số lượng node/attribute và kích thước text. Không đọc một XML stream không giới hạn vào bộ nhớ.
2. **Authentication:** xác thực request ở lớp giao thức hoặc gateway trước khi xử lý tốn tài nguyên; tạo principal đáng tin cậy trong context phía máy chủ.
3. **Parse an toàn:** tắt DTD và external entity nếu nghiệp vụ không cần; tắt XInclude; cấm parser tự tải tài nguyên từ URL bên ngoài.
4. **Well-formedness:** từ chối tài liệu sai cú pháp. Không tự sửa XML lỗi rồi tiếp tục xử lý lệnh.
5. **Schema validation:** dùng schema do máy chủ quản lý, phiên bản được kiểm soát. Không để tài liệu request tự chọn XSD tùy ý.
6. **Mapping:** chuyển dữ liệu đã validate sang DTO/command chỉ chứa các trường nghiệp vụ mà endpoint cho phép.
7. **Business validation:** kiểm tra các quan hệ và trạng thái động như hạn mức, thời hạn, trạng thái đơn hàng hoặc điều kiện phê duyệt.
8. **Authorization:** dùng principal đã xác thực để kiểm tra action trên resource trong đúng tenant/phạm vi.
9. **Thực thi nguyên tử và audit:** khi quyền hoặc quy tắc phụ thuộc vào trạng thái có thể thay đổi, kiểm tra và cập nhật trong transaction hoặc thao tác nguyên tử phù hợp; ghi lại principal, action, resource và kết quả theo nguồn tin cậy.
10. **Output:** serialize response bằng thư viện XML/JSON, không nối chuỗi thủ công.

Không bỏ qua business validation chỉ vì XSD có `minInclusive`, `maxLength` hoặc enum. Schema thường mô tả các ràng buộc tĩnh của định dạng; nhiều quy tắc nghiệp vụ phụ thuộc vào dữ liệu trong database, thời điểm, trạng thái hoặc quyền của principal.

## 4. Dùng schema đáng tin cậy và parser chống XXE

### 4.1. Không để XML request quyết định schema được tải

XML có thể chứa `xsi:schemaLocation` hoặc `xsi:noNamespaceSchemaLocation`. Các thuộc tính này chỉ là gợi ý vị trí schema trong tài liệu XML; ứng dụng không nên tải URL do người gửi chỉ định rồi coi schema đó là chuẩn.

Chọn XSD từ cấu hình phía máy chủ hoặc registry schema có kiểm soát. Phiên bản schema cần được quản lý rõ ràng, tương thích với endpoint và có quy trình nâng cấp. Nếu XSD có `include` hoặc `import`, dùng catalog hoặc resolver giới hạn đến các schema đã được phê duyệt. Không cho phép schema import tùy ý từ file path hoặc URL trong request.

Schema validation chỉ xác nhận dữ liệu theo schema mà ứng dụng chọn. Nếu ứng dụng tải một schema do attacker kiểm soát, việc validate thành công không còn ý nghĩa bảo đảm hợp đồng dự kiến.

### 4.2. Tắt external entity và DTD không cần thiết

XML External Entity (XXE) xảy ra khi parser xử lý DTD hoặc external entity do tài liệu điều khiển. Tùy cấu hình, parser có thể đọc file cục bộ, gọi URL nội bộ, tạo SSRF hoặc tiêu thụ tài nguyên quá mức qua entity expansion.

Với API không cần DTD, hãy từ chối `DOCTYPE`, tắt external general entities, external parameter entities và tải external DTD. Tắt XInclude nếu không dùng. Giới hạn entity expansion và kích thước tài liệu theo khả năng của parser. Chỉ tắt một cờ không đủ nếu parser còn cơ chế tải tài nguyên khác.

Ví dụ Java với JAXP minh họa cách tạo parser namespace-aware, gắn schema do máy chủ cung cấp và cấm truy cập DTD/schema bên ngoài:

```java
import java.io.InputStream;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.validation.Schema;
import org.w3c.dom.Document;
import org.xml.sax.SAXException;

DocumentBuilder createSecureBuilder(Schema trustedSchema) throws Exception {
    DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();
    factory.setNamespaceAware(true);
    factory.setSchema(trustedSchema);
    factory.setXIncludeAware(false);
    factory.setExpandEntityReferences(false);

    factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
    factory.setFeature("http://apache.org/xml/features/disallow-doctype-decl", true);
    factory.setFeature("http://xml.org/sax/features/external-general-entities", false);
    factory.setFeature("http://xml.org/sax/features/external-parameter-entities", false);
    factory.setFeature("http://apache.org/xml/features/nonvalidating/load-external-dtd", false);
    factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
    factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

    DocumentBuilder builder = factory.newDocumentBuilder();
    builder.setEntityResolver((publicId, systemId) -> {
        throw new SAXException("External XML resources are not allowed");
    });
    return builder;
}

// trustedSchema được compile từ XSD do server quản lý.
// InputStream phải có giới hạn kích thước và thời gian đọc ở tầng request.
Document parseRequest(InputStream boundedInput, Schema trustedSchema) throws Exception {
    DocumentBuilder builder = createSecureBuilder(trustedSchema);
    return builder.parse(boundedInput);
}
```

Đây là ví dụ cho JAXP và parser hỗ trợ các feature/attribute tương ứng. Một số implementation có thể không hỗ trợ một cấu hình; ứng dụng phải xử lý lỗi cấu hình và không âm thầm tiếp tục với parser không bảo đảm chính sách. Kiểm tra hành vi trên phiên bản JDK và parser đang triển khai. Schema được compile riêng từ nguồn tin cậy; nếu schema có import/include, cấu hình `SchemaFactory` và resolver theo allowlist hoặc catalog cục bộ, không mở quyền truy cập ngoài chỉ vì parser chính đã được khóa.

### 4.3. Namespace là một phần của tên phần tử

Trong XML namespace-aware, tên phần tử được xác định bởi cặp namespace URI và local name, không chỉ bởi prefix hiển thị. Prefix có thể thay đổi mà vẫn trỏ tới cùng namespace URI. Ngược lại, cùng local name nhưng namespace URI khác có thể là phần tử khác.

Khi đọc DOM, dùng namespace URI và local name để nhận diện phần tử. Không kiểm tra bằng cách so sánh raw tag name hoặc prefix nếu schema và nghiệp vụ dựa trên namespace. Từ chối hoặc xử lý rõ namespace không được hỗ trợ; không tự động bỏ namespace để ép tài liệu lạ thành cấu trúc hợp lệ.

## 5. Schema validation không phải business validation

XSD có thể mô tả nhiều ràng buộc tĩnh như:

- Phần tử bắt buộc, thứ tự và số lần xuất hiện (`minOccurs`, `maxOccurs`).
- Kiểu dữ liệu, độ dài, pattern, enumeration và miền số (`minInclusive`, `maxInclusive`).
- Namespace, complex type, simple type và cấu trúc lồng nhau.
- Một số quan hệ định danh trong phạm vi tài liệu như `key`, `unique` và `keyref`.

Những ràng buộc này hữu ích để từ chối dữ liệu sai hợp đồng sớm. Nhưng schema không thể tự chứng minh trạng thái hiện tại của đơn hàng trong database, số dư còn đủ, người dùng có vai trò phê duyệt, hay tài nguyên thuộc tenant nào của principal đang gọi.

Ví dụ, XSD có thể xác nhận `quantity` là số nguyên dương. Business validation vẫn cần kiểm tra số lượng đó không vượt tồn kho hiện tại và hạn mức mua của khách hàng. XSD có thể xác nhận `action` thuộc enum `read`, `update`, `approve`; authorization vẫn phải xác định principal có quyền thực hiện action đó trên resource cụ thể.

## 6. Tách DTO dữ liệu khỏi command có quyền thực thi

Một lỗi phổ biến là deserialize toàn bộ XML thành entity hoặc object nội bộ rồi lưu trực tiếp. Nếu XML có các trường `role`, `ownerId`, `tenantId`, `approved`, `status` hoặc `isAdmin`, client có thể thử gán các giá trị đó qua mass assignment.

Hãy tạo DTO cho request với đúng những trường mà endpoint cho phép nhận. Sau khi validate schema, ánh xạ sang command nội bộ. Các trường có thẩm quyền như principal ID, tenant ID, người phê duyệt hoặc role phải được lấy từ context xác thực và chính sách máy chủ.

Ví dụ XML request có thể mô tả yêu cầu cập nhật địa chỉ:

```xml
<UpdateAddress xmlns="urn:example:account:v1">
  <AddressId>addr-123</AddressId>
  <Street>12 Nguyen Trai</Street>
  <City>Ho Chi Minh City</City>
</UpdateAddress>
```

Schema có thể xác nhận `AddressId`, `Street` và `City` có định dạng phù hợp. Sau đó ứng dụng tạo command chứa các trường đó và principal lấy từ session/token đã xác minh. Không thêm `ownerId` từ XML vào command chỉ vì một phiên bản schema khác có phần tử này.

```ts
type UpdateAddressRequest = {
  addressId: string;
  street: string;
  city: string;
};

type AuthenticatedPrincipal = {
  subjectId: string;
  tenantId: string;
};

async function updateAddress(
  request: UpdateAddressRequest,
  principal: AuthenticatedPrincipal
): Promise<void> {
  const address = await addressRepository.findByIdAndTenant(
    request.addressId,
    principal.tenantId
  );

  if (!address) {
    throw new NotFoundError();
  }

  await authorization.requirePermission({
    principal,
    action: 'address:update',
    resource: address
  });

  validateAddressChange(address, request);
  await addressRepository.update(address.id, {
    street: request.street,
    city: request.city
  });
}
```

Ví dụ minh họa ranh giới trách nhiệm: request DTO chỉ chứa các trường được cập nhật; principal lấy từ ngữ cảnh xác thực; truy vấn resource bị giới hạn theo tenant; authorization kiểm tra action trên resource đã tìm được. Trong hệ thống thực tế, thao tác kiểm tra và cập nhật cần transaction hoặc optimistic locking nếu trạng thái/permission có thể thay đổi đồng thời.

## 7. Business authorization phải kiểm tra principal, action và resource

Authorization nên trả lời ít nhất ba câu hỏi:

1. **Principal:** ai hoặc dịch vụ nào đang gọi? Danh tính này được xác thực bằng cơ chế nào?
2. **Action:** principal muốn thực hiện hành động gì? Đọc, tạo, sửa, xóa, phê duyệt, xuất dữ liệu hay chuyển trạng thái?
3. **Resource:** hành động áp dụng lên bản ghi, đối tượng hoặc phạm vi nào? Resource có thuộc tenant và phạm vi quản lý của principal không?

Không chỉ kiểm tra role tổng quát. Người có role `editor` có thể được sửa một số tài liệu nhưng không được sửa mọi tài liệu. Cần kiểm tra ownership, tenant, quan hệ chia sẻ, trạng thái và điều kiện nghiệp vụ.

### 7.1. Không tin tenant và owner trong XML

Nếu request chứa `tenantId`, hãy đối chiếu với tenant lấy từ principal đã xác thực hoặc bỏ qua trường client gửi nếu endpoint không cho phép. Không truy vấn tài nguyên toàn cục bằng ID rồi chỉ kiểm tra một trường tenant do request cung cấp.

Truy vấn resource trong phạm vi principal có thể giảm nguy cơ IDOR/BOLA:

```sql
SELECT id, tenant_id, status
FROM documents
WHERE id = :document_id
  AND tenant_id = :authenticated_tenant_id;
```

`authenticated_tenant_id` phải lấy từ context đã xác thực và được máy chủ kiểm soát. `document_id` có thể đến từ XML sau schema validation, nhưng quyền truy cập vẫn phải được kiểm tra trên bản ghi tìm được.

### 7.2. Kiểm tra quyền trên hành động cụ thể

Một tài liệu XML có thể khai báo `action=approve`. Enum trong XSD chỉ xác nhận giá trị thuộc tập cho phép. Máy chủ cần kiểm tra principal có quyền `approve` trên đúng đơn hàng, đơn hàng còn ở trạng thái có thể phê duyệt, người phê duyệt không tự phê duyệt nếu chính sách cấm, và mọi điều kiện tách nhiệm vụ đều được đáp ứng.

Không dùng một trường `approved=true` hoặc `approvedBy` trong XML làm kết quả phê duyệt. Kết quả phải được tạo bởi thao tác được authorization cho phép và ghi nhận phía máy chủ.

### 7.3. Quyền có thể thay đổi theo thời gian

Nếu quyền hoặc trạng thái resource có thể thay đổi giữa lúc kiểm tra và lúc ghi, ứng dụng có thể gặp TOCTOU/race condition. Ví dụ, một request được kiểm tra khi đơn hàng đang chờ duyệt, nhưng một request khác đã hủy đơn trước khi thao tác đầu tiên ghi kết quả.

Dùng transaction, row-level lock, version check hoặc cập nhật có điều kiện để đảm bảo trạng thái và quyền được kiểm tra trên cùng một phiên bản dữ liệu logic. Không dựa vào kết quả authorization được cache quá lâu nếu membership, ownership hoặc policy có thể bị thu hồi.

## 8. XML Signature không thay thế authorization

Một số hệ thống dùng XML Digital Signature để xác minh tính toàn vẹn và nguồn ký của một phần XML. Chữ ký hợp lệ có thể chứng minh dữ liệu được ký bởi một khóa được chấp nhận, nếu chuỗi tin cậy, certificate, thuật toán, thời hạn và phạm vi signed node đều được kiểm tra đúng.

Tuy vậy, chữ ký hợp lệ không tự cấp quyền cho hành động. Một đối tác có thể ký một lệnh đúng định dạng nhưng hợp đồng của họ chỉ cho phép gửi yêu cầu đọc, không cho phép phê duyệt hoặc thay đổi tài khoản. Ứng dụng vẫn phải ánh xạ certificate/key identity sang principal, kiểm tra audience và mục đích sử dụng, rồi chạy authorization theo resource và action.

Khi xử lý XML Signature:

- Dùng thư viện XML Signature đã được duy trì và cấu hình thuật toán được phép.
- Xác minh certificate/key theo trust store và chính sách issuer; không tin certificate chỉ vì nó có trong XML.
- Xác định chính xác node được ký và dùng đúng node đó cho business processing để tránh XML Signature Wrapping.
- Kiểm tra thời hạn, replay protection, audience, recipient và message ID theo giao thức.
- Không coi `KeyInfo`, `Subject` hoặc một trường tên người gửi trong XML là danh tính đáng tin nếu chưa xác minh chuỗi tin cậy.
- Sau khi xác minh chữ ký, vẫn thực hiện schema validation và business authorization theo hợp đồng hệ thống.

Schema validation, chữ ký số và authorization là ba kiểm soát khác nhau: cấu trúc hợp lệ, tính toàn vẹn/nguồn ký và quyền thực hiện. Một kiểm soát không thay thế hai kiểm soát còn lại.

## 9. Xử lý lỗi, audit và response

Phân loại lỗi theo tầng giúp vận hành dễ hơn mà không tiết lộ chi tiết nhạy cảm:

| Loại lỗi | Ví dụ | Phản hồi phù hợp |
|---|---|---|
| XML syntax | Thiếu thẻ đóng, document có nhiều root | Lỗi request không hợp lệ |
| Schema | Thiếu phần tử required, sai namespace, kiểu không đúng | Lỗi validation với mã ổn định và vị trí trường nếu an toàn |
| Business rule | Số lượng vượt hạn mức, trạng thái không cho phép | Lỗi nghiệp vụ phù hợp với hợp đồng API |
| Authentication | Không có session/token hợp lệ | Yêu cầu xác thực theo giao thức |
| Authorization | Principal không có quyền trên resource/action | Từ chối truy cập, không tiết lộ resource của tenant khác |
| Parser/security limit | DTD bị cấm, kích thước quá lớn, external entity | Từ chối và ghi nhận sự kiện bảo mật nội bộ |

Không trả về stack trace, đường dẫn file schema, hostname nội bộ, nội dung entity hoặc chi tiết parser cho client. Log nên ghi mã lỗi, endpoint, principal đã xác thực (theo ID nội bộ phù hợp), resource ID trong phạm vi được phép, action và correlation ID. Không log toàn bộ XML nếu tài liệu có mật khẩu, token, dữ liệu cá nhân hoặc bí mật nghiệp vụ.

Khi ghi audit cho thao tác được phép, phân biệt rõ:

- Người gửi request (principal từ authentication).
- Người hoặc đối tượng được nhắc tới trong XML (dữ liệu khai báo).
- Hành động máy chủ đã cho phép và thực thi.
- Resource bị tác động và trạng thái trước/sau theo chính sách audit.

Khi trả XML, dùng serializer để escape text và attribute theo quy tắc XML. Không ghép dữ liệu vào XML bằng string concatenation. Nếu response chứa dữ liệu có thể được dùng lại như input XML, vẫn phải kiểm soát schema, parser và quyền ở phía consumer.

## 10. Kiểm thử tách biệt schema validation và authorization

Kiểm thử nên chứng minh rằng tài liệu hợp lệ không thể vượt qua quyền truy cập và tài liệu không hợp lệ bị từ chối trước khi thực hiện tác động.

| Nhóm kiểm thử | Dữ liệu/điều kiện | Kết quả mong đợi |
|---|---|---|
| Well-formedness | XML thiếu thẻ đóng hoặc có nhiều root | Từ chối trước business processing |
| Schema positive | XML đúng namespace, kiểu và required fields | Qua schema validation |
| Schema negative | Thiếu trường, sai kiểu, enum ngoài tập, namespace sai | Từ chối; không gọi service nghiệp vụ |
| Schema source | `xsi:schemaLocation` trỏ tới URL ngoài | Không tải schema từ request; dùng schema server đã cấu hình |
| XXE | DOCTYPE, external entity, external DTD hoặc XInclude | Bị từ chối hoặc vô hiệu hóa; không đọc file/gọi mạng |
| Valid but unauthorized | XML hợp lệ chứa ID resource của user/tenant khác | Authorization từ chối; không đọc hoặc sửa dữ liệu ngoài phạm vi |
| Mass assignment | XML có `role`, `ownerId`, `tenantId`, `approved` không được endpoint cho phép | Trường bị từ chối hoặc bỏ khỏi DTO theo hợp đồng; không thay đổi quyền/trạng thái |
| Business rule | XML đúng schema nhưng vượt hạn mức hoặc sai trạng thái | Business validation từ chối |
| Signed XML | Chữ ký hợp lệ nhưng principal không có quyền action | Chữ ký được xác minh, authorization vẫn từ chối |
| Signature wrapping | Có node hợp lệ được ký và node khác cùng tên không được ký | Business processing chỉ dùng node đã xác minh; test phải phát hiện mismatch |
| Tenant boundary | Thay `tenantId` trong XML nhưng giữ principal | Không thể truy cập tenant khác |
| Concurrency | Resource đổi trạng thái giữa check và update | Transaction/version condition ngăn thực thi trên trạng thái cũ |
| Output | Response chứa ký tự XML đặc biệt hoặc dữ liệu nhạy cảm | Serializer tạo XML hợp lệ; response/log không lộ secret |

Một bộ test tích hợp có thể dùng cùng một XML document hợp lệ theo XSD cho hai principal khác nhau: principal A được phép cập nhật resource, principal B không được phép. Kết quả schema validation phải giống nhau, còn authorization có thể khác. Đây là bằng chứng trực tiếp rằng hai bước đang được tách biệt.

## 11. Checklist triển khai

- [ ] XML được giới hạn kích thước, thời gian parse, độ sâu và số lượng node.
- [ ] Parser namespace-aware và được cấu hình chống XXE; DTD/external entity/XInclude bị tắt nếu không cần.
- [ ] Schema được chọn từ nguồn server tin cậy; request không thể ép tải XSD tùy ý.
- [ ] Well-formedness và schema validation được xử lý riêng với business validation.
- [ ] XML được ánh xạ sang DTO/command chỉ chứa trường endpoint cho phép.
- [ ] Principal lấy từ session/token/mTLS đã xác minh, không lấy từ `role`, `ownerId` hay `tenantId` trong XML.
- [ ] Authorization kiểm tra action trên resource cụ thể trong phạm vi tenant của principal.
- [ ] Quy tắc phụ thuộc trạng thái được kiểm tra trong transaction hoặc cơ chế nguyên tử phù hợp.
- [ ] XML Signature, nếu có, được xác minh riêng; chữ ký hợp lệ không tự cấp quyền.
- [ ] Lỗi schema, business, authentication và authorization có mã riêng, không tiết lộ nội bộ.
- [ ] Audit phân biệt principal thực, dữ liệu khai báo trong XML và hành động máy chủ đã thực thi.
- [ ] Response XML được serialize bằng thư viện; không nối chuỗi và không log bí mật.
- [ ] Có kiểm thử valid-but-unauthorized, XXE, mass assignment, tenant boundary, signature wrapping và race condition.

Schema validation trả lời liệu XML có đúng hợp đồng dữ liệu mà máy chủ chấp nhận hay không. Business authorization trả lời principal đã xác thực có được phép thực hiện hành động trên resource cụ thể hay không. Tách hai bước, giữ parser an toàn và chỉ ánh xạ các trường được phép vào command nội bộ giúp ứng dụng xử lý XML đúng cấu trúc mà vẫn bảo vệ ranh giới danh tính, tenant và quyền nghiệp vụ.
