# Thực hành xử lý hàng trả về khác số sê ri với sản phẩm đã giao

> **Trọng tâm bài học:** Dùng chuỗi bàn giao và các quan sát sê ri để đặc tả cách tiếp nhận, giữ riêng và xác minh một sản phẩm trả về khác hồ sơ hàng đi. **Nguyên tắc cốt lõi:** Nhận trách nhiệm bảo quản không đồng nghĩa chấp nhận trả, cho phép bán lại hay phê duyệt hoàn tiền; mọi quyết định phải có đúng chứng cứ, phạm vi và người có thẩm quyền.

## Mục tiêu học tập

- Phân biệt sê ri dự kiến, sê ri nhãn hộp và sê ri đọc trực tiếp từ sản phẩm trong cùng một hồ sơ trả.
- Dựng chuỗi truy vết từ đơn hàng qua kiện, vận đơn và lần giao tới hiện vật đang giữ tại kho.
- Thiết kế quy tắc nhận trả một phần, chống ghi tăng lượng khi quét trùng và ghép sự kiện ngoại tuyến đến sai thứ tự.
- Tính chênh lệch COD và tách hồ sơ đối soát khỏi quyền được hoàn tiền của khách.
- Viết bảng quyết định và ca nghiệm thu kiểm chứng được quyền xử lý, tác động tồn kho, tiền và dấu vết chứng cứ.

Một kiện hoàn đã được kho nhận không đồng nghĩa sản phẩm bên trong đã đủ điều kiện nhập lại tồn bán được, hoàn tiền hoặc đổi sản phẩm. Khi số sê ri trên hàng trả về khác số gắn với hàng đã giao, BA logistics cần mô tả được hai việc chạy song song: bảo quản hàng đang thuộc trách nhiệm của đơn vị nhận và xác minh đơn vị hàng nào thực sự đi qua từng lần bàn giao.

Bài thực hành tập trung vào luồng đổi trả hàng tiêu dùng thông thường có quản lý từng sản phẩm bằng số sê ri. Các mã, ngày, giá tiền và chính sách dưới đây là dữ liệu giả định để học, không phải chính sách chung của mọi doanh nghiệp. Phạm vi không bao gồm hàng nguy hiểm, sinh học hoặc quy trình thu hồi chuyên ngành.

## 1. Bối cảnh và ranh giới nghiệp vụ

Phương án xử lý phải dùng chung được cho kho, giao nhận, bộ phận đổi trả và đối soát tiền. Các bên cần thống nhất thế nào là nhận hàng có kiểm soát, ai đang chịu trách nhiệm bảo quản và điều kiện để chuyển từ ghi nhận sự kiện sang ra quyết định; không kết luận nguyên nhân khi mới phát hiện chênh lệch.

Không cần trình bày lại kỹ thuật BA tổng quát. Sản phẩm đầu ra của bài là bản đồ đối tượng logistics, dòng thời gian, bảng quyết định, quy tắc nghiệp vụ và bộ ca nghiệm thu cho đúng tình huống số sê ri lệch.

### Các đối tượng không được gộp làm một

| Đối tượng | Ý nghĩa trong bài | Điều không được suy ra tự động |
|---|---|---|
| Đơn hàng | Cam kết thương mại gồm hai sản phẩm | Một sản phẩm bị giữ xác minh không làm toàn đơn thành chưa giao |
| Đơn vị hàng có sê ri | Một sản phẩm vật lý riêng biệt | Cùng SKU không có nghĩa là cùng sản phẩm đã giao |
| Kiện hàng | Đơn vị đóng gói để bàn giao | Mã kiện hoặc nhãn hộp không tự chứng minh sê ri sản phẩm bên trong |
| Vận đơn | Hồ sơ vận chuyển liên kết với kiện trong phạm vi bài | Trạng thái vận đơn không thay thế kết quả kiểm tra hàng trả |
| Lần giao | Một lần thực hiện giao tại điểm nhận | Một vận đơn có thể có nhiều lần giao, chỉ lần thành công mới xác nhận giao thành công |
| Yêu cầu trả hàng | Phạm vi sản phẩm khách đề nghị trả và lý do | Được cấp mã trả hàng chưa có nghĩa đã chấp nhận hoàn tiền |
| Lần nhận hàng trả | Một lần nhận vật lý, có người giao, người nhận và chứng từ | Gửi lại cùng sự kiện không phải thêm một lần nhận vật lý |
| Hồ sơ ngoại lệ | Hồ sơ xử lý chênh lệch sê ri và chứng cứ liên quan | Có ngoại lệ chưa phải kết luận khách, kho hay đơn vị vận chuyển có lỗi |

## 2. Hồ sơ tình huống tự chứa

### 2.1. Đơn đi và những gì hệ thống đang biết

Ngày 10/06/2026, kho xử lý đơn `DH-2710`, gồm hai bàn phím có dây, SKU `KB-K8`, đơn giá **1.200.000 đồng/sản phẩm**. Không có phí vận chuyển hoặc khoản khấu trừ trong số tiền COD của bài. Mỗi sản phẩm nằm trong một kiện và một vận đơn riêng.

| Đơn vị hàng | Sê ri được hồ sơ xuất kho gắn cho hàng đi | Kiện đi | Vận đơn đi | Lịch sử lần giao | Tiền COD ghi nhận thu |
|---|---|---|---|---|---:|
| `U-01` | `K8-4812` | `K-DI-01` | `VD-DI-01` | Lần 1 thành công ngày 10/06 | 1.200.000 đồng |
| `U-02` | `K8-4813` | `K-DI-02` | `VD-DI-02` | Lần 1 không gặp người nhận ngày 10/06; lần 2 thành công ngày 11/06 | 1.200.000 đồng |

Bằng chứng ban đầu:

1. Nhật ký lấy hàng và đóng gói ghi `U-01 → K8-4812 → K-DI-01` và `U-02 → K8-4813 → K-DI-02`.
2. Ảnh đóng gói `ANH-DI-01` đọc rõ sê ri ở mặt dưới sản phẩm `K8-4812`; ảnh cùng phiên đóng gói có liên kết với `K-DI-01`. Hồ sơ này là chứng cứ về bước đóng gói, chưa phải bằng chứng độc lập rằng đúng sản phẩm đó đã tới tay khách.
3. Bản kê bàn giao đi có mã hai kiện, mã vận đơn, người giao, người nhận và số lượng. Các điểm quét trung chuyển ghi nhận kiện, không mở hộp để quét lại sê ri sản phẩm.
4. Bằng chứng giao hàng của `VD-DI-01` có mã kiện, chữ ký nhận và số tiền COD. Không có ảnh sê ri sản phẩm tại điểm giao.
5. Bảng kê COD `BK-COD-0610` ghi đã thu 1.200.000 đồng cho `VD-DI-01`, nhưng khoản tiền chuyển về được phân bổ cho vận đơn này mới là **1.190.000 đồng**. Chưa có chứng từ giải thích phần lệch. `VD-DI-02` đã khớp đủ tiền.

Như vậy, dữ liệu hiện có ủng hộ việc kho đã đóng gói sản phẩm `K8-4812` cho kiện thứ nhất. Nó chưa đủ để kết luận nguyên nhân nếu sản phẩm trả về khác sê ri. Cần giữ nguyên sự phân biệt giữa hồ sơ khai báo, ảnh từng công đoạn và xác nhận bàn giao thực tế.

### 2.2. Yêu cầu trả một phần

Ngày 12/06, khách đề nghị trả **một** bàn phím thuộc phần hàng gắn với `U-01`, lý do “một phím thường bị kẹt”. Hồ sơ `RMA-2710-01` được tạo với:

| Trường | Giá trị |
|---|---|
| Đơn hàng gốc | `DH-2710` |
| Phạm vi đề nghị trả | 1 sản phẩm, tham chiếu `U-01` và `VD-DI-01` |
| SKU dự kiến | `KB-K8` |
| Sê ri dự kiến đối chiếu | `K8-4812`, lấy từ hồ sơ hàng đi |
| Kiện trả | `K-TRA-01` |
| Vận đơn trả | `VD-TRA-01` |
| Số tiền đề nghị hoàn nếu được chấp nhận | 1.200.000 đồng |
| Sản phẩm còn lại | `U-02`, không thuộc yêu cầu trả |

Ngày 13/06, nhân viên lấy hàng quét `VD-TRA-01` và nhận một kiện. Phiếu lấy hàng chỉ xác nhận một kiện từ khách; không có trường sê ri được đọc trực tiếp trên sản phẩm. Hộp bên ngoài mang nhãn `K8-4812`.

### 2.3. Sự kiện tại kho nhận trả

Ngày 14/06, kho mở kiện và đọc sê ri trên mặt dưới sản phẩm là **`K8-4831`**. SKU đúng `KB-K8`, số lượng vật lý là một. Hai nhân viên cùng đối chiếu tem, chụp ảnh sản phẩm và nhãn hộp trong cùng phiên kiểm tra. Tem đọc rõ; chưa thấy cơ sở để coi đây là lỗi nhận dạng ký tự. Chưa có tài liệu xác nhận vì sao hộp và sản phẩm mang hai sê ri khác nhau.

| Mã sự kiện | Thời điểm thực tế tại kho | Thời điểm hệ thống nhận | Nội dung |
|---|---|---|---|
| `EV-101` | 14/06 08:55 | 14/06 09:18 | Nhận vật lý một kiện `K-TRA-01` từ nhân viên giao hàng; thiết bị đang mất kết nối |
| `EV-102` | 14/06 09:04 | 14/06 09:04 | Máy trạm có mạng đọc nhãn hộp `K8-4812`, loại quan sát là “nhãn bao bì” |
| `EV-103` | 14/06 09:07 | 14/06 09:09 | Mở kiểm tra: sản phẩm `K8-4831`, ảnh `ANH-TRA-01`, nhãn hộp `K8-4812`, hai người xác nhận |
| `EV-101` gửi lại | Vẫn 14/06 08:55 | 14/06 09:20 | Thiết bị thử gửi lại đúng sự kiện nhận vật lý cũ, cùng mã sự kiện |

Phiếu nhận ngoại tuyến có chữ ký hai bên, mã kiện và vị trí nhận. Hệ thống chưa có ảnh sê ri lúc lấy hàng từ khách và chưa có kết luận xử lý khi người học bắt đầu bài.

### 2.4. Quy ước vận hành dành riêng cho bài

Các quy ước này là đầu vào của bài tập, không phải khuyến nghị áp dụng nguyên trạng cho mọi doanh nghiệp:

- Kho được nhận và giữ một kiện có mã trả hàng hợp lệ, kể cả khi sau đó phát hiện lệch sê ri. Nhận ở đây là nhận trách nhiệm bảo quản, không phải chấp nhận yêu cầu trả.
- Hàng lệch sê ri chuyển vào vị trí giữ riêng `GIU-R15`, có nhãn hồ sơ ngoại lệ và kiểm soát xuất nhập. Chưa được đưa vào tồn có thể bán.
- Chấp nhận trả hàng cần quyết định của người phụ trách xử lý đổi trả. Nhân viên nhận kho không được tự phê duyệt vì đã quét mã xong.
- Thay đổi quan hệ giữa sê ri và hồ sơ hàng đi cần chứng cứ, đề xuất của quản lý kho và phê duyệt của người kiểm soát tồn. Không sửa dữ liệu gốc để làm hai sê ri “trùng nhau”.
- Hồ sơ lệch sê ri phải có người phụ trách kiểm tra ban đầu trong một ca làm việc. Thiếu chứng cứ thì chuyển trạng thái chờ bổ sung và có mốc rà soát tiếp, không tự động từ chối chỉ vì hết ca.
- Không tự động hoàn tiền hoặc cấp hàng đổi khi ngoại lệ chưa có quyết định phù hợp. Với trường hợp được chấp nhận, chỉ hoàn trong phạm vi một sản phẩm và phải có lệnh hoàn riêng, được người có thẩm quyền phê duyệt.
- Trước khi thực thi hoàn tiền phải xác minh tiền khách đã thanh toán, số đã hoàn trước đó, người thụ hưởng và chống lặp lệnh. Chênh lệch tiền nhân viên giao nhận nộp về là hồ sơ đối soát riêng, không tự động chuyển thành khoản khách chưa trả hoặc khoản khấu trừ của khách.

## 3. Đọc chứng cứ trước khi chọn hướng xử lý

### 3.1. Ba giá trị sê ri cần giữ riêng

Trong bài, tối thiểu phải lưu ba trường khác nhau:

```text
expected_serial        = K8-4812  # Theo hồ sơ hàng đi gắn với yêu cầu trả
observed_box_serial    = K8-4812  # Đọc từ nhãn hộp trả về
observed_product_serial= K8-4831  # Đọc trực tiếp từ sản phẩm trả về
```

Không dùng một trường `serial` rồi ghi đè lần lượt cả ba giá trị. Nếu làm vậy, lần quét hộp có thể che mất kết quả kiểm tra sản phẩm, hoặc ảnh chụp hiện vật không còn khớp với dữ liệu hiển thị.

Chuẩn hóa chỉ được thực hiện theo quy tắc đã duyệt cho loại sê ri: ví dụ bỏ khoảng trắng ở đầu/cuối, chuẩn chữ hoa. Phải giữ giá trị đọc gốc và kết quả chuẩn hóa. Không tự đổi `O` thành `0`, bỏ ký tự giữa chuỗi hay chọn một sê ri gần giống để đạt kết quả khớp. Nếu không đọc rõ, trạng thái là “chưa xác định được sê ri”, không phải “sai sê ri đã xác nhận”.

### 3.2. Mỗi chứng cứ trả lời một câu hỏi khác nhau

| Chứng cứ | Có thể hỗ trợ xác định | Chưa đủ để xác định |
|---|---|---|
| Nhật ký lấy hàng | Người, vị trí và sê ri được ghi nhận tại bước lấy | Chính xác hàng khách nhận nếu các bước sau không được kiểm soát |
| Ảnh đóng gói có liên kết kiện | Sê ri sản phẩm hiện diện trong phiên đóng gói | Không có thay đổi nào sau thời điểm ảnh |
| Bản kê bàn giao và quét trung chuyển | Kiện nào đã chuyển giữa các đơn vị, ai nhận trách nhiệm | Sê ri bên trong khi chỉ quét nhãn kiện |
| Bằng chứng giao hàng | Kiện và lần giao được xác nhận, số tiền thu nếu có | Sê ri sản phẩm nếu không ghi nhận sê ri tại giao |
| Phiếu lấy hàng trả | Kiện trả đã được tiếp nhận từ khách | Hộp đúng đồng nghĩa sản phẩm đúng |
| Ảnh kiểm tra tại kho trả | Sê ri quan sát được ở thời điểm mở kiểm tra | Ai gây ra chênh lệch trước đó |
| Bảng kê COD | Dòng tiền được kê khai và phân bổ cho vận đơn | Tính đúng của sê ri hoặc điều kiện chấp nhận trả hàng |

Người điều tra cần ghép chuỗi bàn giao theo mã kiện, thời điểm, người thực hiện và chứng từ. Chỗ không có chứng cứ phải ghi là khoảng trống. Không biến một khoảng trống thành kết luận “khách đổi hàng”, “kho giao nhầm” hoặc “giao nhận tráo hàng”. Nếu cần bổ sung từ khách hay đơn vị vận chuyển, nhân sự có thẩm quyền yêu cầu đúng chứng từ cần thiết và ghi nhận câu trả lời vào hồ sơ.

### 3.3. Các khả năng cần phân biệt

| Kết quả xác minh | Hướng xử lý logistics | Điều kiện để đi tiếp |
|---|---|---|
| Chỉ lỗi đọc hoặc lỗi nhập, hiện vật thực tế khớp | Ghi nhận lại quan sát đúng; lưu dấu vết sửa | Có bằng chứng đọc lại và người xác nhận theo quy trình |
| Nhãn hộp khác nhưng sản phẩm đúng sê ri đã giao | Ghi ngoại lệ bao bì, đánh giá theo điều kiện nhận trả | Không được lấy nhãn hộp làm kết luận sản phẩm sai |
| Sê ri hồ sơ hàng đi sai, có bằng chứng đủ tin cậy rằng hàng thực giao là hàng đang trả | Mở điều chỉnh có phê duyệt, liên kết chứng cứ; xét tiếp yêu cầu trả | Phê duyệt thay đổi quan hệ sê ri, không xóa lịch sử ban đầu |
| Sản phẩm trả khác hồ sơ giao và chưa xác định được nguyên nhân | Giữ riêng, chờ bổ sung và rà soát | Có người phụ trách, chứng cứ cần lấy và mốc xem lại |
| Có quyết định không chấp nhận hàng đang trả | Chờ phương án xử lý hàng theo quyết định được duyệt | Có chỉ dẫn hợp lệ về giao lại hoặc xử lý khác; chứng từ bàn giao mới |
| Tem không đọc được hoặc thông tin mâu thuẫn | Chuyển sang kiểm tra định danh bổ sung | Không đoán sê ri từ nhãn hộp, SKU hoặc hình dáng |

Chấp nhận trả sau điều chỉnh định danh vẫn chưa đồng nghĩa hàng đủ chất lượng để bán lại. Sản phẩm lỗi phím còn phải qua kiểm tra chất lượng và có phân loại tồn phù hợp.

## 4. Thiết kế luồng xử lý và trách nhiệm

### 4.1. Luồng vận hành cho ca lệch sê ri

```mermaid
flowchart TD
    A["Nhận kiện và xác lập bàn giao vật lý"] --> B["Mở kiểm tra, ghi từng đơn vị hàng"]
    B --> C{"Đối chiếu sê ri sản phẩm với hồ sơ hàng đi"}
    C -->|Khớp| D["Xét điều kiện trả và kiểm tra chất lượng"]
    C -->|Không đọc được| E["Giữ riêng, kiểm tra định danh bổ sung"]
    C -->|Lệch| F["Lập ngoại lệ, giữ riêng, bảo toàn chứng cứ"]
    E --> G["Xác minh hồ sơ hàng đi và chuỗi bàn giao"]
    F --> G
    G --> H{"Người có thẩm quyền quyết định"}
    H -->|Chờ bổ sung| I["Tiếp tục giữ, phân công người và mốc rà soát"]
    I --> G
    H -->|Chấp nhận xử lý trả| D
    D --> J["Phân loại tồn theo chất lượng; xử lý tiền hoặc hàng đổi bằng lệnh riêng"]
    H -->|Không chấp nhận| K["Thực hiện phương án hàng hóa đã được duyệt"]
    J --> L["Kiểm tra hàng hóa, chứng từ và tác vụ còn mở"]
    K --> L
    L --> M{"Đã giải quyết hoặc bàn giao trách nhiệm theo dõi rõ ràng?"}
    M -->|Có| N["Đóng hồ sơ theo quy tắc đã duyệt"]
    M -->|Chưa| L
```

Dù máy nhận sự kiện kiểm tra trước sự kiện nhận kiện, hệ thống không được phủ nhận việc hàng đang ở kho hoặc tự trả trạng thái về “chưa nhận”. Có thể hiển thị “đã kiểm tra, chờ liên kết chứng từ nhận ngoại tuyến” cho tới khi đủ dữ liệu. Trong lúc đó, hiện vật vẫn phải nằm ở vị trí giữ riêng đã ghi nhận.

### 4.2. Trách nhiệm theo công đoạn

| Vai trò | Trách nhiệm và quyền quyết định | Chứng từ cần để lại |
|---|---|---|
| Người giao kiện trả | Bàn giao đúng kiện và số lượng kiện; nêu tình trạng bên ngoài | Phiếu bàn giao có bên giao, bên nhận, thời điểm và mã kiện |
| Nhân viên nhận kho | Xác nhận nhận vật lý, kiểm đếm, ghi quan sát, giữ riêng | Phiếu nhận, mã phiên mở kiểm tra, ảnh và vị trí lưu |
| Người kiểm tra thứ hai | Đối chiếu sê ri quan sát và liên kết chứng cứ | Kết quả đối chiếu, danh tính người xác nhận |
| Quản lý kho | Kiểm tra chuỗi xuất/nhận, bảo quản và đề xuất xử lý sai lệch | Dòng thời gian, đề xuất, chứng từ bàn giao còn thiếu |
| Người phụ trách đổi trả | Quyết định chấp nhận, chờ bổ sung hoặc không chấp nhận trong phạm vi được giao | Mã quyết định, căn cứ, phạm vi số lượng, thời điểm |
| Người kiểm soát tồn | Phê duyệt điều chỉnh quan hệ sê ri khi đủ căn cứ; kiểm soát phân loại tồn | Lịch sử trước/sau và phê duyệt điều chỉnh |
| Nhân sự đối soát và tài chính | Xác minh COD, khoản đã hoàn, xử lý lệnh tiền riêng | Bảng kê, chênh lệch, chứng từ hoàn và trạng thái thực thi |

Không để người vừa nhận hàng tự sửa sê ri hàng đi rồi tự duyệt trả trên cùng bằng chứng. Quyền quyết định phải gắn với từng hành động, không chỉ gắn một vai trò chung là “quản trị”.

### 4.3. Trạng thái phải phản ánh đúng đối tượng

Có thể dùng các nhãn dưới đây trong đặc tả, miễn định nghĩa của từng nhãn được thống nhất:

| Lớp trạng thái | Trạng thái phù hợp ở cuối ca tiếp nhận của bài |
|---|---|
| Đơn `DH-2710` | Đã giao đủ hai sản phẩm; có yêu cầu trả một phần đang xử lý |
| Vận đơn đi `VD-DI-01`, `VD-DI-02` | Giữ lịch sử giao thành công và từng lần giao; không đảo ngược do có hàng trả |
| Vận đơn trả `VD-TRA-01` | Đã bàn giao một kiện cho kho theo phiếu nhận |
| Hồ sơ `RMA-2710-01` | Đã nhận vật lý, chờ quyết định do lệch sê ri |
| Đơn vị hàng trả quan sát | `K8-4831`, giữ riêng tại `GIU-R15`, chưa xác lập là hàng trả được chấp nhận của `U-01` |
| Kiểm tra chất lượng | Chưa có kết luận; việc xác nhận sê ri không thay cho kiểm tra lỗi phím |
| Hoàn tiền | Chưa phê duyệt/chưa thực thi, số tiền đề nghị 1.200.000 đồng |
| Đối soát `VD-DI-01` | Chênh lệch tiền chuyển về 10.000 đồng, mở hồ sơ riêng |

Nếu hệ thống chỉ có một trạng thái “hoàn tất”, nhân viên có thể hiểu đó là giao trả xong, đổi trả được duyệt, tiền đã hoàn hoặc kho đã nhập tồn. BA phải tách các nghĩa này trước khi viết điều kiện đóng hồ sơ.

## 5. Quy tắc dữ liệu, tồn kho và tiền cần đặc tả

### 5.1. Một bản ghi kiểm tra phải nối được hiện vật với chứng từ

Các trường cốt lõi gồm:

- Mã hồ sơ trả, dòng sản phẩm đề nghị trả, đơn hàng gốc, mã đơn vị hàng dự kiến.
- Kiện đi, vận đơn đi, lần giao thành công liên quan; kiện trả, vận đơn trả và lần nhận tại kho.
- Mã đơn vị hàng trả do kho gán khi tiếp nhận. Mã này giúp theo dõi hiện vật ngay cả khi chưa đọc được hoặc chưa tin cậy sê ri.
- Sê ri dự kiến, giá trị đọc gốc, giá trị chuẩn hóa, nơi đọc là nhãn hộp hay sản phẩm, phương thức đọc và kết quả đối chiếu.
- Số lượng vật lý, vị trí giữ, tình trạng bên ngoài và tình trạng niêm phong nếu có ghi nhận.
- Người giao, người nhận, người kiểm tra; thời điểm thực tế và thời điểm đồng bộ; thiết bị, mã sự kiện và mã hành động nhận vật lý.
- Mã ảnh, biên bản, phiên kiểm tra và bằng chứng liên kết tới đúng kiện/hiện vật.
- Mã ngoại lệ, người phụ trách, quyết định, người duyệt, lý do và các nhiệm vụ hàng hóa/tài chính còn mở.

Dữ liệu cá nhân không cần thiết không nên xuất hiện trong ảnh nhãn hoặc bản chia sẻ điều tra. Chỉ cấp quyền xem chứng từ giao nhận cho người xử lý hồ sơ; không mở rộng truy cập hồ sơ khách khác chỉ vì tìm thấy một sê ri khác.

### 5.2. Bất biến về số lượng và nhận trùng

Với đúng một hiện vật trong `K-TRA-01`, tại thời điểm sau kiểm tra nhưng trước quyết định:

```text
Số sản phẩm vật lý kho đang giữ cho hồ sơ = 1
Số sản phẩm đã chấp nhận trả của hồ sơ     = 0
Số sản phẩm tăng vào tồn có thể bán       = 0
Số sản phẩm nằm ở nhóm giữ xác minh       = 1
Số sản phẩm còn lại trên đơn, ngoài RMA   = 1  # U-02
```

“Nhóm giữ xác minh” là ghi nhận hiện vật kho đang bảo quản. Không được dùng con số này để khẳng định quyền sở hữu hàng đã chuyển hoặc đã đủ điều kiện ghi nhận vào tồn thương mại. Cách hạch toán thực tế phụ thuộc quy trình doanh nghiệp; đặc tả phải nói rõ hệ thống nào quản lý hiện vật, hệ thống nào quản lý tồn được phép sử dụng.

`EV-101` gửi hai lần chỉ có một tác động nhận vật lý. Kiểm soát cần có hai tầng:

1. **Cùng một sự kiện gửi lại:** cùng mã sự kiện nhận được thì trả lại kết quả đã xử lý, không cộng số lượng hay tạo phiếu nhận mới.
2. **Một hiện vật bị thao tác hai lần với hai mã sự kiện khác nhau:** kiểm tra liên kết mã đơn vị hàng trả, mã hành động nhận và phiếu nhận. Nếu chưa chắc là kiện mới hay thao tác lặp thì mở ngoại lệ, không tự động cộng thêm.

Không chỉ chống trùng bằng sê ri. Sê ri có thể chưa đọc được, nhãn hộp có thể sai, và hai lần quan sát cùng sê ri còn có thể là bước kiểm tra lại hợp lệ. Hệ thống vẫn lưu các lần quan sát nhưng chỉ một lần nhận vật lý được ghi tăng lượng đang giữ.

### 5.3. Quy tắc sự kiện đến sai thứ tự và ngoại tuyến

- Giữ cả `event_time` và `received_time`. Sắp dòng thời gian nghiệp vụ theo thời điểm thực tế có kiểm chứng, nhưng không lấy thời điểm đơn lẻ làm toàn bộ quy tắc xác định trạng thái.
- Sự kiện nhãn hộp đến sau không được tự ghi đè sê ri sản phẩm đã được xác nhận. Nguồn đọc và mục đích sự kiện phải là dữ liệu riêng.
- Khi thiếu tiền đề do thiết bị chưa đồng bộ, đánh dấu thiếu liên kết và chờ ghép. Không tự tạo thêm một lần nhận khác chỉ để hoàn thiện chuỗi trạng thái.
- Thiết bị ngoại tuyến phải giữ mã hành động duy nhất, người thao tác, thời điểm, kiện và chứng từ cục bộ để gửi lại được. Dấu hiệu đã đồng bộ chỉ xuất hiện khi nhận được xác nhận từ hệ thống.
- Quyết định tài chính hoặc giải phóng hàng giữ cần được kiểm tra lại trên dữ liệu đã đồng bộ và đúng thẩm quyền. Không coi một nhãn “đã xử lý” trên thiết bị mất mạng là lệnh xuất hàng hay hoàn tiền.
- Nếu thời gian thiết bị không tin cậy hoặc hai sự kiện mâu thuẫn, đưa vào danh sách cần rà soát cùng chứng từ; không tự dùng sự kiện “mới nhất” để đóng hồ sơ.

### 5.4. COD và hoàn tiền là hai câu hỏi khác nhau

Trong bài, COD ghi đã thu ở khách cho `VD-DI-01` là 1.200.000 đồng; tiền phân bổ chuyển về là 1.190.000 đồng:

```text
Chênh lệch cần đối soát = 1.200.000 - 1.190.000 = 10.000 đồng
```

Khoản lệch này chưa có chứng từ giải thích. Không tự gán là phí, không tự sửa tiền đã thu thành 1.190.000 đồng và không giảm số tiền đề nghị hoàn cho khách còn 1.190.000 đồng. Đây là một ngoại lệ đối soát giữa đơn vị thu hộ và bên nhận tiền.

Mặt khác, có dòng COD “đã thu đủ” cũng không làm yêu cầu trả tự được chấp nhận. Cần ba kiểm soát độc lập:

| Câu hỏi | Chứng cứ/quyết định cần có |
|---|---|
| Hàng trả có đủ điều kiện xử lý theo yêu cầu không? | Hồ sơ định danh, kiểm tra và quyết định xử lý đổi trả |
| Khách đã trả bao nhiêu, đã được hoàn bao nhiêu? | Bằng chứng thu tiền, sổ theo dõi khoản hoàn và đối chiếu theo đơn vị hàng/phạm vi trả |
| Tiền thu hộ đã chuyển đủ cho bên nhận chưa? | Bảng kê COD và chứng từ chuyển tiền, phân bổ chênh lệch riêng |

Nếu về sau đủ căn cứ chấp nhận trả `U-01` và chưa hoàn lần nào, số tiền trong phạm vi lệnh đề nghị của bài là 1.200.000 đồng, không phải 2.400.000 đồng của cả đơn. Thực thi hoàn chỉ diễn ra sau bước phê duyệt và kiểm tra thanh toán đã nêu. Nếu dùng phương án đổi hàng, lệnh cấp sản phẩm thay thế cần liên kết hồ sơ trả và quy định rõ có hay không hoàn tiền, tránh vừa hoàn vừa cấp hàng ngoài quyết định được duyệt.

## 6. Sản phẩm mẫu — Đặc tả kết thúc ca tiếp nhận

### Bối cảnh và đầu ra hoàn chỉnh của ca

Đầu vào là toàn bộ hồ sơ ở mục 2: một sản phẩm trả của `U-01`, sê ri dự kiến `K8-4812`, nhãn hộp `K8-4812`, sản phẩm thực nhận `K8-4831`; `EV-103` đến trước `EV-101` và `EV-101` được gửi lại. Phạm vi sản phẩm mẫu đi từ nhận kiện lúc 08:55 đến bàn giao xử lý ngoại lệ sau khi đồng bộ lúc 09:21 ngày 14/06/2026, **không giả định đã giải quyết xong nguyên nhân lệch sê ri**.

Để biểu mẫu có phân công cụ thể, riêng mẫu này quy ước minh họa `NV-KHO-01` nhận hàng, `NV-KHO-02` đối chiếu, `QL-KHO-01` phụ trách tập hợp chứng cứ, `DT-01` phụ trách quyết định đổi trả và `DS-01` phụ trách COD. Mốc rà soát đề xuất là 15:00 cùng ngày; đây là giá trị thiết kế giả định bổ sung, không phải chứng cứ mới hay thời hạn mặc định của doanh nghiệp.

| Thành phần hồ sơ bàn giao ca | Giá trị đầu ra cần lưu |
|---|---|
| Liên kết gốc | `DH-2710 / U-01 / K-DI-01 / VD-DI-01 / lần giao 1 thành công` |
| Liên kết trả | `RMA-2710-01 / K-TRA-01 / VD-TRA-01`, một lần nhận vật lý theo `EV-101` và phiếu ngoại tuyến |
| Ba quan sát định danh | Dự kiến `K8-4812`; bao bì `K8-4812`; sản phẩm `K8-4831`; không ghi đè giữa các nguồn |
| Hiện vật đang giữ | Một bàn phím `KB-K8`, vị trí `GIU-R15`, `NV-KHO-01` nhận và `NV-KHO-02` đối chiếu, liên kết `ANH-TRA-01` |
| Tình trạng hồ sơ | Đã nhận vật lý, giữ xác minh lệch sê ri; chấp nhận trả 0, tăng tồn bán được 0; nguyên nhân chưa xác định |
| Phạm vi tiền | Đề nghị hoàn 1.200.000 đồng; phê duyệt 0, thực thi 0; không phát sinh lệnh cấp hàng đổi |
| Đối soát riêng | `VD-DI-01 / BK-COD-0610`: đã kê thu 1.200.000, phân bổ về 1.190.000, lệch 10.000 đồng; giao `DS-01` xác minh |
| Việc cần tiếp tục | `QL-KHO-01` tập hợp ảnh đóng gói và bản kê bàn giao, nêu rõ thiếu sê ri tại giao và lấy trả; `DT-01` nhận hồ sơ, rà soát lúc 15:00 |
| Ngoài phạm vi | `U-02 / K8-4813 / VD-DI-02` giữ nguyên lịch sử hai lần giao và kết quả giao thành công |

### Bảng quy tắc chuyển trạng thái của ca

| Điều kiện và sự kiện | Hành động nghiệp vụ | Trạng thái, số lượng và tiền sau xử lý |
|---|---|---|
| Nhận kiện có RMA hợp lệ nhưng thiết bị ngoại tuyến | Lập phiếu bàn giao có người giao/nhận, thời điểm 08:55 và mã kiện; giữ mã hành động để đồng bộ | Kho chịu trách nhiệm một kiện; thiết bị chưa báo đồng bộ thành công; không chấp nhận trả hoặc hoàn tiền |
| Hệ thống nhận `EV-102`, chỉ biết nhãn hộp | Lưu loại quan sát là bao bì và giá trị `K8-4812` | Chưa kết luận sê ri sản phẩm khớp, chưa tăng tồn bán được |
| `EV-103` tới lúc 09:09, thiếu liên kết `EV-101` | Giữ kết quả mở kiểm tra, ảnh và hai người xác nhận; tạo ngoại lệ, đánh dấu chờ ghép phiếu nhận | Hiện vật `K8-4831` giữ tại `GIU-R15`; không tạo thêm lần nhận để lấp chỗ thiếu |
| `EV-101` đồng bộ lúc 09:18, phiếu nhận chứng minh cùng kiện | Ghép vào lần nhận 08:55, lưu cả hai thời điểm và xác nhận đồng bộ | Một lần nhận, một hiện vật đang giữ; chấp nhận trả 0, tăng tồn bán được 0 |
| Cùng `EV-101` gửi lại lúc 09:20 | Trả kết quả nghiệp vụ đã xử lý, lưu dấu vết truyền lại | Vẫn một lần nhận; không tăng lượng, không tạo thêm phiếu hay lệnh tiền |
| Chưa có chứng cứ mới hoặc quyết định hợp lệ lúc bàn giao ca | Giao người phụ trách, nêu chứng cứ còn thiếu và mốc rà soát; liên kết hồ sơ COD riêng | Giữ xác minh; đề nghị hoàn 1.200.000 đồng vẫn chưa được phê duyệt; lệch COD 10.000 đồng còn mở |

**Đầu ra cuối ca:** có thể dựng lại hành trình của đúng một hiện vật, biết vị trí, người phụ trách và bước kế tiếp; dữ liệu đồng bộ không tạo tồn ảo hoặc hoàn tiền sớm. Đây là kết thúc luồng tiếp nhận có kiểm soát, không phải đóng RMA hay quy trách nhiệm cho bất kỳ bên nào. Nếu tới mốc rà soát vẫn thiếu chứng cứ, ghi nhận kết quả rà soát và mốc mới theo quy trình; không tự từ chối, xuất hàng hoặc xóa ngoại lệ.

### Vì sao chọn thiết kế này?

1. **Ba trường sê ri theo nguồn** giúp kho tái kiểm tra được chênh lệch giữa hộp và hiện vật; một trường dùng chung sẽ làm mất căn cứ khi quét hộp lại.
2. **Tách lần nhận vật lý khỏi lần truyền sự kiện** để mạng chập chờn không tăng hàng đang giữ. Mã sự kiện xử lý gửi lại; liên kết hiện vật và phiếu nhận xử lý thao tác lặp có mã mới.
3. **Tách trạng thái hàng, quyết định trả và tiền** vì mỗi lớp cần chứng cứ và quyền khác nhau. Kho bảo quản được hàng ngay nhưng chưa có quyền đưa vào tồn bán được hay hoàn tiền.
4. **Giữ riêng hồ sơ COD và phạm vi một sản phẩm** để khoản nhân viên giao nhận chưa nộp khớp không biến thành nợ khách, đồng thời không tác động `U-02` ngoài RMA.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Quét hộp `K8-4812` rồi kết luận sản phẩm đúng | Nhầm vật mang mã với hiện vật cần xác minh; bỏ sót sản phẩm `K8-4831` | Sai: một trường sê ri khớp là thông qua → Đúng: lưu riêng ba nguồn, dùng quan sát trên sản phẩm để đối chiếu và giữ ảnh |
| Nhận kiện xong đưa ngay vào tồn bán được hoặc tự duyệt trả | Gộp bàn giao vật lý, quyết định thương mại và kiểm tra chất lượng; hàng chưa xác minh có thể bị xuất lại | Ghi tăng lượng bảo quản một, giữ `GIU-R15`, chấp nhận trả 0 và tăng tồn bán được 0 cho đến khi có quyết định/phân loại phù hợp |
| Gửi lại `EV-101` làm tăng lượng lên hai | Đếm thông điệp thay vì lần nhận, khiến tồn và trách nhiệm kho sai | Trả lại kết quả cũ cho cùng mã sự kiện; nếu mã mới nhưng cùng hiện vật/phiếu nhận, rà soát trùng hành động trước khi cộng lượng |
| Dùng sự kiện đến sau làm trạng thái cuối cùng | Trộn thời điểm thực tế với thời điểm đồng bộ; phiếu nhận muộn có thể xóa kết quả kiểm tra | Giữ cả hai thời điểm, ghép theo mã kiện/lần nhận và kiểm tra tiền đề; không lùi trạng thái kiểm tra khi nhận `EV-101` muộn |
| Sửa sê ri hàng đi thành `K8-4831` để hết cảnh báo | Làm mất dấu vết và có thể che lỗi ở công đoạn chưa xác định | Giữ dữ liệu gốc; chỉ tạo điều chỉnh trước/sau khi có chứng cứ, đề xuất quản lý kho và phê duyệt kiểm soát tồn |
| Từ chối ngay vì cho rằng khách tráo sản phẩm | Ảnh đóng gói và nhãn kiện không chứng minh toàn bộ chuỗi bàn giao; kết luận vượt chứng cứ | Ghi trung lập “sản phẩm khác hồ sơ hàng đi, nguyên nhân chưa xác định”; phân công xác minh, giữ riêng và hẹn rà soát |
| Hoàn cả đơn hoặc trừ 10.000 đồng vào tiền của khách | Nhầm phạm vi RMA và nhầm lệch nộp COD với tiền khách chưa trả | Chỉ xét `U-01`, đề nghị 1.200.000 đồng; giữ lệch 10.000 đồng ở đối soát riêng, kiểm tra thẩm quyền và chống lặp lệnh hoàn |

## Bài thực hành

Dừng ở đây để tự làm trước khi đọc phần đối chiếu. Chỉ dùng dữ kiện trong bài; không giả định đã có bằng chứng khách đổi sản phẩm hoặc kho xuất nhầm.

Năm bài dưới đây dùng chung hồ sơ tự chứa ở mục 2 nhưng có thể giải độc lập, không cần kết quả bài trước. Những nhánh có chứng cứ mới trong bài 4–5 là giả định kiểm thử, không được cộng vào dữ kiện ban đầu; không bắt buộc dùng các mã nhân sự minh họa của sản phẩm mẫu.

### Bài 1. Dựng chuỗi truy vết

Tạo một bảng liên kết từ `DH-2710` đến `U-01`, kiện đi, vận đơn đi, lần giao thành công, yêu cầu trả, kiện trả và hiện vật kho đang giữ. Chỉ ra:

1. Sê ri nào thuộc hồ sơ dự kiến, bao bì, sản phẩm thực nhận.
2. Điểm bàn giao nào xác nhận được mã kiện nhưng chưa xác nhận được sê ri sản phẩm.
3. Phần nào của đơn không chịu tác động bởi yêu cầu trả lần này.

### Bài 2. Chốt trạng thái tại 09:21 ngày 14/06

Sau khi tất cả các sự kiện trong bảng đã tới hệ thống, ghi trạng thái của vận đơn trả, hồ sơ trả, hiện vật, tồn có thể bán, hoàn tiền và đối soát COD. Tính số lượng đang giữ và số tiền chênh lệch. Giải thích cách xử lý hai bản gửi của `EV-101`.

### Bài 3. Lập phiếu ngoại lệ trung lập

Soạn nội dung phiếu đủ để một nhân viên ca sau tiếp tục làm mà không cần hỏi lại người nhận. Phiếu cần có người phụ trách, vị trí hiện vật, điều đã xác minh, khoảng trống chứng cứ và bước tiếp theo. Không ghi nguyên nhân chưa được chứng minh như một kết luận.

### Bài 4. Viết bảng quyết định

Xét độc lập năm nhánh đầu vào: (1) kiểm tra lại chứng minh lỗi nhập, sản phẩm thực tế khớp hồ sơ; (2) tem hộp khác nhưng sản phẩm được xác nhận đúng sê ri hàng đi; (3) có chứng cứ mới được người kiểm soát tồn phê duyệt chứng minh hồ sơ hàng đi ghi sai; (4) đúng tình huống ban đầu, chênh lệch chưa rõ nguyên nhân; (5) người phụ trách đổi trả đã ra quyết định hợp lệ không chấp nhận nhưng chưa có chỉ dẫn giao lại. Tạo bảng quyết định ít nhất năm nhánh. Mỗi nhánh ghi rõ hàng đi đâu, ai quyết định, chứng từ gì được bổ sung và hành động tài chính nào được phép hoặc còn bị chặn. Giữ lại trường hợp hộp khớp nhưng sản phẩm lệch của dữ kiện ban đầu, không suy rộng nhánh (2) thành tình huống này.

### Bài 5. Viết quy tắc và ca nghiệm thu

Viết tối thiểu tám ca, bao phủ:

- Nhận vật lý nhưng chưa chấp nhận trả.
- Đọc nhãn hộp khác đọc sê ri trên sản phẩm.
- Nhận trả một phần của đơn.
- Gửi lại cùng sự kiện và thao tác lặp với mã sự kiện mới.
- Sự kiện đến sai thứ tự, ngoại tuyến rồi đồng bộ.
- Người không có thẩm quyền cố chấp nhận hoặc giải phóng hàng.
- Chênh lệch COD không bị chuyển thành khoản khách còn nợ.
- Điều chỉnh hồ sơ hàng đi có phê duyệt và giữ lịch sử.

Mỗi ca nêu dữ kiện đầu vào, hành động, trạng thái mong đợi, tác động số lượng/tiền và chứng cứ cần lưu. Chưa có quyết định thì kết quả đúng có thể là tiếp tục giữ xác minh, không nhất thiết phải chọn chấp nhận hoặc từ chối.

## Đáp án gợi ý bài thực hành

<details>
<summary>Đáp án bài thực hành 1–5 và giải thích</summary>

### Đáp án bài 1. Chuỗi liên kết và kết luận ban đầu

Chuỗi đúng là:

```text
DH-2710 / U-01 / sê ri hồ sơ K8-4812
 → K-DI-01 / VD-DI-01 / lần giao 1 thành công
 → RMA-2710-01 / đề nghị trả 1 sản phẩm
 → K-TRA-01 / VD-TRA-01 / một lần nhận vật lý
 → hiện vật trả do kho quản lý / sê ri sản phẩm K8-4831
```

Sê ri nhãn hộp `K8-4812` là một quan sát riêng gắn với kiện trả, không thay thế dòng cuối. `U-02`, sê ri `K8-4813`, có lịch sử giao hai lần và không nằm trong yêu cầu trả. Không được hủy lần giao thành công của `U-02`, hoàn tiền cả đơn hoặc ghi nhận trả hai sản phẩm.

Lần quét trung chuyển, phiếu lấy hàng trả và bằng chứng giao hàng trong bài đều không trực tiếp xác nhận sê ri sản phẩm. Ảnh đóng gói hỗ trợ truy vết xuất kho; ảnh mở kiểm tra xác nhận hiện vật đang giữ. Hai điểm này chưa nối kín được nguyên nhân chênh lệch.

### Đáp án bài 2. Trạng thái và số liệu cần đạt

Tại 09:21:

- Kho đang giữ **một** sản phẩm ở `GIU-R15`. Một lần nhận vật lý được ghi nhận cho `K-TRA-01`.
- Vận đơn trả có bằng chứng đã bàn giao kiện cho kho. Hồ sơ đổi trả vẫn chờ quyết định vì lệch sê ri.
- Sê ri dự kiến vẫn `K8-4812`; sê ri quan sát trên sản phẩm vẫn `K8-4831`. Không có căn cứ sửa quan hệ hàng đi.
- Chấp nhận trả: **0 sản phẩm**. Tăng tồn có thể bán: **0**. Tăng nhóm hàng giữ xác minh: **1**.
- Tiền đề nghị hoàn: **1.200.000 đồng**. Tiền đã được phê duyệt/thực thi hoàn trong bài: **0 đồng**.
- Chênh lệch COD cần đối soát: **10.000 đồng**, không phải khoản tự động trừ khỏi tiền hoàn cho khách.
- Bản gửi lại `EV-101` chỉ bổ sung dấu vết lần truyền lại. Không tạo phiếu nhận thứ hai và không tăng hàng đang giữ lên hai.

`EV-103` đến trước `EV-101` không làm nội dung kiểm tra mất giá trị. Khi `EV-101` đồng bộ thành công, hệ thống liên kết cùng lần nhận đã được phiếu nhận ngoại tuyến chứng minh. Trạng thái tổng hợp tiếp tục là “đã nhận, giữ xác minh”, không lùi về “chờ nhận” hoặc tự tiến thành “đã chấp nhận trả”.

### Đáp án bài 3. Mẫu nội dung phiếu ngoại lệ

> **Ngoại lệ:** Lệch sê ri sản phẩm khi nhận trả `RMA-2710-01`.
>
> **Phạm vi:** Một sản phẩm SKU `KB-K8`, kiện `K-TRA-01`, vận đơn `VD-TRA-01`, tham chiếu hàng đi `U-01 / K-DI-01 / VD-DI-01`.
>
> **Ghi nhận:** Nhận một kiện lúc 08:55 ngày 14/06/2026 theo phiếu bàn giao ngoại tuyến. Nhãn hộp đọc `K8-4812`. Lúc 09:07, hai nhân viên kiểm tra xác nhận tem trên sản phẩm đọc `K8-4831`; ảnh `ANH-TRA-01` đã liên kết với phiên kiểm tra. Hồ sơ hàng đi đang ghi `K8-4812`.
>
> **Hiện trạng:** Một sản phẩm giữ tại `GIU-R15`; chưa chấp nhận trả, chưa đưa vào tồn bán được, chưa phê duyệt hoàn tiền hoặc cấp hàng đổi.
>
> **Chưa kết luận:** Chưa xác định nguyên nhân chênh lệch. Phiếu lấy trả và bằng chứng giao không ghi sê ri sản phẩm. Chưa có căn cứ quy trách nhiệm cho một bên.
>
> **Bàn giao xử lý:** Quản lý kho phụ trách tập hợp ảnh đóng gói, bản kê và nhật ký bàn giao; người phụ trách đổi trả tiếp nhận hồ sơ để yêu cầu chứng cứ cần thiết theo thẩm quyền và ra quyết định. Kiểm tra ban đầu phải được phân công trong ca hiện tại; nếu thiếu chứng cứ, ghi người chịu trách nhiệm và mốc rà soát tiếp trên hồ sơ.
>
> **Tiền:** Liên kết hồ sơ đối soát lệch COD 10.000 đồng của `VD-DI-01`, không coi là khoản khách thiếu. Mọi lệnh tiền thực hiện riêng sau quyết định và kiểm tra thanh toán.

Trong vận hành thật, phải điền danh tính người nhận, người kiểm tra, người phụ trách và mốc rà soát cụ thể vào biểu mẫu. Mẫu mô tả vai trò không thay cho việc phân công thực tế.

Với quy ước minh họa của sản phẩm mẫu, có thể điền `QL-KHO-01` tập hợp chứng cứ, `DT-01` phụ trách quyết định và mốc rà soát 15:00 ngày 14/06/2026. Cách viết trung lập giúp ca sau biết việc cần làm mà không biến một giả thuyết chưa được kiểm chứng thành căn cứ từ chối.

### Đáp án bài 4. Bảng quyết định theo các nhánh độc lập

| Nhánh đầu vào | Hàng hóa và quyền quyết định | Chứng từ phải bổ sung / giữ lại | Giới hạn tài chính |
|---|---|---|---|
| 1. Lỗi nhập hoặc lỗi đọc, sản phẩm thực tế khớp | Người kiểm tra xác nhận lại, người phụ trách đổi trả xét điều kiện; chuyển từ giữ xác minh sang chờ kiểm tra chất lượng khi đủ căn cứ | Giá trị cũ/mới, ảnh đọc lại, người xác nhận và lý do sửa quan sát | Chưa hoàn chỉ vì sửa xong sê ri; vẫn cần quyết định trả và lệnh tiền riêng |
| 2. Hộp khác, sản phẩm đúng sê ri hàng đi | Ghi ngoại lệ bao bì; xét điều kiện trả và chất lượng theo thẩm quyền, chưa đưa thẳng vào tồn bán được | Ảnh hộp/sản phẩm cùng phiên, kết quả định danh và quyết định đánh giá bao bì | Không tự phạt hoặc khấu trừ vì nhãn hộp; chỉ xử lý theo quyết định được duyệt |
| 3. Hồ sơ hàng đi sai, đã đủ chứng cứ và phê duyệt | Quản lý kho đề xuất, kiểm soát tồn phê duyệt điều chỉnh liên kết; người phụ trách đổi trả xét tiếp; hiện vật vẫn theo nhóm chất lượng phù hợp | Chứng cứ hàng thực giao, liên kết sê ri trước/sau, người duyệt và phiên bản hồ sơ gốc | Không tự sinh lệnh hoàn từ thao tác sửa dữ liệu; nếu trả được duyệt thì chỉ xét một sản phẩm 1.200.000 đồng và kiểm tra thanh toán |
| 4. Hộp khớp nhưng sản phẩm lệch, chưa rõ nguyên nhân | Giữ một hiện vật `K8-4831` ở `GIU-R15`; quản lý kho tập hợp chứng cứ, người phụ trách đổi trả chờ bổ sung và hẹn rà soát | `ANH-TRA-01`, ba giá trị sê ri, phiếu nhận, khoảng trống chứng cứ tại giao/lấy trả, người phụ trách và mốc xem lại | Phê duyệt hoàn 0, thực thi 0, không cấp hàng đổi; lệch COD 10.000 đồng theo dõi riêng |
| 5. Không chấp nhận, chưa có chỉ dẫn giao lại | Người phụ trách đổi trả có quyết định; kho tiếp tục bảo quản, chưa xuất hàng khi chưa có phương án và bên nhận hợp lệ | Quyết định có căn cứ, tình trạng hàng, vị trí giữ; bổ sung chỉ dẫn và phiếu bàn giao trước khi dịch chuyển | Không có lệnh hoàn tự động; mọi xử lý tiền khác phải có quyết định hợp lệ riêng |

Các nhánh không phải năm bước nối tiếp và không cộng số lượng giữa chúng. Nhánh 2 không áp dụng cho dữ kiện ban đầu vì ở đó chính sản phẩm, không phải chỉ bao bì, khác sê ri dự kiến. Không nhánh nào cho phép bỏ qua chất lượng chỉ vì đã giải quyết định danh.

### Đáp án bài 5. Bộ ca nghiệm thu tham khảo

Với các ca chưa có quyết định chấp nhận, dùng bất biến chung: kho giữ một hiện vật, chấp nhận trả 0, tăng tồn bán được 0, thực thi hoàn 0 và `U-02` không đổi. Mỗi ca bắt đầu lại từ tiền đề được nêu, không cộng dồn tác động từ ca trước. Bảng dưới ghi kết quả khác biệt cần kiểm chứng cùng các dấu vết trọng yếu.

| Ca | Khi thực hiện | Kết quả cần quan sát |
|---|---|---|
| 1. Nhận kiện trước kiểm tra | Nhân viên ghi nhận một kiện có mã RMA hợp lệ | Tăng lượng đang bảo quản một; không tăng tồn bán được, không phát sinh hoàn tiền; có chứng từ bàn giao |
| 2. Hộp khớp, sản phẩm lệch | Đọc hộp `K8-4812`, sau đó đọc sản phẩm `K8-4831` | Giữ hai quan sát theo nguồn; mở ngoại lệ, gắn vị trí giữ và ảnh; không kết luận khớp chỉ từ hộp |
| 3. Trả một phần | Xử lý `RMA-2710-01` của `U-01` | Phạm vi một sản phẩm; `U-02` giữ nguyên; số đề nghị hoàn không vượt 1.200.000 đồng theo dữ kiện bài |
| 4. Cùng sự kiện gửi lại | Nhận lần hai `EV-101` | Không thêm phiếu nhận, không cộng số lượng; kết quả nghiệp vụ và mã phiếu nhận nhất quán với lần đầu |
| 5. Thao tác lặp bằng mã mới | Quét lại cùng hiện vật trên cùng lần nhận bằng mã sự kiện khác | Kiểm tra quan hệ hiện vật/phiếu nhận; lưu lần quan sát, không tự tăng số lượng; yêu cầu xác minh nếu chưa phân biệt được lần nhận mới |
| 6. Kiểm tra đến trước nhận | `EV-103` đến trước `EV-101` | Giữ chứng cứ kiểm tra và cảnh báo thiếu liên kết nhận; sau đồng bộ chỉ có một lần nhận và một hiện vật giữ xác minh |
| 7. Mất mạng rồi gửi bù | Thiết bị gửi nhận vật lý 08:55 vào 09:18 | Lưu cả hai thời điểm, người nhận và phiếu ngoại tuyến; không biến 09:18 thành thời điểm bàn giao thực tế; có xác nhận đồng bộ |
| 8. Nhãn hộp được quét lại sau kiểm tra | Gửi thêm quan sát hộp `K8-4812` | Không ghi đè sê ri sản phẩm `K8-4831`, không tự đóng ngoại lệ và không thay đổi số lượng |
| 9. Thiếu thẩm quyền | Người nhận kho chọn chấp nhận trả hoặc xuất khỏi vị trí giữ | Từ chối hành động, lưu dấu vết; không đổi trạng thái, không tạo lệnh tiền hay phiếu xuất |
| 10. Lệch COD | Mở yêu cầu hoàn khi bảng kê có thu 1.200.000 và phân bổ về 1.190.000 đồng | Hiển thị ngoại lệ 10.000 đồng riêng; không ghi khách còn nợ, không tự trừ vào đề nghị hoàn; lệnh tiền vẫn cần các điều kiện phê duyệt |
| 11. Hồ sơ hàng đi được chứng minh sai | Bổ sung chứng cứ được phê duyệt rằng hàng thực giao là `K8-4831` | Tạo điều chỉnh liên kết có người duyệt và dữ liệu trước/sau; giữ hồ sơ gốc; chuyển sang xét điều kiện trả, không tự nhập hàng lỗi vào tồn bán được |
| 12. Chưa đủ chứng cứ hết ca | Người phụ trách chưa kết luận được nguyên nhân | Giữ riêng và chuyển chờ bổ sung có người/mốc rà soát; không tự từ chối, không hoàn tiền, không giải phóng hàng |
| 13. Chấp nhận trả về sau | Có quyết định hợp lệ cho một sản phẩm và đủ kiểm tra thanh toán | Chỉ tác động đúng phạm vi được duyệt; hàng chuyển theo phân loại chất lượng; lệnh hoàn có mã riêng và không thực thi hai lần khi gửi lại |
| 14. Không chấp nhận về sau | Có quyết định hợp lệ nhưng chưa có chỉ dẫn giao lại | Hàng vẫn được bảo quản; chưa tự phát sinh vận đơn gửi lại, chưa coi đã kết thúc trách nhiệm kho |

Ở ca 11 và 13, kết quả là giả định kiểm thử với chứng cứ mới được cung cấp đầy đủ. Không được dùng các ca này để sửa kết luận của dữ kiện ban đầu: hiện tại vẫn chưa biết nguyên nhân chênh lệch và chưa có quyết định chấp nhận.

Khi chuyển bảng này thành ca Given–When–Then để nghiệm thu, dùng ảnh chụp trạng thái trước/sau để kiểm số lượng và tiền. Ca 4–8 phải lưu mã sự kiện, mã hành động/lần nhận, hai thời điểm, phiếu nhận liên kết và kết quả xử lý từng lần truyền; ca 9 lưu người yêu cầu và kết quả từ chối quyền; ca 10 lưu bảng kê/chứng từ phân bổ; ca 11–14 lưu quyết định, người duyệt và mọi bàn giao tiếp theo. Các ca chấp nhận về sau chỉ thay đổi lượng/tài chính trong phạm vi quyết định, không mặc định hoàn ngay 1.200.000 đồng nếu chưa đủ điều kiện thực thi.

Vì chuyển trạng thái dựa trên chứng cứ và thẩm quyền chứ không dựa trên thông điệp đến cuối, cùng một tập sự kiện hợp lệ phải cho cùng kết quả nghiệp vụ, bất kể gửi lại hay nhận sai thứ tự. Dấu vết lần truyền vẫn khác nhau và phải được giữ để điều tra.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một SKU trùng và nhãn hộp đúng vẫn chưa chứng minh đúng đơn vị hàng khách đã nhận?
2. Ảnh đóng gói nhìn rõ sê ri có đủ để quy trách nhiệm cho khách khi hàng trả lệch sê ri không? Vì sao?
3. Vì sao giải quyết xong định danh vẫn chưa đủ để chuyển bàn phím lỗi vào tồn có thể bán?
4. “Chờ bổ sung” khác “không chấp nhận” ở điều kiện ra quyết định và trách nhiệm bảo quản thế nào?
5. Nếu tiền COD đã đối soát đủ, điều đó có tự động cho phép chấp nhận trả hàng không?
6. Vì sao một sê ri không nên là khóa duy nhất để chống nhận trùng hiện vật?

<details>
<summary>Đáp án câu hỏi tự kiểm tra 1–6 và giải thích</summary>

1. **SKU định danh loại hàng, không định danh từng sản phẩm; nhãn hộp chỉ định danh quan sát trên bao bì.** Cần đối chiếu sê ri trực tiếp trên hiện vật và liên kết chứng cứ tới lần giao liên quan; cùng SKU hoặc đúng hộp chưa nối kín được chuỗi này.
2. **Không.** Ảnh hỗ trợ xác nhận sê ri hiện diện trong phiên đóng gói, không chứng minh mọi bước sau đó không thay đổi. Khi thiếu quan sát ở điểm giao và lấy trả, nguyên nhân phải tiếp tục xác minh chứ không quy lỗi tự động.
3. **Định danh và chất lượng là hai điều kiện khác nhau.** Hàng đúng sê ri vẫn có thể lỗi phím, nên cần kiểm tra chất lượng và quyết định phân loại tồn trước khi cho phép xuất bán lại.
4. **Chờ bổ sung là chưa đủ căn cứ để ra quyết định cuối; không chấp nhận là đã có quyết định hợp lệ với căn cứ và người có thẩm quyền.** Cả hai chưa tự kết thúc trách nhiệm bảo quản: kho chỉ chuyển giao khi có phương án được duyệt, chứng từ và bên nhận.
5. **Không.** Đối soát COD giải quyết việc tiền thu đã được chuyển đủ, còn chấp nhận trả phụ thuộc định danh, điều kiện trả và người quyết định. Lệnh hoàn cũng phải kiểm tra thanh toán, số đã hoàn và phạm vi được duyệt riêng.
6. **Sê ri có thể chưa đọc được, ghi sai hoặc được quan sát nhiều lần hợp lệ.** Cần kết hợp mã sự kiện để nhận biết gửi lại và mã hành động/hiện vật/phiếu nhận để nhận biết thao tác lặp; chỉ tăng lượng khi xác nhận một lần nhận vật lý mới.

</details>

## Checklist nghiệm thu

Đóng cảnh báo trên màn hình chưa đủ để kết thúc công việc. Đặc tả cần buộc người xử lý xác nhận:

- [ ] **Hiện vật:** Xác định được sản phẩm, sê ri quan sát, vị trí và người chịu trách nhiệm; mọi dịch chuyển khỏi vị trí giữ có chứng từ và bên nhận.
- [ ] **Định danh:** Giữ ba giá trị sê ri theo nguồn; có kết luận đối chiếu hoặc quyết định xử lý khi không thể xác định, kèm người có thẩm quyền; không “làm sạch” bằng ghi đè.
- [ ] **Phạm vi:** Quyết định chỉ áp dụng cho một sản phẩm thuộc hồ sơ; `U-02` và lịch sử các lần giao không bị thay đổi ngoài phạm vi.
- [ ] **Tồn kho:** Hàng ở đúng nhóm giữ, nhóm tồn hoặc bên nhận theo quyết định; hàng lỗi chưa vào tồn bán được chỉ vì đã giải quyết sê ri.
- [ ] **Tiền:** Xác định riêng hoàn tiền, đổi hàng hoặc không thực hiện; lệnh tiền có kết quả hoặc hồ sơ tiếp nhận theo dõi với người chịu trách nhiệm; chưa thực thi không hiển thị “đã hoàn tiền”.
- [ ] **Đối soát:** Liên kết hồ sơ COD lệch 10.000 đồng và người xử lý riêng; đóng ngoại lệ sê ri không tự đóng chênh lệch tiền, thu đủ COD không tự đóng ngoại lệ hàng hóa.
- [ ] **Dấu vết:** Bảo toàn sự kiện gốc, lần truyền lại, ảnh, chứng từ và lịch sử phê duyệt để ca sau dựng lại được quá trình.
- [ ] **Quét trùng:** Kiểm thử cùng `EV-101` gửi lại và thao tác lặp có mã mới; lượng đang giữ vẫn là một khi không có lần nhận vật lý mới.
- [ ] **Ngoại tuyến/sai thứ tự:** Kiểm thử `EV-103` tới trước `EV-101`; giữ hai thời điểm và phiếu ngoại tuyến, ghép đúng lần nhận, không lùi kết quả kiểm tra hoặc tự duyệt trả.
- [ ] **Quyền và bàn giao:** Người nhận kho không tự sửa định danh/duyệt trả/giải phóng hàng; hồ sơ còn mở có người, việc và mốc rà soát; ảnh chia sẻ chỉ chứa dữ liệu cần thiết, chỉ người xử lý được truy cập.

Checklist này dùng để nghiệm thu đặc tả và điều kiện đóng hồ sơ. Nếu mục kết luận hoặc lệnh xử lý chưa đạt, hồ sơ phải còn mở hoặc được bàn giao theo quy tắc được duyệt; không đánh dấu đạt chỉ vì đã ghi nhận việc chưa xong.

## Tổng kết

Điểm cốt lõi của bài là kiểm soát được sự khác nhau giữa **đã nhận hàng**, **đã xác định đúng hàng**, **đã chấp nhận trả**, **được phép sử dụng lại hàng** và **đã xử lý tiền**. Khi năm việc này được phân định rõ, một sê ri chênh lệch sẽ trở thành ngoại lệ có thể truy vết và xử lý, thay vì kéo theo sửa sai tồn kho, lịch sử giao nhận và tiền thu hộ.

## Tài liệu tham khảo

- [GS1 — General Specifications](https://www.gs1.org/): Tra cứu bộ đặc tả chung, phần mã định danh ứng dụng AI (01) cho GTIN và AI (21) cho số sê ri để phân biệt loại hàng và đơn vị hàng có sê ri; truy cập mục Standards từ trang chính thức.
- [GS1 — EPCIS and Core Business Vocabulary](https://www.gs1.org/standards/epcis): Tra cứu mô hình sự kiện truy vết, ngữ cảnh công đoạn/vị trí và cách biểu diễn hiệu chỉnh sự kiện mà vẫn giữ dấu vết. Đây là nguồn tham khảo cho yêu cầu lưu sự kiện, không bắt buộc doanh nghiệp phải triển khai EPCIS.
- [GS1 — Global Traceability Standard](https://www.gs1.org/): Tra cứu tiêu chuẩn truy xuất nguồn gốc toàn cầu, các sự kiện theo dõi trọng yếu và dữ liệu cần ghi qua bàn giao; tìm theo tên tiêu chuẩn trong mục Standards của trang chính thức.

Các nguồn trên hỗ trợ thiết kế định danh và truy vết, không quy định số tiền hoàn, quyền quyết định hay thời hạn rà soát giả định trong bài. Những nội dung đó phải được doanh nghiệp xác lập bằng chính sách và phân quyền áp dụng cho quy trình thực tế.
