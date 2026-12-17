# Nhận thừa, nhận thiếu và nhận hàng ngoài danh sách dự kiến

> Sáu kiện có mặt tại cửa nhận không chứng minh đã nhận đủ sáu kiện trong bảng kê: có thể thiếu một kiện dự kiến và xuất hiện một kiện của chuyến khác. Phải đối chiếu danh tính, phạm vi hàng và mức kiểm trước khi kết luận; nhận giữ vật lý, chấp nhận nhập hàng và cho phép sử dụng tồn là những kết quả khác nhau.

## Mục tiêu học tập

- Phân loại thiếu kiện, thừa lượng, sai lô và vật thể ngoài danh sách bằng đúng tập mã, đơn vị và phiên bản được đối chiếu.
- Lập bảng nhận giữ và bảng lượng riêng để giải thích phần khớp, phần vượt chờ duyệt và nghĩa vụ chưa giao mà không bù trừ sai cấp.
- Thiết kế hồ sơ xử lý có chủ công việc, thẩm quyền, bằng chứng và điều kiện kết thúc cho từng sai lệch.
- Kiểm chứng tác động của bảng kê bổ sung, nhãn thay và chứng từ ngoại tuyến lên kết quả nhận tại các mốc dữ liệu khác nhau.
- Đối chiếu POD, khoản thu và bảng kê nộp COD độc lập với quyết định nhận kho; phát hiện bản gửi lại và chênh nộp đúng phạm vi.

Bài học tập trung vào quyết định nghiệp vụ tại kho: phần nào đã được xác nhận, phần nào chưa khớp, ai đang giữ và ai phải xử lý tiếp. Các mã, thời điểm, lượng và quy tắc trong ví dụ là dữ liệu giả định của một dịch vụ học tập. Không lấy cách xử lý của ví dụ làm quy định mặc định cho mọi kho, hợp đồng hoặc phần mềm.

## 1. Xác định đang nhận đối tượng gì và để làm gì

Một chuyến xe có thể đưa đến cùng cửa kho cả hàng để lưu kho lẫn kiện chỉ đi qua để chuyển tiếp. Cần xác định mục đích tiếp nhận trước khi chọn đơn vị đếm và bằng chứng nghiệm thu.

| Đối tượng | Ý nghĩa trong đối chiếu | Không được suy ra chỉ từ một kết quả của đối tượng này |
| --- | --- | --- |
| Đơn hàng hoặc yêu cầu cung ứng | Phạm vi nhu cầu thương mại, dòng hàng, lượng cần đáp ứng | Mọi kiện của đơn đã đến; mọi lượng đã đủ điều kiện sử dụng |
| Kiện hàng | Vật thể riêng đang được xuất trình, kiểm và bàn giao | Nội dung bên trong đã được mở kiểm hoặc đúng toàn bộ khai báo |
| Vận đơn | Phạm vi dịch vụ vận chuyển liên kết với một hay nhiều kiện | Tất cả kiện cùng đến một lúc hoặc cùng kết quả nhận |
| Lần bàn giao vào kho | Giao dịch giữa bên giao và bên nhận, có tập hàng và mốc hiệu lực | Một lần bàn giao đủ đại diện cho mọi lần bổ sung sau đó |
| Dòng sản phẩm, lô, số sê ri | Nội dung cần kiểm tại mức dịch vụ cho phép | Nhận đủ số thùng là đủ lượng của từng lô hoặc từng cá thể |
| Lần giao cho người nhận cuối | Công việc giao sau đó, có kết quả và POD riêng | Kho đã nhận kiện thì khách cuối đã nhận hoặc COD đã được thu |

Với **hàng để lưu kho**, có thể phải đối chiếu lượng theo sản phẩm, lô, sê ri và đơn vị tính, sau đó xét quyền sử dụng tồn. Với **kiện chuyển tiếp**, kết quả thường cần chỉ rõ từng kiện đã nhận giữ, vị trí và hướng xử lý; không tự mở kiện hoặc cộng nội dung khai báo vào tồn bán.

Một kho được quyền đếm nội dung của lô A không có nghĩa cũng được mở kiện của vận đơn B. Hồ sơ phải thể hiện mức kiểm thực tế: kiểm vỏ và mã, kiểm đơn vị chứa, kiểm toàn bộ nội dung hay kiểm một phần được chỉ định. Các mức này không thay thế nhau.

## 2. Tách danh sách dự kiến, hàng xuất trình và hàng được chấp nhận

Trước khi ghi “thừa” hoặc “thiếu”, cần cố định ba phạm vi chính:

- **Dự kiến:** hàng thuộc một phiên bản thông báo, đơn nhập hoặc bảng kê đã xác định.
- **Xuất trình thực tế:** vật thể hoặc nội dung được nhìn thấy, đếm hay kiểm tại mốc đang xét.
- **Chấp nhận:** phần đã được bên có quyền xác nhận theo điều kiện dịch vụ và bằng chứng tương ứng.

Trong đó, **xuất trình chưa chắc đã chấp nhận**. Kho có thể đang giữ một kiện chờ xác minh mà chưa chấp nhận nhập theo đơn của khách. Ngược lại, một kiện đã được chấp nhận nhận giữ nhưng lượng sản phẩm bên trong vẫn chờ kiểm và chưa được dùng cho xuất hàng.

### So sánh tập mã kiện thay vì chỉ so hai tổng số

Giả sử `E` là tập mã kiện dự kiến của đúng phiên bản; `O` là tập kiện đã được nhận diện thực tế; `R` là tập kiện được chấp nhận bàn giao. Khi danh tính đã được xác minh:

```text
Dự kiến nhưng chưa xuất trình: E \ O
Có mặt nhưng ngoài dự kiến:    O \ E
Đúng dự kiến và đã chấp nhận:  E ∩ R
Đã xuất trình nhưng chưa được chấp nhận: O \ R
```

`E \ O` khác với `E \ R`. Trường hợp thứ hai còn có thể chứa kiện đã thấy nhưng bị từ chối hoặc đang chờ quyết định. Vì vậy không được gọi tất cả phần chưa chấp nhận là “hàng chưa đến”.

Các mã chưa phân giải được phải nằm trong nhóm **chưa xác định danh tính**, không ép vào `O` bằng cách đoán mã gần giống. Nếu một mã nhãn thay thế đã được chứng minh thuộc cùng kiện, hai mã là hai cách tham chiếu một vật thể, không phải hai kiện.

Ví dụ, dự kiến `{A, B, C}`, thực tế `{A, B, X}`. Hai tổng đều bằng ba nhưng có **C chưa xuất trình** và **X ngoài danh sách**. Kết luận “nhận đủ vì đủ ba kiện” làm mất cả hai công việc cần xử lý.

### Giữ hai thời điểm cho hai câu hỏi khác nhau

- Mốc sự việc và bằng chứng chấp nhận cho biết lúc nào việc bàn giao thực sự xảy ra.
- Mốc hệ thống nhận hoặc xác minh dữ liệu cho biết tại thời điểm báo cáo có thể kết luận đến đâu.

Một biên bản ký ngoại tuyến lúc 09:20 được kiểm nhận vào hệ thống lúc 10:10 không tạo ra hai lần nhận. Báo cáo chốt 09:50 có thể chưa đủ căn cứ xác nhận bàn giao; báo cáo hồi cứu sau 10:10 có thể ghi nhận mốc thực nhận 09:20, đồng thời giữ việc trước đó hệ thống chưa biết. Không sửa im lặng ảnh báo cáo cũ thành như đã biết từ đầu.

## 3. Phân loại sai lệch theo đúng cấp, không bù trừ cho đẹp số

| Dạng sai lệch | Ví dụ | Quyết định cần tách rõ |
| --- | --- | --- |
| Thiếu kiện trong tập dự kiến | Bảng kê có K3 nhưng chưa xuất trình K3 | Chưa giao lên xe, còn trên xe, ở cửa khác hay chưa rõ? Có bằng chứng nào để kết luận? |
| Thừa lượng trong một dòng đã biết | K1 kê 10 cuốn, được phép mở kiểm và đếm 12 cuốn | Chấp nhận 10 và giữ hai chờ duyệt, chấp nhận bổ sung hay trả phần thừa theo quy trình? |
| Thiếu lượng trong kiện đã nhận | K2 có mặt nhưng chỉ có tám cuốn thay vì 10 | Nhận giữ kiện vẫn có thể hợp lệ; lượng thiếu phải có hồ sơ riêng |
| Hàng ngoài danh sách | X1 chưa thuộc đơn nhập/bảng kê đang xét | Đúng kho, đúng chủ hàng, đúng chuyến và đủ quyền nhận không? |
| Khác lô hoặc khác sê ri | Đủ 10 chiếc nhưng không thuộc lô/cá thể dự kiến | Phù hợp điều kiện thay thế được chấp nhận hay phải chờ xử lý? |
| Thừa do đếm trùng | Một kiện quét hai lần hoặc có hai nhãn đang cùng được đọc | Giữ lịch sử quan sát, chỉ tính một vật thể và một kết quả bàn giao hợp lệ |
| Sai đơn vị hoặc cấp bao gói | So năm thùng với năm chiếc | Chuẩn hóa đơn vị/cấp kiểm trước khi tính chênh lệch |
| Cùng lượng nhưng sai tình trạng | Đủ kiện, có kiện móp hoặc niêm phong không khớp | Tách lượng đã nhận với tình trạng, mức kiểm và bảo lưu |

**Không bù thiếu lô này bằng thừa lô khác.** Nếu dự kiến lô L1 là 20 cuốn và lô L2 là 10 cuốn, thực tế L1 có 22 còn L2 có tám, tổng vẫn là 30. Kết quả đúng là thừa hai cuốn L1 và thiếu hai cuốn L2, không phải “khớp 30/30”. Mỗi sai lệch có thể gắn với mục đích sử dụng hoặc đơn của khách khác nhau.

Cũng không bù số kiện với khối lượng. Đủ 100 kg chưa chứng minh đủ mã kiện; một kiện nặng hơn không thay thế một kiện chưa tìm thấy. Mọi phép so phải cùng đối tượng, đơn vị, tình trạng bao bì và phạm vi kiểm.

### Dung sai là quyền xử lý theo cấu hình, không phải quyền sửa dữ kiện

Nếu có dung sai, phải biết nó áp dụng cho trường nào, tính trên cơ sở nào, theo chiều thừa hay thiếu, do ai phê duyệt và còn hiệu lực không. Cấu hình chấp nhận giao thừa hai phần trăm không cho phép nhân viên đổi số đếm thực tế, tự nhận hàng của chủ khác hoặc bỏ qua điều kiện an toàn.

Bài học không giả định một mức dung sai phổ quát. Khi chưa có quy tắc áp dụng rõ, giữ số đo gốc, ghi chênh lệch và chuyển đúng người quyết định. Ngay cả khi được tự động chấp nhận một sai lệch nhỏ, hồ sơ vẫn phải truy được số dự kiến, số thực tế, căn cứ và phạm vi được chấp nhận.

## 4. Tổ chức luồng nhận có điểm dừng và người xử lý

```mermaid
flowchart TD
    A["Chốt phạm vi và phiên bản dự kiến"] --> B["Nhận thông tin chuyến và bên giao"]
    B --> C["Nhận diện từng vật thể xuất trình"]
    C --> D["Kiểm mã, đơn vị và mức kiểm được phép"]
    D --> E["Đối chiếu đúng kiện, dòng hàng, lô hoặc sê ri"]
    E --> F{"Khớp phạm vi và điều kiện?"}
    F -->|Có| G["Xác nhận phần chấp nhận và nhận giữ"]
    F -->|Chưa| H["Ghi sai lệch, vị trí và bên đang giữ"]
    H --> I["Giao chủ hồ sơ cùng yêu cầu chứng cứ"]
    I --> J{"Có quyết định đủ căn cứ?"}
    J -->|Chưa| H
    J -->|Có| K["Nhận bổ sung, giữ chờ hoặc bàn giao trả đúng phạm vi"]
    K --> L["Cập nhật quyền, vị trí và hướng xử lý theo kết quả"]
    G --> L
    L --> M["Đối chiếu kết quả với bên giao và phần còn mở"]
```

Luồng trên không yêu cầu mọi kiện phải chờ nhau. Nếu dịch vụ cho phép, phần đã đủ căn cứ có thể đi tiếp trong khi phần chưa khớp có hồ sơ độc lập. Điều kiện là phân tách được vật thể, chứng từ, vị trí và trách nhiệm; không để việc cho đi tiếp làm mất bằng chứng cần kiểm cho phần còn lại.

Nếu hàng chưa rõ loại hoặc có dấu hiệu không an toàn, dừng luồng thông thường và chuyển người chuyên trách theo quy trình được duyệt. Không tự mở, thử hoặc xử lý vật liệu chưa xác định để hoàn thành chỉ tiêu nhận hàng. Các ví dụ dưới đây chỉ dùng hàng thông thường không nguy hiểm.

### Bảng quyết định tối thiểu

| Tình huống tại nhận | Kết quả được phép ghi khi đủ căn cứ | Điều chưa được phép làm |
| --- | --- | --- |
| Đúng dự kiến, kiểm đúng phạm vi, bên nhận chấp nhận | Nhận đúng tập kiện hoặc lượng đã xác nhận | Tự ghi đủ những phần không được kiểm |
| Dự kiến nhưng chưa thấy | Chưa xuất trình tại mốc chốt; mở công việc xác minh | Kết luận ngay mất hàng hoặc tự đánh dấu đã nhận |
| Đã thấy nhưng chưa xác định mã/chủ | Giữ hồ sơ vật thể chưa phân giải, vị trí và người giữ | Mượn một mã đang thiếu để làm khớp bảng kê |
| Đúng mặt hàng, lượng vượt phần được chấp thuận | Ghi số đếm thật và phần vượt; xử lý theo quyền được giao | Sửa lượng dự kiến hoặc đưa toàn bộ vào tồn khả dụng để tránh chờ |
| Ngoài danh sách nhưng có bổ sung đã duyệt | Nhận theo hồ sơ bổ sung liên kết, giữ bản gốc | Chèn ngầm vào bản kê đã có chữ ký |
| Ngoài danh sách, đúng nhận dạng nhưng sai nơi đến | Ghi giữ tạm hoặc bàn giao trả/chuyển có căn cứ | Cộng thành nhận thừa của đơn hiện tại hoặc tự đổi địa điểm đích |
| Bên giao và bên nhận chưa thống nhất | Ghi riêng phát biểu, căn cứ và phạm vi tranh chấp | Cho một bên sửa lời xác nhận của bên kia |
| Nhận đủ mã kiện nhưng có bất thường | Nhận có bảo lưu theo quyết định, nêu phần kiểm được | Dùng số lượng đủ để kết luận nội dung hoặc chất lượng đều đạt |

## 5. Hồ sơ sai lệch phải đủ để quyết định và theo dõi đến cuối

Một dòng “thừa một, thiếu một” không giúp người ca sau tiếp tục công việc. Hồ sơ cần nối được dữ kiện với hành động:

| Nhóm thông tin | Nội dung cần có |
| --- | --- |
| Phạm vi gốc | Mã đơn nhập/yêu cầu, vận đơn, phiên bản bảng kê, các mã kiện hoặc dòng hàng đang xét |
| Nhận diện thực tế | Mã đã đọc, mã gốc chưa chuẩn hóa, ánh xạ nhãn nếu có; mô tả vật thể chưa xác định |
| Kết quả kiểm | Lượng dự kiến, xuất trình, kiểm được, chấp nhận; đơn vị, lô/sê ri, mức kiểm và tình trạng |
| Bằng chứng | Biên bản, ảnh gắn đúng kiện, tệp nguồn, kết quả đếm/cân; ai thực hiện và thời điểm |
| Hai phía bàn giao | Bên giao khai gì, bên nhận chấp nhận gì, bảo lưu gì, người có quyền của từng bên |
| Nhận giữ | Vị trí thật, người/bộ phận giữ, mốc nhận giữ, việc được phép và bị chặn |
| Xử lý | Chủ hồ sơ, người quyết định, yêu cầu bổ sung, hạn xử lý hoặc điều kiện chuyển cấp |
| Quyết định và hậu quả | Nhận bổ sung, sửa liên kết, bàn giao trả hoặc tiếp tục chờ; phần tồn/hướng đi bị ảnh hưởng |
| Lịch sử | Bản trước/sau, lý do sửa, liên kết quyết định, thời điểm hiệu lực và thời điểm hệ thống biết |

Ảnh chỉ hữu ích nếu biết nó đang mô tả kiện nào và được chụp trong bối cảnh nào. Ảnh một chồng thùng không tự chứng minh mã ở lớp khuất hoặc nội dung bên trong. Chữ ký chung cũng không thể thay thế bảng kết quả từng phần mà hai bên thực sự đã xác nhận.

### Phân quyền theo quyết định, không chỉ theo chức danh

Trong dịch vụ giả định có thể phân công:

- Nhân viên tiếp nhận ghi quan sát, đếm trong mức được phép và đề nghị kết quả.
- Trưởng ca xác nhận nhận giữ, khu vực chờ và luồng xử lý được phép theo cấu hình.
- Chủ hàng hoặc bộ phận được chủ hàng ủy quyền quyết định nhận lượng bổ sung ngoài nhu cầu đã chốt.
- Bộ phận mua hàng/đơn nhập xử lý thay đổi nhu cầu, chứng từ và phần chưa giao; không giả định kho có quyền sửa mọi cam kết thương mại.
- Điều phối vận chuyển cùng bên giao xác minh kiện chưa xuất trình hoặc bàn giao trả/chuyển đúng đích.
- Bộ phận đối soát tiền xử lý chứng từ thu/nộp; không lấy quyết định về lượng hàng để sửa tiền đã thực thu.

Đây là ví dụ phân vai, không phải mô hình bắt buộc. Điều cần nghiệm thu là mỗi quyết định có người đủ quyền, đúng phạm vi và có chứng cứ; một hồ sơ không bị mất chủ khi đổi ca hoặc chờ đối tác.

## 6. Kiểm soát quét trùng, dữ liệu muộn và sai phiên bản

### Quét lại có thể là quan sát mới, không phải nhận thêm

Cần tách ít nhất ba việc:

1. Cùng sự kiện bị gửi lại: một bản nhận dữ liệu bổ sung, không cộng hàng lần nữa.
2. Cùng kiện được quét ở hai thao tác khác nhau: giữ hai quan sát, nhưng chỉ có một kiện trong tập của lần bàn giao.
3. Hai vật thể cùng mang một mã: đây là xung đột nhận diện, không được tự gộp để che khuất vật thể thứ hai.

Điểm nhận phải biết đang xử lý trường hợp nào. Chỉ kiểm trùng chuỗi mã là chưa đủ để kết luận hai thùng là một; chỉ đếm mọi dòng quét lại càng không đủ để kết luận có thêm hàng.

### Phiên bản mới không được viết lại biên bản cũ

Nếu bảng kê V2 thêm kiện X sau khi V1 đã được ký, cần xác định V2 là sửa kế hoạch tương lai, bổ sung một lần giao khác hay sửa sai của dữ liệu trước. Không tự thay phạm vi chữ ký V1 thành V2. Hồ sơ bổ sung phải chỉ ra mốc áp dụng, ai duyệt và lúc nào X thực sự được bàn giao.

Nếu mã B2-R được xác minh là nhãn thay thế của B2, ánh xạ cần giữ được mã gốc và hiệu lực. Một bản quét B2-R đến muộn không tạo ra “kiện thừa”; cũng không dùng mọi mã gần giống để tự nhận đúng kiện đang thiếu.

### Khi chưa thể kết luận, chặn đúng phần việc

Có thể biết chắc X đang ở khu chờ Q2 nhưng chưa biết có được nhập theo đơn không. Khi đó ghi nhận vị trí/nhận giữ có căn cứ, chặn quyền sử dụng hoặc chuyển tiếp chưa được phép và duy trì công việc xác minh. Không chuyển tất cả về một nhãn mơ hồ “lỗi nhập” khiến không biết hàng thật đang nằm ở đâu.

Thiết bị mất mạng không phải lý do tự khẳng định “chưa ai nhận”. Quy trình cần có căn cứ kiểm tra ngoài hiện trường, hồ sơ ngoại tuyến được phép và mốc xác minh khi kết nối lại. Nếu không đủ điều kiện xác nhận, người phụ trách phải đưa ra biện pháp tạm phù hợp; không tự tạo thêm lần nhập chỉ vì chưa thấy phản hồi.

## 7. Ví dụ hoàn chỉnh: tổng kiện bằng nhau nhưng vẫn vừa thiếu vừa ngoài danh sách

### 7.1. Dữ kiện và quy tắc đã chốt

Kho `WH-N` nhận chuyến `CX-90` theo bảng kê `BK-90-V1`. Có hai phạm vi dịch vụ độc lập trên cùng xe:

| Phạm vi | Kiện dự kiến | Mục đích nhận | Dữ kiện bổ sung |
| --- | --- | --- | --- |
| `DN-A`, vận đơn `VD-A` | A1, A2, A3 | Nhận hàng lưu kho cho chủ A | Mỗi kiện kê 10 cuốn sổ NB; A1/A2 lô L1, A3 lô L2; kho được mở kiểm nội dung |
| `YC-B`, vận đơn `VD-B` | B1, B2, B3 | Nhận kiện để chuyển tiếp | COD theo kiện đã duyệt: B1 300.000, B2 200.000, B3 100.000 đồng; không mở kiểm nội dung |

Cấu hình giả định cho phép nhận từng phần. Nhân viên kho không được tự nhận thêm lượng sản phẩm ngoài nhu cầu; lượng vượt phải giữ riêng đến khi có quyết định. Xác nhận nhận giữ kiện không tự đưa nội dung vào tồn khả dụng. Hàng lưu kho chỉ được cho phép sử dụng sau kiểm phù hợp, chấp nhận lượng và xác nhận vị trí lưu.

Một kiện `X1` cùng đi trên xe nhưng nhãn ghi kho `WH-E`, chủ C. Kho `WH-N` không có yêu cầu nhận X1. Trong tình huống, hai bên đồng ý giữ tạm X1 tại khu Q2 trong lúc xác minh và chỉ bàn giao trả khi có người nhận được chỉ định. Đây không phải quyết định nhận X1 vào dịch vụ của A hoặc B.

### 7.2. Nhật ký và những số không được cộng nhầm

| Thời điểm sự việc | Dữ kiện và bằng chứng | Ý nghĩa |
| --- | --- | --- |
| 08:30 | Chốt BK-90-V1 với sáu mã A1/A2/A3/B1/B2/B3 | Tập dự kiến của lần nhận, chưa phải thực nhận |
| 09:00 | Xe CX-90 đến cửa D1 | Xe đã đến, chưa xác nhận sáu kiện đã bàn giao |
| 09:03–09:08 | Thiết bị có tám dòng quét theo bảng dưới | Quan sát cần phân giải, chưa dùng để tự chốt đủ hàng |
| 09:20 | Biên bản BG-90 được hai bên xác nhận ngoại tuyến: A1/A2/A3/B1/B2 được nhận giữ; X1 giữ tạm Q2; B3 chưa xuất trình | Nhận năm kiện thuộc dự kiến, không phải sáu; giữ riêng X1 |
| 09:40 | Mở kiểm A theo thẩm quyền: A1 có 12 cuốn L1, A2 có 10 cuốn L1, A3 có tám cuốn L2 | Thừa hai L1, thiếu hai L2; không dùng tổng 30 để coi mọi dòng đều khớp |
| 10:00 | Bên gửi cùng điều phối xác minh B3 chưa được giao lên xe, vẫn ở điểm gửi | B3 còn mở tại nguồn; chưa có căn cứ kết luận bị mất trên chặng |
| 10:10 | Máy chủ tiếp nhận và kiểm nhận BG-90 đã ký lúc 09:20 | Bổ sung căn cứ cho mốc nhận giữ, không nhận thêm một lượt |
| 11:00 | Chủ A cùng bộ phận đơn nhập duyệt nhận thêm hai cuốn L1 bằng hồ sơ BS-A-01 | Chấp nhận phần vượt có căn cứ; không sửa số đếm hoặc xóa thiếu L2 |
| 11:30 | Kiểm phù hợp và lưu vị trí cho 22 L1 cùng tám L2 hoàn tất | 30 cuốn được phép sử dụng theo cấu hình; hai L2 chưa giao vẫn có công việc riêng |
| 11:40 | Người vận chuyển được chỉ định nhận lại X1, ký BG-X-01 đúng kiện tại Q2 | Kết thúc giữ tạm X1 ở WH-N; lịch sử giữ tạm vẫn được bảo toàn |

Tám dòng quét gồm:

| Dòng | Mã sự kiện | Mã đọc | Kết quả nhận diện |
| --- | --- | --- | --- |
| 1 | EV-01 | A1 | Kiện A1 |
| 2 | EV-02 | A2 | Kiện A2 |
| 3 | EV-02, gửi lại | A2 | Bản gửi lại cùng sự kiện của A2 |
| 4 | EV-03 | A3 | Kiện A3 |
| 5 | EV-04 | B1 | Kiện B1 |
| 6 | EV-05 | B2-R | Nhãn thay thế của B2, có hồ sơ ánh xạ hợp lệ |
| 7 | EV-06 | B2 | Quan sát tiếp theo của cùng kiện B2 |
| 8 | EV-07 | X1 | Kiện ngoài BK-90-V1 |

Có **tám dòng dữ liệu, bảy mã sự kiện khác nhau và sáu vật thể được nhận diện**. Trong sáu vật thể, chỉ năm thuộc dự kiến; X1 không bù được B3. Hai quan sát B2/B2-R không tạo ra hai kiện. Mã gốc, ánh xạ và các dòng quan sát vẫn được giữ để giải thích phép đếm.

### 7.3. Sản phẩm đầu ra: bảng kết quả theo đúng cấp

**Cấp kiện tại mốc sự việc 09:20, sau khi đủ căn cứ được kiểm nhận lúc 10:10:**

| Phạm vi | Dự kiến | Nhận giữ được chấp nhận theo bảng kê | Chưa xuất trình | Ngoài bảng kê |
| --- | ---: | ---: | ---: | ---: |
| VD-A | 3 | 3: A1/A2/A3 | 0 | 0 |
| VD-B | 3 | 2: B1/B2 | 1: B3 | 0 |
| BK-90-V1 | 6 | 5 | 1 | Không cộng X1 vào mẫu số hoặc kết quả nhận |
| X1 | Không thuộc BK-90-V1 | Không chấp nhận theo V1 | Không áp dụng | 1 vật thể giữ tạm riêng tại Q2 |

Kho đang có sáu vật thể thực tế nhưng chỉ nhận năm kiện theo phạm vi V1. Báo cáo cần thể hiện cả hai, không bỏ X1 khỏi danh sách vật thể đang giữ và không đưa X1 vào tập kiện đã nhận cho A/B.

**Cấp sản phẩm của DN-A tại 09:40:**

| Dòng | Dự kiến gốc | Đếm được | Khớp phần được phép nhận | Phần vượt chờ duyệt | Phần chưa giao |
| --- | ---: | ---: | ---: | ---: | ---: |
| NB, lô L1 | 20 cuốn | 22 cuốn | 20 cuốn | 2 cuốn | 0 |
| NB, lô L2 | 10 cuốn | 8 cuốn | 8 cuốn | 0 | 2 cuốn |
| Tổng vật lý | 30 cuốn | 30 cuốn | 28 cuốn | 2 cuốn | 2 cuốn theo lô L2 |

Tổng “28 khớp + 2 vượt” giải thích 30 cuốn có mặt. Hai cuốn L2 chưa giao là nghĩa vụ còn thiếu, không phải vật thể cần cộng vào 30 đang giữ. Khi chưa có kiểm phù hợp và vị trí lưu, không suy toàn bộ 28 cuốn khớp đã khả dụng.

Hồ sơ BS-A-01 lúc 11:00 chấp thuận bổ sung **hai cuốn L1**, giữ nguyên nhu cầu gốc 20 L1/10 L2 trong lịch sử. Sau bổ sung, phạm vi được chấp thuận là 22 L1/10 L2, tổng 32 cuốn; đã nhận 30, còn hai L2 chưa giao. Không ghi lại bản gốc thành “nhận đủ 30”; cũng không tự phát hành đơn mua mới nếu quyết định bổ sung chưa bao gồm quyền đó.

**Cấp công việc còn mở:**

| Hồ sơ | Câu hỏi/việc cần xử lý | Chủ xử lý trong ví dụ | Điều kiện kết thúc |
| --- | --- | --- | --- |
| CL-B3 | B3 còn tại nguồn, kế hoạch bàn giao tiếp theo là gì? | Điều phối cùng bên gửi | Có quyết định tiếp tục/hủy đúng quyền và kết quả tương ứng, không chỉ một lời báo đã biết |
| CL-A-L2 | Hai cuốn L2 chưa giao sẽ bổ sung hay đóng phần thiếu? | Bộ phận đơn nhập cùng chủ A | Có quyết định có thẩm quyền về nghĩa vụ còn lại; không bù bằng L1 |
| CL-A-L1 | Hai cuốn vượt có được nhận thêm không? | Chủ A/bộ phận được ủy quyền | BS-A-01 đã chấp thuận, xử lý lượng cùng quyền sử dụng xong; liên kết quyết định còn lưu |
| CL-X1 | X1 về sai kho, đang ở đâu và trả cho ai? | Trưởng ca cùng điều phối | BG-X-01 xác nhận nhận lại lúc 11:40; đóng giữ tạm, không xóa lịch sử |

### 7.4. Kết quả giao và COD là một đối chiếu khác

Ngày D1, B1 và B2 được chuyển tiếp, giao ở các lần `LG-B1-01` và `LG-B2-01`, mỗi kiện có POD hợp lệ. B3 chưa đi trên tuyến này nên chưa có lần giao hoặc khoản thực thu.

Bảng kê thô có PT-B1 300.000 đồng, PT-B2 200.000 đồng và PT-B2 bị gửi lại thêm 200.000 đồng. Sau khi đối chiếu định danh và bằng chứng của cùng khoản thu:

```text
Tổng dòng thô                  = 700.000 đồng
Bản gửi lại PT-B2 không tính   = 200.000 đồng
Thực thu hợp lệ               = 500.000 đồng
Quỹ xác nhận thực nhận        = 490.000 đồng
Chênh lệch nộp còn mở          =  10.000 đồng
COD kế hoạch của B3 chưa thu   = 100.000 đồng
```

Khoản 100.000 của B3 chưa từng được thu không phải tiền nhân viên thiếu nộp. Hai cuốn L1 vượt và hai cuốn L2 thiếu thuộc phạm vi hàng lưu kho A, không bù trừ vào COD của B. Kho nhận đủ một phần hàng không tự chứng minh COD đã được chuyển cho bên hưởng; kết quả quỹ nhận 490.000 cũng không làm POD của B1/B2 mất hiệu lực.

### 7.5. Vì sao chọn thiết kế này?

1. **Chốt phiên bản và so tập mã:** phát hiện được tình huống tổng vật thể bằng tổng dự kiến nhưng danh tính không khớp. Nếu chỉ giữ tổng sáu, B3 và X1 đều biến mất khỏi hàng đợi xử lý.
2. **Tách cấp kiện với cấp sản phẩm:** A1/A2/A3 đã chuyển nhận giữ nhưng việc chấp nhận lượng, kiểm phù hợp và quyền dùng tồn được theo dõi riêng. Tránh vừa phủ nhận hàng đang cầm giữ, vừa cho dùng lượng chưa duyệt.
3. **Giữ sai lệch theo lô:** thừa L1 không làm đủ L2. Hồ sơ bổ sung thay đổi nghĩa vụ tương lai có căn cứ, không viết lại bằng chứng của lần kiểm trước.
4. **Không đồng nhất dữ liệu với vật thể:** gửi lại EV-02, quét B2 lần nữa và tải BG-90 muộn đều có lịch sử riêng nhưng không tăng số nhận.
5. **Tách hàng với tiền:** các kết quả nhận kho, giao cuối, thu và nộp COD được nối để tra soát nhưng không thay thế nhau.

Nhánh biên độc lập: nếu lúc 10:00 chưa xác minh được X1 thuộc WH-E, giữ hồ sơ “chưa đủ căn cứ định tuyến” và vị trí Q2, không tự trả cho người chỉ đọc được mã. Nhánh này không cộng thêm X1 hay tiền vào tình huống chính; việc trả/chuyển chỉ xảy ra khi người nhận và phạm vi đủ căn cứ theo quy trình.

## 8. Quy tắc nghiệp vụ và tiêu chí nghiệm thu

| Mã | Tình huống kiểm | Kết quả cần quan sát được |
| --- | --- | --- |
| NT-01 | Sáu mã dự kiến, thực tế năm mã khớp và một mã ngoài | Hiển thị năm nhận theo dự kiến, một chưa xuất trình, một ngoài danh sách; không ghi đủ sáu |
| NT-02 | Gửi lại cùng EV-02 hoặc BG-90 | Có thể nhận thêm bản tin, nhưng số vật thể, lượng nhận và hiệu lực bàn giao không tăng |
| NT-03 | B2 và B2-R đã chứng minh cùng kiện | Cùng tham chiếu một vật thể; vẫn tra được mã gốc và căn cứ ánh xạ |
| NT-04 | Hai vật thể mang một mã nhưng chưa phân giải | Tạo xung đột nhận diện, không tự gộp hoặc chấp nhận một vật thể thay vật thể khác |
| NT-05 | L1 thừa hai, L2 thiếu hai, tổng lượng bằng nhau | Giữ hai sai lệch theo lô và người xử lý; không tự đóng vì tổng khớp |
| NT-06 | Kiện đã nhận giữ nhưng lượng vượt chưa duyệt | Vị trí/người giữ có căn cứ, phần vượt bị chặn sử dụng theo cấu hình |
| NT-07 | BS-A-01 chấp thuận hai L1 bổ sung | Có quyết định và phạm vi mới liên kết; lịch sử V1 không đổi, thiếu L2 vẫn hiện |
| NT-08 | X1 giữ tạm rồi bàn giao trả | Có hai mốc và hai phía đúng kiện; kết thúc giữ tạm không xóa lịch sử vật thể |
| NT-09 | B3 chưa thấy nhưng có xác minh còn tại nguồn | Ghi phần chưa bàn giao và chủ xử lý, không suy mất trên chặng hoặc nhận kho |
| NT-10 | BG-90 phát sinh 09:20, hệ thống kiểm nhận 10:10 | Không tạo lượt nhận thứ hai; báo cáo theo mốc biết dữ liệu và hồi cứu được phân biệt |
| NT-11 | Phần đã đủ điều kiện được cho đi tiếp | Chỉ đúng tập/ lượng được phép; phần chờ và bằng chứng liên quan không bị tự đóng |
| NT-12 | COD có bản PT-B2 gửi lại và tiền nộp thiếu | Chỉ 500.000 thực thu, chênh nộp 10.000; 100.000 chưa thu của B3 và sai lệch A không bị trộn |

Nghiệm thu không chỉ xem một thông báo “thành công”. Cần xem bảng kết quả, vị trí/nhận giữ, lượng được dùng, hồ sơ còn mở và lịch sử ở ít nhất hai mốc trước/sau khi nhận dữ liệu muộn. Thay đổi quyền hoặc quyết định cũng phải được thử trên phần hàng đã đi tiếp để không giả định có thể thu hồi vật lý chỉ bằng sửa trạng thái.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả vận hành | Cách sửa cụ thể |
| --- | --- | --- |
| Tổng thực tế bằng tổng dự kiến thì chốt đủ | Không phát hiện kiện ngoài danh sách bù một kiện chưa đến | So tập mã đã xác minh và phần chấp nhận theo từng vận đơn, không chỉ hai tổng |
| Đếm dòng quét thành số kiện nhận | Quét lại, gửi lại và nhãn thay làm tăng hàng giả | Tách bản tin, sự kiện, vật thể và quyết định bàn giao; lưu ánh xạ có căn cứ |
| Lấy lượng thừa của lô này bù thiếu lô khác | Đơn khách cần lô cụ thể vẫn thiếu nhưng báo cáo đã đóng | Giữ dòng so sánh theo mã hàng/lô/sê ri/đơn vị và quyết định riêng |
| Cho hàng ngoài danh sách vào tồn khả dụng trước khi rõ chủ | Có thể xuất hàng không được phép, mất dấu trách nhiệm | Ghi nhận giữ tạm đúng vị trí, chặn sử dụng và giao người xác minh/duyệt |
| Đánh dấu từ chối rồi bỏ khỏi danh sách hàng đang giữ | Hàng vẫn ở kho nhưng không ai chịu trách nhiệm tiếp | Tách quyết định dịch vụ với nhận giữ; đóng nhận giữ sau bằng chứng bàn giao thực tế |
| Sửa V1 cho khớp thực nhận sau khi đã ký | Không còn biết hai bên đã xác nhận tập nào, không đối chiếu được tranh chấp | Lập bổ sung hoặc sửa sai có liên kết/hiệu lực, giữ bản đã ký và phạm vi chữ ký |
| Coi nhận đủ kiện là kiểm đủ nội dung và chất lượng | Tồn bán có thể bao gồm lượng chưa kiểm hoặc chưa duyệt | Ghi mức kiểm, kết quả lượng, trạng thái chất lượng và quyền dùng tồn riêng |
| Đóng toàn bộ đơn hoặc COD khi một phần nhận kho xong | Hàng chưa đến và tiền chưa nộp mất đầu mối | Tổng hợp theo phần nghĩa vụ; giữ hồ sơ hàng, giao cuối và tiền tách biệt nhưng liên kết |

## Bài thực hành

Các bài sau độc lập với tình huống chính và độc lập với nhau. Dùng đúng dữ kiện của từng bài, không cộng lượng hoặc tiền giữa các bài.

### Bài 1 — Tổng vật thể đủ nhưng sai danh tính

Bảng kê V1 có bốn kiện `P1/P2/P3/P4`. Tại cửa kho thấy bốn vật thể: P1, P2, P3 và Z9. P2 bị quét hai lần với cùng mã sự kiện. Hai bên đã xác nhận nhận giữ P1/P2/P3 đúng phạm vi. Z9 chưa có yêu cầu nhận; hai bên xác nhận kho giữ tạm Z9 tại khu Q5 để chờ đối chiếu, chưa chấp nhận nhập theo V1. Chưa biết P4 có lên xe hay không.

**Yêu cầu:** lập bảng kết quả theo V1 và bảng vật thể đang giữ; nêu câu hỏi cần xác minh cho P4/Z9, chủ công việc và hai kết luận không được đưa ra.


### Bài 2 — Tổng lượng khớp nhưng sai lô

Đơn nhập yêu cầu sản phẩm C: lô L7 là 24 chiếc, lô L8 là 12 chiếc. Mức kiểm được phép là đếm đầy đủ theo lô, bao bì đã mở đúng thẩm quyền. Thực tế đếm L7 là 26, L8 là 10 chiếc. Nhân viên kho có quyền ghi số đếm và nhận giữ, không có quyền thay thế lô hoặc nhận lượng vượt; mọi hàng chưa qua kiểm phù hợp đều chưa được xuất.

**Yêu cầu:** lập bảng lượng theo lô, lượng khớp nhu cầu, lượng vượt chờ duyệt và lượng thiếu; nêu hồ sơ nào cần mở. Nếu người có quyền chấp nhận thêm hai chiếc L7 bằng bổ sung riêng, hãy tính phạm vi sau bổ sung và phần còn mở.


### Bài 3 — Nhận ngoại tuyến, bổ sung kế hoạch và COD

Vận đơn V9 theo bảng kê V1 có K1/K2, COD lần lượt 250.000/150.000 đồng. Hai bên ký nhận giữ K1 lúc 09:00 trên thiết bị ngoại tuyến; K2 chưa xuất trình. Lúc 09:10, V2 đề nghị thêm K3, COD 100.000 đồng, nhưng chưa được người có quyền chấp thuận. K3 có mặt lúc 09:20 và được giữ tạm, chưa nhập theo V2. Lúc 10:00 máy chủ kiểm nhận biên bản K1 và nhận lại cùng biên bản lúc 10:02. Tới ngày D1, chỉ K1 có POD hợp lệ và khoản thu PT1 250.000 đồng; PT1 xuất hiện hai lần trong bảng kê thô. Quỹ xác nhận nhận 245.000 đồng. Không có bằng chứng giao hoặc thu tiền K2/K3.

**Yêu cầu:** lập hai báo cáo theo mốc dữ liệu 09:30 và 10:05; chỉ ra phạm vi V1/V2, công việc cần xử lý với K2/K3 và kết quả COD ngày D1. Nêu ít nhất ba tiêu chí nghiệm thu chống ghi trùng hoặc đóng sớm.

### Bài 4 — Bảng kê bổ sung không sửa lần nhận đã ký

Ca nhận có hai hồ sơ được quản lý độc lập nhưng liên kết:

- V1 lúc 08:00 dự kiến R1/R2/R3. Lúc 08:40, hai bên ký BG1 nhận giữ R1/R2; R3 chưa xuất trình. X5 không thuộc V1 nhưng đang được giữ tạm có biên bản tại Q6, chưa được phép nhập hoặc xuất theo yêu cầu nào.
- BG1 được lưu ngoại tuyến, máy chủ chỉ kiểm nhận lúc 09:20. Bản BG1 gửi lại lúc 09:35 có cùng định danh và nội dung.
- Lúc 09:00, người có quyền duyệt BS2 **bổ sung riêng X5**, không thay thế V1 và không xác nhận đã nhận X5. Lúc 09:30, người nhận có quyền ký BG2 chấp nhận X5 đúng BS2; thông tin BG2 được máy chủ kiểm nhận ngay. Kho không được tự quyết định đóng phần R3.
- Lúc 09:40, bên gửi cung cấp bằng chứng R3 vẫn ở nguồn. Điều phối chấp nhận chứng cứ này lúc 09:45 và chưa chốt lịch bàn giao tiếp theo. Không có POD, khoản thu hay chứng từ nộp COD trong bài này.

**Yêu cầu:** lập bảng kết quả theo mốc dữ liệu 09:10 và 09:50, tách kết quả V1, BS2 và vật thể đang giữ; xác định mốc thay đổi điều kiện giữ X5. Lập hai công việc hoặc dấu vết cần giữ cho R3 và BG1, rồi viết ba tiêu chí nghiệm thu để không ghi nhận kép, sửa chữ ký cũ hoặc đóng sớm phần thiếu.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

1. **Bài 1 — Sai danh tính dù đủ tổng vật thể.** Kết quả của V1 là ba kiện P1/P2/P3 đã được chấp nhận, P4 chưa xuất trình. Z9 không được dùng bù P4 vì không thuộc cùng phạm vi.

   | Bảng | Phạm vi | Kết quả và căn cứ |
   | --- | --- | --- |
   | Nhận theo V1 | P1/P2/P3 | Ba kiện nhận theo biên bản hai bên; bản quét P2 gửi lại không thêm kiện |
   | Phần chưa khớp V1 | P4 | Một kiện chưa xuất trình, chưa có căn cứ xác định mất ở đâu |
   | Vật thể đang giữ | P1/P2/P3 | Nhận giữ theo phạm vi đã xác nhận |
   | Vật thể đang giữ | Z9 | Giữ tạm tại Q5 theo biên bản riêng; chưa nhập theo V1, chưa dùng tồn |

   Điều phối cùng bên giao phải xác minh P4 có được giao lên xe không, dựa trên kiểm xếp và bàn giao trước; trưởng ca cùng điều phối xác minh Z9 thuộc yêu cầu/chủ/đích nào, ai có quyền nhận lại và quyết định giữ/chuyển tiếp ra sao. Hai kết luận bị chặn là “P4 đã mất trên đường” và “Z9 được nhập theo V1 hoặc được dùng ngay”. Cả hai vượt quá bằng chứng. Nếu chưa rõ người nhận lại Z9, tiếp tục ghi vị trí, người giữ và hạn chuyển cấp, không tự trả cho người chỉ biết mã.

2. **Bài 2 — Giữ chênh lệch theo từng lô.** Kiểm đếm đủ theo lô tạo ra kết quả sau, không phải đủ 36/36 theo nhu cầu:

   | Lô | Nhu cầu gốc | Đếm thực tế | Khớp nhu cầu | Vượt chờ duyệt | Thiếu |
   | --- | ---: | ---: | ---: | ---: | ---: |
   | L7 | 24 chiếc | 26 chiếc | 24 chiếc | 2 chiếc | 0 |
   | L8 | 12 chiếc | 10 chiếc | 10 chiếc | 0 | 2 chiếc |
   | Tổng | 36 chiếc | 36 chiếc | 34 chiếc | 2 chiếc | 2 chiếc thuộc L8 |

   Mở hồ sơ chấp thuận hoặc trả lượng vượt L7 và hồ sơ giải quyết hai chiếc L8 chưa giao; ghi việc kiểm phù hợp/quyền xuất cho lượng đang giữ. Hai chiếc L8 thiếu là nghĩa vụ còn lại, không cộng vào 36 chiếc vật lý. Khi bổ sung hai L7 được duyệt, phạm vi mới là 26 L7 + 12 L8 = 38 chiếc, đã nhận 36 và còn thiếu hai L8. Lịch sử gốc 24/12 vẫn giữ. Phê duyệt nhận thêm lượng không tự chứng minh kiểm phù hợp đã xong hoặc cấp quyền xuất; nhân viên ghi đếm không tự thay lô được.

3. **Bài 3 — Tách mốc biết dữ liệu và phạm vi đề nghị.** Hai báo cáo trung tâm không được giả vờ biết cùng một tập căn cứ:

   | Mốc dữ liệu | K1 và V1 | K2 | K3 và V2 |
   | --- | --- | --- | --- |
   | 09:30 | BG nhận K1 ngoài hiện trường được nêu trong đề nhưng máy chủ chưa kiểm nhận; báo cáo trung tâm ghi kết quả chưa đủ căn cứ, không kết luận K1 chưa được giữ | Chưa xuất trình theo V1, cần theo dõi riêng | V2 mới đề nghị; Xác nhận giữ tạm K3 ở hiện trường không được đổi thành nhập theo V2 |
   | 10:05 | K1 đã nhận giữ theo BG với mốc sự việc 09:00, mốc máy chủ kiểm nhận 10:00; không nhận lần nữa lúc 10:02 | V1 vẫn có nghĩa vụ K2 chưa bàn giao | Chưa có quyết định duyệt V2; giữ hồ sơ tạm và chặn nhập/đi tiếp chưa được phép |

   Nếu trung tâm chưa nhận chứng từ giữ tạm K3, phải ghi rõ đây là thông tin chờ kiểm nhận; dữ kiện đề mô tả thực tế không tự thành căn cứ trung tâm đã có. Điều phối cùng bên gửi xử lý K2, người có quyền dịch vụ xử lý V2, trưởng ca giữ rõ vị trí/người giữ và điều kiện giải quyết K3.

   | Đối chiếu COD ngày D1 | Số tiền |
   | --- | ---: |
   | Kế hoạch V1 đã chấp thuận | 400.000 đồng |
   | Dòng thô PT1 lặp hai lần | 500.000 đồng |
   | Thực thu hợp lệ sau loại bản gửi lại | 250.000 đồng |
   | Quỹ xác nhận nhận | 245.000 đồng |
   | Thiếu nộp còn mở | 5.000 đồng |
   | COD K2 chưa thu | 150.000 đồng, không phải thiếu nộp |

   Khoản đề nghị K3 100.000 chưa là nghĩa vụ đã duyệt, chưa có POD/thu nên không cộng vào thực thu. Ba tiêu chí tối thiểu: gửi lại BG không tạo thêm nhận; V2 chưa duyệt không nhập K3 vào V1; PT1 gửi lại chỉ tính một khoản thu, mở chênh nộp 5.000 chứ không 155.000. POD hợp lệ của K1 vẫn giữ khi tiền chưa nộp đủ.

4. **Bài 4 — Bổ sung theo hồ sơ riêng và giữ lịch sử nhận.** BG1 và BG2 chứng minh hai quyết định với hai phạm vi; BS2 chỉ cấp căn cứ cho quyết định nhận X5 sau đó.

   | Mốc dữ liệu | V1 | BS2/X5 | Vật thể và nhận giữ |
   | --- | --- | --- | --- |
   | 09:10 | BG1 chưa được máy chủ kiểm nhận; không hiển thị nhận đủ hoặc kết luận ngoài thực tế chưa nhận R1/R2 | BS2 đã duyệt X5 nhưng chưa có BG2; quyền nhập/đi tiếp của X5 chưa hình thành từ việc duyệt kế hoạch | Theo thực tế đề bài, R1/R2 đã nhận giữ 08:40, X5 giữ tạm Q6; nếu căn cứ chưa lên trung tâm thì báo rõ phần chờ kiểm nhận |
   | 09:50 | Ba dự kiến, hai nhận R1/R2 theo BG1, R3 chưa bàn giao và đã có căn cứ còn ở nguồn | X5 được nhận theo BS2/BG2 lúc 09:30; không chèn vào BG1/V1 | Ba vật thể R1/R2/X5 đã nhận theo hai phạm vi; R3 không nằm ở kho theo dữ kiện đã xác minh |

   Điều kiện giữ X5 chuyển từ giữ tạm sang nhận theo BS2 tại **09:30**, không phải lúc BS2 được duyệt 09:00 hoặc lúc nhìn thấy X5. Việc đủ điều kiện dùng/xuất tiếp vẫn theo quy trình riêng; đề chỉ xác nhận chấp nhận nhận giữ.

   | Công việc/dấu vết | Chủ xử lý | Điều kiện xử lý hoặc giữ lại |
   | --- | --- | --- |
   | Phần R3 còn mở | Điều phối cùng bên gửi và người có quyền quyết định nghĩa vụ | Chốt tiếp tục/hủy đúng quyền và ghi kết quả tương ứng; chứng minh còn ở nguồn chỉ giải quyết câu hỏi vị trí, chưa khép việc bàn giao |
   | BG1 gốc và lần gửi lại | Bộ phận tiếp nhận dữ liệu cùng chủ hồ sơ nhận | Giữ mốc ký 08:40, kiểm nhận 09:20 và bản gửi lại 09:35; chỉ một hiệu lực nhận R1/R2, không cần mở một nghiệp vụ nhận mới cho bản trùng |

   Ba tiêu chí nghiệm thu: BG1 gửi lại không tăng hai thành bốn kiện; BG2/X5 không làm thay phạm vi hoặc chữ ký của BG1; V1 vẫn thể hiện R3 chưa bàn giao cùng người xử lý dù tổng vật thể kho đang là ba. Không có POD/tiền trong bài nên không tự phát sinh COD hoặc kết quả giao cuối.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai tổng số kiện bằng nhau vẫn có thể vừa thiếu vừa ngoài danh sách?
2. Khác nhau giữa “dự kiến nhưng chưa xuất trình” và “dự kiến nhưng chưa chấp nhận” là gì?
3. Khi nào hai mã nhãn có thể chỉ được tính là một kiện, và khi nào phải giữ hai vật thể đang xung đột nhận diện?
4. Tại sao phê duyệt nhận thêm lượng vượt không tự làm toàn bộ lượng đó thành tồn được phép xuất?
5. Biên bản ký 09:20 nhưng kiểm nhận 10:10 ảnh hưởng thế nào đến báo cáo chốt 09:50 và báo cáo hồi cứu?
6. Một kiện chưa đến có COD kế hoạch 100.000 đồng, hai kiện đã giao thực thu 500.000 và quỹ nhận 490.000. Phần nào là thiếu nộp và ai cần xử lý phần chưa đến?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Hai tổng không kiểm được danh tính. Một mã ngoài tập dự kiến có thể chiếm đúng vị trí số lượng của mã chưa xuất trình; phải so tập mã đã phân giải và kết quả từng phần.
2. Chưa xuất trình là chưa có vật thể trong phạm vi quan sát có căn cứ. Chưa chấp nhận còn bao gồm vật thể đã thấy nhưng đang chờ quyết định hoặc bị từ chối; dùng chung một nhãn “chưa đến” làm sai nơi và trách nhiệm giữ hàng.
3. Chỉ tính một vật thể khi có ánh xạ nhãn thay cùng bằng chứng đối chiếu đúng kiện và hiệu lực. Nếu hai vật thể mang cùng mã, không tự gộp; giữ cả hai trong hồ sơ xung đột đến khi có kết luận đúng quyền.
4. Quyết định về lượng và quyền dùng tồn có căn cứ khác nhau. Phần hàng còn phải qua mức kiểm phù hợp, xác nhận vị trí và điều kiện giải phóng theo cấu hình; quyền nhận thêm không thay thế các cổng đó.
5. Báo cáo 09:50 giữ rõ chưa có căn cứ máy chủ kiểm nhận, không giả định ngoài thực tế chưa bàn giao. Hồi cứu sau 10:10 ghi mốc sự việc 09:20 nhưng vẫn lưu mốc biết dữ liệu và báo cáo cũ; không tạo nhận lần thứ hai hoặc sửa im lặng lịch sử.
6. Thiếu nộp là 500.000 − 490.000 = 10.000 đồng, do đầu mối đối soát/thu nộp xử lý theo quy tắc. Khoản 100.000 chưa thu không là tiền đã thất thoát; điều phối cùng bên gửi theo dõi kiện chưa đến và quyết định nghĩa vụ còn mở. Hai công việc liên kết nhưng không bù trừ.

</details>

## Checklist nghiệm thu

- [ ] Mỗi kết quả nhận nêu đúng phiên bản dự kiến, phạm vi vận đơn/đơn nhập và thời điểm chốt.
- [ ] Bảng đếm dựa trên danh tính kiện đã xác minh, không cộng số dòng quét hoặc mã nhãn thay.
- [ ] Phần chưa xuất trình, đã thấy chưa chấp nhận và ngoài danh sách được tách, không gộp thành một trạng thái “thiếu”.
- [ ] Dòng hàng so cùng mã sản phẩm, lô/sê ri, đơn vị và mức kiểm; thừa lô này không xóa thiếu lô khác.
- [ ] Mọi vật thể đang giữ, kể cả giữ tạm hoặc bị từ chối dịch vụ, có vị trí, người giữ và bằng chứng đầu vào.
- [ ] Quyết định nhận thêm/trả/chuyển có người đủ quyền, phạm vi và bằng chứng bàn giao khi thực hiện.
- [ ] Nhận giữ, chấp nhận lượng, kiểm phù hợp và quyền dùng tồn không bị đóng cùng một mốc nếu thiếu căn cứ.
- [ ] Bổ sung hoặc sửa sai giữ bản đã ký, lý do, phạm vi ảnh hưởng và mốc hệ thống biết; bản gửi lại không tăng hiệu lực.
- [ ] Phần hàng chưa giao và hồ sơ sai lệch có chủ xử lý, bước tiếp theo và điều kiện kết thúc/chuyển cấp kiểm được.
- [ ] POD, thực thu và thực nộp COD được đối chiếu riêng; tiền chưa thu hoặc hàng thừa không bù chênh nộp.

## 9. Ghi nhớ khi chốt ca nhận

Hãy đọc kết quả theo năm câu hỏi: **so với bản nào, đang nói vật thể hay nội dung, đã kiểm đến mức nào, bên nào đã chấp nhận điều gì, phần chưa khớp đang chờ ai**. Một số tổng đúng không thay thế được năm câu trả lời đó.

Nhận thừa không tự cho phép dùng hàng; nhận thiếu chưa chứng minh hàng mất; ngoài danh sách không đồng nghĩa vô chủ. Bảo toàn nhận diện, phiên bản và bằng chứng của từng lần bàn giao giúp kho tiếp tục xử lý phần hợp lệ mà không làm mất phần ngoại lệ, không tạo tồn giả và không bù trừ sai sang POD hay COD.

## Tài liệu tham khảo

- [GS1 — Logistic Label Guideline, Release 1.3](https://ref.gs1.org/guidelines/logistic-label/1.3.0/): tra phần nhận hàng, liên kết nhãn với thông báo gửi hàng và phản hồi kết quả nhận; dùng để đối chiếu khả năng truy vết đơn vị logistics, không thay chính sách chấp nhận hàng của ví dụ.
- [Microsoft Learn — Product receipt against purchase orders](https://learn.microsoft.com/en-us/dynamics365/supply-chain/procurement/product-receipt-against-purchase-orders): tham khảo sự tách biệt giữa thông tin trước khi hàng đến, ghi nhận hàng, kiểm phù hợp và xác nhận nhận sản phẩm trong một hệ thống cụ thể; các tên trạng thái của sản phẩm không được coi là chuẩn chung cho mọi kho.
- [GS1 — EPCIS Standard](https://ref.gs1.org/standards/epcis/2.0.1/): tra thông tin sự kiện, thời điểm phát sinh/ghi nhận và liên kết bối cảnh nghiệp vụ để mô tả nhật ký nhận hàng; không lấy một sự kiện để suy toàn bộ điều kiện nhập hoặc kết quả COD.
