# Thống nhất địa chỉ, tuyến, điểm khai thác và mã chủ hàng giữa các bên

> **Trọng tâm bài học:** Thống nhất địa chỉ, tuyến, điểm khai thác và mã chủ hàng theo đúng nguồn mã, phạm vi dịch vụ và thời gian hiệu lực để chia đúng hàng, bàn giao đúng nơi và đối soát đúng bên. **Nguyên tắc cốt lõi:** Giữ dữ liệu gốc và phiên bản đã chốt; chỉ diễn giải thành kết quả vận hành khi có liên kết được duyệt và bằng chứng phù hợp, không sửa mã để che mâu thuẫn hàng hoặc tiền.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt dữ liệu địa chỉ, điểm khai thác, tuyến và chủ hàng với định danh đơn hàng, kiện hàng, vận đơn và lần giao.
- Thiết kế khóa tra cứu mã gồm loại đối tượng, không gian mã, phạm vi và mốc hiệu lực; phát hiện hai liên kết bị chồng lấn.
- Chọn và giải thích phiên bản địa chỉ/tuyến áp dụng cho một giao dịch, kể cả sự kiện offline đến sau thời điểm đổi danh mục.
- Xác định thao tác bị chặn, người xử lý và điều kiện giải tỏa khi mã lạ, địa chỉ mơ hồ hoặc nguồn quét mâu thuẫn.
- Viết tiêu chí nghiệm thu kiểm chứng được bằng nhật ký quét, POD và bảng kê COD, không gộp giao một phần hay cộng trùng tiền thu hộ.

Trong một mạng lưới logistics, cùng một bưu cục có thể mang ba mã ở ba hệ thống; ngược lại, hai đơn vị có thể cùng dùng mã `H01` để chỉ hai kho khác nhau. Một địa chỉ được viết gọn không nhất thiết sai, nhưng địa chỉ thiếu số nhà cũng không trở nên giao được chỉ nhờ được viết đúng định dạng. Nếu coi những trường hợp này là vấn đề đổi tên cột, doanh nghiệp có thể chia sai tuyến, ghi nhận nhầm bên bàn giao hoặc chuyển tiền thu hộ cho sai chủ hàng.

Bài học tập trung vào cách phân tích và thống nhất ý nghĩa nghiệp vụ của dữ liệu giữa chủ hàng, nền tảng bán hàng, đơn vị vận chuyển và đối tác kho. Mục tiêu không phải bắt mọi bên thay mã nội bộ, mà là giúp mỗi lần tiếp nhận, chia kiện, trung chuyển, giao và hoàn đều xác định được: **đối tượng nào, tại đâu, thuộc ai, theo phiên bản quy tắc nào**. Tất cả tên đơn vị, địa chỉ, mã và tình huống dưới đây là giả lập, chỉ dùng cho đào tạo với hàng hóa thông thường.

## 1. Thống nhất đúng đối tượng trước khi thống nhất mã

### Bốn đối tượng không được nhập làm một

| Đối tượng | Ý nghĩa trong vận hành | Hệ quả khi chuẩn hóa dữ liệu |
|---|---|---|
| Đơn hàng | Yêu cầu thương mại cần được thực hiện cho khách hàng | Một đơn có thể có nhiều địa chỉ thực hiện nếu nghiệp vụ cho phép, nhiều kiện và nhiều vận đơn; phải xác định địa chỉ áp dụng cho từng phần |
| Kiện hàng | Đơn vị vật lý được đóng gói, dán nhãn và bàn giao | Mỗi kiện phải truy được mã nhận diện, vị trí khai thác và quan hệ với đơn/vận đơn; không suy rằng quét một kiện là đã nhận toàn bộ đơn |
| Vận đơn | Hồ sơ/yêu cầu vận chuyển theo quan hệ dịch vụ đã thỏa thuận | Có thể bao phủ một hoặc nhiều kiện tùy mô hình; phải khai báo quan hệ thực tế, không mặc định luôn một-một |
| Lần giao | Một lần tổ chức giao cho người nhận của phạm vi hàng xác định | Có kết quả, thời điểm, bằng chứng và khoản thu riêng; giao lại không tạo ra một đơn hàng thương mại mới |

Địa chỉ, tuyến, điểm khai thác và chủ hàng là các tham chiếu phục vụ những đối tượng này. Chúng không thay thế mã đơn, mã kiện hay mã vận đơn. Ví dụ, hai kiện đi cùng tuyến và cùng địa chỉ vẫn là hai kiện; một kiện đổi tuyến giữa hành trình vẫn là kiện ban đầu.

### Phân biệt các vai trò thường bị gộp

- **Chủ hàng theo hợp đồng dịch vụ:** bên được xác định trong quan hệ cung cấp dịch vụ logistics.
- **Bên tạo đơn:** tài khoản hoặc hệ thống gửi yêu cầu, có thể là nền tảng trung gian.
- **Điểm gửi/điểm lấy:** địa điểm vật lý nhận hàng đầu vào, không nhất thiết thuộc sở hữu của chủ hàng.
- **Bên thanh toán cước:** có thể là chủ hàng, người nhận hoặc một bên được chỉ định.
- **Bên nhận tiền COD:** bên thụ hưởng khoản thu hộ theo thỏa thuận hợp lệ, không mặc định là bên tạo đơn.

Một mã chủ hàng không được dùng thay cho tất cả các vai trò trên chỉ vì các bên thường trùng nhau. Nếu một nền tảng tạo đơn cho nhiều nhà bán, mã nền tảng không đủ để nhận diện chủ hàng hoặc người thụ hưởng COD của từng đơn.

## 2. Bộ dữ liệu dùng chung phải giữ những ý nghĩa nào?

Một mô hình dùng chung cần có mã định danh nội bộ ổn định, dữ liệu do đối tác gửi và bản diễn giải được duyệt. Không cần mọi bên cùng lưu một cấu trúc, nhưng cần cùng hiểu phạm vi của từng trường.

### 2.1. Địa chỉ: tách cách viết, nơi chốn và khả năng phục vụ

| Nhóm dữ liệu | Ví dụ hoặc nội dung | Quy tắc nghiệp vụ cần làm rõ |
|---|---|---|
| Địa chỉ gốc | Chuỗi nguyên văn do người gửi cung cấp | Giữ để tra cứu và xử lý khiếu nại; không ghi đè bằng bản đã sửa |
| Thành phần địa chỉ | Số nhà/lô, đường, khu, đơn vị địa bàn theo danh mục áp dụng | Phân biệt thiếu, chưa xác minh và không áp dụng; không tự điền để đủ trường |
| Địa chỉ đã chuẩn hóa | Cách trình bày thống nhất từ dữ kiện đã có | Sửa định dạng không đồng nghĩa đã xác minh nơi nhận thực tế |
| Mã địa bàn và phiên bản danh mục | Ví dụ `DB-G7`, phiên bản `2030-08` | Tên gọi hoặc ranh giới thay đổi phải được xử lý theo thời gian hiệu lực |
| Vị trí và độ tin cậy, nếu có | Tọa độ, nguồn xác minh, mức chắc chắn | Không mặc định tọa độ do một bên cung cấp là đúng cổng giao nhận |
| Kết quả phục vụ | Thuộc vùng nào, điểm phát phụ trách, dịch vụ được nhận | Phụ thuộc mạng lưới và thời điểm; không phải thuộc tính bất biến của địa chỉ |
| Phiên bản áp dụng cho đơn | Bản chụp địa chỉ đã được chấp nhận | Chỉnh hồ sơ khách hàng không được âm thầm đổi địa chỉ của hàng đang vận chuyển |

Ví dụ, hai chuỗi “12 đường Gió Lam, khu M4, phường Minh Vân, thành phố Hải Lưu” và “Số 12 Đ. Gió Lam, K.M4, P. Minh Vân, TP. Hải Lưu” có thể được đề xuất là cùng nơi. Chuỗi “12 Gió Lam, gần kho” chưa đủ để kết luận như vậy nếu thiếu địa bàn hoặc có nhiều nơi trùng tên. Số điện thoại trùng cũng không chứng minh hai địa chỉ là một.

Thông tin liên hệ người nhận cần được kiểm soát riêng: chỉ chia sẻ cho bên được phép xử lý chặng tương ứng và chỉ ở mức cần thiết. Không phát tán cả danh bạ khách hàng để phục vụ việc đối chiếu mã địa chỉ.

### 2.2. Điểm khai thác: không chỉ là một dòng địa chỉ

Điểm khai thác là nơi phát sinh trách nhiệm nhận, giữ, xử lý hoặc giao hàng: kho lấy, trung tâm chia chọn, điểm trung chuyển, bưu cục phát, điểm hoàn. Một cơ sở có thể đảm nhiệm nhiều vai trò theo dịch vụ hoặc ca vận hành.

Các dữ liệu tối thiểu nên làm rõ gồm:

- Mã điểm chuẩn, tên hiển thị, loại/vai trò khai thác và đơn vị vận hành.
- Địa chỉ vị trí, phạm vi nhận hàng và cổng/khu bàn giao nếu cần phân biệt.
- Trạng thái hoạt động và khoảng thời gian hiệu lực.
- Mã tương ứng tại từng đối tác; bên có quyền xác nhận hoặc thay đổi liên kết.
- Trường hợp một địa chỉ có nhiều kho hoặc nhiều đơn vị cùng khai thác.

Hai kho cùng trong một khu công nghiệp không nhất thiết là cùng điểm. Ngược lại, đổi tên kho không nhất thiết tạo ra một điểm mới. BA cần hỏi: trách nhiệm lưu giữ có đổi không, địa điểm vật lý có đổi không, hồ sơ bàn giao cũ có còn truy nguyên được không? Quyết định giữ mã hay tạo mã mới phải theo quy tắc được các chủ dữ liệu thống nhất.

### 2.3. Tuyến: tách kế hoạch chạy với hành trình thực tế

Tuyến là cách tổ chức luồng vận chuyển/phát hàng trong một phạm vi đã định nghĩa. Hai bên phải thống nhất “tuyến” đang nói tới tuyến trung chuyển giữa điểm, vùng phát hay chuyến vận hành cụ thể.

| Thành phần | Cần xác định |
|---|---|
| Mã tuyến và loại tuyến | Không dùng một trường mơ hồ cho cả tuyến trung chuyển và vùng phát |
| Điểm đầu, điểm cuối, các điểm qua | Dùng mã điểm đã đối chiếu, có thứ tự nếu thứ tự ảnh hưởng chia chọn |
| Chiều vận chuyển | Chiều đi và chiều hoàn có thể có quy tắc khác nhau |
| Phạm vi dịch vụ | Loại hàng thông thường, sản phẩm dịch vụ, điều kiện nhận và năng lực áp dụng |
| Phiên bản và hiệu lực | Thay điểm qua, vùng phụ trách hoặc quy tắc chia chọn phải truy được bản áp dụng |
| Chuyến/lượt thực hiện | Phân biệt mẫu tuyến với lần chạy cụ thể, bảng kê và người chịu trách nhiệm |

Mã tuyến kế hoạch không chứng minh hàng đã ở trên xe hoặc đã qua một điểm. Vị trí và trách nhiệm thực tế phải dựa trên nhật ký quét, bảng kê, xác nhận bàn giao và bằng chứng phù hợp. Nếu phải đi vòng, cần lưu tuyến dự kiến và điều chỉnh được phép; không sửa ngược lịch sử để làm như hàng luôn đi đúng kế hoạch.

### 2.4. Chủ hàng: mã phải gắn với đúng quan hệ dịch vụ

Hồ sơ chủ hàng cần phân biệt định danh đối tác, tài khoản nghiệp vụ, hợp đồng/phạm vi dịch vụ, các điểm lấy và vai trò tài chính. Hai tài khoản có tên gần giống nhau không đủ cơ sở để hợp nhất. Một doanh nghiệp có nhiều tài khoản hoặc hợp đồng cũng không có nghĩa mọi tài khoản được quyền dùng chung cấu hình COD.

Liên kết mã chủ hàng phục vụ nhận diện. Việc thay đổi bên nhận tiền hoặc chỉ dẫn thanh toán là thay đổi nghiệp vụ tài chính riêng, phải được xác minh và phê duyệt theo thẩm quyền; không coi đó là tác dụng phụ tự động của sửa bảng mã.

## 3. Thiết kế bảng đối chiếu mã có ngữ cảnh và thời gian

Cách làm dễ gây lỗi là lập bảng hai cột `mã đối tác → mã nội bộ`. Cách này không trả lời được mã thuộc bên nào, loại đối tượng gì, dùng trong hợp đồng nào hoặc có còn hiệu lực không.

Một bản ghi đối chiếu nên thể hiện ít nhất:

```text
Loại đối tượng
Không gian mã: hệ thống/đối tác phát sinh mã
Mã gốc: giữ nguyên kiểu chuỗi
Phạm vi áp dụng: hợp đồng/dịch vụ/chi nhánh nếu thực sự cần
Mã chuẩn được liên kết
Phiên bản đối tượng hoặc danh mục liên quan
Hiệu lực từ, hiệu lực đến
Trạng thái: đề xuất / đã duyệt / tạm ngừng / hết hiệu lực
Nguồn xác nhận, bên phê duyệt, lý do thay đổi
Thời điểm bản đối chiếu được ghi nhận
```

**Không gian mã** cho biết ai có quyền định nghĩa một mã. `H01` của đơn vị A không phải `H01` của đơn vị B. Tên hiển thị không được dùng thay cho không gian mã ổn định vì đối tác có thể đổi tên.

**Phạm vi áp dụng** chỉ nên bổ sung khi nghiệp vụ có thật. Nếu mã `017` có ý nghĩa khác nhau giữa hai hợp đồng, hợp đồng là một phần khóa tra cứu. Nếu mọi hợp đồng đều dùng chung ý nghĩa, không tạo thêm phạm vi tùy tiện khiến cùng mã bị phân mảnh.

### Các ràng buộc quan trọng

1. Với cùng loại đối tượng, không gian mã, phạm vi và thời điểm nghiệp vụ, một mã gốc chỉ được có một kết quả đang được duyệt. Hai kết quả cùng hiệu lực là xung đột, không phải cơ hội chọn bản ghi mới nhất.
2. Nhiều mã gốc có thể cùng trỏ đến một đối tượng chuẩn nếu đã chứng minh chúng là các bí danh của cùng đối tượng.
3. Một mã gốc có vẻ trỏ đến nhiều đối tượng phải được bổ sung ngữ cảnh phân biệt hoặc đưa vào xử lý ngoại lệ. Không tự nhân đôi dữ liệu sang tất cả đối tượng.
4. Mã là chuỗi: `017` và `17` không mặc nhiên giống nhau. Chỉ bỏ số 0 đầu nếu bên sở hữu mã xác nhận quy tắc tương đương.
5. Khoảng hiệu lực không được chồng lấn đối với khóa cần duy nhất. Có thể quy ước dạng `[từ, đến)` để một thời điểm chuyển đổi không thuộc đồng thời hai bản.
6. Không xóa bản đối chiếu đã được dùng cho chứng từ hoặc sự kiện. Bản hết hiệu lực vẫn cần cho tra soát lịch sử.

Cần phân biệt **thời điểm hiệu lực nghiệp vụ** với **thời điểm hệ thống biết thông tin**. Một bản sửa được nhập ngày 13 không có nghĩa mọi quét mã nhận ngày 13 đều phải dùng nó. Cũng không được tin mù quáng đồng hồ thiết bị: nếu giờ quét không đáng tin hoặc nằm ngoài khoảng hợp lý đã thỏa thuận, phải kiểm tra bảng kê/chuyến và nguồn xác nhận trước khi diễn giải.

Khi giao dịch đã chốt một phiên bản hợp lệ lúc phân tuyến hoặc bàn giao, hãy lưu phiên bản ấy cùng giao dịch. Việc chọn bản nào cho một sự kiện phụ thuộc mốc nghiệp vụ của trường dữ liệu đó, không áp dụng chung một công thức “lấy ngày quét” cho mọi tham chiếu.

## 4. Chuẩn hóa và đối sánh: mức nào được tự động?

Chuẩn hóa cách viết giúp so sánh thuận lợi; đối sánh quyết định hai bản ghi có cùng ý nghĩa hay không. Hai việc này phải có quy tắc và hậu quả khác nhau.

| Mức xử lý | Có thể làm | Không được ngầm làm |
|---|---|---|
| Chuẩn hóa trình bày | Bỏ khoảng trắng thừa, thống nhất viết tắt theo danh mục, chuẩn cách hiển thị ngày giờ | Làm mất chuỗi gốc hoặc tự tạo thành phần địa chỉ còn thiếu |
| Chuẩn hóa mã theo thỏa thuận | Phân biệt/không phân biệt hoa thường theo quy tắc từng bên | Tự bỏ dấu gạch, số 0 hoặc đổi mã thành số vì thuận tiện |
| Tra cứu chính xác | Dùng bảng đối chiếu đã duyệt, đúng loại, phạm vi và hiệu lực | Chọn mã cùng tên từ không gian khác khi tra cứu thất bại |
| Đề xuất đối sánh gần đúng | Tìm ứng viên địa chỉ/tên điểm có thể trùng | Gán chắc chắn chỉ vì tên gần giống hoặc tọa độ gần nhau |
| Xác minh nghiệp vụ | Kiểm tra bên sở hữu, địa điểm, hợp đồng, chứng từ và người phê duyệt | Dùng tên công ty gần giống để đổi người thụ hưởng tiền |

Với tiếng Việt, giữ đầy đủ dấu trong bản hiển thị chuẩn. Một biểu diễn không dấu có thể hỗ trợ tìm ứng viên, nhưng không được trở thành lý do tự động gộp các tên khác nhau. Cũng cần lưu rõ việc sửa là sửa cách viết hay sửa nội dung: đổi “Đ.” thành “đường” khác hoàn toàn với đổi số nhà từ 12 thành 21.

Kết quả xử lý nên thể hiện rõ một trong các trạng thái nghiệp vụ, chẳng hạn:

- **Đã đối chiếu:** có đúng một liên kết được duyệt và phù hợp giao dịch.
- **Cần xác minh:** có ứng viên nhưng thiếu bằng chứng hoặc có nhiều kết quả.
- **Chưa có liên kết:** mã hợp lệ về hình thức nhưng chưa được khai báo.
- **Không phù hợp:** liên kết tồn tại nhưng điểm ngừng hoạt động, sai dịch vụ hoặc sai phạm vi.

Không dùng một mã “khác” chung cho mọi tình huống nếu nó làm mất nguyên nhân và không còn giao được hàng. Tuy nhiên, chặn diễn giải dữ liệu cũng không có nghĩa tự ý từ chối giữ hàng đã nhận vật lý. Kho cần quy trình giữ hàng an toàn, biên nhận ngoại lệ, người phụ trách và bước giải tỏa rõ ràng.

## 5. Đưa bộ mã vào luồng vận hành và phân định trách nhiệm

### Một luồng tham chiếu từ tiếp nhận đến hoàn

```mermaid
flowchart TD
    A["Nhận dữ liệu và nhãn gốc"] --> B["Kiểm tra loại đối tượng, nguồn mã và trường bắt buộc"]
    B --> C["Tra liên kết đã duyệt theo phạm vi và mốc hiệu lực"]
    C --> D{"Có đúng một liên kết hợp lệ?"}
    D -->|Không| X["Giữ dữ liệu gốc, lập ngoại lệ và xác định bên đang giữ hàng"]
    D -->|Có| E["Kiểm tra địa bàn, điểm khai thác, dịch vụ và tuyến"]
    E --> F{"Phù hợp để tiếp tục?"}
    F -->|Không| X
    X --> Y["Bên có thẩm quyền xác minh và duyệt giải tỏa"]
    Y --> C
    F -->|Có| G["Chốt tham chiếu và phiên bản cho giao dịch"]
    G --> H["Chia chọn, lập bảng kê và bàn giao từng kiện"]
    H --> I["Ghi nhận từng lần giao, tiền thu hoặc hoàn"]
    I --> J["Đối soát mã gốc, mã chuẩn, phiên bản và bằng chứng"]
```

Tại mỗi bước, BA phải xác định **chặn thao tác nào**, **ai xử lý** và **điều kiện được tiếp tục**:

- Khi tạo đơn, thiếu địa chỉ đủ để phân vùng có thể khiến đơn ở trạng thái chờ xác minh, chưa được cam kết tuyến phát.
- Khi nhập kho, mã điểm không xác định không được tự biến thành điểm mặc định. Nếu hàng đã đến, lập tiếp nhận ngoại lệ theo quyền được cấp và giữ dấu vết người đang giữ hàng.
- Khi chia chọn, tuyến chỉ được phát hành bảng kê nếu các điểm tham chiếu hợp lệ và bản tuyến phù hợp ca/chuyến.
- Khi giao hàng, phải dùng địa chỉ được chấp thuận cho nhiệm vụ giao. Yêu cầu đổi địa chỉ sau xuất kho cần được xử lý như thay đổi hành trình, có tác động đến vùng phát, cước, bằng chứng và thông báo được phép.
- Khi hoàn, điểm nhận hoàn không mặc định là địa chỉ lấy hàng. Dùng thỏa thuận hoàn và phiên bản địa chỉ hoàn áp dụng; không làm mất liên hệ với vận đơn gốc.
- Khi đối soát COD, đối chiếu đúng chủ hàng, phạm vi hợp đồng và bên thụ hưởng đã được xác nhận. Bản cập nhật tên hiển thị không được đổi số tiền hoặc người nhận tiền.

### Ai được quyết định điều gì?

| Vai trò nghiệp vụ | Trách nhiệm chính |
|---|---|
| Bên sở hữu mã | Giải thích ý nghĩa mã gốc, xác nhận việc đổi mã/ngừng dùng, cung cấp dữ kiện có thẩm quyền |
| Đơn vị quản trị dữ liệu | Quản lý mã chuẩn, bí danh, lịch sử và phát hiện chồng lấn |
| Điều phối mạng lưới/kho | Xác nhận điểm, vùng, tuyến và thời điểm vận hành thực tế |
| Vận hành chủ hàng/đối tác | Xác nhận quan hệ tài khoản, hợp đồng, điểm lấy và điểm hoàn |
| Tài chính/đối soát | Phê duyệt nội dung liên quan quyền nhận COD theo thẩm quyền |
| Đội xử lý ngoại lệ | Nhận hồ sơ không đối chiếu được, bổ sung bằng chứng và giải tỏa đúng phạm vi |

Quyền đề xuất không đồng nghĩa quyền duyệt. Với thay đổi có thể chuyển hướng hàng hoặc tiền, cần tách bước kiểm tra phù hợp theo rủi ro và lưu ai đã phê duyệt. Nhóm kỹ thuật không tự quyết hai chủ hàng là một chỉ vì muốn giao dịch đi qua.

Ở chiều gửi dữ liệu cho đối tác, cũng phải tra cứu mã mà **đối tác nhận** chấp nhận. Một đối tượng chuẩn có ba bí danh không có nghĩa có thể chọn ngẫu nhiên một mã để xuất. Cần biết đúng hệ thống đích, phạm vi và phiên bản; thiếu liên kết chiều ra là ngoại lệ riêng.

## 6. Sản phẩm mẫu: hai kiện, một lần giao thành công và sự kiện đến muộn

### Dữ kiện đã thống nhất

Ngày nghiệp vụ trong ví dụ dùng múi giờ `+07:00`. Mạng lưới giả lập có:

- Chủ hàng chuẩn `CH-017`, cửa hàng Mây Xanh. Nền tảng `SAN_MAY` gửi mã `017`; hãng vận chuyển `VC_LAM` dùng mã `C17` cho cùng chủ hàng trong hợp đồng `HD-L1`.
- Kho chuẩn `DC-L01`; bưu cục phát `BC-N02`; điểm trung chuyển bổ sung `TC-N03`; kho khác `DC-M09` do một hãng khác khai thác.
- Địa chỉ giao đã được xác minh: số 12, đường Gió Lam, khu M4, phường Minh Vân, thành phố Hải Lưu; mã địa chỉ `ADDR-104`, phiên bản 1. Địa chỉ này thuộc vùng phát của `BC-N02` trong tình huống.
- Tuyến mẫu `T-LN` là luồng từ `DC-L01` đến `BC-N02`. Phiên bản 1 đi thẳng; phiên bản 2 bổ sung điểm qua `TC-N03`. Thay đổi nằm trong quy tắc quản trị phiên bản tuyến đã được duyệt của mạng lưới giả lập.

Bảng đối chiếu rút gọn, tất cả bản ghi sau đều đã được duyệt trong phạm vi đã nêu:

| Loại | Không gian mã | Mã gốc | Kết quả chuẩn | Hiệu lực |
|---|---|---|---|---|
| Chủ hàng | `SAN_MAY` | `017` | `CH-017` | Trong thời hạn `HD-L1` |
| Chủ hàng | `VC_LAM` | `C17` | `CH-017` | Trong thời hạn `HD-L1` |
| Điểm khai thác | `VC_LAM` | `H01` | `DC-L01` | Suốt tình huống |
| Điểm khai thác | `VC_SAO` | `H01` | `DC-M09` | Suốt tình huống |
| Điểm khai thác | `VC_LAM` | `D02` | `BC-N02` | Suốt tình huống |
| Tuyến | `VC_LAM` | `R05` | `T-LN`, phiên bản 1 | Từ 01/08/2030 đến trước 00:00 ngày 13/08/2030 |
| Tuyến | `VC_LAM` | `R05` | `T-LN`, phiên bản 2 | Từ 00:00 ngày 13/08/2030 |

Đơn `DH-M104` có hai kiện. Riêng ví dụ này, mỗi kiện được lập một vận đơn, không suy rộng quan hệ đó cho mọi mô hình:

| Kiện | Vận đơn | COD được phân bổ | Trạng thái cuối ngày 12/08 |
|---|---|---:|---|
| `PK-M104-01` | `VD-L10401` | 300.000 đồng | Giao thành công, thu 300.000 đồng |
| `PK-M104-02` | `VD-L10402` | 200.000 đồng | Giao không thành công, thu 0 đồng, chờ giao lại |

Tổng COD dự kiến là 500.000 đồng; cước đã trả riêng, không khấu trừ vào các số tiền này. Đơn vị giao được phép giao một phần theo từng kiện, không mở kiện để giao lẻ nội dung. Việc phân bổ COD đã được chủ hàng xác nhận trước khi giao. Bên thụ hưởng COD của cả hai vận đơn là chủ thể đã được xác minh cho `CH-017` trong `HD-L1`.

### Nhật ký cần diễn giải

| Mốc nghiệp vụ | Dữ liệu nhận được | Cách hiểu đúng |
|---|---|---|
| 12/08, nhập kho | `VC_LAM`, điểm `H01`, đủ hai mã kiện | Cả hai kiện ở `DC-L01`; không tra `H01` không kèm nguồn |
| 12/08, lập chuyến | Tuyến `R05`; chốt bản tuyến tại lúc lập chuyến | Chuyến dùng `T-LN` phiên bản 1 |
| 12/08, tiếp nhận tại điểm phát | `VC_LAM`, điểm `D02`, bảng kê hai kiện | Bàn giao tới `BC-N02`, đối chiếu theo từng kiện |
| 12/08, giao kiện 01 | Lần giao `LG-01`, POD hợp lệ, xác nhận thu 300.000 đồng | Chỉ kiện 01 và vận đơn tương ứng giao xong |
| 12/08, giao kiện 02 | Lần giao `LG-02`, kết quả không thành công, không thu tiền | Kiện 02 còn nghĩa vụ giao/hoàn theo quy trình |
| 13/08, nhận sự kiện offline | Quét xuất kho có thời điểm nghiệp vụ ngày 12/08, thuộc chuyến đã chốt bản 1 | Gắn đúng chuyến và bản tuyến 1; không bắt lịch sử phải qua `TC-N03` của bản 2 |

Nếu sự kiện offline có giờ sai hoặc không xác định được chuyến, chưa đủ cơ sở khẳng định bản tuyến. Giữ nguyên sự kiện, đánh dấu cần xác minh và dùng bằng chứng được phép như bảng kê để quyết định; không sửa giờ cho khớp tuyến hiện tại.

### Ba kết luận nghiệp vụ

**Thứ nhất, dữ liệu chủ có phiên bản không được viết lại lịch sử.** Tuyến bản 2 có hiệu lực cho giao dịch mới theo mốc đã thống nhất; không biến chuyến ngày 12 thành chuyến có điểm qua bổ sung. Địa chỉ khách hàng cập nhật sau đó cũng không được tự thay bản địa chỉ mà các lần giao trước đã sử dụng.

**Thứ hai, thống nhất mã không thay thế quy tắc trạng thái.** Sau hai kết quả giao, đơn là giao một phần theo mô hình trạng thái của doanh nghiệp, không phải giao toàn bộ. COD đã thu là 300.000 đồng, phần chưa thu là 200.000 đồng. Bảng kê đối soát phải giữ đúng hai vận đơn, các lần giao và chủ hàng chuẩn tương ứng.

**Thứ ba, dữ liệu bằng chứng phải phân vai.** POD hỗ trợ xác nhận giao đúng phạm vi hàng; nhật ký quét hỗ trợ truy vết xử lý/bàn giao; bảng kê thu hộ hỗ trợ đối chiếu tiền. Không tự suy đã thu đủ tiền chỉ từ trạng thái “đã giao”, cũng không suy hàng đã được nhận vật lý chỉ từ việc mã điểm đã đối chiếu được.

Nếu bảng kê COD ghi 500.000 đồng cho riêng `VD-L10401`, trong khi bằng chứng thu được xác nhận là 300.000 đồng, chênh lệch cần điều tra là 200.000 đồng đối với dòng kê đó. Không chuyển 200.000 đồng sang kiện 02 để làm tổng khớp; không đổi mã chủ hàng để đẩy chênh lệch cho bên khác. Khoản chi trả liên quan phải được giữ/xử lý theo chính sách đối soát đã duyệt, còn trạng thái giữ hàng thực tế không bị tự ý đảo ngược.

### Hồ sơ đầu ra hoàn chỉnh và điều kiện chấp nhận

Đầu ra của BA không chỉ là danh sách tên mới. Bộ quy tắc bàn giao cho vận hành và kiểm thử trong ca này gồm: bảng đối chiếu đã duyệt ở trên, phiên bản tham chiếu của chuyến/nhiệm vụ giao, bảng kết quả dưới đây và các điều kiện chấp nhận đi kèm. Mỗi kết quả phải truy được bản tin gốc và bằng chứng; các nhãn trạng thái trong bảng là nhãn nghiệp vụ của tình huống, không phải tên trạng thái bắt buộc của mọi hệ thống.

| Phạm vi đầu ra | Kết quả được chấp nhận | Dấu vết phải truy được |
|---|---|---|
| Nhận diện chủ hàng | `SAN_MAY/017` và `VC_LAM/C17` cùng liên kết `CH-017` trong `HD-L1` | Nguồn mã, phạm vi hợp đồng và bản đối chiếu được duyệt; chỉ dẫn thụ hưởng COD được xác minh riêng |
| Nhập kho và bàn giao | Hai kiện được ghi nhận riêng tại `DC-L01`, sau đó đối chiếu bảng kê nhận tại `BC-N02` | Quét `VC_LAM/H01`, `VC_LAM/D02`, danh sách hai kiện và xác nhận bàn giao tương ứng |
| Tham chiếu hành trình | Chuyến ngày 12/08 giữ `T-LN` bản 1; nhiệm vụ giao dùng `ADDR-104` bản 1 | Mốc chốt, phạm vi áp dụng và phiên bản đã dùng; không thay bằng bản hiện hành ngày nhận tin |
| Kiện và vận đơn 01 | `PK-M104-01` / `VD-L10401`: đã giao; thu xác nhận 300.000 đồng | `LG-01`, POD hợp lệ, chứng cứ thu và dòng bảng kê liên quan; không suy đã chi trả COD |
| Kiện và vận đơn 02 | `PK-M104-02` / `VD-L10402`: giao không thành công, chờ giao lại; thu 0 đồng | `LG-02`, kết quả lần giao, phạm vi kiện còn phải xử lý và địa chỉ nhiệm vụ tiếp theo khi được duyệt |
| Tổng hợp đơn | `DH-M104`: giao một phần; đã thu 300.000 đồng, chưa thu 200.000 đồng | Quan hệ hai kiện/hai vận đơn, phân bổ COD đã được duyệt và tổng thu không trùng |
| Sự kiện offline đến ngày 13/08 | Bổ sung lịch sử xuất kho thuộc chuyến ngày 12, dùng tuyến bản 1; không lùi trạng thái đã giao của kiện 01 | Giờ nghiệp vụ, giờ nhận, tham chiếu chuyến và kết quả kiểm tra tính tin cậy của giờ thiết bị |

**Điều kiện chấp nhận đầu-cuối:**

1. **Given** bảng đối chiếu đã duyệt đúng phạm vi, **When** nhận yêu cầu của `SAN_MAY/017` có hai kiện, **Then** liên kết `CH-017`, giữ mã gốc và tạo quan hệ hai kiện/hai vận đơn như dữ kiện, không hợp nhất vì cùng địa chỉ.
2. **Given** hai kiện nhập kho và được đưa vào chuyến ngày 12, **When** lập bảng kê bàn giao tới `VC_LAM/D02`, **Then** đầu ra dùng `DC-L01`, `BC-N02`, `T-LN` bản 1 và giữ xác nhận nhận thực tế theo từng kiện; tra được mã không thay thế xác nhận bàn giao.
3. **Given** nhiệm vụ giao dùng `ADDR-104` bản 1 và phân bổ COD được duyệt, **When** nhận `LG-01` thành công và `LG-02` thất bại, **Then** chỉ đóng giao kiện 01; đơn giao một phần và tổng thu xác nhận là 300.000 đồng, chưa thu 200.000 đồng.
4. **Given** một POD hoặc quét đã được áp dụng, **When** nhận lại cùng mã sự kiện, nguồn và ngữ cảnh nghiệp vụ, **Then** lưu dấu vết gửi lại nhưng không thêm lần bàn giao, kiện hay tiền; bản tin khác cùng mã sự kiện nhưng khác nội dung phải được đánh dấu xung đột để xác minh.
5. **Given** quét offline đến ngày 13 có chứng cứ thuộc chuyến ngày 12, **When** diễn giải lại, **Then** gắn tuyến bản 1 và bổ sung lịch sử không lùi kết quả giao. Nếu giờ hoặc chuyến không xác minh được, giữ sự kiện ở diện cần xác minh, không tự gán bản tuyến hay tạo bàn giao mới.
6. **Given** dòng COD của `VD-L10401` kê 500.000 đồng nhưng chứng cứ thu là 300.000 đồng, **When** đối soát, **Then** mở ngoại lệ chênh 200.000 đồng trên chính dòng đó và áp chính sách giữ/xử lý khoản chi trả liên quan; không bù sang kiện 02 hay đổi chủ hàng.

Các quyết định thiết kế và lý do đã được giải thích ở ba kết luận phía trên: chốt phiên bản để không viết lại lịch sử, tổng hợp theo phạm vi kiện/lần giao để không đóng nhầm toàn đơn, và phân vai bằng chứng để không suy tiền từ trạng thái hàng. Nhánh thiếu chứng cứ offline cùng nhánh lệch COD cho thấy hệ thống phải giữ phần đã xác minh, cô lập phần chưa rõ và ghi rõ ai được giải tỏa.

## 7. Ngoại lệ phải giữ được hàng, lịch sử và trách nhiệm

| Ngoại lệ | Điều không được làm | Cách xử lý nghiệp vụ cần thiết |
|---|---|---|
| Mã chủ hàng lạ | Gán sang chủ hàng có tên gần giống để nhận đơn | Giữ yêu cầu chờ xác minh quan hệ hợp đồng; xác định bên xử lý và điều kiện nhận tiếp |
| Mã điểm bị hai bản đối chiếu cùng hiệu lực | Chọn dòng cập nhật cuối | Báo xung đột; chặn bước cần địa điểm chắc chắn; đối chiếu bên sở hữu và dấu vết bàn giao |
| Địa chỉ thiếu địa bàn hoặc có hai ứng viên | Tự chọn nơi gần kho nhất | Lưu cả dữ liệu gốc và ứng viên; xác minh qua kênh được phép trước khi chốt tuyến |
| Điểm cũ đã đóng nhưng mã vẫn được gửi | Đổi âm thầm sang kho đang hoạt động | Kiểm tra thời điểm giao dịch; nếu cần chuyển tiếp, tạo chỉ dẫn được duyệt và thông báo phạm vi ảnh hưởng |
| Quét trùng cùng một sự kiện | Tạo thêm lần bàn giao hoặc cộng thêm một kiện | Nhận diện trùng theo nguồn, mã sự kiện và ngữ cảnh đã thỏa thuận; giữ dấu vết nhưng chỉ áp dụng tác động một lần |
| Hai quét khác nhau của cùng kiện | Xóa một quét chỉ vì mã kiện giống nhau | Kiểm tra công đoạn, điểm, thời gian và chứng từ; có thể là hai lần xử lý hợp lệ |
| Cập nhật sai thứ tự | Đổi “đã giao” về “đang ở kho” chỉ vì bản tin kho tới sau | Bổ sung lịch sử đúng nguồn/thời điểm; không lùi trạng thái tự động trái quy tắc chuyển trạng thái |
| Mất kết nối khi đang bàn giao | Ghi chắc chắn đồng bộ xong hoặc bỏ việc xác nhận trách nhiệm | Giữ nhật ký và biên nhận theo quy trình offline; đối chiếu đủ kiện khi kết nối lại, xử lý thiếu/thừa riêng |
| Đổi điểm hoàn sau khi xuất tuyến | Sửa trực tiếp nhãn tham chiếu mà không lưu vết | Xác minh quyền yêu cầu, địa chỉ hoàn và tác động hành trình; giữ bản trước/sau cùng quyết định |
| Lệch COD hoặc đổi bên thụ hưởng | Chỉnh bảng mã để số tiền tự khớp | Tách ngoại lệ tiền khỏi nhận diện hàng; đối soát chứng từ và phê duyệt tài chính đúng thẩm quyền |

Một sự kiện quét không đối chiếu được vẫn có thể được lưu nguyên trạng để tránh mất bằng chứng, nhưng chưa được công bố thành kết luận “đã đến kho X”. Cần hiển thị rõ dữ liệu chưa xác minh, không để màn hình người dùng biến nó thành một trạng thái chắc chắn.

Khi sửa một liên kết sai đã được sử dụng, không chỉ sửa dòng danh mục. Phải xác định những đơn, kiện, vận đơn, bảng kê và khoản COD nào bị ảnh hưởng; quyết định trường hợp chỉ chú giải lịch sử và trường hợp cần xử lý lại. Việc xử lý lại phải có danh sách, người chịu trách nhiệm và kết quả kiểm tra, tránh chạy lại làm nhân đôi bàn giao hoặc tiền thu.

## 8. Tiêu chí nghiệm thu bám vào hậu quả vận hành

Các tiêu chí sau là ví dụ để BA cụ thể hóa trong dự án. Ngưỡng thời gian xử lý, quyền giải tỏa và trường bắt buộc phải do các bên chốt theo dịch vụ, không coi số liệu giả lập là chuẩn ngành.

| Điều kiện kiểm thử | Kết quả mong đợi có thể kiểm tra |
|---|---|
| Nhận `H01` từ `VC_LAM` và `H01` từ `VC_SAO` | Hai mã được diễn giải lần lượt là `DC-L01` và `DC-M09`; màn hình/bảng kê giữ được nguồn mã |
| Nhận mã `17` trong khi chỉ có liên kết cho `017` | Không tự coi là cùng chủ hàng nếu chưa có quy tắc tương đương được duyệt |
| Một khóa đối chiếu có hai kết quả duyệt cùng hiệu lực | Không phát hành chỉ dẫn tuyến dựa trên lựa chọn tùy ý; xuất hiện hồ sơ ngoại lệ có chủ xử lý |
| Chuyến ngày 12 dùng `R05`, bản tin nhận ngày 13 và có chứng cứ thuộc chuyến đó | Giữ `T-LN` bản 1; tra soát thấy mốc chốt và lý do chọn bản, không bắt qua điểm mới của bản 2 |
| Chuyến mới thuộc hiệu lực bản 2 | Chỉ dẫn chia chọn dùng điểm qua `TC-N03` và các tham chiếu điểm hợp lệ của bản 2 |
| Cùng quét nhập kho được gửi lại hai lần | Số kiện nhận và số lần bàn giao không tăng; thấy được bản gửi lại và kết quả xử lý |
| Quét cũ đến sau POD hợp lệ | Lịch sử được bổ sung, không tự lùi trạng thái giao thành công; nếu có mâu thuẫn thì tạo việc xác minh |
| Địa chỉ chuẩn hóa còn hai ứng viên | Không chốt chắc một điểm phát; giữ chuỗi gốc và lý do cần xác minh |
| Hồ sơ địa chỉ thay đổi sau khi lập nhiệm vụ giao | Nhiệm vụ cũ giữ bản địa chỉ đã chốt cho đến khi có thay đổi được phép; lịch sử trước/sau truy được |
| Chỉ kiện 01 giao thành công và có thu 300.000 đồng | Không đóng kiện 02/đơn toàn bộ; tổng thu là 300.000 đồng, chưa thu 200.000 đồng theo dữ kiện ví dụ |
| COD kê 500.000 đồng cho vận đơn 01 nhưng chứng cứ thu xác nhận 300.000 đồng | Nêu chênh lệch 200.000 đồng đúng dòng; không chuyển khoản lệch sang vận đơn 02 và không đổi chủ hàng |
| Xuất dữ liệu cho bên nhận chưa có mã tương ứng | Không dùng bí danh của đối tác khác; ghi nhận thiếu liên kết chiều ra và bước cần hoàn tất |

Bộ dữ liệu kiểm thử cần có cả mã mới, mã hết hiệu lực, khoảng chuyển phiên bản, địa chỉ thiếu và sự kiện offline. Không chỉ kiểm tra dữ liệu “đẹp” đã khớp hoàn toàn. Cần xem được bằng chứng quyết định: bản ghi gốc, liên kết được chọn, phiên bản, mốc nghiệp vụ, kết quả xử lý và người phê duyệt ngoại lệ.

Có thể theo dõi sức khỏe dữ liệu bằng các chỉ số được định nghĩa rõ:

- **Tỷ lệ yêu cầu chưa đối chiếu được:** số yêu cầu có ít nhất một tham chiếu bắt buộc chưa giải quyết chia tổng yêu cầu trong cùng kỳ và phạm vi. Một yêu cầu lỗi ba trường vẫn chỉ tính một lần ở chỉ số này; có thể thống kê lỗi theo trường riêng.
- **Tồn đọng ngoại lệ theo tuổi:** tính từ lúc phát hiện đến lúc giải quyết hoặc thời điểm xem; tách theo bên chịu trách nhiệm và mức ảnh hưởng.
- **Số giao dịch bị tác động bởi liên kết sai:** đếm theo loại đối tượng đã thống nhất, không cộng số đơn với số kiện thành một tổng mơ hồ.
- **Tỷ lệ điều chỉnh tuyến do dữ liệu tham chiếu sai:** chỉ tính trường hợp đã xác nhận nguyên nhân, tách khỏi điều phối đổi tuyến vì năng lực vận hành.
- **Chênh lệch COD liên quan nhận diện chủ hàng:** tách số vụ và số tiền; không coi toàn bộ chênh lệch COD đều do bảng mã.

Tỷ lệ tự động đối chiếu cao không phải mục tiêu duy nhất. Một hệ thống “khớp” 100% bằng cách chọn kho mặc định có thể làm vận hành kém an toàn hơn hệ thống giữ rõ các trường hợp cần xác minh.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Tra `H01` không kèm đối tác rồi mặc định là `DC-L01` | Bỏ mất không gian mã nên có thể gán nhầm kho và trách nhiệm giữ hàng | Sai: `H01 → DC-L01`. Đúng: tra loại điểm + `VC_LAM/H01` theo phạm vi và hiệu lực; trường hợp `VC_SAO/H01` phải cho kết quả `DC-M09` rồi kiểm tra bằng chứng thực tế |
| Đổi tất cả mã thành số để `017` và `17` tự khớp | Coi mã là số đếm làm mất đặc trưng phân biệt tài khoản; có thể ghi nhầm chủ hàng | Lưu mã kiểu chuỗi và giữ nguyên bản gốc; chỉ thêm bí danh có bằng chứng và phê duyệt của bên sở hữu mã |
| Địa chỉ đã viết đẹp nên tự chốt là giao được | Nhầm chuẩn hóa cách viết với xác minh nơi nhận; dẫn tới chia sai vùng và phát thất bại | Tách kết quả chuẩn hóa, kết quả xác minh và khả năng phục vụ; hai ứng viên thì mở ngoại lệ, chưa phát hành chỉ dẫn tuyến chắc chắn |
| Dùng tuyến hiện hành cho mọi quét nhận ngày 13/08 | Nhầm giờ nhận tin với mốc hiệu lực của chuyến; tạo báo thiếu quét tại điểm mới không có trong hành trình cũ | Giữ giờ nghiệp vụ/giờ nhận và bản chốt theo chuyến; quét ngày 12 đủ chứng cứ dùng `T-LN` bản 1, giờ đáng ngờ cần xác minh |
| Xóa bản đối chiếu cũ sau khi sửa điểm hoặc đổi tên | Muốn danh mục gọn nhưng làm mất khả năng giải thích bảng kê lịch sử và giao dịch bị tác động | Kết thúc hiệu lực bản cũ, giữ lịch sử phê duyệt và danh sách giao dịch ảnh hưởng; xử lý lại chỉ trên phạm vi được duyệt và chống lặp tác động |
| Nhận lại POD thì cộng tiền hoặc đóng toàn đơn hai kiện | Không kiểm tra trùng sự kiện và phạm vi hoàn tất; đếm sai cả hàng lẫn tiền | Áp dụng cùng sự kiện một lần, kiểm tra từng kiện/lần giao; ca mẫu vẫn thu 300.000 đồng, kiện 02 chưa giao xong và còn 200.000 đồng chưa thu |
| Đổi mã chủ hàng hoặc bên thụ hưởng để bảng COD hết lệch | Gộp quản trị định danh với phê duyệt tài chính, có thể chuyển sai người nhận tiền | Giữ đúng chủ hàng đã xác minh; mở hồ sơ lệch 200.000 đồng ở dòng vận đơn 01 và chuyển tài chính xử lý, không bù sang vận đơn 02 |

## Bài thực hành

Dùng đúng dữ kiện ở phần 6. Chưa có liên kết nào khác ngoài bảng đã nêu. Năm bài độc lập, không cộng dồn tiền hay thay đổi dữ kiện giữa các bài; độ khó tăng từ tra cứu mã đến xử lý thay đổi và bảo toàn bằng chứng. Mỗi bài cần nêu kết luận, căn cứ và việc phải làm trước khi được đi tiếp.

1. **Tra cứu mã chủ hàng.** Một yêu cầu từ `SAN_MAY` có chủ hàng `17`, địa chỉ đầy đủ và mã tuyến hợp lệ. Nhân viên đề xuất bỏ số 0 trong toàn bộ danh mục. Đầu ra: kết luận có được nhận diện ngay là `CH-017` không; nêu dữ kiện cần xác minh, bên xác nhận và cách lưu liên kết nếu được duyệt.
2. **Đối chiếu nguồn và nơi giữ hàng.** Thiết bị ghi `VC_SAO/H01`, nhưng kiện đang thuộc chặng dự kiến của `VC_LAM` tới `DC-L01`. Đầu ra: một dòng kết quả tra cứu và một hồ sơ ngoại lệ ngắn gồm mâu thuẫn, dữ liệu phải giữ, kết luận bị chặn và bằng chứng cần kiểm tra; trả lời có được sửa nguồn cho khớp tuyến không.
3. **Chọn phiên bản khi mất kết nối.** Quét xuất kho nhận ngày 13/08 có mã `R05`, giờ nghiệp vụ 12/08 và tham chiếu đúng chuyến đã chốt bản 1. Hệ thống báo thiếu quét tại `TC-N03`. Đầu ra: kết luận cảnh báo có đúng không, phiên bản phải dùng và hai loại thời gian phải giữ; nêu cách xử lý nếu không xác minh được chuyến.
4. **Chống trùng và tính phạm vi hoàn tất.** POD kiện 01 gửi lại cùng mã sự kiện, lần giao và bằng chứng. Bảng kê đang ghi thu 300.000 đồng; kiện 02 vẫn có kết quả thất bại như ca mẫu. Đầu ra: bảng ba dòng cho kiện 01, kiện 02 và toàn đơn, ghi tình trạng giao, COD đã thu, COD chưa thu; nêu tác động của bản gửi lại lên tổng tiền và số lần giao.
5. **Thiết kế thay đổi địa chỉ có kiểm soát.** Sau lần giao không thành công của kiện 02, hồ sơ khách hàng đổi sang số nhà 21 cùng đường. Nhân viên muốn dùng ngay địa chỉ mới cho lần giao tiếp và sửa POD cũ kiện 01. Đầu ra: quy tắc tách cập nhật hồ sơ, phê duyệt đổi địa chỉ nhiệm vụ mới và đính chính bằng chứng cũ; viết hai tiêu chí Given–When–Then cho yêu cầu đổi địa chỉ chưa duyệt và yêu cầu đã duyệt. Không giả định số nhà mới vẫn cùng vùng phát.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. Chưa được khẳng định `17` là `017`. Cần bên sở hữu không gian mã xác nhận quy tắc mã, phạm vi tài khoản/hợp đồng và quan hệ chủ hàng. Nếu được duyệt, thêm bí danh hoặc quy tắc đúng phạm vi, giữ mã gốc; không sửa hàng loạt những mã có thể mang ý nghĩa khác.
2. Không sửa nguồn cho khớp kế hoạch. Theo bảng hiện có, `VC_SAO/H01` chỉ `DC-M09`, nhưng sự kiện mâu thuẫn chặng dự kiến nên cần xác minh nguồn, kiện và chứng từ bàn giao. Giữ nguyên bản tin, tuyến dự kiến và kết quả đối chiếu. Chưa kết luận chắc hàng đã đến `DC-L01`; cũng không tự chuyển quyền giữ hàng chỉ bằng phép tra mã.
3. Kết luận thiếu điểm là sai nếu chỉ do áp bản tuyến hiện tại. Chuyến đã chốt bản 1, không có điểm qua `TC-N03`. Dùng tham chiếu chuyến và lịch sử phiên bản để diễn giải; giữ cả thời gian nghiệp vụ lẫn thời gian nhận.
4. Không cộng lại. Cùng sự kiện chỉ có tác động nghiệp vụ một lần. Tổng đã thu vẫn là 300.000 đồng; kiện 02 còn 200.000 đồng chưa thu. Đơn chưa hoàn tất toàn bộ theo dữ kiện.
5. Cần xác minh yêu cầu đổi địa chỉ và quyền yêu cầu, đánh giá lại vùng/tuyến phát rồi mới chốt bản cho nhiệm vụ giao mới của kiện 02. Không sửa POD kiện 01 cho giống hồ sơ hiện tại: đó là bằng chứng của lần giao đã xảy ra. Nếu bằng chứng cũ có sai sót thực sự, xử lý đính chính có lưu vết riêng, không viết lại lịch sử như chưa từng có bản cũ.

**Hồ sơ ngoại lệ mẫu cho bài 2:** Ghi kết quả tra `VC_SAO/H01 → DC-M09`, mâu thuẫn với chặng dự kiến tới `DC-L01`; bên xử lý là đội ngoại lệ phối hợp bên sở hữu nguồn mã và vận hành chặng. Chỉ giải tỏa khi xác minh được sự kiện, đối tượng và bàn giao thực tế theo thẩm quyền, vì phép tra mã không đủ chứng minh ai đang giữ kiện.

**Nhánh cần xác minh của bài 3:** Nếu không xác minh được chuyến hoặc giờ quét không đáng tin, giữ nguyên cả hai mốc thời gian, ghi lý do nghi vấn và chờ kiểm tra bảng kê/chứng từ; không tự áp bản 1 chỉ vì thiết bị ghi ngày 12, cũng không chọn bản 2 chỉ vì nhận ngày 13.

**Bảng kết quả bài 4:**

| Phạm vi | Tình trạng giao | COD đã thu | COD chưa thu |
|---|---|---:|---:|
| Kiện 01 | Đã giao | 300.000 đồng | 0 đồng |
| Kiện 02 | Không thành công, chờ giao lại | 0 đồng | 200.000 đồng |
| Toàn đơn | Giao một phần | 300.000 đồng | 200.000 đồng |

Bản gửi lại không làm tăng tiền hay thêm lần giao. Ba dòng là ba mức tổng hợp, không cộng các dòng lại thành 600.000 đồng, vì dòng toàn đơn đã bao gồm hai kiện.

**Hai tiêu chí bài 5:**

- **Given** hồ sơ khách hàng đổi số nhà nhưng yêu cầu đổi địa chỉ nhiệm vụ giao chưa duyệt, **When** chuẩn bị lần giao mới cho kiện 02, **Then** không tự dùng số nhà 21 làm chỉ dẫn đã xác nhận; giữ bản đã chốt và đưa yêu cầu đổi vào xác minh trước khi phát hành nhiệm vụ theo địa chỉ mới.
- **Given** yêu cầu đổi địa chỉ đã được người có thẩm quyền duyệt sau khi kiểm tra vùng phục vụ/tuyến, **When** lập nhiệm vụ mới cho kiện 02, **Then** chốt bản địa chỉ mới và tuyến phù hợp cùng dấu vết phê duyệt; POD kiện 01 vẫn giữ bản gốc. Nếu POD thực sự sai, tạo đính chính có liên kết đến bản trước và người duyệt, vì bằng chứng lịch sử không phải hồ sơ khách hàng hiện hành.

</details>

## Câu hỏi tự kiểm tra

1. Địa chỉ chuẩn hóa, điểm khai thác và tuyến có thay thế cho nhau được không? Vì sao một địa chỉ viết đúng vẫn có thể chưa được phục vụ?
2. Vì sao mã đối tác cần đi kèm không gian mã và phạm vi? Khi nào phạm vi hợp đồng phải là một phần khóa tra cứu?
3. Nhiều bí danh cùng trỏ một điểm khác gì một mã có hai kết quả chuẩn cùng hiệu lực?
4. Tuyến kế hoạch và bảng đối chiếu điểm có đủ chứng minh kiện đã được bàn giao không? Cần thêm nhóm bằng chứng nào?
5. Vì sao thay mã chủ hàng không được tự đổi bên thụ hưởng COD, kể cả tên hai tài khoản gần giống nhau?
6. Khi sửa một liên kết sai đã dùng cho nhiều bảng kê, vì sao không chỉ xóa bản cũ rồi chạy lại tất cả sự kiện?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Không. Địa chỉ mô tả nơi chốn, điểm khai thác là nơi phát sinh trách nhiệm vận hành, còn tuyến tổ chức luồng giữa điểm/vùng. Đúng định dạng không chứng minh đã xác minh cổng nhận hoặc thuộc vùng/dịch vụ đang hoạt động; phải kiểm tra riêng khả năng phục vụ và thời điểm áp dụng.
2. Một chuỗi mã có thể được các bên hoặc các hợp đồng dùng cho các đối tượng khác nhau. Hợp đồng chỉ tham gia khóa khi cùng nguồn và mã có ý nghĩa khác nhau theo hợp đồng; thêm phạm vi không có thật cũng làm phân mảnh đối chiếu không cần thiết.
3. Nhiều bí danh đã xác minh trỏ cùng đối tượng chuẩn là quan hệ nhiều-một hợp lệ. Một khóa đầy đủ có hai kết quả được duyệt cùng hiệu lực là xung đột vì không thể chọn duy nhất đối tượng cho giao dịch; cần giải quyết chồng lấn, không chọn dòng mới nhất.
4. Không. Chúng cho biết kế hoạch và cách diễn giải mã, không chứng minh di chuyển vật lý. Cần nhật ký quét, bảng kê theo từng kiện và xác nhận bên giao/bên nhận phù hợp; POD chứng minh kết quả giao trong phạm vi được ghi, không thay chứng cứ cho mọi lần bàn giao trước đó.
5. Mã chủ hàng nhận diện quan hệ dịch vụ, còn quyền nhận tiền là chỉ dẫn tài chính cần xác minh riêng. Gộp hai việc có thể chuyển sai tiền; phải giữ chủ thể và phạm vi hợp đồng đã xác nhận, chuyển thay đổi thụ hưởng qua phê duyệt đúng thẩm quyền.
6. Xóa bản cũ làm mất căn cứ giải thích lịch sử, còn chạy lại không kiểm soát có thể nhân đôi bàn giao hoặc tiền. Cần giữ phiên bản, khoanh vùng giao dịch chịu ảnh hưởng, duyệt việc xử lý lại và kiểm tra không lặp tác động; phần chỉ cần chú giải không nhất thiết phải tái xử lý.

</details>

## Checklist nghiệm thu

- [ ] Kiểm thử hai nguồn cùng gửi `H01` cho ra đúng hai điểm chuẩn, đồng thời giữ nguyên nguồn và mã gốc trên hồ sơ tra soát.
- [ ] Kiểm thử mã `017`/`17` không tự hợp nhất khi chưa có quy tắc được bên sở hữu duyệt, và mã không bị đổi thành số.
- [ ] Xác minh khóa đối chiếu có loại đối tượng, phạm vi thực sự cần và khoảng hiệu lực không chồng lấn; hai kết quả cùng hiệu lực phải tạo ngoại lệ có chủ xử lý.
- [ ] Kiểm thử địa chỉ thiếu hoặc có hai ứng viên chưa thể phát hành chỉ dẫn tuyến chắc chắn; giữ chuỗi gốc và lý do xác minh.
- [ ] Truy được mốc chốt và bản địa chỉ/tuyến của từng nhiệm vụ/chuyến, kể cả khi danh mục hiện tại đã thay đổi.
- [ ] Kiểm thử quét offline có chứng cứ thuộc chuyến cũ dùng đúng bản tuyến; giờ hoặc chuyến đáng ngờ phải chờ xác minh thay vì tự chọn bản.
- [ ] Gửi lại cùng quét/POD không làm tăng số kiện, bàn giao, lần giao hoặc COD; cùng mã sự kiện nhưng khác nội dung phải hiện xung đột để kiểm tra.
- [ ] Kiểm thử quét cũ đến sau POD chỉ bổ sung lịch sử, không tự lùi kết quả giao đã xác nhận; mâu thuẫn có hồ sơ xử lý riêng.
- [ ] Kiểm thử giao một phần giữ đúng trạng thái từng kiện/vận đơn, toàn đơn và tổng thu 300.000 đồng/chưa thu 200.000 đồng của ca mẫu.
- [ ] Kiểm thử lệch COD 200.000 đồng nằm đúng dòng vận đơn 01, không bù sang kiện 02 hay tự đổi bên thụ hưởng, và có người tài chính được giao xử lý.
- [ ] Xác minh điểm hoàn và mã chiều xuất cho đối tác nhận theo đúng phạm vi; không lấy điểm lấy hàng hoặc bí danh đối tác khác làm mặc định.
- [ ] Hồ sơ ngoại lệ chỉ chia sẻ dữ liệu cần thiết cho bên được phép; truy được người đề xuất, người duyệt, bằng chứng và kết quả giải tỏa mà không sửa mất lịch sử.

## Ghi nhớ

Một bộ mã dùng chung đạt yêu cầu khi người điều phối không chỉ thấy các chuỗi giống nhau, mà còn biết chúng có cùng chỉ một đối tượng hay không, có hiệu lực cho giao dịch này không và ai chịu trách nhiệm khi chưa thể kết luận. Đó là nền tảng để chia đúng hàng, ghi đúng bàn giao, giao đúng nơi và đối soát đúng tiền giữa nhiều bên.

## Tài liệu tham khảo

- [GS1 — Global Location Number, GLN](https://www.gs1.org/): Tại cổng GS1, tra chuẩn GLN về nhận diện các bên và địa điểm trong chuỗi cung ứng để phân biệt điểm vật lý, vai trò và mã do từng tổ chức quản lý. Không mặc định mọi mã kho nội bộ trong bài là GLN.
- [GS1 — EPCIS và Core Business Vocabulary](https://ref.gs1.org/standards/epcis/): Tra cứu mô hình sự kiện truy xuất, ngữ cảnh nghiệp vụ và các thời điểm liên quan; dùng để kiểm tra yêu cầu giữ sự kiện gốc và phân biệt sự kiện thực tế với dữ liệu danh mục.
- [Universal Postal Union — tài liệu chuẩn địa chỉ S42](https://www.upu.int/): Tại cổng UPU, tra chuẩn S42 về thành phần và mẫu địa chỉ bưu chính. Dùng để xây bộ trường/kiểm tra trình bày địa chỉ; định dạng chuẩn không thay xác minh địa chỉ thực tế hoặc vùng phục vụ của hãng.
- [UNECE — UN/LOCODE](https://unece.org/): Tại cổng UNECE, tra UN/LOCODE để tham khảo mã địa điểm phục vụ thương mại và vận tải. Mã địa điểm theo chuẩn không tự thay thế mã kho, cổng bàn giao hoặc tuyến nội bộ; vẫn cần bảng đối chiếu đúng phạm vi.
