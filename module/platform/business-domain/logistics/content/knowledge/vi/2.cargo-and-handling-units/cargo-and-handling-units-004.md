# Mã hàng, lô hàng, số sê ri và số lượng bên trong kiện

> **Trọng tâm bài học:** Liên kết mã kiện với đúng loại hàng, lô, cá thể và đơn vị tính để xác định phần nội dung đang được quản lý. **Nguyên tắc cốt lõi:** Chỉ xác nhận điều mà công đoạn và bằng chứng thực sự kiểm được; số lượt quét, bản kê kê khai và số kiện không được tự biến thành lượng sản phẩm đã kiểm.

## Mục tiêu học tập

- Phân biệt mã hàng, lô hàng hóa, số sê ri, mã kiện và mã vận đơn theo phạm vi nhận diện của từng loại.
- Thiết kế bảng nội dung kiện có mã hàng, lô, lượng, đơn vị và danh sách cá thể khi dịch vụ yêu cầu.
- Tính và kiểm chứng lượng sau quy đổi hoặc tách/gộp mà không cộng trùng kiện nguồn và kiện đích.
- Xử lý quét lặp, xung đột phân bổ cá thể và bản tin đến muộn bằng quy tắc có căn cứ.
- Lập kết quả giao/hoàn và đối chiếu COD, giữ rõ nội dung kê khai với nội dung đã được thực kiểm.

## Bối cảnh và phạm vi

Một mã kiện giúp biết đơn vị vận chuyển đang giữ vật gì ở cấp bàn giao, nhưng không tự cho biết chính xác bên trong có những hàng nào. Người phân tích nghiệp vụ logistics cần nối được mã kiện với từng dòng hàng, lô, số sê ri và đơn vị tính, đồng thời giữ rõ nội dung nào do bên gửi kê khai và nội dung nào đã được kiểm thực tế. Nếu bỏ qua sự phân biệt này, quét đủ ba kiện có thể bị diễn giải sai thành đã kiểm đủ mọi sản phẩm bên trong.

Bài học tập trung vào yêu cầu vận hành từ kho đóng gói, bàn giao và trung chuyển đến giao nhận, hoàn hàng và đối chiếu COD. Các mã, đơn giá và quy tắc dịch vụ trong ví dụ là dữ liệu giả định để học; không đại diện cho quy định pháp luật hay chính sách chung của mọi hãng.

## 1. Chốt đúng cấp định danh trước khi đếm

Các câu hỏi “hàng gì?”, “thuộc đợt nào?”, “đúng cá thể nào?” và “nằm trong kiện nào?” cần các định danh khác nhau.

| Khái niệm | Phạm vi nhận diện | Ví dụ giả định | Điều không thể kết luận chỉ từ mã này |
|---|---|---|---|
| Mã hàng nội bộ, thường gọi SKU | Một loại hàng trong danh mục của một bên quản lý | `PIN-10` của chủ hàng `CH-04` | Không nhận diện một pin cụ thể hoặc một kiện cụ thể |
| GTIN, khi doanh nghiệp áp dụng GS1 | Một loại thương phẩm ở cấp đóng gói được định danh | GTIN của một chiếc hoặc của một hộp bán được | Không tự nhận diện từng cá thể; cấp chiếc và cấp hộp không được mặc định là một mã |
| Mã lô | Nhóm hàng theo phạm vi lô do bên chịu trách nhiệm xác lập | `CAP-2M / LC-01` | Không phải mã vận đơn, mã chuyến hay số lượng hàng |
| Số sê ri | Một cá thể trong phạm vi định danh đã thống nhất | `PIN-10 / S101` | Chuỗi `S101` đứng riêng chưa chắc duy nhất giữa các loại hàng hoặc các nhà cung cấp |
| Mã kiện | Đơn vị vật lý được đóng gói và quản lý bàn giao | `K-704-A` | Không tự chứng minh danh sách hàng bên trong hoặc quyền được mở kiện |
| Mã vận đơn | Phạm vi yêu cầu hoặc chứng từ dịch vụ vận chuyển của hệ thống đang xét | `VD-704` gồm ba kiện | Không phải mã của từng sản phẩm, từng lô hoặc từng lần giao |

GS1 phân biệt nhận diện loại thương phẩm bằng GTIN và nhận diện cá thể bằng GTIN kết hợp số sê ri. Khi khai báo lô, phải giữ quan hệ giữa lô với loại hàng liên quan; không dùng một chuỗi lô đứng riêng để gộp hàng khác nhau. Xem [GS1 Vietnam: Global Trade Item Number](https://gs1.gov.vn/en/standards/identify/gtin).

Trong nội bộ, khóa tra cứu phải có đủ phạm vi. Ví dụ `chủ hàng + SKU + mã lô` có thể là khóa phù hợp nếu doanh nghiệp xác nhận mã lô duy nhất trong phạm vi đó. Nếu mã lô còn phụ thuộc nhà sản xuất hoặc nhà cung cấp, phải bổ sung phạm vi tương ứng. Tương tự, chỉ chọn `SKU + sê ri` khi quy tắc cấp số thực sự bảo đảm tính duy nhất đó. Không tự thêm một trường chỉ để làm mất cảnh báo trùng mà chưa làm rõ quy tắc nhận diện.

### Lô sản xuất khác lô vận chuyển

Từ “lô” có thể chỉ một đợt sản xuất, một nhóm hàng nhập, một lệnh xuất hoặc một chuyến hàng được gom. Đây là các quan hệ khác nhau. Trong bài, **mã lô hàng hóa** dùng cho truy vết theo dòng hàng; **nhóm vận chuyển** dùng để điều phối nhiều kiện. Nếu đối tác dùng cùng từ “lot” cho cả hai, bảng dữ liệu cần tên và định nghĩa riêng.

Một pallet có thể chứa hai lô sản xuất; một lô sản xuất có thể được chia vào nhiều kiện, nhiều vận đơn và nhiều chuyến. Không dùng quan hệ “cùng chuyến” để thay cho quan hệ “cùng lô”.

### Nhận diện kiện không thay cho nhận diện nội dung

Nếu áp dụng GS1, SSCC nhận diện đơn vị logistics. Nó không phải danh sách sê ri, số lượng tồn hay bằng chứng nhận đủ nội dung. Mã kiện nội bộ chỉ được xem là liên kết với SSCC khi quan hệ đó đã được quản lý rõ; không gọi mọi mã vận đơn hoặc mã kiện tự sinh là SSCC. Xem [GS1 Vietnam: Serial Shipping Container Code](https://gs1.gov.vn/en/standards/identify/sscc).

## 2. Một kiện cần nhiều dòng nội dung, không chỉ một trường “số lượng”

Một kiện hỗn hợp có thể chứa nhiều mã hàng, mỗi mã hàng có nhiều lô, và một số mã hàng phải theo dõi đến từng sê ri. Vì vậy, mô hình nghiệp vụ cần ít nhất hai cấp: **hồ sơ kiện** và **dòng nội dung kiện**. Danh sách sê ri là chi tiết của đúng dòng nội dung, không phải một ô văn bản tự do không kiểm đếm được.

| Cấp dữ liệu | Dữ kiện cần có | Mục đích vận hành |
|---|---|---|
| Kiện | Mã kiện, chủ hàng, trạng thái đóng gói, phiên bản nội dung, mã niêm phong nếu có | Biết kiện nào đang được bàn giao và bản kê nào đang có hiệu lực |
| Dòng nội dung | Mã dòng, mã hàng và phạm vi danh mục, lô nếu yêu cầu, số lượng, đơn vị tính | Đối chiếu phần hàng cần xử lý theo đúng loại và lô |
| Chi tiết sê ri | Định danh cá thể liên kết đúng dòng; trạng thái xác minh | Phát hiện thiếu, thừa, trùng hoặc gán sai cá thể |
| Bằng chứng kiểm | Người kiểm, công đoạn, thời điểm, phạm vi kiểm, kết quả và chứng từ | Phân biệt kê khai với kiểm thực tế; xác định điểm phát sinh chênh lệch |
| Quan hệ vận hành | Dòng đơn, vận đơn, kiện nguồn/đích khi đóng lại, lần giao liên quan | Lần từ kết quả giao hoặc hoàn về đúng phần hàng |

**Phiên bản nội dung** cần được hiểu như một bản kê có hiệu lực tại thời điểm cụ thể, không phải quyền sửa quá khứ. Khi đã bàn giao, thay đổi phải có lý do và chứng từ điều chỉnh; không cập nhật đè để làm cho bản kê cũ “khớp” với kiểm đếm mới.

Cũng cần xác định bên sở hữu từng dữ kiện. Chủ hàng có thể cung cấp danh mục mã hàng và lô; kho xác nhận số thực đóng tại công đoạn được giao; hãng vận chuyển xác nhận nhận kiện niêm phong; nhân viên giao xác nhận giao kiện hoặc phần hàng theo dịch vụ. Một bên không mặc nhiên được xác nhận thay cho mọi công đoạn của bên khác.

### Những dữ kiện nhìn giống nhau nhưng ý nghĩa khác

- **Số dự kiến đóng:** yêu cầu từ phân bổ hàng hoặc lệnh đóng gói.
- **Số bên gửi kê khai:** danh sách nội dung mà bên gửi công bố cho kiện.
- **Số thực kiểm tại kho:** kết quả kiểm tại một công đoạn, có phương pháp và phạm vi cụ thể.
- **Số kiện thực nhận tại trung chuyển:** lượng đơn vị bao ngoài được nhận, không mặc định là số sản phẩm.
- **Số giao được khách xác nhận:** phải đọc đúng phạm vi của bằng chứng, là kiện nguyên niêm phong hay từng sản phẩm.
- **Số được chấp nhận hoàn:** kết quả sau kiểm nhận hoàn, có thể khác số khách khai đã trả hoặc số kho dự kiến nhận.

Không nên có một cột `quantity` được mọi bộ phận sửa qua lại để biểu diễn tất cả các ý nghĩa trên. Tối thiểu phải làm rõ **đối tượng + số lượng + đơn vị + loại xác nhận + bằng chứng**.

## 3. Đơn vị tính quyết định phép cộng có hợp lệ hay không

“Số lượng 3” không đủ cho một yêu cầu giao nhận. Ba chiếc, ba hộp và ba kiện có thể là ba phạm vi hoàn toàn khác nhau. Mỗi dòng phải có đơn vị; quy đổi chỉ dùng khi đã biết loại hàng, cấp đóng gói và hệ số có hiệu lực.

Ví dụ, mã `CAP-2M` có quy ước của chủ hàng là một gói bán gồm bốn sợi cáp. Hai gói tương đương tám sợi **chỉ khi** đúng quy cách đó được áp dụng cho dòng đang xử lý. Một mã hàng khác đóng sáu sợi/gói không được dùng chung hệ số.

| Dữ liệu đầu vào | Phép đối chiếu được phép | Cách làm sai cần chặn |
|---|---|---|
| 3 gói, mỗi gói 4 sợi của `CAP-2M` | 12 sợi của đúng mã hàng, nếu gói đủ và hệ số đã xác nhận | Ghi 3 sợi hoặc mặc định 3 kiện |
| 1 kiện chứa 8 sợi lô `LC-01` và 4 sợi lô `LC-02` | Tổng mã hàng là 12 sợi; vẫn giữ hai dòng lô | Gộp thành 12 sợi lô `LC-01` |
| 2 pin có sê ri `S101`, `S102` | Hai cá thể khác nhau của đúng mã hàng | Quét `S101` hai lần rồi tính đủ hai pin |
| 2 kiện, mỗi kiện có số lượng sản phẩm khác nhau | Tổng kiện là 2; tổng nội dung tính từ dòng của từng kiện | Nhân số kiện với một số sản phẩm/kiện không có căn cứ |
| 4,8 kg hàng cân thực tế | Đối chiếu theo kg cùng quy tắc cân và dung sai đã được chốt | Làm tròn thành 5 chiếc hoặc suy số lượng từ trọng lượng vỏ kiện |

Đối với hàng đo theo cân nặng hoặc thể tích, cần thống nhất độ chính xác và dung sai của dịch vụ. Không dùng quy tắc “số lượng luôn là số nguyên” cho mọi loại hàng; cũng không áp dụng dung sai trọng lượng vào hàng đếm từng cá thể theo sê ri.

### Ba kiểm tra bảo toàn cơ bản

1. **Theo lượng:** tổng lượng phân bổ vào các kiện đang có hiệu lực không vượt lượng được phép xuất của đúng dòng hàng, sau khi tính các điều chỉnh hợp lệ.
2. **Theo sê ri:** một cá thể không được đồng thời có mặt trong hai kiện đang có hiệu lực tại cùng thời điểm. Hàng hoàn rồi được xuất lại là lịch sử mới, không phải một quan hệ chứa đồng thời.
3. **Theo lô:** tách hoặc gộp bao bì phải bảo toàn lượng của từng lô trong phạm vi thao tác; không chỉ bảo toàn tổng SKU rồi làm mất nguồn lô.

Số sê ri là định danh dạng chuỗi. Phải giữ các ký tự có ý nghĩa như số 0 đầu và tuân thủ quy tắc chuẩn hóa đã thống nhất với nguồn cấp. Không tự chuyển `000123` thành `123`, đổi hoa/thường hoặc bỏ dấu phân cách nếu chưa biết điều đó có làm đổi định danh hay không.

## 4. Từ đóng gói đến bàn giao: xác nhận đúng điều đã kiểm

Một luồng phân tích hữu ích bắt đầu từ số dự kiến, tạo bản kê nội dung, kiểm theo quyền của công đoạn, xử lý chênh lệch rồi mới phát hành kiện cho bước kế tiếp.

```mermaid
flowchart TD
    A["Dòng hàng và lượng được phép xuất"] --> B["Phân bổ mã hàng, lô và sê ri vào kiện"]
    B --> C["Kiểm thực đóng tại công đoạn được phép"]
    C --> D{"Khớp lượng và định danh?"}
    D -->|Không| E["Giữ kiện, ghi chênh lệch và giao người xử lý"]
    E --> B
    D -->|Có| F["Chốt bản kê và niêm phong nếu áp dụng"]
    F --> G["Bàn giao kiện theo phạm vi xác nhận"]
    G --> H["Giao hoặc hoàn với bằng chứng tương ứng"]
    H --> I["Đối chiếu nội dung, kết quả hàng và COD riêng"]
```

Ở trung chuyển, bên nhận có thể chỉ được kiểm mã kiện, số kiện, tình trạng bao ngoài và niêm phong. Kết quả khi đó nên là “đã nhận một kiện nguyên niêm phong theo bản kê X”, không phải “đã kiểm đủ 12 sản phẩm lô LC-01”. Muốn xác nhận nội dung phải có quyền mở kiểm, phương pháp và bằng chứng phù hợp.

Nếu nhãn bị rách nhưng đọc được mã kê khai qua chứng từ, nghiệp vụ cần quy định cách xác minh và dán nhãn thay. Không tự tạo một kiện mới chỉ vì in lại nhãn, cũng không tự coi hai nhãn khác nhau là hai kiện. Nếu thực sự tách hoặc đóng lại hàng, đó là thay đổi quan hệ chứa, phải có đầu vào/đầu ra và thời điểm hiệu lực.

## 5. Tách, gộp và đóng lại phải giữ lịch sử hàng bên trong

Giả sử kiện `K-1` chứa 10 chiếc của hai lô: lô A có 6, lô B có 4. Khi được phép mở và tách thành `K-2` và `K-3`, bản ghi cần cho biết từng lượng lô đi vào đâu. Chỉ ghi “K-1 tách thành hai kiện” chưa đủ để truy lô hoặc xử lý thiếu hàng sau này.

| Nội dung | Trước thao tác | Sau thao tác hợp lệ |
|---|---|---|
| `SKU-X / lô A` | K-1: 6 chiếc | K-2: 4; K-3: 2 |
| `SKU-X / lô B` | K-1: 4 chiếc | K-2: 0; K-3: 4 |
| Tổng | 10 chiếc trong K-1 | 4 chiếc trong K-2 và 6 chiếc trong K-3 |

Tại thời điểm hoàn tất tách, quan hệ chứa hiện hành của K-1 phải kết thúc theo quy trình. Lịch sử vẫn cho thấy K-1 từng chứa hàng, nhưng không được cộng cả K-1, K-2 và K-3 để báo thành 20 chiếc. Nếu thao tác dang dở, cần trạng thái giữ và quyền tiếp tục rõ ràng, không để đồng thời xuất được kiện nguồn lẫn kiện đích.

Với hàng có sê ri, việc chuyển phải chỉ rõ từng cá thể. Chuyển hai chiếc từ kiện nguồn sang kiện đích mà không biết hai sê ri nào khiến kiểm tra “đã giao đúng máy chưa” không thực hiện được. Với hàng theo lô, chỉ yêu cầu sê ri nếu chính sách thật sự quản lý cá thể; không bịa sê ri để lấp dữ liệu thiếu.

Những thay đổi bao ngoài không làm đổi lô sản xuất của sản phẩm. Đổi vận đơn, chuyển kho hoặc đóng lại không phải căn cứ để cấp một lô sản xuất mới. Nếu danh mục đối tác cần mã tham chiếu mới, phải lưu ánh xạ và loại mã, không sửa mã gốc để mất truy vết.

## 6. Nhật ký quét không được dùng như bộ đếm sản phẩm đơn giản

Cần phân biệt **một sự kiện được gửi nhiều lần** với **hai hành động vật lý khác nhau**. Cùng một sản phẩm có thể được quét khi đóng gói, kiểm tra, xuất kho và nhận hoàn. Đếm toàn bộ lượt quét của sê ri sẽ làm tăng lượng hàng giả.

| Tình huống | Cách xác định | Hành vi nghiệp vụ cần có |
|---|---|---|
| Thiết bị gửi lại sau mất mạng | Cùng định danh sự kiện và cùng nội dung | Chỉ áp hiệu lực một lần; không cộng thêm lượng hoặc COD |
| Hai bản tin cùng mã sự kiện nhưng nội dung khác | Xung đột dữ liệu | Giữ dấu vết, chặn tự ghi đè và giao người xác minh |
| Sê ri bị quét lần hai trong cùng tác vụ đóng | Cùng cá thể, cùng phạm vi tác vụ | Cảnh báo trùng; không cộng thành cá thể thứ hai |
| Sê ri được kiểm ở công đoạn khác | Tác vụ và mục đích kiểm khác | Lưu bằng chứng công đoạn mới; không mặc định là hàng nhập thêm |
| Sự kiện đóng gói cũ đến sau sự kiện xuất | Thời điểm xảy ra, phiên bản và chuỗi liên quan | Bổ sung lịch sử nếu hợp lệ; không tự đưa kiện đã xuất về đang đóng |
| Có nhu cầu sửa sai lượng hoặc mã lô | Chứng từ điều chỉnh được phê duyệt | Liên kết sửa sai với dữ liệu gốc và lý do; không sửa im lặng |

Đối với yêu cầu cập nhật lượng, phải biết bản tin biểu diễn **số chốt của lần kiểm** hay **lượng tăng/giảm**. Gửi lại bản chốt “đã kiểm 12 chiếc” không được cộng thành 24. Ngược lại, hai điều chỉnh cộng một chiếc có chứng từ riêng có thể là hai thay đổi thật; không gộp chỉ vì chúng có cùng SKU và số lượng.

Khi thiết bị mất kết nối, kiểm tra trùng cục bộ không bảo đảm biết mọi tác vụ ở thiết bị khác. Chính sách cần quy định công đoạn nào được tiếp tục tạm thời, kiện nào phải giữ chờ xác minh và ai giải quyết xung đột lúc đồng bộ. Không báo “đã xác minh duy nhất toàn mạng” nếu chưa đối chiếu được dữ liệu cần thiết.

## 7. Ví dụ hoàn chỉnh: ba kiện, hai loại hàng và giao một phần

### 7.1. Dữ kiện đầu vào

Chủ hàng `CH-04` gửi đơn `DH-704` bằng vận đơn `VD-704`. Dịch vụ cho phép giao riêng từng kiện nguyên niêm phong và chỉ thu COD phân bổ cho kiện được nhận. Đơn giá minh họa không gồm phí vận chuyển; không có chiết khấu hoặc phụ phí trong bài.

| Mã hàng | Cách quản lý | Yêu cầu | Đơn giá COD | Tổng COD |
|---|---|---:|---:|---:|
| `PIN-10` | Từng chiếc theo sê ri, thuộc lô `LP-06` | 4 chiếc | 300.000 đồng/chiếc | 1.200.000 đồng |
| `CAP-2M` | Theo lô, đơn vị sợi; một gói đủ có 4 sợi | 12 sợi | 50.000 đồng/sợi | 600.000 đồng |
| **Tổng** | Hai dòng đơn | Không cộng 4 chiếc và 12 sợi thành một lượng chung | | **1.800.000 đồng** |

Bản kê dự kiến chia như sau:

| Kiện | Dòng nội dung dự kiến | Định danh chi tiết | COD phân bổ |
|---|---|---|---:|
| `K-704-A` | PIN-10, lô LP-06, 2 chiếc | S101, S102 | 600.000 đồng |
| `K-704-B` | PIN-10, lô LP-06, 2 chiếc | S103, S104 | 600.000 đồng |
| `K-704-C` | CAP-2M, lô LC-01: 8 sợi; lô LC-02: 4 sợi | Không quản lý sê ri; dự kiến 3 gói đủ, mỗi gói 4 sợi | 600.000 đồng |

Các chuỗi sê ri là mã minh họa của phạm vi danh mục đã được xác nhận. Không xem chúng là số GS1 hợp lệ hoặc số nhận diện toàn cầu.

### 7.2. Kiểm đóng và xử lý chênh lệch trước khi niêm phong

Kho được quyền kiểm sản phẩm tại công đoạn đóng gói. Khi kiểm `K-704-B`, thiết bị đọc S103 một lần và S104 hai lần. Kết quả là **hai cá thể khác nhau**, không phải ba pin; lượt quét lặp được giữ trong dấu vết nhưng không làm tăng số lượng.

Ở `K-704-C`, kiểm mở gói tại công đoạn này cho thấy lô LC-01 có 8 sợi, lô LC-02 chỉ có 3 sợi. Nhãn “3 gói” chưa đủ để xác nhận 12 sợi vì một gói không đủ quy cách. Chênh lệch là **thiếu 1 sợi CAP-2M của lô LC-02**, không phải thiếu 1 kiện và không được gán thành thiếu lô LC-01.

Kho giữ K-704-C, lập phiếu chênh lệch `CL-704-01`; người có quyền cho bổ sung 1 sợi lô LC-02 từ lượng còn được phép xuất. Sau kiểm lại, bản kê chốt `BKDG-704-v2` ghi 8 sợi LC-01 và 4 sợi LC-02. Bản ghi kiểm thiếu trước đó vẫn tồn tại, có liên kết với hành động bổ sung. Cả ba kiện được chốt nội dung, niêm phong và bàn giao theo danh sách đã chấp nhận.

### 7.3. Giao nhận và giới hạn bằng chứng

Trong lần giao `LG-704-01`, người nhận chấp nhận K-704-A và K-704-C nguyên niêm phong, từ chối K-704-B vì bao ngoài móp. POD ghi rõ hai kiện đã nhận và một kiện bị từ chối; không ghi “đã nhận đủ đơn”. Nhân viên giao thu **1.200.000 đồng**, tương ứng 600.000 của A và 600.000 của C.

K-704-B được giữ theo nhánh ngoại lệ, sau đó chủ hàng chấp thuận hoàn. Khi kho hoàn xác nhận nhận đúng K-704-B, mở kiểm theo quyền và kiểm được S103, S104, mới ghi kết quả kiểm nhận hoàn của hai cá thể này. Yêu cầu hoàn hoặc quét mã kiện hoàn trước đó không tự chứng minh đã nhận đúng hai pin.

POD của A và C trong dịch vụ này xác nhận **bàn giao kiện nguyên niêm phong**. Báo cáo có thể hiển thị nội dung kê khai của những kiện đã giao, nhưng phải giữ nhãn “theo bản kê đóng gói”. Không gọi đó là bằng chứng người nhận đã mở kiểm từng sê ri hoặc từng lô cáp.

### 7.4. Sản phẩm phân tích: bảng kết quả và quy tắc nghiệm thu

| Phạm vi | Kết quả hàng | Căn cứ và giới hạn | Kết quả COD |
|---|---|---|---|
| K-704-A | Giao thành công | POD theo kiện; nội dung đóng được kho kiểm gồm S101, S102 | Thực thu 600.000 đồng |
| K-704-B | Đã nhận hoàn tại kho sau kiểm | Chứng từ nhận hoàn và kết quả kiểm S103, S104 | Chưa thu 600.000 đồng của kiện này; không gọi đó là thiếu nộp |
| K-704-C | Giao thành công | POD theo kiện; bản kê chốt v2 có LC-01: 8, LC-02: 4 | Thực thu 600.000 đồng |
| VD-704 | Hai kiện giao, một kiện hoàn | Không đánh dấu ba kiện đã giao | Tổng thực thu 1.200.000 đồng |
| DH-704 | Phần pin của B chưa hoàn thành giao thương mại | Quyết định giao lại/hoàn tiền của bán hàng là phần việc khác | COD dự kiến 1.800.000 không đồng nghĩa đã thu từng ấy |

Khi nhân viên nộp quỹ chỉ được xác nhận **1.190.000 đồng**, chênh lệch so với tiền đã thu là **10.000 đồng**. Không lấy 600.000 của kiện B chưa giao để nhập chung thành thiếu nộp 610.000. Việc xử lý chênh lệch tiền không tự thay đổi sê ri, lô hoặc kết quả giao của A và C.

Bộ quy tắc kiểm thử cho tình huống:

| Mã | Điều kiện đầu vào | Kết quả được phép | Điều phải chặn |
|---|---|---|---|
| R1 | K-B cần hai sê ri; đọc S103, S104, S104 | Xác nhận hai cá thể khác nhau | Tăng lượng thành ba hoặc kết luận có pin thừa |
| R2 | K-C dự kiến LC-02: 4; thực kiểm: 3 | Giữ kiện, ghi thiếu một sợi LC-02 | Xuất kiện vì đủ ba lượt quét gói |
| R3 | Đã bổ sung và kiểm lại đủ lượng của từng lô | Phát hành bản kê v2 có liên kết điều chỉnh | Xóa kết quả kiểm thiếu để mất lịch sử |
| R4 | POD chỉ nhận A và C | Ghi hai kiện giao, một kiện chưa giao; thu đúng phần phân bổ | Đóng toàn bộ VD-704 hoặc thu đủ 1.800.000 |
| R5 | Bản tin POD được gửi lại khi thiết bị có mạng | Một kết quả giao và một khoản thu cho cùng giao dịch | Thu hoặc ghi nợ quỹ lần hai |
| R6 | Kho xác nhận nhận hoàn B và kiểm đúng sê ri | Ghi nhận hoàn và kết quả kiểm cá thể theo chứng từ | Dùng yêu cầu hoàn thay cho kiểm nhận thực tế |

Bốn điểm thiết kế đáng chú ý:

1. **Tách định danh khỏi lượng:** mã kiện, sê ri và lô trả lời các câu hỏi khác nhau; số lượt đọc không thể thay cho số cá thể.
2. **Tách các mức bằng chứng:** kho kiểm được nội dung, trong khi trung chuyển và giao nhận có thể chỉ xác nhận bao ngoài. Trạng thái phải diễn đạt đúng phạm vi này.
3. **Giữ từng lô và từng phiên bản:** thiếu một sợi LC-02 chỉ được đóng khi đúng phần đó được xử lý, không bù bằng hàng khác lô hoặc sửa đè lịch sử.
4. **Tách lượng hàng khỏi tiền:** số tiền thu dựa trên phương án đã chốt của đúng kiện; chênh lệch nộp quỹ dựa trên tiền thực thu, không dựa trên lượng lô hoặc số sê ri.

Nhánh biên cần dự liệu: sau khi A đã giao, một bản tin cũ “đang kiểm đóng A” mới đến. Dữ liệu này có thể bổ sung bằng chứng trước xuất nếu xác minh đúng, nhưng không được làm A quay về đang đóng hoặc làm lại phân bổ S101/S102 vào một kiện khác. Nếu nội dung bản tin mâu thuẫn bản kê đã dùng để bàn giao, mở hồ sơ xác minh; không chọn bản tin mới nhận làm sự thật duy nhất.

## Lỗi thường gặp và cách sửa

| Cách mô tả hoặc xử lý sai | Hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Chỉ lưu mã hàng và một tổng lượng cho cả kiện | Không biết lô nào thiếu, hàng có sê ri nào được nhận | Tách dòng theo mã hàng/lô và liên kết danh sách cá thể khi cần |
| Coi mã lô hoặc sê ri đứng riêng là duy nhất toàn mạng | Gộp nhầm hàng của mã khác hoặc chủ hàng khác | Chốt phạm vi cấp mã; kiểm tra theo khóa có đủ ngữ cảnh |
| Quét kiện nghĩa là đã kiểm nội dung | Biên bản bàn giao xác nhận quá phạm vi kiểm thực tế | Lưu loại kiểm, niêm phong, bản kê tham chiếu và bằng chứng riêng |
| Đếm lượt quét thay cho số cá thể khác nhau | Quét lặp làm đủ lượng giả hoặc thừa giả | Kiểm theo tập định danh trong đúng tác vụ; phân biệt phát lại và công đoạn mới |
| Chuyển số lượng gói sang chiếc bằng một hệ số chung | Xuất sai lượng khi thay quy cách hoặc gặp gói không đủ | Quản lý hệ số đúng mã/cấp đóng gói và xác nhận trạng thái gói |
| Đổi vận đơn thì đổi luôn mã lô hàng hóa | Mất khả năng truy nguồn của hàng đi qua nhiều chặng | Giữ lô gốc; lưu mã vận chuyển mới như quan hệ riêng |
| Đóng lại rồi cộng cả kiện nguồn và kiện đích | Báo lượng tăng gấp đôi, cho xuất trùng cá thể | Đặt thời điểm hiệu lực của quan hệ chứa, khóa kiện nguồn sau hoàn tất tách |
| Hàng giao một phần thì chia COD đều theo số kiện | Thu sai khi giá trị nội dung từng kiện khác nhau | Dùng bảng phân bổ đã được chấp thuận, giữ riêng khoản chưa thu và thiếu nộp |

## Bài thực hành

### Bài 1. Đọc đúng mã và đơn vị

Chủ hàng C có mã `AO-M`, lô `L07`; sáu chiếc được đóng thành hai gói, mỗi gói ba chiếc, rồi đặt trong một kiện `K-11`. Vận đơn `VD-11` chỉ chứa kiện này. Không quản lý sê ri. Đề nghị một bảng ghi tối thiểu thể hiện mã hàng, lô, số gói, số chiếc và số kiện. Chỉ ra vì sao không được báo “đã giao sáu kiện” hoặc mặc định C dùng cùng mã lô L07 với chủ hàng khác.

### Bài 2. Phát hiện trùng cá thể trước xuất

K-21 dự kiến chứa hai máy `MAY-X`: sê ri A001 và A002. K-22 dự kiến chứa A002 và A003 của cùng mã hàng, cùng chủ hàng. Cả hai bản kê đều đang có hiệu lực và chưa xuất. Thiết bị của K-21 gửi lượt đọc A002 hai lần do mất mạng. Lập hai loại cảnh báo riêng: trùng trong cùng tác vụ và xung đột phân bổ giữa hai kiện. Đề xuất điều kiện để kho được phát hành từng kiện, không tự quyết định A002 thực sự nằm ở đâu.

### Bài 3. Đối chiếu hoàn hàng theo lô và COD

Vận đơn VD-31 có hai kiện đã được phép giao tách. K-31 chứa mã H, lô B1: 6 chiếc, COD 600.000 đồng; K-32 chứa cùng mã H, lô B2: 4 chiếc, COD 400.000 đồng. Khách nhận K-31, từ chối K-32; nhân viên thu 600.000 và nộp được xác nhận 590.000. Kho sau đó nhận kiện hoàn K-32 nguyên niêm phong nhưng chưa mở kiểm. Hãy lập kết quả ở cấp kiện, mã hàng/lô và tiền; phân biệt nội dung kê khai đã hoàn về với số nội dung thực kiểm. Nêu hai chứng từ hoặc xác nhận còn cần để đóng các phần việc đang mở.

### Bài 4. Thiết kế kiểm tra tách kiện và đồng bộ muộn

Chủ hàng D có kiện K-41 chứa mã `DAY-X`, đơn vị mét: lô L-A là 6,5 m và lô L-B là 3,5 m, tổng 10 m; không quản lý sê ri. Kho được phép mở và tách tại công đoạn này, không có hao hụt và không có thay đổi lượng được phép xuất. Phiếu tách T-41 dự kiến K-42 nhận 4 m L-A; K-43 nhận 2,5 m L-A và 3,5 m L-B. Sau khi kiểm đủ và chốt T-41, hai kiện đích được bàn giao; quan hệ chứa hiện hành của K-41 kết thúc nhưng hồ sơ nguồn được giữ.

Đồng bộ xảy ra theo thứ tự máy chủ nhận: (a) xác nhận chốt T-41; (b) bản ghi kiểm cũ K-41 gồm 10 m, xảy ra trước lúc tách; (c) gửi lại cùng mã sự kiện chốt T-41 với nội dung giống hệt. Bản ghi kiểm cũ là **số chốt nội dung tại thời điểm kiểm**, không phải lệnh cộng 10 m.

Yêu cầu đầu ra: lập bảng lượng hiện hành theo kiện/lô và một bảng xử lý ba bản tin; viết ít nhất ba tiêu chí nghiệm thu để chặn xuất trùng, cộng lặp và đổi lô. Nêu người hoặc nhóm phải xác minh nếu bản gửi lại cùng mã sự kiện lại mang nội dung K-43 có 4 m L-B, thay vì 3,5 m đã chốt.

<details>
<summary>Đáp án gợi ý Bài 1–4</summary>

1. **Bài 1:** Một bảng tối thiểu là:

   | Chủ hàng | Mã hàng | Lô | Số gói | Quy cách | Lượng cơ sở | Kiện | Số kiện | Vận đơn |
   |---|---|---|---:|---|---|---|---:|---|
   | C | AO-M | L07 | 2 | 3 chiếc/gói | 6 chiếc | K-11 | 1 | VD-11 |

   Các cấp phải được giữ riêng: có 6 chiếc nhưng chỉ 1 kiện, nên ghi “sáu kiện” làm sai số đơn vị bàn giao. Cần đọc L07 trong đúng phạm vi chủ hàng/danh mục đã xác nhận; chuỗi giống nhau ở chủ hàng khác không chứng minh cùng lô. Đề chưa có POD nên cũng chưa được kết luận đã giao, dù đã biết lượng dự kiến.
2. **Bài 2:** Cảnh báo thứ nhất là quét lại A002 trong tác vụ K-21: không tăng số cá thể đã kiểm. Cảnh báo thứ hai là quan hệ chứa A002 đồng thời trong hai bản kê có hiệu lực: đây là xung đột phân bổ, không giải quyết bằng bỏ bản tin tải lên sau. Giữ phát hành các kiện liên quan trong phạm vi xung đột; kho kiểm vật lý, đối chiếu lịch sử đóng và người có quyền chốt bản kê điều chỉnh có lý do. Chỉ phát hành một kiện khi tập sê ri thực kiểm khớp bản kê được duyệt và từng cá thể không còn thuộc kiện hiện hành khác. A001/A003 không tự chứng minh vị trí của A002.
3. **Bài 3:** Bảng kết quả cần tách ba phạm vi:

   | Phạm vi | Kết quả đúng tại thời điểm đề bài | Giới hạn/công việc còn mở |
   |---|---|---|
   | K-31 | Đã giao; 6 chiếc H/B1 là nội dung gắn với kiện theo dữ liệu đã cho | Không gọi POD theo kiện là bằng chứng mở kiểm từng chiếc nếu dịch vụ chưa xác nhận điều đó |
   | K-32 | Đã nhận lại kiện hoàn nguyên niêm phong; bản kê là 4 chiếc H/B2 | Chưa có kết quả thực kiểm 4 chiếc, cần kiểm nhận nội dung theo quyền và ghi chênh lệch nếu có |
   | COD | Thực thu 600.000; thực nộp 590.000; thiếu nộp 10.000 đồng | 400.000 của K-32 chưa thu, không cộng thành thiếu nộp 410.000 |

   Hai xác nhận cần thêm là kết quả kiểm nhận hoàn của đúng mã/lô/lượng, và chứng từ giải quyết chênh lệch 10.000 đồng có người có thẩm quyền xác nhận. Chúng đóng hai phần việc khác nhau; có một xác nhận không tự làm phần còn lại hoàn tất. Nếu dịch vụ chỉ yêu cầu nhận kiện nguyên niêm phong thì phải chốt rõ giới hạn đó, không ép kết quả thành “đã kiểm nội dung”.
4. **Bài 4:** Bảng lượng hiện hành sau tách là:

   | Kiện | L-A | L-B | Tổng cùng đơn vị mét | Hiệu lực |
   |---|---:|---:|---:|---|
   | K-41 | Không cộng hiện hành | Không cộng hiện hành | Không cộng hiện hành | Bản kê lịch sử trước tách giữ 6,5 m và 3,5 m |
   | K-42 | 4 m | 0 m | 4 m | Kiện đích đã chốt |
   | K-43 | 2,5 m | 3,5 m | 6 m | Kiện đích đã chốt |
   | Tổng hiện hành | 6,5 m | 3,5 m | 10 m | Bảo toàn theo từng lô |

   | Bản tin | Xử lý phù hợp | Vì sao |
   |---|---|---|
   | (a) Chốt T-41 | Ghi quan hệ chứa đích có hiệu lực và kết thúc hiệu lực nguồn theo phiếu | Là thao tác được phê duyệt và đã kiểm đủ |
   | (b) Số chốt K-41 trước tách | Liên kết vào lịch sử trước tách sau khi xác minh thời điểm/phạm vi | Không phải lượng tăng, không tái mở kiện nguồn hoặc cộng thêm 10 m |
   | (c) Phát lại T-41 giống hệt | Giữ dấu vết tiếp nhận, không áp hiệu lực lần hai | Cùng một sự kiện đã được ghi nhận, không tạo thêm hàng |

   Ba tiêu chí nghiệm thu: chỉ các kiện đích được xuất sau khi T-41 chốt; tổng hiện hành từng lô bằng 6,5 m L-A và 3,5 m L-B; một mã sự kiện chốt chỉ áp hiệu lực một lần. Có thể bổ sung tiêu chí bản tin cũ không làm đổi trạng thái đã bàn giao. Nếu bản gửi lại ghi 4 m L-B thì tổng L-B vượt dữ kiện nguồn 0,5 m; ghi xung đột, chặn tự ghi đè và chuyển người quản lý đóng gói/kiểm soát tồn cùng người duyệt T-41 xác minh phiếu và hàng thực tế. Không tự coi bản tin đến sau là điều chỉnh đã được chấp thuận.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một mã lô đứng riêng chưa đủ để ghép mọi hàng có cùng chuỗi mã vào một nhóm truy vết?
2. Trong dịch vụ chỉ nhận kiện nguyên niêm phong, một lần quét SSCC có chứng minh đủ mọi sê ri bên trong không? Cần thêm loại bằng chứng nào để kết luận về nội dung?
3. Vì sao gửi lại số chốt “đã kiểm 12 sợi” không được xử lý giống hai phiếu tăng một sợi có định danh và căn cứ khác nhau?
4. Tách một kiện thành hai kiện mới có tự tạo ra lô sản xuất mới không? Quan hệ nào phải thay đổi trong lịch sử?
5. Khi một cá thể có số sê ri `000123`, vì sao việc tự đổi thành `123` có thể làm hỏng kiểm tra nhận đúng hàng?
6. Hàng đã giao có POD nhưng bảng kê nộp COD chưa khớp. Có được sửa giảm lượng sản phẩm hoặc xóa kết quả giao để cân tiền không?

<details>
<summary>Đáp án gợi ý Câu hỏi 1–6</summary>

1. Mã lô có phạm vi do nguồn cấp quy định, thường phải đi kèm mã hàng và có thể cả chủ hàng, nhà sản xuất hoặc nhà cung cấp. Ghép chỉ theo chuỗi lô làm trộn những nguồn hoặc sản phẩm không liên quan; cần khóa nhận diện đã được doanh nghiệp xác nhận, không tự suy tính duy nhất toàn mạng.
2. Không. SSCC nhận diện đơn vị logistics, còn bản quét kèm xác nhận nhận giữ chỉ chứng minh đúng phạm vi được kiểm ở công đoạn đó. Muốn xác nhận từng sê ri phải có kết quả kiểm cá thể tại công đoạn được quyền mở/kiểm, liên kết đúng bản kê và chứng từ; dữ liệu kê khai chỉ giúp tra cứu, không thay thế kiểm thực tế.
3. Số chốt mô tả trạng thái lượng tại một lần kiểm; phát lại cùng sự kiện không phải hàng tăng thêm. Hai phiếu điều chỉnh độc lập chỉ được cộng nếu mỗi phiếu hợp lệ, được duyệt và chưa áp hiệu lực; sự giống nhau về SKU/lượng không đủ kết luận là trùng hoặc là hai thay đổi thật.
4. Không. Tách bao bì đổi quan hệ chứa và hiệu lực của kiện nguồn/đích, không làm đổi lô sản xuất. Lịch sử phải cho thấy lượng từng lô đi từ nguồn sang đâu, khi nào chốt và bằng chứng nào phê duyệt; nếu cộng cả nguồn và đích sẽ tạo lượng giả.
5. Sê ri là chuỗi định danh, số 0 đầu có thể có ý nghĩa theo quy tắc của bên cấp. Chuẩn hóa tùy tiện có thể gộp hai cá thể khác nhau hoặc làm mất khả năng đối chiếu với tem/chứng từ; phải giữ dữ liệu gốc và chỉ chuẩn hóa theo quy tắc đã xác nhận.
6. Không. POD, kết quả hàng và bằng chứng thu/nộp có phạm vi riêng. Phải giữ kết quả giao hợp lệ và mở hồ sơ chênh lệch cho tiền thực thu so với tiền thực nộp; mọi sửa sai thật sự cần căn cứ và lịch sử điều chỉnh, không lấy thao tác hàng để che lệch tiền.

</details>

## Checklist nghiệm thu

- [ ] Từng mã được gắn đúng loại đối tượng và phạm vi cấp mã; mã kiện không bị dùng thay SKU, lô hoặc sê ri.
- [ ] Mỗi dòng nội dung ghi đủ mã hàng, lô khi bắt buộc, số lượng và đơn vị tính rõ ràng.
- [ ] Danh sách sê ri liên kết đúng dòng; giữ số 0 đầu và không có một cá thể thuộc hai kiện hiện hành cùng lúc.
- [ ] Quy đổi gói/hộp sang đơn vị cơ sở dùng đúng mã hàng, cấp đóng gói và quy cách đã được xác nhận.
- [ ] Dữ liệu phân biệt lượng dự kiến, kê khai và thực kiểm; từng xác nhận có công đoạn, người thực hiện và chứng từ.
- [ ] Bàn giao nguyên niêm phong không được hiển thị như đã kiểm mọi lô/sê ri bên trong.
- [ ] Tách/gộp bảo toàn lượng từng lô và đóng hiệu lực quan hệ nguồn, không cho xuất trùng nguồn–đích.
- [ ] Bản tin trùng chỉ áp hiệu lực một lần; bản tin cùng mã nhưng khác nội dung có luồng chặn và người xử lý.
- [ ] Bản tin cũ đến muộn không làm lùi kết quả đã được chứng minh; sửa sai phải liên kết dữ kiện gốc và lý do.
- [ ] Kết quả giao/hoàn theo đúng phạm vi bằng chứng; COD chưa thu được tách khỏi thiếu nộp, không đổi lượng để cân tiền.

## 8. Ghi nhớ khi chốt yêu cầu vận hành

Trước mỗi yêu cầu “quét để xác nhận đủ”, hãy hỏi: đang quét định danh của **loại hàng, lô, cá thể hay kiện**; lượng nào và đơn vị gì; bằng chứng thực sự kiểm được đến đâu; bản kê nào có hiệu lực; ai có quyền xử lý chênh lệch. Câu trả lời phải đủ cụ thể để phân biệt thiếu sản phẩm với thiếu kiện, quét trùng với nhận thêm hàng, và nhận nguyên niêm phong với kiểm nội dung.

Một mô hình dùng được không chỉ trả lời “kiện có bao nhiêu hàng” mà còn trả lời “ai đã xác nhận số đó, tại công đoạn nào, theo chứng từ nào, và sau thay đổi thì lịch sử còn truy được không”. Đây là nền để xử lý giao một phần, đóng lại, hoàn hàng và đối chiếu COD mà không làm mất dấu lô hoặc cá thể.

## Tài liệu tham khảo

- [GS1 Vietnam: Global Trade Item Number (GTIN)](https://gs1.gov.vn/en/standards/identify/gtin): tra cứu nhận diện thương phẩm và phân biệt cấp loại hàng với mức lô hoặc cá thể; mã nội bộ trong ví dụ không được trình bày như GTIN thực.
- [GS1 Vietnam: Serial Shipping Container Code (SSCC)](https://gs1.gov.vn/en/standards/identify/sscc): tham khảo phạm vi nhận diện đơn vị logistics; dùng để phân biệt mã đơn vị bao ngoài với dữ liệu nội dung liên kết.
- [GS1: Application Identifiers](https://ref.gs1.org/ai/): tra cứu ý nghĩa các trường nhận diện chuẩn, gồm SSCC, mã lô và sê ri; bài học chỉ sử dụng ý nghĩa nghiệp vụ, không cung cấp chuỗi mã vạch sản xuất hoặc hướng dẫn tự cấp mã.
