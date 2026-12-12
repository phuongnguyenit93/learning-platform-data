# Khai báo tên, mô tả và nhóm hợp đồng

## 1. Mục tiêu bài học

Khi một dự án chỉ có ba hợp đồng HTTP, người đọc có thể mở từng file để đoán hợp đồng nào kiểm tra tình huống nào. Nhưng khi provider có hàng chục endpoint, nhiều consumer và hàng trăm kịch bản thành công/lỗi, một file tên như contract-17.groovy không còn giúp ích. Test bị lỗi nhưng báo cáo chỉ có phương thức sinh tự động khó đọc; stub được xuất bản mà không rõ thuộc consumer hoặc nghiệp vụ nào; người review không biết vì sao một response có field nhất định.

Vì vậy, trong **DSL hợp đồng HTTP**, đặt **tên**, viết **mô tả** và tổ chức **nhóm hợp đồng** là một phần của thiết kế kiểm thử, không phải trang trí. Những thông tin này giúp trả lời:

- Hợp đồng bảo vệ hành vi nào?
- Consumer hoặc luồng nghiệp vụ nào sử dụng hành vi đó?
- Tình huống thành công, dữ liệu thiếu, lỗi xác thực hay xung đột được đặt ở đâu?
- Khi test sinh từ hợp đồng thất bại, làm sao tìm đúng file nguồn và người chịu trách nhiệm?
- Khi xuất bản stub hoặc chuyển version, làm sao biết nhóm hợp đồng bị ảnh hưởng?

Bài thuộc chương **DSL hợp đồng HTTP** của module **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING**. Phạm vi module là thực hành kiểm thử hợp đồng trong Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract (SCC), bao gồm consumer test, provider verification, sinh stub, quản lý version, cô lập dữ liệu và CI/CD.

Trọng tâm bài này là **Spring Cloud Contract Groovy HTTP DSL**: trường name, trường description và cách nhóm file hợp đồng. Bài cũng đối chiếu với cách đặt interaction description trong Pact để tránh nhầm tên hợp đồng với danh tính consumer/provider.

Sau khi học, bạn có thể:

1. Đặt tên hợp đồng ổn định, diễn đạt được hành vi và kết quả mong đợi.
2. Viết mô tả thể hiện nhu cầu consumer, tiền điều kiện và quy tắc response.
3. Phân biệt tên file, tên trong DSL, mô tả interaction và danh tính participant.
4. Nhóm hợp đồng HTTP theo consumer, tính năng hoặc endpoint mà không làm sai ownership.
5. Hiểu vai trò của name/description trong generated tests, stub và review.
6. Duy trì nhóm hợp đồng qua nhiều phiên bản Java/Spring và trong CI/CD.

## 2. Bốn khái niệm dễ bị lẫn

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Tên hợp đồng** | Tên định danh một kịch bản cụ thể trong DSL. | getStockWhenSkuExists |
| **Mô tả hợp đồng** | Câu giải thích hành vi ở ngôn ngữ nghiệp vụ. | Khi SKU tồn tại, trả tồn kho và mã HTTP 200. |
| **Nhóm hợp đồng** | Cách tổ chức nhiều file/kịch bản theo ranh giới có ý nghĩa. | contracts/checkout-service/stock |
| **Danh tính ứng dụng** | Tên consumer/provider thực sự tham gia tích hợp. | checkout-service và inventory-service |

Hai tên hợp đồng có thể thuộc cùng một provider và cùng nhóm. Hai provider khác nhau có thể cùng có kịch bản mang nghĩa "getById", nhưng không vì thế mà có cùng danh tính. Ngược lại, hai consumer riêng biệt không được gộp thành một pacticipant chỉ vì dùng chung tên tính năng "stock".

Trong Spring Cloud Contract, việc khai báo name và description **không tự tạo một participant trong Pact Broker**. Pacticipant là khái niệm thuộc Pact và được xác định từ consumer/provider names của pact. SCC thường quản lý contract source và stub artifacts theo dự án/provider, không mặc nhiên xuất bản Pact interaction lên Broker.

## 3. Ví dụ bài toán xuyên suốt: inventory-service

Giả sử inventory-service cung cấp API:

~~~http
GET /api/stocks/SKU-123 HTTP/1.1
Accept: application/json
~~~

Khi có sản phẩm:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-123",
  "available": 7,
  "warehouseId": "WH-01"
}
~~~

Khi không có SKU:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/json

{
  "code": "STOCK_NOT_FOUND",
  "message": "Stock item does not exist"
}
~~~

Checkout-service cần số lượng available để đặt hàng; warehouse-ui cần warehouseId để hiển thị. Provider nên có những hợp đồng dễ phân biệt như:

- getStockAvailableForCheckout
- getStockNotFoundForCheckout
- getStockWithWarehouseForUi

Tên nào được dùng còn phụ thuộc cách tổ chức hợp đồng: nếu response và expectation hoàn toàn chung cho nhiều consumer, có thể dùng tên trung tính getStockAvailable và nhóm theo feature. Nếu có yêu cầu riêng thực sự của từng consumer, tách tên và nhóm theo consumer có thể rõ hơn.

## 4. Khai báo tên và mô tả trong SCC Groovy DSL

Với Spring Cloud Contract, một file Groovy thường trả về một Contract:

~~~groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    name "getStockWhenSkuExists"
    description "Khi SKU-123 tồn tại, trả số lượng tồn kho và HTTP 200"

    request {
        method GET()
        urlPath("/api/stocks/SKU-123")
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            sku: "SKU-123",
            available: 7
        )
    }
}
~~~

Ý nghĩa của các thành phần:

- **name** đặt tên ngắn và ổn định cho kịch bản hợp đồng.
- **description** giải thích ở mức hành vi mà một consumer có thể dựa vào.
- **request** xác định request kích hoạt interaction.
- **response** xác định điều kiện phía provider phải đáp ứng.

Các cú pháp DSL có thể có khác biệt nhỏ theo phiên bản SCC và cấu hình generator; ví dụ minh họa sử dụng cú pháp Groovy HTTP phổ biến. Chọn phiên bản dependency/plugin nhất quán trong dự án. Không lấy đoạn ví dụ thay cho việc xác minh API thực tế ở bước QA sau này.

### Tên không thay thế request/response

Đặt tên getStockReturns404 không làm verifier tự kiểm tra HTTP 404. DSL phải khai báo status thực tế:

~~~groovy
response {
    status NOT_FOUND()
}
~~~

Tương tự, mô tả ghi "trả đúng số lượng" không tạo matcher cho số lượng. Ràng buộc HTTP và JSON phải được thể hiện ở các khối request/response và matching rules tương ứng.

## 5. Quy ước đặt tên hợp đồng

Một tên tốt thường có dạng:

~~~text
<hành động><đối tượng><điều kiện hoặc kết quả đặc biệt>
~~~

Ví dụ:

| Tên | Dễ hiểu? | Ghi chú |
| --- | --- | --- |
| getStockWhenSkuExists | Tốt | Nêu hành động và điều kiện. |
| getStockWhenSkuMissing | Tốt | Phân biệt nhánh 404. |
| createReservationWhenStockAvailable | Tốt | Phân biệt nhánh tạo đặt chỗ. |
| rejectReservationWhenQuantityExceedsStock | Tốt | Thể hiện business rule. |
| contract001 | Kém | Không có ý nghĩa nghiệp vụ. |
| getStuff | Kém | Không rõ object và điều kiện. |
| testcaseForFixIssue4321 | Kém | Gắn chặt ticket; không thể hiện contract. |
| shouldWork | Kém | Không chỉ ra kết quả gì. |

Nên dùng chữ Latin không dấu, một phong cách nhất quán như camelCase cho trường name và snake_case cho tên file. Tránh khoảng trắng, ký tự đặc biệt, thời điểm build hay UUID ngẫu nhiên trong name để tên bền vững khi được dùng làm cơ sở cho generated identifiers.

Tên hợp đồng không cần chứa mọi thông tin. Một tên có thể ngắn, còn description giải thích chính xác trường hợp. Không tạo tên dài đến mức phải copy toàn bộ body vào tên.

## 6. Tên file và tên DSL: liên quan nhưng không giống nhau

Ví dụ file:

~~~text
src/test/resources/contracts/
  stock/
    get_stock_when_sku_exists.groovy
~~~

Nội dung file:

~~~groovy
Contract.make {
    name "getStockWhenSkuExists"
    description "SKU tồn tại; provider trả 200 với trường available"
    // request và response được định nghĩa bên dưới
}
~~~

Tên file giúp con người tìm và review hợp đồng. Trường name trong DSL là tên kịch bản mà công cụ có thể dùng khi sinh test/đặt định danh, tùy phiên bản và generator. **Chúng không nhất thiết phải giống nhau từng ký tự**, nhưng nên có cùng nghĩa.

Nếu file tên get_stock_when_sku_exists.groovy nhưng name lại là createReservationFailure thì reviewer sẽ nghi ngờ có thao tác copy-paste sai.

### Nguyên tắc ổn định

- Không đổi tên file hoặc name mỗi khi giá trị ví dụ như SKU hay quantity thay đổi.
- Đổi tên khi phạm vi hành vi thực sự thay đổi hoặc tên cũ gây hiểu sai.
- Không phụ thuộc vào tên file ngẫu nhiên do script tạo.
- Trong pull request, nếu đổi tên thì giải thích lý do để reviewer tách được thay đổi tổ chức và thay đổi contract.

## 7. Viết description theo cách consumer hiểu được

Mô tả tốt nên trả lời ba câu hỏi:

1. **Bối cảnh:** request đi vào lúc nào hoặc dữ liệu đang ở trạng thái nào?
2. **Hành vi:** provider sẽ trả gì?
3. **Ý nghĩa:** consumer cần tin cậy phần nào?

Ví dụ mô tả tốt:

~~~text
Khi checkout hỏi SKU đang có tồn kho,
inventory trả HTTP 200 kèm SKU và available là số nguyên.
~~~

Hoặc:

~~~text
Khi SKU chưa tồn tại, inventory trả HTTP 404
với mã lỗi STOCK_NOT_FOUND để checkout dừng đặt hàng.
~~~

Mô tả kém:

~~~text
Test GET stock.
~~~

Hoặc:

~~~text
Kiểm tra controller gọi service và repository đúng ba lần.
~~~

Ví dụ thứ hai mô tả triển khai nội bộ, không phải hợp đồng HTTP giữa hai hệ thống. Contract nên bảo vệ yêu cầu nhìn thấy ở boundary, không đóng băng cấu trúc lớp, tên repository hay số lần gọi hàm nội bộ.

## 8. Phân biệt mô tả với provider state và dữ liệu mẫu

Trong Pact, provider state như "SKU-123 tồn tại" là tiền điều kiện để provider verification có thể dựng fixture. Trong SCC HTTP DSL, nhiều hợp đồng được viết dựa trên request/response mẫu và generated tests; cần tự thiết kế dữ liệu test để provider trả đúng kết quả.

Description ghi "SKU tồn tại" không tự insert một hàng SKU vào database. Việc dựng fixture được triển khai ở test setup/base class, Testcontainers, repository setup hoặc các cơ chế cô lập khác. Không nên trông chờ rằng tên/mô tả của contract có tác dụng tạo dữ liệu.

Ví dụ:

~~~text
description:
  "SKU-123 tồn tại và có available=7"

fixture:
  SKU-123 -> available=7 trong test DB

actual DSL:
  GET /api/stocks/SKU-123
  expected HTTP 200
  expected JSON fields sku, available
~~~

Ba phần phải phù hợp nhau. Nếu fixture tạo available=0 còn contract mong đợi 7 theo equality thì generated provider test có thể fail, bất kể description viết đúng.

## 9. Một tính năng thường cần nhiều hợp đồng có tên riêng

Chỉ một endpoint GET /api/stocks/{sku} đã có nhiều nhánh:

| Tên kịch bản | Request/điều kiện | Kết quả mong đợi |
| --- | --- | --- |
| getStockWhenSkuExists | SKU hợp lệ, có dữ liệu | 200 + stock body |
| getStockWhenSkuMissing | SKU hợp lệ nhưng không có dữ liệu | 404 + error code |
| getStockWhenSkuInvalid | SKU không đúng format | 400 + validation error |
| getStockWhenCallerUnauthorized | Thiếu hoặc sai credentials | 401 hoặc chính sách xác thực thực tế |
| getStockWhenProviderUnavailable | Phụ thuộc ngoài không khả dụng | 503 theo public contract nếu được cam kết |

Không nhất thiết phải viết Pact/SCC contract cho mọi lỗi mà consumer không sử dụng. Nhưng các tình huống consumer cần xử lý khác nhau nên có tên và mô tả riêng, tránh gộp mọi thứ thành oneGetStockContract rồi dùng một body phức tạp.

### Một file một kịch bản

Một file một hợp đồng thường là cách dễ đọc và dễ review:

~~~text
get_stock_exists.groovy
get_stock_missing.groovy
get_stock_invalid.groovy
~~~

SCC cho phép các cách biểu diễn contract khác tùy DSL/version, nhưng việc tách kịch bản nhỏ giúp diff, generated tests và ownership dễ theo dõi. Đừng gom một loạt nhánh không liên quan chỉ để giảm số file.

## 10. Nhóm hợp đồng HTTP: không nhầm với trường name

**Nhóm** là cách tổ chức để người và pipeline tìm hợp đồng liên quan. Với SCC HTTP Groovy DSL, không nên giả định tồn tại một trường group chuẩn, phổ quát có thể đặt bên trong Contract.make để tự nhóm test/stub. Cách nhóm thông dụng, dễ hiểu nhất là **cấu trúc thư mục dưới contracts**, kết hợp quy ước tên và cấu hình build khi cần.

Ví dụ nhóm theo tính năng:

~~~text
src/test/resources/contracts/
  stock/
    get_stock_exists.groovy
    get_stock_missing.groovy
  reservation/
    create_reservation.groovy
    reject_reservation.groovy
~~~

Hoặc nhóm theo consumer trước rồi đến tính năng:

~~~text
src/test/resources/contracts/
  checkout-service/
    stock/
      get_stock_for_checkout.groovy
    reservation/
      create_reservation.groovy
  warehouse-ui/
    stock/
      get_stock_with_warehouse.groovy
~~~

Cấu trúc này là **quy ước tổ chức nguồn**. Ý nghĩa đường dẫn đối với generated packages, mappings hoặc stub packaging có thể phụ thuộc phiên bản SCC và cấu hình plugin. Không coi tên thư mục là một Pact participant hay một nhãn Broker tự động.

## 11. Chọn tiêu chí nhóm theo nhu cầu nhóm phát triển

### Nhóm theo endpoint hoặc bounded context

Phù hợp khi provider sở hữu hợp đồng chung cho nhiều consumer:

~~~text
contracts/
  stock/
  reservation/
  warehouse/
~~~

Ưu điểm: dễ tìm mọi trường hợp của một API/domain; tránh bản sao không cần thiết. Hạn chế: khó nhận ra consumer nào phụ thuộc một kịch bản nếu không có metadata/quy trình trao đổi khác.

### Nhóm theo consumer rồi theo feature

Phù hợp khi provider cung cấp các tương tác có nhu cầu khác nhau cho nhiều consumer:

~~~text
contracts/
  checkout-service/stock/
  warehouse-ui/stock/
~~~

Ưu điểm: ranh giới nhu cầu của từng consumer rõ hơn, thuận lợi khi dùng convention để chia stub/test resources. Hạn chế: nếu hai consumer dùng y hệt contract, có thể trùng lặp hoặc gây lệch khi cập nhật.

### Nhóm theo loại kết quả

~~~text
contracts/
  stock/
    success/
    validation-error/
    not-found/
~~~

Phù hợp nếu một endpoint có rất nhiều biến thể. Với dự án nhỏ, cách này có thể làm cây thư mục quá sâu.

### Quy tắc lựa chọn

Chọn **một trục chính** (feature hoặc consumer) rồi dùng tên file nêu hành vi còn lại. Giữ cấu trúc đủ nông để dễ duyệt, không tạo cây thư mục năm hoặc sáu cấp chỉ để mã hóa mọi metadata trong path.

## 12. Cây thư mục minh họa cho inventory provider

~~~text
inventory-service/
  src/
    test/
      resources/
        contracts/
          checkout-service/
            stock/
              get_stock_available.groovy
              get_stock_not_found.groovy
            reservation/
              create_reservation.groovy
              reject_insufficient_stock.groovy
          warehouse-ui/
            stock/
              get_stock_with_warehouse.groovy
  pom.xml
~~~

Danh sách file giải thích được hai chiều:

- Checkout-service có nhu cầu tra tồn kho và đặt chỗ.
- Warehouse-ui có nhu cầu hiển thị thông tin kho.

Mỗi file vẫn có name và description riêng. Nếu checkout chuyển sang API khác, nhóm checkout có thể đổi mà không gây nhiễu vào nhóm warehouse-ui, với điều kiện các contract thực sự khác nhau.

Nếu một consumer name đổi trong tổ chức, đó không nhất thiết là thay đổi HTTP contract, nhưng có thể ảnh hưởng đường dẫn và quy trình stub selection; cần đánh giá pipeline trước khi di chuyển hàng loạt.

## 13. Hai hợp đồng hoàn chỉnh cùng nhóm

### Hợp đồng thành công

Đường dẫn:

~~~text
src/test/resources/contracts/checkout-service/stock/get_stock_available.groovy
~~~

Nội dung:

~~~groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    name "getStockAvailable"
    description "Checkout nhận SKU và số lượng tồn khi sản phẩm tồn tại"

    request {
        method GET()
        urlPath("/api/stocks/SKU-123")
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            sku: "SKU-123",
            available: 7
        )
    }
}
~~~

### Hợp đồng 404

Đường dẫn:

~~~text
src/test/resources/contracts/checkout-service/stock/get_stock_not_found.groovy
~~~

Nội dung:

~~~groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    name "getStockNotFound"
    description "Checkout nhận 404 và mã lỗi khi SKU chưa tồn tại"

    request {
        method GET()
        urlPath("/api/stocks/SKU-NOT-FOUND")
    }

    response {
        status NOT_FOUND()
        headers {
            contentType(applicationJson())
        }
        body(
            code: "STOCK_NOT_FOUND",
            message: "Stock item does not exist"
        )
    }
}
~~~

Hai hợp đồng cùng nhóm stock nhưng có name và description khác nhau. Test fixture phía provider phải tạo SKU-123 và bảo đảm SKU-NOT-FOUND không tồn tại. Dữ liệu test ổn định giúp generated verification tái lập; tên và mô tả giúp người đọc hiểu hai hành vi được bảo vệ.

## 14. Đặt tên và mô tả cho trường hợp validation

HTTP 400 với một request không hợp lệ khác về semantics so với 404. Ví dụ:

~~~groovy
Contract.make {
    name "getStockRejectsInvalidSku"
    description "SKU sai định dạng trả 400 để consumer hiển thị lỗi đầu vào"

    request {
        method GET()
        urlPath("/api/stocks/INVALID%20SKU")
    }

    response {
        status BAD_REQUEST()
        headers {
            contentType(applicationJson())
        }
        body(
            code: "INVALID_SKU",
            message: "SKU format is invalid"
        )
    }
}
~~~

Đường dẫn percent-encoded và xử lý URL decoding phải được thống nhất theo framework/router thực tế. Nếu đường dẫn này không kích hoạt đúng validation trong ứng dụng, thay bằng một example input được provider thực sự coi là invalid. Quan trọng là đặt tên theo **hành vi HTTP nhìn thấy từ bên ngoài**, không theo exception class.

Ví dụ tên getStockThrowsIllegalArgumentException không tốt bằng getStockRejectsInvalidSku: exception nội bộ có thể đổi mà hợp đồng HTTP vẫn giữ nguyên 400 + error body.

## 15. Tên và mô tả gắn với generated tests và stubs thế nào?

Spring Cloud Contract đọc contract source và có thể sinh:

1. **Provider-side tests** kiểm tra implementation đáp ứng request/response.
2. **Stub mappings** để consumer có thể chạy với stub thay cho provider thật.

Tên hợp đồng có thể được dùng trong quá trình đặt tên/generated identifiers theo DSL và generator; file path cùng package/group structure giúp truy vết artifact. Cách tên xuất hiện chính xác trong tên class/method generated phụ thuộc phiên bản SCC và cấu hình plugin. **Không tự suy rằng mọi bản SCC luôn sinh method tên đúng 100% theo name**.

Ví dụ báo lỗi:

~~~text
Generated contract test failed:
  expected HTTP 404
  actual HTTP 200

Source contract:
  checkout-service/stock/get_stock_not_found.groovy

DSL name:
  getStockNotFound

Description:
  Checkout nhận 404 và mã lỗi khi SKU chưa tồn tại
~~~

Việc có thể lần lại file nguồn và intent giúp debug nhanh hơn so với file contract002.groovy không có mô tả.

### Không coi tên là bảo chứng về behavior

Một generated test có tên getStockNotFound vẫn có thể pass sai logic nếu DSL mô tả body quá lỏng hoặc fixture không đúng. Verification phụ thuộc request/response definition, test setup và provider code thực tế; naming chỉ giúp nhận diện và bảo trì.

## 16. Cấu hình Maven để xử lý tập hợp đồng

Ví dụ một provider dùng Spring Cloud Contract Maven plugin:

~~~xml
<plugin>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-contract-maven-plugin</artifactId>
    <version>4.2.0</version>
    <extensions>true</extensions>
    <configuration>
        <testFramework>JUNIT5</testFramework>
        <baseClassForTests>
            com.example.inventory.contract.InventoryContractBase
        </baseClassForTests>
    </configuration>
</plugin>
~~~

Ví dụ chỉ minh họa plugin và cơ chế lựa chọn base class; phiên bản cần đồng bộ với Spring Cloud release train được dự án hỗ trợ. File hợp đồng theo convention thường ở thư mục resources/contracts của module tương ứng. Nếu thay đổi vị trí này, phải cấu hình đường dẫn contract nguồn theo plugin/version thực tế và bảo đảm build vẫn tìm được hợp đồng.

### Vai trò của base class

Base class có thể chứa:

- Setup MockMvc hoặc môi trường HTTP kiểm thử.
- Fixture database cho stock và reservation.
- Spring test configuration, Clock cố định, mock dependency có chủ ý.
- Logic reset state trước test để tránh phụ thuộc thứ tự chạy.

Không nhầm baseClassForTests với group name. Base class là nền tảng chạy generated tests; group được tổ chức theo đường dẫn/kịch bản và có thể cần mapping tới base class phù hợp.

## 17. Khi nhiều nhóm cần base class khác nhau

Một provider có thể có hai tập contract:

~~~text
contracts/
  stock/
    get_stock_available.groovy
  reservation/
    create_reservation.groovy
~~~

Nhóm stock có fixture riêng cho tồn kho; nhóm reservation cần khởi tạo đơn đặt chỗ, khóa tồn kho và repository khác. Trong SCC, có cơ chế cấu hình nhiều base classes, chẳng hạn qua baseClassMappings ở Maven plugin và regex ánh xạ đường dẫn/package hợp đồng sang base class.

Ví dụ cấu trúc mapping mang tính minh họa:

~~~xml
<baseClassMappings>
    <baseClassMapping>
        <contractPackageRegex>.*stock.*</contractPackageRegex>
        <baseClassFQN>com.example.inventory.contract.StockBase</baseClassFQN>
    </baseClassMapping>
    <baseClassMapping>
        <contractPackageRegex>.*reservation.*</contractPackageRegex>
        <baseClassFQN>com.example.inventory.contract.ReservationBase</baseClassFQN>
    </baseClassMapping>
</baseClassMappings>
~~~

Regex và cơ chế matching phải được kiểm tra theo package/path do SCC generator phiên bản dự án tạo ra; không coi một tên thư mục bất kỳ luôn map được mà không kiểm chứng. Nếu hai regex chồng lên nhau, policy chọn base class có thể khó đoán hoặc sai. Dùng tên nhóm rõ, regex không mơ hồ và base class không can thiệp dữ liệu của nhóm khác.

## 18. Grouping không đồng nghĩa chạy một nhóm test tự động

Chỉ tạo thư mục stock/ không nhất thiết khiến Maven test -Dgroups=stock hoặc JUnit @Tag("stock") chạy đúng tập generated tests. File grouping, class/package naming và test runner filtering là **các tầng khác nhau**.

Nếu cần chạy hợp đồng theo nhóm trong CI:

1. Quy định cây hợp đồng và generated tests có thể nhận diện.
2. Xác định cách plugin SCC tạo class/package hoặc file output ở phiên bản đang dùng.
3. Cấu hình Surefire/Failsafe/Gradle Test để chọn đúng generated tests theo class, package hoặc tag mà pipeline thật sự hỗ trợ.
4. Kiểm tra không có hợp đồng bắt buộc nào bị bỏ sót trong provider verification.

Một CI stage chỉ chạy stock group có thể hữu ích để feedback nhanh, nhưng gate cuối cho provider cần bảo vệ **đầy đủ tập hợp đồng còn được hỗ trợ**, không chỉ một thư mục tiện dụng.

## 19. Có nên dùng label để nhóm hợp đồng HTTP?

SCC DSL có khái niệm label, đặc biệt hữu ích trong những workflow messaging để kích hoạt hoặc xác định một message contract. **Label không phải một cơ chế nhóm HTTP phổ quát** có thể thay cho tên file, thư mục hoặc selector của CI.

Ví dụ tên label như stock-events có thể hợp lý trong message-driven workflow, nhưng không nên cho rằng:

- label trên một HTTP contract tự tạo thư mục stub stock-events,
- label tự cấu hình JUnit tag,
- label tự tạo Pact participant,
- label tự bảo đảm Broker chọn đúng consumer versions.

Nếu dự án muốn gắn metadata nhóm tùy chỉnh, cần quy định bộ xử lý metadata và cách dùng nó trong code/CI; thêm một trường mô tả không có nghĩa công cụ mặc định hiểu trường đó.

## 20. Mối liên hệ với Pact consumer DSL

Pact JVM mô tả interaction từ phía consumer bằng các trường như:

~~~java
@Pact(consumer = "checkout-service", provider = "inventory-service")
RequestResponsePact stockPact(PactDslWithProvider builder) {
    return builder
        .given("SKU-123 tồn tại và có 7 sản phẩm")
        .uponReceiving("Checkout lấy tồn kho của một SKU")
        .path("/api/stocks/SKU-123")
        .method("GET")
        .willRespondWith()
        .status(200)
        .body(new PactDslJsonBody()
            .stringValue("sku", "SKU-123")
            .integerType("available", 7))
        .toPact();
}
~~~

Đây là **Pact**, không phải SCC Groovy DSL. Các phần tương ứng về mặt ý tưởng:

| Mục đích | SCC HTTP DSL | Pact HTTP DSL |
| --- | --- | --- |
| Nhận diện hợp đồng/kịch bản | name, file name | uponReceiving interaction description |
| Giải thích nhu cầu | description | interaction description, tên test |
| Mô tả điều kiện dữ liệu | Fixture/base test setup | given provider state |
| Tên consumer | Không do name tự quyết định | consumer trong @Pact |
| Tên provider | Không do name tự quyết định | provider trong @Pact |
| Nhóm để tìm source | Cây contracts và quy ước file | Package/test class, file pact theo cặp consumer/provider |
| Xác minh implementation | SCC-generated provider tests | Pact provider verification |

Trong Pact, description của interaction không phải là tên consumer, provider state cũng không phải tên nhóm. Những khái niệm này làm các công việc khác nhau.

### Interaction description nên diễn đạt sự kiện nhận request

Nên viết:

~~~text
Checkout lấy tồn kho của một SKU
~~~

Tránh:

~~~text
Thực thi phương thức Repository.findBySku trong StockService
~~~

Tương tự SCC, description nên gắn với hành vi hợp đồng ở boundary, không với chi tiết implementation.

## 21. Nhóm test Java không phải nhóm pact participant

Với JUnit 5, team có thể dùng @Tag để chọn nhóm test:

~~~java
@Tag("contract")
class CheckoutConsumerContractTest {
    // Consumer interactions for inventory-service.
}
~~~

Hoặc:

~~~java
@Tag("provider-verification")
class InventoryProviderPactTest {
    // Verify pacts selected from Broker.
}
~~~

Tag là metadata của test runner, không đổi tên consumer/provider. Trong Spring Cloud Contract, generated tests không tự nhiên nhận tag từ một thư mục hoặc trường description trừ khi pipeline/generator được cấu hình để làm điều đó.

Không dùng @Tag("inventory-service") để thay việc khai báo provider name trong Pact verifier. Tên ứng dụng và nhóm chạy test có thể giống về chuỗi nhưng ý nghĩa khác hẳn.

## 22. Liên hệ giữa grouping, versioning và Pact Broker

Trong Pact, mỗi pact mô tả quan hệ consumer/provider và được publish gắn với consumer version, branch hoặc tag metadata theo quy trình. Provider verification publish kết quả gắn provider version. Broker dùng dữ liệu này để đánh giá compatibility, không dựa vào thư mục SCC hay tên method JUnit.

Ví dụ:

~~~text
checkout-service version 4.8
   |
   +-- pact với inventory-service
   |      +-- GET stock exists
   |      +-- GET stock missing
   |
inventory-service version 7.3
   |
   +-- provider verification result
~~~

Đổi tên interaction chỉ để đẹp hơn có thể làm pact artifact/diff thay đổi, tùy cấu trúc tương tác. Không đổi tên tùy tiện ngay trước release. Ngược lại, đổi tên source file SCC không tự thay đổi Pact Broker identity. Hai workflow phải được theo dõi riêng.

### Điểm cần giữ ổn định

- Consumer/provider names phản ánh ứng dụng deployable.
- Consumer và provider versions phản ánh build bất biến.
- Contract names phản ánh scenario có ý nghĩa.
- Thư mục nhóm phản ánh domain/consumer ownership.
- Mô tả giải thích behavior, không chứa build version hoặc timestamp.

## 23. Naming và review khi hợp đồng tiến hóa

Giả sử hợp đồng ban đầu:

~~~text
name: getStockAvailable
description: Trả HTTP 200 với sku và available
~~~

Provider thêm warehouseId vào response cho warehouse-ui. Có hai tình huống:

**Tình huống A — consumer checkout không cần field mới.** Giữ contract checkout như cũ nếu checkout vẫn chỉ cần sku và available. Tạo contract riêng cho warehouse-ui khi nhu cầu khác biệt. Không nhất thiết đổi tên getStockAvailable thành getStockAvailableWithWarehouseId ở mọi consumer.

**Tình huống B — chính checkout nay cần warehouseId.** Cập nhật request/response expectation và description cho checkout, đồng thời cân nhắc tên mới nếu name cũ không còn mô tả đủ hành vi. Reviewer cần thấy điều gì đã thay đổi trong contract body, không chỉ tên.

### Phân biệt refactor tên và breaking change

| Thay đổi | Rủi ro chính |
| --- | --- |
| Đổi tên file nhưng DSL request/response giữ nguyên | Ảnh hưởng file discovery, generated identifiers, review history. |
| Đổi description thuần túy | Diff metadata hoặc generated reports; không tự đổi HTTP behavior. |
| Đổi name | Có thể đổi generated test identity và artifact diff; cần xem generator. |
| Đổi path/method/status/body | Có thể là thay đổi contract thực sự, cần kiểm chứng consumer/provider. |
| Di chuyển nhóm thư mục | Có thể ảnh hưởng lựa chọn base class, stubs và pipeline. |
| Gộp hai consumer dưới một participant trong Pact | Sai danh tính và version lifecycle, tác động nghiêm trọng đến Broker. |

## 24. Quản lý mô tả nhất quán trong nhiều nhóm

Trong một tổ chức lớn, mô tả nên theo cùng một định dạng để reviewer dễ hiểu, nhưng tránh copy nguyên văn rồi không còn phù hợp với scenario.

Một mẫu tham khảo:

~~~text
Khi <điều kiện nghiệp vụ>,
provider <tên hành vi HTTP>,
consumer dựa vào <status/field/semantics quan trọng>.
~~~

Ví dụ:

~~~text
Khi khách đặt số lượng vượt tồn kho,
inventory trả HTTP 409 với code INSUFFICIENT_STOCK,
để checkout không xác nhận đơn hàng.
~~~

Không cần nhắc mọi header nếu đó không phải thông tin quan trọng để hiểu scenario. Các trường hợp security và error mapping nên ghi rõ status/code mà consumer sử dụng để phân nhánh.

### Tránh mô tả mâu thuẫn với DSL

Nếu description nói 404 nhưng response.status là OK, đó là một tín hiệu review cần làm rõ. Nội dung thực thi của generated test đến từ DSL, không từ văn bản description.

Một checklist review nội bộ có thể so sánh name, description, request path, response status và important fields trên từng contract. Đó là quy trình tác giả đề xuất; không ngụ ý SCC tự chạy kiểm tra semantic consistency.

## 25. Tổ chức nhóm hợp đồng khi nhiều dự án Java/Spring cùng dùng

Một monorepo có ba provider độc lập:

~~~text
platform/
  inventory-service/
    src/test/resources/contracts/stock/
  pricing-service/
    src/test/resources/contracts/price/
  payment-service/
    src/test/resources/contracts/payment/
~~~

Mỗi provider module giữ contract source của chính API do mình sở hữu. Parent Maven POM hoặc Gradle convention plugin có thể dùng chung plugin versions và test defaults, nhưng không tự buộc tất cả provider dùng cùng thư mục output hoặc base class.

Ví dụ:

- Inventory generated tests cần inventory database fixture.
- Pricing generated tests cần currency/rule fixture.
- Payment generated tests cần trạng thái thanh toán và sandbox isolation.

Đặt cả ba nhóm trong một root contracts chung mà không có mapping rõ có thể khiến stub artifact hoặc generated tests chứa nhầm endpoint. Dùng **cấu hình chung, ownership riêng**, tương tự nguyên tắc giữ riêng pacticipant name trong Pact.

## 26. CI/CD: dùng tên và nhóm để truy vết lỗi

Một luồng có thể là:

~~~mermaid
flowchart TD
    A["Thêm hợp đồng HTTP có name + description"] --> B["Đặt file vào nhóm hợp lý"]
    B --> C["Commit và review thay đổi"]
    C --> D["SCC sinh provider tests / stubs"]
    D --> E["Provider test với fixture cô lập"]
    E --> F["Publish stub artifact theo provider version"]
    F --> G["Consumer dùng đúng version stub"]
~~~

Với Pact, workflow tương đương nhưng phân phối hợp đồng khác:

~~~text
Consumer test có interaction description
   -> sinh Pact cho đúng consumer/provider
   -> publish với consumer version
   -> provider verifier chọn pact versions
   -> publish verification với provider version
   -> can-i-deploy trước deployment
~~~

SCC grouping không thay thế Pact Broker selectors; Pact participant names không thay thế source contract grouping. Chúng bổ trợ ở các cấp khác nhau.

### Thông tin hữu ích trong CI report

~~~text
Project: inventory-service
Contract group: checkout-service/stock
File: get_stock_not_found.groovy
Name: getStockNotFound
Description: Checkout nhận 404 khi SKU chưa tồn tại
Expected: HTTP 404
Actual: HTTP 200
~~~

Ví dụ là cách trình bày báo cáo mong muốn, không khẳng định plugin mặc định in ra toàn bộ các trường theo định dạng này. CI có thể liên kết report về file và thông tin version để người sửa tìm đúng nơi.

## 27. Các anti-pattern phổ biến

| Anti-pattern | Vấn đề | Hướng khắc phục |
| --- | --- | --- |
| Tên test001, test002 | Không cho biết mục đích | Dùng tên mô tả hành vi và kết quả. |
| Description chỉ ghi "GET /stocks" | Không phân biệt 200/404/400 | Nêu điều kiện và response quan trọng. |
| Tên chứa ticket ID duy nhất | Không bền vững khi ticket đóng | Ghi ticket trong issue/commit, dùng tên nghiệp vụ. |
| Tất cả contracts trong một thư mục lớn | Khó tìm, dễ duplicate | Nhóm theo feature hoặc consumer có chủ đích. |
| Một thư mục cho mỗi trường JSON | Nhóm quá sâu, khó duyệt | Nhóm theo hành vi/endpoint. |
| Nhầm label với HTTP group | Build không chạy đúng nhóm | Dùng folder và test runner config rõ ràng. |
| Dùng chung một pacticipant name cho nhiều consumer | Broker mất identity thật | Đặt consumer/provider names theo ứng dụng deployable. |
| Description trỏ vào repository nội bộ | Tăng coupling không cần thiết | Mô tả HTTP boundary và consumer behavior. |
| Di chuyển folder nhưng không cập nhật mapping | Generated tests/stubs có thể sai setup | Kiểm tra base class mappings và pipeline. |
| Sửa name/description nhưng không sửa DSL lỗi | Test vẫn bảo vệ hành vi cũ | Cập nhật request/response thật sự. |
| Tên chứa timestamp/UUID ngẫu nhiên | Diff nhiễu | Dùng tên ổn định qua các lần chạy. |
| Shared contract folder writable giữa nhiều job | File bị ghi đè hoặc trộn | Tách output theo project/build. |

## 28. Bài tập: thiết kế bộ hợp đồng cho inventory-service

Giả sử provider có ba endpoint:

~~~text
GET  /api/stocks/{sku}
POST /api/reservations
GET  /api/reservations/{reservationId}
~~~

Checkout-service cần: tồn kho, lỗi SKU thiếu, tạo đặt chỗ và lỗi không đủ hàng. Warehouse-ui chỉ cần: tồn kho có warehouseId.

### Nhiệm vụ A — đặt tên

Đề xuất:

| Kịch bản | Tên DSL |
| --- | --- |
| Stock tồn tại | getStockAvailable |
| Stock không tồn tại | getStockNotFound |
| Tạo đặt chỗ thành công | createReservationWhenStockAvailable |
| Không đủ hàng | rejectReservationWhenStockInsufficient |
| UI xem thông tin kho | getStockWithWarehouseForUi |

### Nhiệm vụ B — viết description

Ví dụ cho rejectReservationWhenStockInsufficient:

~~~text
Khi checkout yêu cầu số lượng lớn hơn tồn kho,
inventory trả 409 cùng mã INSUFFICIENT_STOCK
để checkout không xác nhận đặt chỗ.
~~~

### Nhiệm vụ C — đề xuất nhóm

~~~text
contracts/
  checkout-service/
    stock/
      get_stock_available.groovy
      get_stock_not_found.groovy
    reservation/
      create_reservation.groovy
      reject_insufficient_stock.groovy
  warehouse-ui/
    stock/
      get_stock_with_warehouse.groovy
~~~

### Nhiệm vụ D — chỉ ra ba kiểu nhầm lẫn

1. Thư mục checkout-service là nhóm SCC source, không tự thiết lập Pact consumer identity.
2. name getStockNotFound không thay response status NOT_FOUND() trong DSL.
3. label hoặc JUnit tag không tự thay provider name, test base class hoặc Broker selectors.

### Câu hỏi tự kiểm tra

1. Name có thể thay cho request/response DSL không?
2. Description nên nói đến repository implementation hay hành vi HTTP?
3. Có một trường group phổ quát cho mọi SCC HTTP contract không?
4. Vì sao không nên dùng cùng participant name cho warehouse-ui và checkout-service?
5. Việc di chuyển thư mục contract có thể tác động tới phần nào ngoài review?
6. Provider state trong Pact và description trong SCC có cùng chức năng không?

**Đáp án:** (1) Không. (2) Hành vi HTTP và nhu cầu consumer. (3) Không nên giả định; nhóm thông dụng bằng thư mục và cấu hình build. (4) Hai ứng dụng có version/deployment lifecycle khác nhau. (5) Generated package, base class mappings, file discovery, stub pipeline. (6) Không; provider state dùng để dựng tiền điều kiện verification, còn description là văn bản giải thích.

## 29. Checklist trước khi chấp nhận một hợp đồng HTTP mới

- [ ] File đặt trong đúng provider module và thư mục contracts.
- [ ] Tên file gợi đúng hành vi và nhất quán với name trong DSL.
- [ ] Name ngắn, ổn định, phân biệt được kịch bản.
- [ ] Description nêu tiền điều kiện, hành vi và điều consumer cần.
- [ ] Description không mâu thuẫn request path, method, status hoặc body.
- [ ] Mỗi tình huống thành công/lỗi cần bảo vệ có kịch bản riêng.
- [ ] Hợp đồng không dựa vào tên lớp repository hoặc cách triển khai nội bộ.
- [ ] Quy ước grouping theo feature/consumer được áp dụng nhất quán.
- [ ] Không coi folder là Pact participant identity.
- [ ] Không dùng label như công cụ HTTP group/test tag mặc định.
- [ ] Nếu có baseClassMappings, đường dẫn/package mới vẫn map đúng.
- [ ] Fixture cho generated provider tests được cô lập và tái lập.
- [ ] Stub artifact thuộc đúng provider project/version.
- [ ] Nếu dùng Pact, consumer/provider names đúng ứng dụng và description phân biệt interaction.
- [ ] Version/branch metadata thuộc đúng build khi publish.
- [ ] CI cuối cùng không bỏ sót nhóm hợp đồng cần xác minh.
- [ ] Thay đổi tên/nhóm không bị nhầm với thay đổi tương thích HTTP.

## 30. Tổng kết

**Tên giúp nhận diện, mô tả giúp hiểu mục đích, nhóm giúp quản lý nhiều hợp đồng.** Ba lớp này quan trọng khi dự án Java/Spring phát triển từ vài HTTP contracts thành nhiều tính năng, consumer và provider versions.

Trong Spring Cloud Contract:

~~~text
Contract.make
  name        -> tên kịch bản
  description -> hành vi/ý nghĩa nghiệp vụ
  request     -> điều consumer gửi
  response    -> điều provider cam kết

contracts/<nhóm>/<file>.groovy
  -> tổ chức source, review và có thể hỗ trợ mapping build
~~~

Trong Pact:

~~~text
@Pact consumer/provider -> danh tính ứng dụng
uponReceiving           -> mô tả interaction
given                   -> provider state
consumer version        -> version dùng để publish pact
provider version        -> version gắn verification result
~~~

Ba nguyên tắc cần ghi nhớ:

1. **Không lấy tên để thay hành vi.** DSL request/response và matching rules mới thực sự định nghĩa contract.
2. **Nhóm có chủ đích nhưng không làm sai danh tính.** Thư mục, test tags, labels và Pact participant names là các cơ chế khác nhau.
3. **Duy trì khả năng truy vết.** Một thay đổi hợp đồng cần lần được từ kịch bản và mô tả, qua file nguồn, tới generated test/stub hoặc Pact verification và build version.

Khi tên, mô tả và nhóm được thiết kế nhất quán, các nhóm có thể review hợp đồng HTTP nhanh hơn, tìm lỗi provider verification chính xác hơn và giữ được ranh giới trách nhiệm giữa consumer, provider, contract source và CI/CD.
