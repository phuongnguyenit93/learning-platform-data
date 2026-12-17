# Tách hàng không được đóng chung theo yêu cầu bảo quản

> **Trọng tâm:** Quyết định tách kiện phải dựa trên hồ sơ bảo quản và cấu hình đóng gói được phê duyệt, không dựa vào khoảng trống còn lại trong hộp. **Nguyên tắc cốt lõi:** Mỗi lần tách hoặc đóng lại phải bảo toàn số lượng, nghĩa vụ thu hộ và dấu vết bàn giao; một kiện đạt không làm những kiện còn lại tự động đủ điều kiện đi tiếp.

## Mục tiêu học tập

- Phân biệt tách kế hoạch, tách thực tế và tách dịch vụ vận chuyển qua đầu ra, bằng chứng của từng bước.
- Lập bảng quyết định đóng chung theo tổ hợp hàng, giới hạn toàn kiện, phiên bản quy tắc và điều kiện dịch vụ.
- Kiểm chứng phân bổ dòng hàng và COD trước, sau khi thay thế kiện để phát hiện đếm trùng.
- Xác định trạng thái từng kiện và trách nhiệm bàn giao khi giao một phần, nhận hoàn hoặc thiếu bằng chứng.
- Viết tiêu chí nghiệm thu cho quét trùng, cập nhật sai thứ tự, mất kết nối và chênh lệch tiền thu hộ.

## 1. Vấn đề nghiệp vụ cần giải quyết

Một đơn hàng có thể đã được lấy đủ nhưng chưa thể đưa tất cả sản phẩm vào cùng một kiện. Có mặt hàng cần tránh mùi, có mặt hàng cần giữ phẳng, có mặt hàng chỉ được sử dụng cấu hình chèn giữ đã được phê duyệt. Đặt chung để giảm số kiện có thể làm mất điều kiện bảo quản mà dịch vụ đã cam kết, dù từng sản phẩm vẫn nguyên vẹn lúc rời bàn đóng gói.

Trong bài này, **tách hàng không được đóng chung** là phân bổ số lượng đã lấy vào các kiện khác nhau theo quy tắc bảo quản và cấu hình đóng gói được chủ hàng, đơn vị vận hành chấp nhận. Mục tiêu không phải là chia càng nhiều kiện càng tốt, mà là:

- Không có kiện nào chứa tổ hợp hàng bị cấm đóng chung theo quy tắc áp dụng.
- Giữ nguyên số lượng và mối liên hệ với từng dòng đơn hàng.
- Biết kiện nào được phép đi tiếp, kiện nào đang bị giữ và ai chịu trách nhiệm xử lý.
- Không làm phát sinh trùng vận đơn, lần giao hoặc nghĩa vụ thu hộ khi một đơn được chia thành nhiều kiện.
- Có bằng chứng để giải thích quyết định chia kiện, nghiệm thu bàn giao và đối soát sau giao hàng.

Phạm vi là phân tích nghiệp vụ logistics, từ yêu cầu đóng gói, thực hiện tại kho, chia kiện, trung chuyển đến giao nhận, thu hộ và hoàn hàng. Các ví dụ chỉ sử dụng hàng thông thường, không nguy hại. Đây không phải hướng dẫn xử lý hàng nguy hiểm hay thay thế quy cách bảo quản của nhà sản xuất.

## 2. Đúng đối tượng trước khi quyết định tách

| Đối tượng | Ý nghĩa trong bài | Điều không được suy diễn |
|---|---|---|
| Đơn hàng | Nhu cầu thương mại của khách, gồm các dòng hàng và số lượng | Một đơn không mặc nhiên tương ứng một kiện |
| Dòng hàng | Sản phẩm, biến thể và số lượng cần thực hiện | Một dòng có thể được phân bổ vào nhiều kiện |
| Nhóm yêu cầu bảo quản | Bộ điều kiện áp dụng cho hàng, chẳng hạn giữ khô, giữ phẳng, tránh tiếp nhận mùi | Cùng một nhãn nhóm chưa đủ chứng minh mọi tổ hợp đều được đóng chung |
| Kiện hàng | Đơn vị vật lý có định danh và danh sách hàng thực đóng | Tạo thêm kiện không có nghĩa là tạo thêm hàng hoặc thêm khoản phải thu |
| Vận đơn | Bản ghi dịch vụ vận chuyển theo mô hình của đơn vị vận hành | Không được mặc định luôn có quan hệ một-một với kiện |
| Lần giao | Một nỗ lực giao nhận được ghi nhận theo quy ước của dịch vụ | Quét lại mã hoặc tải lại sự kiện không tự tạo ra lần giao mới |
| Bảng kê bàn giao | Danh sách kiện và kết quả bên nhận xác nhận tiếp nhận | In bảng kê không chứng minh hàng đã được bên nhận chấp nhận |

BA phải chốt quan hệ giữa các đối tượng theo dịch vụ thực tế. Một đơn vị có thể dùng một vận đơn cho nhiều kiện; đơn vị khác cấp vận đơn riêng cho mỗi kiện. Không xây quy tắc thu hộ hoặc kết luận “giao đủ đơn” từ một quan hệ do người phân tích tự giả định.

### Ba việc thường bị gọi chung là “tách”

1. **Tách kế hoạch:** dự kiến phân bổ hàng vào bao nhiêu kiện và theo cấu hình nào; chưa phải bằng chứng có kiện vật lý hoàn chỉnh.
2. **Tách thực tế:** người đóng gói xác nhận số lượng và danh sách hàng trong từng kiện; có thể khác kế hoạch và phải ghi nhận lý do.
3. **Tách dịch vụ vận chuyển:** đăng ký các đơn vị vận chuyển, vận đơn hoặc nhãn tương ứng; chỉ thực hiện khi đã đủ điều kiện nghiệp vụ.

Ví dụ, kế hoạch yêu cầu ba kiện nhưng kho mới đóng xong hai kiện thì không được đánh dấu cả ba là sẵn sàng bàn giao. Tương tự, nhãn đã in cho kiện thứ ba không chứng minh kiện đó đã tồn tại và được kiểm tra.

## 3. Nguồn của quy tắc “không được đóng chung”

Quy tắc phải có chủ sở hữu và phạm vi áp dụng. Không nên biến kinh nghiệm cá nhân của một nhân viên thành điều kiện chặn tất cả đơn hàng, cũng không nên cho phép người đóng gói bỏ qua một điều kiện bắt buộc chỉ vì thấy còn chỗ trống.

Một hồ sơ quy tắc phục vụ vận hành nên trả lời:

| Nội dung | Câu hỏi cần làm rõ |
|---|---|
| Đối tượng áp dụng | Theo mã hàng, biến thể, nhóm hàng, chủ hàng hay hợp đồng dịch vụ? |
| Điều kiện cần giữ | Điều kiện nào là bắt buộc, điều kiện nào chỉ là khuyến nghị? |
| Tổ hợp bị cấm | Cấm hai nhóm cùng kiện, hay chỉ cấm khi thiếu một cấu hình ngăn cách đã duyệt? |
| Cấu hình được chấp nhận | Loại bao gói, cách phân khu hoặc giới hạn số lượng nào đã được phê duyệt cho tổ hợp đó? |
| Phạm vi hành trình | Chỉ tại kho xuất hay cả trung chuyển, giao cuối và hoàn hàng? |
| Phiên bản và hiệu lực | Quy tắc nào áp dụng cho lệnh đóng gói này và xử lý thế nào khi có bản mới? |
| Quyền quyết định | Ai được duyệt thay đổi, ai được giữ hàng, ai quyết định xuất tiếp? |
| Bằng chứng | Cần bản ghi kiểm tra, ảnh hay xác nhận nào để chứng minh đã đáp ứng? |

**Thiếu quy tắc không đồng nghĩa với được phép đóng chung.** Tuy nhiên, cũng không tự động đồng nghĩa phải hủy đơn. Cần một nhánh xử lý rõ ràng: giữ tại công đoạn nào, người nào trả lời, thời hạn phản hồi và cách cập nhật kế hoạch sau khi có quyết định.

Trong phạm vi bài học, quyết định phê duyệt quy cách là đầu vào của BA. BA làm rõ và chuyển nó thành quy tắc vận hành có thể kiểm chứng, không tự xác nhận một cấu hình bảo quản là an toàn chỉ bằng mô tả trong tài liệu nghiệp vụ.

### Phân biệt yêu cầu bảo quản và sở thích đóng gói

- “Không được ép cong theo hồ sơ sản phẩm” là điều kiện phải kiểm tra trước khi đóng kiện.
- “Ưu tiên cùng một màu hộp” có thể là lựa chọn hình thức, trừ khi hợp đồng quy định khác.
- “Nhân viên thường tách riêng” là tín hiệu cần khảo sát nguyên nhân, chưa phải quy tắc đủ căn cứ.
- “Khách muốn nhận tất cả cùng lúc” là yêu cầu dịch vụ giao hàng; nó không làm mất hiệu lực điều kiện cấm đóng chung. Có thể giao cùng đợt nhưng vẫn giữ nhiều kiện độc lập.

## 4. Từ yêu cầu bảo quản đến bảng quyết định

### 4.1. Không chỉ xét tên nhóm hàng

Các yêu cầu có thể xung đột theo nhiều cách. Ví dụ minh họa dưới đây không phải quy cách áp dụng cho mọi sản phẩm cùng tên:

| Yêu cầu | Xung đột cần làm rõ | Hướng phân tích nghiệp vụ |
|---|---|---|
| Giữ phẳng cho sản phẩm giấy | Cấu hình chung khiến sản phẩm bị uốn hoặc chịu lực không được phép | Kiểm tra cấu hình đã duyệt; nếu không đáp ứng thì tách kiện |
| Tránh tiếp nhận mùi cho hàng vải | Hàng khác có đặc tính mùi mà hồ sơ sản phẩm không cho phép tiếp xúc chung | Dùng danh mục tương thích của chủ hàng, không đánh giá chỉ bằng cảm nhận tại bàn đóng gói |
| Chèn giữ theo cấu hình riêng cho đồ gốm | Bổ sung hàng khác làm thay đổi cấu hình được phê duyệt | Không tự thêm hàng dù còn khoảng trống; xin cấu hình mới hoặc tách |
| Giữ khô cho sản phẩm giấy | Bao gói chung hoặc tuyến dịch vụ không đáp ứng điều kiện đã cam kết | Phân biệt vấn đề có thể giải quyết bằng tách kiện với vấn đề phải đổi dịch vụ hoặc giữ hàng |
| Giới hạn số lượng trong cấu hình | Từng cặp có thể tương thích nhưng tổng số lượng làm vượt cấu hình | Kiểm tra cả cấp kiện, không chỉ từng cặp sản phẩm |

**Tách kiện không tự giải quyết mọi yêu cầu bảo quản.** Nếu cả hai kiện vẫn đi trên một dịch vụ không đáp ứng điều kiện bắt buộc thì việc đổi nhãn không khắc phục được vi phạm. Trường hợp đó phải dừng để chọn dịch vụ đủ điều kiện hoặc xin quyết định xử lý đơn.

### 4.2. Ví dụ bảng tương thích có điều kiện

Giả sử một kho sử dụng hồ sơ đóng gói đã được chủ hàng phê duyệt, phiên bản `PK-07`. Các mã nhóm dưới đây chỉ phục vụ tình huống học tập:

- `G-PAPER`: sổ giấy, yêu cầu giữ khô và không làm cong.
- `G-TEXTILE`: túi vải không có đặc tính mùi cần cách ly theo hồ sơ của tình huống.
- `G-CERAMIC`: cốc gốm dùng bộ chèn riêng đã được duyệt, cấu hình hiện tại không cho thêm nhóm hàng khác.

| Tổ hợp | Kết luận theo PK-07 | Điều kiện kèm theo |
|---|---|---|
| PAPER + PAPER | Được phép | Tối đa 4 cuốn sổ trong cấu hình đang dùng |
| PAPER + TEXTILE | Được phép có điều kiện | Không quá 4 sổ và 1 túi; đáp ứng kiểm tra giữ phẳng, giữ khô |
| TEXTILE + TEXTILE | Được phép | Không vượt giới hạn cấu hình riêng của nhóm này |
| CERAMIC + CERAMIC | Được phép có điều kiện | Tối đa 2 cốc trong bộ chèn tương ứng |
| CERAMIC + PAPER | Không được phép | Chưa có cấu hình chung được phê duyệt trong PK-07 |
| CERAMIC + TEXTILE | Không được phép | Chưa có cấu hình chung được phê duyệt trong PK-07 |
| Nhóm chưa có trong hồ sơ | Chưa đủ căn cứ | Giữ để người có thẩm quyền xác định, không tự suy ra “được phép” |

Các giới hạn và kết luận trong bảng là **chính sách giả định của kho**, không phải giới hạn vật lý phổ quát của sổ, túi hay cốc gốm.

### 4.3. Kiểm tra cả tập hàng trong kiện

Không thể chỉ hỏi “mặt hàng A có được đi với B không?”. Một kiện còn phải đáp ứng số lượng, cấu hình, điều kiện dịch vụ và các giới hạn khác của hồ sơ áp dụng.

Ví dụ, từng cặp sổ trong PK-07 đều tương thích, nhưng 5 cuốn vẫn vượt cấu hình tối đa 4 cuốn. Hoặc một túi được phép đi với 4 cuốn sổ không có nghĩa là có thể thêm túi thứ hai. Các điều kiện đều phải đúng cùng lúc.

Thứ tự ra quyết định nên là:

1. Xác định hồ sơ áp dụng cho từng dòng hàng và dịch vụ đã chọn.
2. Loại các tổ hợp bị cấm hoặc chưa đủ căn cứ.
3. Kiểm tra toàn bộ số lượng và cấu hình của từng kiện dự kiến.
4. Kiểm tra khả năng vận hành của dịch vụ cho từng kiện.
5. Trong các phương án hợp lệ, mới cân nhắc số kiện, chi phí và khả năng giao cùng đợt.

Không dùng mục tiêu giảm phí để hợp thức hóa một phương án vốn không đạt yêu cầu bảo quản.

## 5. Luồng nghiệp vụ tách kiện

```mermaid
flowchart TD
    A["Hàng đã lấy và đối chiếu với đơn"] --> B["Xác định hồ sơ bảo quản có hiệu lực"]
    B --> C{"Đủ thông tin và cấu hình hợp lệ?"}
    C -- Không --> H["Giữ tại đóng gói và yêu cầu quyết định"]
    H --> B
    C -- Có --> D["Lập phân bổ hàng vào từng kiện"]
    D --> E["Đóng thực tế và kiểm tra danh sách hàng"]
    E --> F{"Đúng cấu hình và đủ bằng chứng?"}
    F -- Không --> R["Cách ly kiện cần xử lý và lập lại phần bị ảnh hưởng"]
    R --> D
    F -- Có --> G["Xác nhận kiện hoàn tất"]
    G --> I["Đăng ký dịch vụ và nhãn theo mô hình đã chốt"]
    I --> J["Đối chiếu bảng kê và bàn giao có xác nhận"]
    J --> K["Theo dõi riêng từng kiện khi giao hoặc hoàn"]
```

Sơ đồ thể hiện các cổng kiểm soát nghiệp vụ, không bắt buộc phần mềm phải có đúng các tên trạng thái này.

### 5.1. Trước khi đóng gói

Nhân viên cần thấy đúng phiên bản hồ sơ áp dụng, các dòng hàng và số lượng thực nhận từ công đoạn lấy hàng. Nếu thiếu hàng, không được dùng thao tác tách kiện để che đi chênh lệch đó.

Đầu ra của kế hoạch tách tối thiểu gồm định danh kế hoạch, các kiện dự kiến, phân bổ dòng hàng, quy tắc dẫn đến việc tách và các điều kiện còn chờ xử lý. Các kiện chưa thực đóng phải được phân biệt với kiện đã sẵn sàng.

### 5.2. Khi thực đóng

Người đóng gói đối chiếu hàng thực tế với phân bổ, xác nhận cấu hình và ghi nhận kết quả kiểm tra. Thao tác quét mã hỗ trợ xác nhận hàng được đưa vào kiện, nhưng một bản quét đơn lẻ chưa đủ chứng minh cấu hình bảo quản đã đạt.

Nếu phải thay đổi, cần biết:

- Thay đổi chỉ ở kiện nào và ảnh hưởng các dòng hàng nào?
- Số lượng đã được chuyển từ kiện cũ sang kiện mới hay chỉ sửa kế hoạch?
- Nhãn cũ đã in, kích hoạt hoặc bàn giao chưa?
- Quyền thay đổi thuộc nhân viên đóng gói, trưởng ca hay chủ hàng?
- Có phải kiểm tra lại những kiện còn lại do thay đổi phân bổ không?

### 5.3. Khi bàn giao cho trung chuyển hoặc giao nhận

Bên nhận đối chiếu danh sách kiện được giao thực tế, tình trạng bên ngoài theo phạm vi kiểm tra của dịch vụ và các ghi chú bảo quản cần thiết. Bảng kê cần phân biệt **được đề nghị bàn giao**, **đã nhận**, **từ chối nhận** và lý do từ chối.

Một kiện bị từ chối tiếp nhận không được biến thành “đã xuất kho” chỉ vì hai kiện khác cùng đơn đã được nhận. Quy tắc có cho các kiện đạt đi trước hay giữ toàn bộ đơn phải được xác định từ cam kết dịch vụ, không do hệ thống tự chọn ngầm.

### 5.4. Khi giao hàng hoặc hoàn hàng

Kết quả giao nhận gắn với đúng kiện và lần giao. Đơn hàng chỉ đạt điều kiện hoàn thành theo tiêu chí tổng hợp đã chốt: giao đủ, chấp nhận giao một phần, hay có phần hoàn được xử lý xong.

Nếu cần mở kiện để xử lý lại trong quá trình hoàn, phải có quy trình được phép và biên bản liên quan. Không mặc nhiên coi cấu hình ban đầu còn nguyên sau một lần mở. Kiện hoàn chưa được kiểm tra cũng không được tự chuyển thành hàng sẵn sàng bán lại.

## 6. Dữ liệu và bằng chứng để truy vết

### 6.1. Bản phân bổ kiện

| Nhóm dữ liệu | Nội dung cần giữ | Giá trị nghiệp vụ |
|---|---|---|
| Định danh | Đơn hàng, dòng hàng, kiện, kế hoạch tách, vận đơn liên quan | Nối được nhu cầu thương mại với đơn vị vật lý và dịch vụ |
| Phân bổ | Số lượng từng dòng trong từng kiện, đơn vị tính | Phát hiện thiếu, thừa, chuyển nhầm hoặc tính trùng |
| Căn cứ | Hồ sơ bảo quản, phiên bản, cấu hình, mã lý do tách | Giải thích tại sao không đóng chung |
| Thực hiện | Người thao tác, vị trí, thời điểm, kết quả kiểm tra | Xác định trách nhiệm tại công đoạn |
| Thay đổi | Kiện trước/sau, quan hệ thay thế, lý do, người duyệt | Truy vết khi đóng lại, đổi nhãn hoặc chuyển hàng giữa kiện |
| Giao nhận | Bảng kê, bên giao, bên nhận, kết quả chấp nhận từng kiện | Xác định trách nhiệm qua từng lần bàn giao |
| Tài chính | COD được phân bổ, quy tắc sửa đổi, chứng từ thu và đối soát | Không nhân đôi nghĩa vụ thu hộ theo số kiện |

Không nhất thiết bắt nhân viên nhập tay mọi thông tin. Điều cần nghiệm thu là dữ liệu thực sự có thể truy ra và không bị thay đổi âm thầm sau khi công đoạn liên quan đã được xác nhận.

### 6.2. Hai nguyên tắc bảo toàn

**Bảo toàn số lượng tại một mốc đối chiếu:**

> Số lượng của một dòng theo phạm vi gốc đã chốt = số đã phân bổ vào các kiện còn hiệu lực + số chưa phân bổ + số đã được loại khỏi phạm vi bằng quyết định điều chỉnh hợp lệ.

Các vế phải có cùng đơn vị, cùng thời điểm đối chiếu và các nhóm ở vế phải không chồng lặp. Nếu tăng phạm vi bằng một yêu cầu mới được duyệt, phải xác định lại mốc gốc dùng để đối chiếu, không tự cộng phần tăng vào mục đã loại khỏi phạm vi. Kiện bị thay thế chỉ được giữ như lịch sử, không cộng thêm vào số đang thực hiện. Còn số lượng đã giao, đang vận chuyển hay đã hoàn là các trạng thái của phần hàng được phân bổ, không phải những khoản cộng thêm vào chính phân bổ đó.

**Bảo toàn nghĩa vụ thu hộ:**

> Tổng COD còn hiệu lực phân bổ cho các đơn vị thu phải bằng COD cần thu của đơn theo quyết định thương mại được phê duyệt tại mốc đó.

Một khoản chưa thu không tự mất đi vì kiện đang hoàn. Khi thương mại chấp thuận hủy phần hàng hoặc thay đổi phí, phải có quyết định làm căn cứ cập nhật nghĩa vụ. Không lấy thao tác quét hoàn làm chứng từ miễn thu tiền.

### 6.3. Bằng chứng nào trả lời câu hỏi nào?

| Câu hỏi | Bằng chứng chính cần đối chiếu | Điều bằng chứng đó chưa tự chứng minh |
|---|---|---|
| Hàng nào đã được xác nhận vào kiện? | Nhật ký quét gắn với dòng hàng, số lượng và kiện; danh sách thực đóng | Điều kiện bảo quản đã đạt trong toàn bộ hành trình |
| Vì sao tách kiện? | Quy tắc, phiên bản và mã lý do của kế hoạch | Cấu hình thực tế đã được làm đúng |
| Kiện có đủ điều kiện xuất? | Kết quả kiểm tra, phê duyệt ngoại lệ nếu có | Bên vận chuyển đã nhận kiện |
| Ai đang chịu trách nhiệm? | Các xác nhận bàn giao có chấp nhận của bên nhận | Chỉ riêng vị trí quét gần nhất chưa đủ kết luận |
| Khách đã nhận kiện nào? | Bằng chứng giao hàng gắn với kiện và lần giao theo quy định dịch vụ | Toàn bộ đơn đã giao đủ hoặc đã thu đúng COD |
| Đã thu bao nhiêu và còn lệch bao nhiêu? | Chứng từ thu, bảng kê COD, số thực nộp và kết quả đối soát | Một dòng sự kiện “đã thu” không tự chứng minh tiền đã nộp đủ |

Ảnh đóng gói, nếu dịch vụ yêu cầu, phải liên hệ được với đúng kiện và thời điểm kiểm tra. Một ảnh chung của bàn đóng gói không tự chứng minh tất cả kiện trong ca đã đạt. Chỉ thu thập bằng chứng cần thiết cho mục đích vận hành và quyền truy cập đã được xác định.

## 7. Ví dụ hoàn chỉnh: một đơn, ba kiện

### 7.1. Dữ kiện và giả định

Kho xử lý đơn `DH-410`, dùng hồ sơ `PK-07` ở mục 4. Toàn bộ hàng đã lấy đủ. Giá và chính sách sau đây là giả định riêng để thực hành, không phải biểu phí của một nhà vận chuyển:

| Dòng | Sản phẩm | Số lượng | Giá trị phải thu cho dòng |
|---|---|---:|---:|
| L1 | Sổ giấy G-PAPER | 8 cuốn | 240.000 đồng |
| L2 | Cốc gốm G-CERAMIC | 2 chiếc | 300.000 đồng |
| L3 | Túi vải G-TEXTILE | 1 chiếc | 60.000 đồng |
| **Tổng** | | **11 đơn vị sản phẩm** | **600.000 đồng** |

Trong tình huống này:

- Khách chưa thanh toán tiền hàng; COD ban đầu là 600.000 đồng.
- Không có phí vận chuyển, giảm giá hoặc khoản khác cộng vào COD của ví dụ.
- Chủ hàng cho phép giao, thu tiền theo phần hàng của từng kiện và đã phê duyệt cách phân bổ tương ứng giá trị dòng hàng.
- Dịch vụ cấp một vận đơn cho mỗi kiện; khách có thể nhận một số kiện và hẹn lại hoặc từ chối kiện khác.
- Mỗi cốc có giá trị 150.000 đồng, mỗi sổ 30.000 đồng, túi vải 60.000 đồng. Không phát sinh làm tròn.

Nếu đổi giả định sang “chỉ được thu đủ toàn bộ đơn trong một lần”, phương án COD dưới đây không còn áp dụng. BA phải chỉ ra điểm khác biệt đó thay vì dùng chung một quy tắc cho mọi hợp đồng.

### 7.2. Phương án chia hợp lệ

| Kiện | Nội dung thực đóng | Căn cứ hợp lệ | Vận đơn | COD được phân bổ |
|---|---|---|---|---:|
| K1 | 4 sổ + 1 túi | PAPER + TEXTILE đúng giới hạn PK-07 | VD1 | 180.000 đồng |
| K2 | 4 sổ | PAPER trong giới hạn 4 cuốn | VD2 | 120.000 đồng |
| K3 | 2 cốc | Bộ chèn cho 2 cốc, không thêm nhóm khác | VD3 | 300.000 đồng |
| **Tổng** | **8 sổ + 1 túi + 2 cốc** | | **3 vận đơn** | **600.000 đồng** |

Không thể dùng hai kiện theo PK-07: riêng 8 sổ cần ít nhất hai cấu hình chứa sổ; cốc không được đi cùng các nhóm còn lại nên cần thêm kiện. Có thể bố trí túi vào kiện sổ đủ điều kiện để không tạo kiện thứ tư. Kết luận này chỉ đúng trong tập cấu hình và số lượng của tình huống.

Mỗi kiện có danh sách hàng riêng nhưng cùng tham chiếu `DH-410`. Khách không có ba đơn hàng mới, và kho không có quyền lập ba khoản COD 600.000 đồng.

### 7.3. Giao từng phần và kết quả cuối

Cả ba kiện được xác nhận đóng gói, bàn giao hợp lệ. Trong giao nhận phát sinh:

| Diễn biến | Kết quả được xác nhận | COD phát sinh thực tế |
|---|---|---:|
| Lần giao đầu của VD1 | Khách nhận K1; có bằng chứng giao hàng và chứng từ thu hợp lệ | 180.000 đồng |
| Lần giao đầu của VD2 | Khách hẹn lại K2; chưa giao, chưa thu | 0 đồng |
| Lần giao đầu của VD3 | Khách từ chối K3 vì tình trạng bên ngoài của kiện; ghi nhận lý do và chứng cứ theo quy trình | 0 đồng |
| Lần giao sau của VD2 | Khách nhận K2; có chứng từ riêng | 120.000 đồng |
| Luồng hoàn của VD3 | K3 được bàn giao hoàn và kho xác nhận nhận về; chưa tự kết luận tình trạng từng cốc | 0 đồng |

Từ trạng thái K1 đã giao không được suy ra `DH-410` đã giao đủ. Từ lý do từ chối K3 cũng chưa thể kết luận đồ gốm bên trong hỏng hoặc quy lỗi cho một bên; cần kiểm tra và chứng cứ theo từng điểm bàn giao.

Tổng tiền **đã thu được xác nhận** là 300.000 đồng. Phần 300.000 đồng gắn với K3 chưa thu phải được theo dõi cho đến khi có quyết định thương mại hợp lệ. Giả sử sau đó chủ hàng duyệt hủy phần L2 trị giá 300.000 đồng và không thu thêm phí, nghĩa vụ COD của đơn được điều chỉnh từ 600.000 xuống 300.000 đồng. Khi đó mới có thể đối chiếu nghĩa vụ sau điều chỉnh với số đã thu.

Cần phân biệt ba mốc độc lập: K3 được nhận hoàn; phần thương mại được chấp thuận hủy; tiền thu của K1 và K2 được nộp, đối soát. Một mốc hoàn tất không tự thay thế hai mốc còn lại.

### 7.4. Nhật ký trùng không phải hai lần thu tiền

Chứng từ thu `R1` của K1 bị gửi lên hai lần khi thiết bị kết nối lại. Bảng sự kiện thô có ba dòng tiền: 180.000, 180.000 và 120.000 đồng. Nếu cộng máy móc sẽ ra 480.000 đồng.

Khi kiểm tra, hai dòng 180.000 cùng tham chiếu giao dịch thu `R1`, đúng một lần giao và cùng khoản thu đã được xác nhận. Giữ lịch sử nhận dữ liệu nhưng chỉ ghi nhận nghĩa vụ tài chính một lần cho giao dịch đó. Kết quả thu hợp lệ vẫn là 300.000 đồng.

Đây là trường hợp **đã xác minh trùng dữ liệu**, không phải quyền tự xóa tiền chênh lệch. Nếu tiền thực nộp là 480.000 đồng hoặc hai dòng có chứng từ thu khác nhau, phải mở chênh lệch để điều tra. Không được dùng nhãn “quét trùng” để làm khớp sổ trước khi xác minh.

### 7.5. Sản phẩm bàn giao của BA và lý do thiết kế

Với đầu vào trên, bộ quy tắc đầu ra cho DH-410 được chốt như sau. Các mã chứng từ trong bảng là định danh minh họa của riêng tình huống.

| Quy tắc | Điều kiện và hành động | Đầu ra được nghiệm thu |
|---|---|---|
| Q1 — Chốt phân bổ | Kiểm tra PK-07, thực đóng K1/K2/K3 và các kết quả kiểm tra cấu hình | Ba danh sách hàng đúng mục 7.2; tổng 8 sổ, 2 cốc, 1 túi; COD 600.000 đồng; chưa coi đã bàn giao |
| Q2 — Chuyển trách nhiệm | Bên vận chuyển đối chiếu và chấp nhận từng kiện trên bảng kê BG-410 | K1/K2/K3 có kết quả nhận riêng, bên giao/nhận và thời điểm; chỉ kiện được chấp nhận mới chuyển trách nhiệm theo thỏa thuận |
| Q3 — Giao từng phần | K1 nhận, K2 hẹn lại, K3 bị từ chối; sau đó K2 nhận | K1/K2 có bằng chứng giao gắn lần giao, R1 = 180.000 và R2 = 120.000 đồng; đơn chưa giao đủ; không tạo COD mới khi giao lại |
| Q4 — Nhận hoàn | Kho nhận K3 theo biên bản HO-410 | Ghi nhận K3 đã về kho và chờ kiểm tra; giữ riêng phần thương mại 300.000 đồng chưa xử lý |
| Q5 — Kết thúc thương mại và tiền | Có duyệt HUY-410 hủy L2; tiền thực nộp 300.000 đồng và bảng kê COD được xác nhận khớp R1/R2 | Nghĩa vụ COD còn hiệu lực = 300.000 đồng, đã thu/nộp/đối soát = 300.000 đồng; lưu kết quả giao một phần và hủy phần L2, không đổi thành giao đủ |

**Nhánh ngoại lệ:** Nếu K3 chưa đạt kiểm tra trước xuất, giữ K3, không ghi nhận bên vận chuyển đã nhận K3 và không thu 300.000 đồng của K3 trước. Vì tình huống cho phép giao tách, K1/K2 chỉ đi trước sau khi bảng kê thể hiện đúng hai kiện được nhận; nghĩa vụ chưa thu vẫn được theo dõi cho đến quyết định hợp lệ. Nếu dịch vụ thực tế không cho giao tách, giữ toàn bộ lô theo chính sách đó, không mặc định áp nhánh này.

Ba lựa chọn thiết kế cần bảo vệ khi nghiệm thu:

1. **Giữ đơn gốc, tách danh sách kiện:** giúp nối từng dòng nhu cầu với hàng thực tế mà không nhân đôi đơn hoặc COD. Quan hệ vận đơn riêng cho từng kiện là giả định đã chốt của tình huống, không phải chuẩn chung.
2. **Tách kết quả vật lý, thương mại và tài chính:** nhận hoàn chỉ chứng minh chuyển giao vật lý; quyết định hủy và bảng kê tiền phải có căn cứ riêng. Nhờ vậy K3 nhận hoàn không âm thầm xóa khoản đang chờ xử lý.
3. **Đối soát theo giao dịch có bằng chứng, giữ sự kiện thô:** R1 tải lại không sinh khoản thu thứ hai, nhưng vẫn truy được dữ liệu gửi lặp và người xác minh. Nếu số tiền thực nộp khác 300.000 đồng, mở chênh lệch thay vì sửa lịch sử cho cân.

## 8. Các ngoại lệ phải chốt trong đặc tả

### 8.1. Có hàng chưa xác định được nhóm bảo quản

Giữ phần chưa đủ căn cứ ở công đoạn phù hợp, ghi rõ hàng đang ở đâu và ai xử lý. Chỉ cho các kiện khác đi trước nếu chính sách cho phép giao tách. Một mã hàng chưa được phân nhóm không được tự xếp vào nhóm “thông thường” để vượt qua cổng kiểm tra.

### 8.2. Hết cấu hình hoặc vật tư đã duyệt

Còn hộp khác không đồng nghĩa có cấu hình thay thế hợp lệ. Nhân viên có thể đề nghị đổi phương án, nhưng người có thẩm quyền phải xác nhận điều kiện áp dụng. Cần ghi nhận ảnh hưởng đến thời gian xuất, số kiện, phí và cam kết giao trước khi thực hiện.

### 8.3. Quy tắc thay đổi trong lúc đang đóng

Lệnh được mở theo PK-07 nhưng vừa có PK-08. Không mặc định mọi lệnh cũ luôn được miễn kiểm tra, cũng không âm thầm áp PK-08 lên lịch sử đã chốt.

Cần quy định rõ cơ chế chuyển tiếp: các lệnh chưa đóng, đã đóng chưa bàn giao và đã bàn giao được xử lý ra sao. Quyết định tiếp tục hoặc giữ phải có căn cứ và người phê duyệt. Phiên bản thực dùng khi xác nhận kiện phải truy lại được.

### 8.4. Thiết bị đóng gói mất kết nối

Cần biết thiết bị đang dùng phiên bản quy tắc nào và được phép hoàn thành bước nào khi chưa kiểm tra được điều kiện hiện tại. Có thể cho ghi nhận thao tác tạm nhưng giữ kiện chưa được bàn giao, tùy chính sách đã duyệt.

Nếu thiết bị A và B cùng ghi nhận một lượng hàng vào hai kiện khác nhau, không chấp nhận cả hai chỉ vì hai bản quét đều hợp lệ về định dạng. Phải đối chiếu hàng thực tế, bản phân bổ và quyền thao tác, giải quyết xung đột trước khi xác nhận xuất.

### 8.5. Sự kiện về sai thứ tự

Bản ghi bàn giao bị lưu tạm khi mất mạng, sau đó mới được gửi lên, trong khi kết quả giao đã đến trước. Cần phân biệt thời điểm nghiệp vụ xảy ra và thời điểm hệ thống nhận bản ghi.

Không lùi trạng thái kiện từ “đã giao được xác nhận” về “vừa bàn giao” chỉ vì bản bàn giao đến muộn. Nhưng cũng không bỏ qua bằng chứng bàn giao còn thiếu: phải kiểm tra chuỗi trách nhiệm, xử lý khoảng trống hoặc mâu thuẫn theo quy tắc. Một sự kiện đến muộn không mặc nhiên đúng chỉ vì nó làm lịch sử trông hợp lý hơn.

### 8.6. Đóng lại và thay nhãn

Giả sử K3 chưa bàn giao nhưng cần đóng lại. Quy trình phải xác định có tiếp tục cùng định danh kiện hay tạo kiện thay thế. Nếu tạo K3B thay K3, cần quan hệ thay thế, xử lý nhãn cũ và chuyển phân bổ đang có hiệu lực.

Không để cả K3 và K3B đều được coi là đang chứa hai cốc và đều được phép thu 300.000 đồng. Nhãn cũ còn trong lịch sử không được coi là một kiện đang chờ giao. Nếu K3 đã được bên vận chuyển nhận, quyền đổi nhãn hoặc mở kiện cần một quy trình phối hợp khác, không làm như còn ở bàn đóng gói.

## 9. Tiêu chí nghiệm thu theo nghiệp vụ

Các tiêu chí dưới đây là ví dụ để cụ thể hóa quy tắc, không phải toàn bộ bộ kiểm thử của một hệ thống.

| Mã | Với điều kiện ban đầu | Khi | Kết quả cần quan sát |
|---|---|---|---|
| AC01 | Đơn theo PK-07 có sổ và cốc | Đề nghị đưa hai nhóm vào một kiện | Không cho xác nhận cấu hình đó; hiển thị căn cứ và đường xử lý, chưa tạo sự kiện bàn giao |
| AC02 | Một kiện đã có 4 sổ theo cấu hình PK-07 | Thêm cuốn thứ 5 | Không cho xác nhận kiện vượt giới hạn, dù các sổ cùng nhóm tương thích |
| AC03 | Đơn DH-410 đã lấy đủ hàng | Hoàn tất chia theo K1, K2, K3 | Tổng phân bổ đúng 8 sổ, 2 cốc, 1 túi; mỗi kiện có danh sách và căn cứ riêng |
| AC04 | K1 đã xác nhận thực đóng | Cùng sự kiện quét được gửi lại | Không tăng số lượng, không tạo kiện hoặc vận đơn mới; vẫn truy được bản nhận lặp |
| AC05 | K3 chưa đạt kiểm tra, K1 và K2 đã đạt | Lập bàn giao | K3 không được ghi là đã nhận bởi bên vận chuyển; việc hai kiện còn lại đi trước tuân theo chính sách giao tách |
| AC06 | K3 được thay bằng K3B trước bàn giao theo quyền cho phép | Xác nhận thay thế | Chỉ một phân bổ hai cốc và một nghĩa vụ COD 300.000 đồng còn hiệu lực; nhãn cũ không được dùng để nhận bàn giao mới |
| AC07 | K1 được giao, K2 hẹn lại, K3 bị từ chối | Tổng hợp kết quả đơn | Hiện kết quả từng kiện và trạng thái giao một phần; không đánh dấu giao đủ hoặc thu đủ |
| AC08 | Bằng chứng giao của K2 đã được chấp nhận, bản ghi bàn giao đến muộn | Tiếp nhận bản ghi muộn | Không lùi trạng thái chỉ theo thứ tự nhận; kiểm tra quan hệ và bằng chứng của chuỗi bàn giao |
| AC09 | Hai dòng thu cùng được xác minh là một giao dịch R1 | Lập bảng kê COD | Chỉ ghi nhận giao dịch thu một lần; giữ dấu vết xử lý trùng và đối chiếu số thực nộp |
| AC10 | K3 được kho nhận hoàn nhưng chưa có quyết định hủy L2 | Chốt nghĩa vụ COD | Không tự xóa 300.000 đồng chưa thu chỉ từ trạng thái hoàn; hiển thị phần chờ xử lý thương mại |

Ngoài kết quả hiển thị, khi nghiệm thu phải truy được lý do từ chối, người quyết định, các mã chứng từ liên quan và trạng thái hiệu lực của bản phân bổ. Một thông báo “thao tác thành công” không đủ chứng minh đúng nghiệp vụ.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Hệ quả nghiệp vụ | Cách sửa cụ thể |
|---|---|---|
| Chỉ kiểm tra từng cặp hàng tương thích, bỏ qua toàn kiện | Năm sổ vẫn được duyệt dù cấu hình chỉ cho bốn | Kiểm tra đồng thời tổ hợp, tổng số lượng, cấu hình và dịch vụ; dùng ca thêm cuốn thứ năm để nghiệm thu |
| Tách kiện thành các đơn mới rồi sao chép toàn bộ COD | Lặp nhu cầu, phí hoặc khoản phải thu | Giữ tham chiếu đơn gốc; phân bổ COD theo chính sách được duyệt và đối chiếu tổng, không nhân COD theo số kiện |
| Coi kế hoạch hoặc nhãn đã in là kiện đã bàn giao | Báo đã xuất dù chưa đóng hoặc bên nhận chưa nhận | Tách mốc dự kiến, thực đóng đạt và tiếp nhận; chỉ chuyển trách nhiệm với kết quả nhận từng kiện trên bảng kê |
| Thu thêm ảnh nhưng không gắn với kiện và cổng kiểm tra | Không biết ảnh chứng minh điều kiện nào, ai xác nhận | Liên kết ảnh cần thiết với định danh kiện, thời điểm, bước kiểm tra và người xác nhận; không dùng ảnh chung của ca thay kiểm tra |
| Dùng một trạng thái đơn thay cho kết quả từng kiện | K1 giao che mất K2 hẹn lại và K3 hoàn | Hiện kết quả từng kiện, từng lần giao; chỉ tổng hợp đơn theo tiêu chí đã chốt, gồm phần chưa xử lý |
| Sửa đè lịch sử hoặc xóa K3 sau khi tạo K3B | Mất phiên bản quy tắc, chứng từ và chuỗi trách nhiệm | Lưu quan hệ thay thế, chuyển phân bổ có kiểm soát và vô hiệu nhãn cũ cho thao tác mới; báo cáo tách hiệu lực với lịch sử |
| Bỏ dòng tiền nghi trùng để làm khớp số nộp | Có thể che thu hai lần hoặc thiếu nộp thực tế | Xác minh mã giao dịch, chứng từ và lần giao trước khi tính một lần; đối chiếu tiền thực nộp riêng, mở chênh lệch khi chưa đủ căn cứ |
| Chỉ chốt điều kiện tại kho xuất | Điều kiện không được tiếp tục giữ ở trung chuyển, giao hoặc hoàn | Ghi phạm vi hành trình, bằng chứng tiếp nhận và trách nhiệm của từng bên; tách kiện không thay thế dịch vụ đủ điều kiện |

## Bài thực hành

Các bài độc lập, dữ kiện và giới hạn đều là chính sách giả định cho hàng thông thường, không nguy hại. Không suy giới hạn từ tên sản phẩm trong thực tế.

### 1. Chọn phương án đóng hợp lệ

**Dữ kiện:** Đơn DH-520 có 8 sổ, 2 cốc và 1 túi. Hồ sơ áp dụng cho phép kiện chỉ chứa tối đa 4 sổ, hoặc tối đa 4 sổ với 1 túi; cốc chỉ được đi với cốc, tối đa 2 cốc mỗi kiện. Dịch vụ đáp ứng yêu cầu cho các cấu hình này. Nhân viên đề xuất A = 4 sổ + 1 cốc, B = 4 sổ + 1 cốc, C = 1 túi.

**Đầu ra:** Chỉ ra từng vi phạm, lập bảng phân bổ hợp lệ có ít kiện nhất theo dữ kiện và giải thích vì sao không thể giảm còn hai kiện nếu chưa thay hồ sơ được duyệt.

### 2. Phát hiện đếm trùng sau đóng lại

**Dữ kiện:** DH-530 ban đầu có K1 (4 sổ + 1 túi, COD 180.000 đồng), K2 (4 sổ, COD 120.000 đồng) và K3 (2 cốc, COD 300.000 đồng). Trước bàn giao, K3 được đề nghị thay bằng K3B cũng ghi 2 cốc và COD 300.000 đồng. Báo cáo đang hiện 4 kiện, 4 cốc, COD 900.000 đồng. Không có quyết định thay đổi thương mại.

**Đầu ra:** Lập danh sách ít nhất năm kiểm tra trước khi sửa báo cáo; nêu các tổng đúng nếu thay thế được xác minh hợp lệ và cách giữ lịch sử mà không đếm trùng.

### 3. Đối soát giao một phần và dữ liệu đến muộn

**Dữ kiện:** DH-540 có K1/K2/K3 với COD lần lượt 180.000/120.000/300.000 đồng, cho phép giao và thu theo kiện. K1 giao thành công, R1 thu 180.000 đồng xuất hiện hai lần trong log, chưa xác minh có phải gửi lặp. K2 có bằng chứng giao và R2 thu 120.000 đồng được chấp nhận; bản ghi bàn giao K2 tải lên sau kết quả giao. K3 đã nhận hoàn, chưa được chủ hàng duyệt hủy. Tiền thực nộp là 300.000 đồng.

**Đầu ra:** Nêu việc cần xác minh trước khi kết luận số đã thu; tính số thu khi R1 được xác minh trùng; xác định phần còn chờ xử lý và ít nhất ba kết luận chưa được phép đưa ra.

### 4. Thiết kế bộ quy tắc giữ kiện và đối soát ngoại lệ

**Dữ kiện:** DH-620 có 6 sổ giá 20.000 đồng/cuốn, 1 túi giá 40.000 đồng và 1 cốc giá 160.000 đồng; không có phí khác. Hồ sơ PK-20 cho phép kiện chỉ chứa tối đa 3 sổ, hoặc tối đa 3 sổ + 1 túi; cốc phải ở riêng, tối đa 1 cốc/kiện. K-A chứa 3 sổ + túi, K-B chứa 3 sổ, K-C chứa cốc. COD phân bổ theo giá trị thực trong kiện; được giao tách, thu theo kiện. K-A/K-B đã được vận chuyển tiếp nhận, K-C chưa bàn giao. Hai thiết bị mất kết nối cùng ghi nhận một cốc ấy vào K-C và K-C2; chưa kiểm tra hàng thực tế hoặc duyệt thay thế. K-A/K-B sau đó có bằng chứng giao, chứng từ thu được chấp nhận; bản bàn giao K-B đến muộn. Tiền nộp cho hai khoản thu là 150.000 đồng.

**Đầu ra:** Lập bảng có số lượng/COD hiệu lực và phần đang tranh chấp; viết bốn tiêu chí Với điều kiện–Khi–Thì cho xung đột mất mạng, sự kiện quét gửi lặp, bàn giao đến muộn và lệch tiền nộp. Chỉ rõ người/bộ phận phải giải quyết từng ngoại lệ, không tự chọn K-C hay K-C2 là đúng.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

### Đáp án 1

A và B đều vi phạm cấm sổ đi cùng cốc. Số kiện bằng phương án đúng không làm nội dung bên trong hợp lệ. Một phân bổ đạt là:

| Kiện | Nội dung | Căn cứ |
|---|---|---|
| P1 | 4 sổ + 1 túi | Đúng cấu hình hỗn hợp và giới hạn |
| P2 | 4 sổ | Không vượt giới hạn sổ |
| P3 | 2 cốc | Chỉ có cốc, không vượt hai cốc |

Tám sổ cần ít nhất hai kiện; cốc không được đi chung với sổ nên cần kiện thứ ba. Muốn thay kết luận phải có cấu hình hoặc quy tắc mới được phê duyệt và kiểm tra lại điều kiện dịch vụ, không chỉ đổi quyết định trên màn hình. Tên kiện có thể khác, nhưng tổng hàng và giới hạn phải giữ đúng.

### Đáp án 2

1. Kiểm tra quan hệ thay thế K3 → K3B, lý do và người có quyền duyệt, không suy từ tên mã.
2. Kiểm tra bằng chứng chuyển nội dung và hàng thực tế; nếu mâu thuẫn thì giữ phần bị ảnh hưởng chờ kiểm tra.
3. Kiểm tra trạng thái hiệu lực của hai bản phân bổ: hai cốc chỉ được tính một lần sau khi thay thế hợp lệ.
4. Kiểm tra nhãn K3 đã bị vô hiệu cho thao tác mới và có bên vận chuyển nhận nhầm nhãn cũ hay chưa.
5. Kiểm tra việc chuyển COD 300.000 đồng, không tạo thêm một khoản phải thu.
6. Kiểm tra cách báo cáo chọn bản ghi đang hiệu lực so với lịch sử tại cùng mốc đối chiếu.

Nếu thay thế được xác minh hợp lệ: có ba kiện hiệu lực K1/K2/K3B, tổng 8 sổ + 1 túi + 2 cốc và COD 600.000 đồng. K3 vẫn có trong lịch sử nhưng không cộng thêm vào số hàng hoặc COD đang thực hiện. Không xóa K3 để làm số liệu đẹp vì sẽ mất căn cứ giải thích biến động.

### Đáp án 3

Trước hết đối chiếu định danh giao dịch R1, chứng từ, kiện, lần giao và bằng chứng thu. Hai dòng cùng số tiền chưa đủ để kết luận trùng. Nếu xác minh là một giao dịch được gửi lại, số thu được xác nhận là 180.000 + 120.000 = **300.000 đồng**, không phải 480.000 đồng; giữ lịch sử nhận lặp.

Tiền nộp 300.000 đồng khớp hai khoản thu hợp lệ trong dữ kiện, nhưng vẫn cần bước đối soát và phê duyệt của dịch vụ trước khi đóng bảng kê. K2 không lùi trạng thái theo thời điểm nhận dữ liệu; kiểm tra thời điểm nghiệp vụ, chứng cứ và chuỗi bàn giao còn thiếu. K3 còn 300.000 đồng chờ quyết định thương mại; nhận hoàn không tự hủy khoản này.

Chưa được kết luận đơn đã giao đủ, đã thu đủ nghĩa vụ 600.000 đồng, đã hủy phần K3 hoặc đã hoàn tất mọi trách nhiệm chỉ từ số tiền nộp khớp. Nếu R1 chưa được xác minh, cũng chưa được kết luận chắc chắn số thu chỉ là 300.000 đồng.

### Đáp án 4

| Phần | Số lượng và COD cần theo dõi | Kết luận |
|---|---|---|
| K-A | 3 sổ + 1 túi; 100.000 đồng | Đã giao, đã thu theo chứng từ được chấp nhận |
| K-B | 3 sổ; 60.000 đồng | Đã giao, đã thu; bản bàn giao muộn cần kiểm tra chuỗi trách nhiệm, không tự lùi trạng thái |
| K-C/K-C2 | Cùng tranh chấp phân bổ 1 cốc; nghĩa vụ liên quan 160.000 đồng chỉ có một | Giữ phần này chưa cho bàn giao; chưa xác nhận bản phân bổ nào đúng hoặc thay thế hợp lệ |
| Toàn đơn | 6 sổ + 1 túi + 1 cốc; COD 320.000 đồng | Chỉ có một cốc theo đầu vào, không cộng thành hai cốc hoặc COD 480.000 đồng |
| Thu và nộp | Đã thu 160.000 đồng; đã nộp 150.000 đồng | Lệch thiếu nộp 10.000 đồng; 160.000 đồng của cốc là phần chưa thu, không phải cùng loại chênh lệch |

Bộ tiêu chí minh họa:

1. **Xung đột mất mạng:** Với điều kiện hai bản ghi cùng phân bổ một cốc vào K-C/K-C2, khi đồng bộ, thì chặn xác nhận/bàn giao phần bị xung đột, giữ cả chứng cứ và giao trưởng ca kho kiểm kê, đối chiếu phân bổ, quyền thay thế. Chỉ chốt một phân bổ sau quyết định có căn cứ; K-A/K-B không bị phủ nhận bàn giao chỉ vì xung đột ở kiện cốc.
2. **Quét gửi lặp:** Với điều kiện một sự kiện đã được đối chiếu cùng định danh và cùng nội dung nghiệp vụ, khi thiết bị gửi lại, thì không tăng số lượng, không tạo kiện/vận đơn hoặc COD mới, vẫn giữ dấu vết nhận lặp. Nếu nội dung cùng mã khác nhau, bộ phận kiểm soát kho phải xác minh, không tự bỏ một bản.
3. **Bàn giao đến muộn:** Với điều kiện bằng chứng giao K-B đã được chấp nhận, khi bản bàn giao tải lên sau, thì không lùi trạng thái theo thứ tự nhận; bộ phận điều phối đối chiếu định danh, thời điểm xảy ra, bên nhận và chứng từ, mở ngoại lệ nếu chuỗi trách nhiệm mâu thuẫn.
4. **Lệch tiền nộp:** Với điều kiện chứng từ thu K-A/K-B tổng 160.000 đồng, khi bảng kê ghi nộp 150.000 đồng, thì kế toán/đối soát COD mở lệch 10.000 đồng để kiểm tra với nhân viên thu/nộp; không giảm khoản đã thu, không lấy COD cốc bù lệch và không đóng bảng kê là khớp.

Những tiêu chí này tách sai lệch dữ liệu, tồn hàng và tiền mặt để đúng bộ phận có thể xử lý; không quy lỗi cá nhân khi chưa kiểm tra chứng cứ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai nhóm hàng được phép đi cùng nhau vẫn có thể tạo một kiện không hợp lệ?
2. Hồ sơ chưa có quy tắc cho một mã hàng có cho phép tự xếp mã đó vào nhóm thông thường không? Điểm dừng cần mô tả là gì?
3. Tạo thêm một kiện có bắt buộc tạo thêm một đơn hàng, một vận đơn và một lần giao không?
4. Một ảnh bàn đóng gói và một nhãn đã in có đủ để xác nhận bên vận chuyển đang chịu trách nhiệm với kiện không?
5. Vì sao phải tách thời điểm sự kiện xảy ra với thời điểm hệ thống nhận sự kiện?
6. Kiện đã về kho hoàn và tổng tiền đã thu bằng tiền nộp có đủ để kết luận đơn đã hoàn tất không?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. **Không chỉ xét cặp tương thích.** Tổng số lượng, cấu hình chèn giữ, điều kiện dịch vụ và các giới hạn toàn kiện đều phải đạt; ví dụ cuốn sổ thứ năm vượt cấu hình bốn cuốn dù cùng nhóm.
2. **Không.** Chưa có căn cứ phải giữ phần liên quan tại cổng đóng gói đã xác định, giao người có quyền làm rõ quy tắc và thời hạn trả lời. Chỉ cho phần khác đi trước nếu chính sách giao tách cho phép, không tự hủy cả đơn hoặc bỏ qua điều kiện.
3. **Không.** Đơn là nhu cầu thương mại, kiện là đơn vị vật lý; mô hình vận đơn phải chốt theo dịch vụ. Lần giao là một nỗ lực giao theo quy ước, không phải số nhãn hoặc số lần quét. Cả ba quan hệ không được tự suy từ việc tăng số kiện.
4. **Không đủ.** Ảnh cần gắn với đúng kiện và cổng kiểm tra, nhãn chỉ phục vụ nhận diện. Cần xác nhận bên nhận chấp nhận kiện trên bằng chứng bàn giao theo thỏa thuận mới xác định được chuyển trách nhiệm.
5. **Để không biến sự chậm đồng bộ thành diễn biến vật lý giả.** Bản bàn giao đến sau kết quả giao không tự làm kiện quay về công đoạn trước; vẫn phải đối chiếu bằng chứng, thời điểm nghiệp vụ và khoảng trống trách nhiệm thay vì bỏ qua bản ghi muộn.
6. **Chưa đủ.** Nhận hoàn, hủy thương mại và đối soát tiền là ba mốc độc lập. Tiền thu bằng tiền nộp chỉ trả lời phạm vi hai khoản đó; vẫn cần xử lý nghĩa vụ chưa thu, kiểm tra hàng hoàn và quyết định thương mại còn chờ.

</details>

## Checklist nghiệm thu

- [ ] Chỉ rõ nguồn phê duyệt, phiên bản và phạm vi hiệu lực của quy tắc bảo quản cho từng dòng hàng.
- [ ] Kiểm tra cả tổ hợp hàng lẫn số lượng/cấu hình toàn kiện và dịch vụ; có ca vượt giới hạn dù từng cặp hợp lệ.
- [ ] Đối chiếu tổng phân bổ theo từng dòng, cùng đơn vị và cùng mốc; kiện lịch sử không làm tăng hàng hiệu lực.
- [ ] Phân biệt kế hoạch, thực đóng đạt, nhãn đã tạo và bên nhận đã chấp nhận trên bằng chứng bàn giao.
- [ ] Kiểm tra nhánh giữ hàng khi chưa đủ quy tắc hoặc vật tư; xác định người xử lý và điều kiện cho các kiện khác đi trước.
- [ ] Truy được quan hệ thay thế, người duyệt và nhãn cũ bị vô hiệu khi đóng lại; không mất chứng cứ gốc.
- [ ] Thử gửi lặp cùng sự kiện và xung đột hai thiết bị mất mạng; không tăng hàng/COD hoặc tự chọn một phân bổ chưa xác minh.
- [ ] Thử bản bàn giao đến sau bằng chứng giao; không lùi trạng thái theo thứ tự nhận, vẫn phát hiện khoảng trống trách nhiệm.
- [ ] Tổng hợp giao một phần từ từng kiện và lần giao; bằng chứng giao một kiện không làm toàn đơn thành giao đủ.
- [ ] Đối chiếu COD hiệu lực, giao dịch thu và tiền nộp riêng; có xử lý lệch và không xóa khoản chưa thu chỉ vì nhận hoàn.

## Tổng kết

Tách hàng không được đóng chung là quyết định nghiệp vụ dựa trên yêu cầu bảo quản và cấu hình đã được chấp nhận, không phải thao tác chia số lượng cho vừa hộp. Một phương án đúng phải đồng thời bảo toàn hàng hóa, bảo toàn nghĩa vụ thu hộ và giữ được chuỗi chứng cứ qua từng lần bàn giao.

Khi mô tả yêu cầu, hãy luôn trả lời được: **quy tắc nào buộc tách; hàng nào thực nằm trong từng kiện; kiện nào được phép đi tiếp; ai đang chịu trách nhiệm; kết quả giao và tiền thu nào đã được xác nhận**. Nếu một câu trả lời chỉ có thể suy từ trạng thái tổng của đơn hoặc số lần quét mã, đặc tả vẫn còn thiếu điểm kiểm soát.

## Tài liệu tham khảo

1. [UPS Việt Nam — Packaging Tips: How to Pack Your Shipments](https://www.ups.com/vn/en/support/shipping-support/packaging-tips): Tra cứu lựa chọn hộp, vật liệu bảo vệ, nhận diện nhãn và hướng dẫn đóng gói của nhà vận chuyển để lập câu hỏi xác nhận cấu hình. Đây không phải căn cứ xác nhận bảng PK-07 hoặc PK-20 trong bài, vốn là chính sách giả định.
2. [GS1 Việt Nam — Mã Công-ten-nơ vận chuyển theo Sê-ri (SSCC)](https://gs1.gov.vn/vi/standards/identify/sscc): Tra cứu định danh duy nhất đơn vị logistics và liên kết đơn vị vật lý với thông tin vận chuyển khi chia hoặc tái tạo kiện; không đồng nhất mã kiện với mã đơn thương mại.
3. [GS1 Việt Nam — EPCIS](https://gs1.gov.vn/vi/standards/share/epcis): Tra cứu tiêu chuẩn ghi nhận, chia sẻ sự kiện và quan hệ đóng gói trong chuỗi cung ứng; dùng để xác định dữ liệu truy vết cần trao đổi. Quy tắc thu COD, bằng chứng giao và chuyển trạng thái cụ thể vẫn phải được chốt trong hợp đồng/quy trình của dịch vụ, không suy ra chỉ từ tiêu chuẩn này.
