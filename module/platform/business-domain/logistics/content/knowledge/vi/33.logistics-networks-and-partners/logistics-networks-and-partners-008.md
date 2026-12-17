# Thay đối tác khi hàng đang chờ nhận hoặc đã được một bên tiếp nhận

> **Trọng tâm bài học:** Phân tích điều kiện chuyển công việc từ đối tác A sang B theo từng kiện và chặng, phân biệt hàng còn tại kho với hàng A đã tiếp nhận vật lý. **Nguyên tắc cốt lõi:** Quyền thực hiện công việc chỉ đổi khi đủ điều kiện kiểm soát lệnh; bên giữ hàng chỉ đổi theo bằng chứng bàn giao, còn nghĩa vụ COD phải được đối soát riêng.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân loại từng kiện vào nhánh đổi lệnh tại kho, bàn giao từ A hoặc chờ xác minh dựa trên bằng chứng hiện có.
- Thiết kế điều kiện dừng quyền lấy của A và mở quyền nhận của B mà không tạo hai phân công thực hiện cùng hiệu lực trên một kiện, cùng chặng.
- Lập hồ sơ chuyển nối được mã kiện, vận đơn cũ/mới, sự kiện quét và chứng từ bàn giao theo từng phần thực nhận.
- Xử lý quét trùng, sự kiện đến trễ, cập nhật sai thứ tự và nhập bù khi mất mạng mà không làm sai bên đang giữ hàng.
- Tính số COD còn giao B thu, tách tiền A đã thu khỏi tiền A đã chuyển về và xác định khoản chênh lệch cần theo dõi.
- Viết tiêu chí nghiệm thu quan sát được cho chuyển một phần và cho việc hoàn tất chuyển hàng trong khi đối soát A còn mở.

Thay đối tác vận chuyển giữa chừng không chỉ là sửa tên đơn vị giao nhận. Lệnh mới có thể được phát đi trong khi tài xế cũ vẫn đến lấy hàng, hàng đã rời kho nhưng chưa được đồng bộ, hoặc đối tác cũ còn giữ tiền thu hộ. Nếu chỉ chuyển trạng thái trên màn hình, hệ thống có thể tạo hai bên cùng đi nhận một kiện, làm mất dấu bên đang giữ hàng hoặc giao lại hàng đã giao thành công.

Bài học này phân tích việc chuyển công việc từ đối tác A sang đối tác B đối với hàng hóa thông thường. Mục tiêu là xác định khi nào được đổi lệnh, khi nào phải có bàn giao vật lý, dữ liệu nào chứng minh trách nhiệm và điều kiện nào đủ để cho B tiếp tục xử lý. Các mã, mốc giờ và số tiền trong ví dụ là dữ liệu minh họa, không phải chính sách chung của mọi doanh nghiệp.

## 1. Xác định đúng đối tượng được chuyển

Một yêu cầu “đổi đơn sang B” chưa đủ rõ để kho hoặc bộ phận điều phối thực hiện. Cần xác định đơn nào, kiện nào, chặng nào và phần công việc nào chưa hoàn thành.

| Đối tượng | Ý nghĩa trong việc thay đối tác | Điều không được suy diễn |
|---|---|---|
| Đơn hàng | Cam kết thương mại về hàng, người nhận và nghĩa vụ thanh toán | Đổi đối tác không tự hủy hay tạo lại đơn mua hàng |
| Kiện hàng | Đơn vị vật lý có mã nhận diện, số lượng, tình trạng và bên đang giữ | Hai kiện của cùng một đơn có thể đang ở hai nơi khác nhau |
| Vận đơn | Hồ sơ thực hiện dịch vụ vận chuyển của một đối tác, cho phạm vi đã xác định | Hủy vận đơn không chứng minh hàng đã quay về kho |
| Chặng vận chuyển | Phần hành trình như lấy hàng, trung chuyển, giao cuối | Đổi bên giao cuối không mặc nhiên đổi cả bên đang vận chuyển chặng trước |
| Lần giao | Một lần tổ chức giao đến người nhận, có kết quả và bằng chứng riêng | Đổi đối tác chưa phải là một lần giao thất bại hay một lần giao mới |
| Yêu cầu chuyển đối tác | Hồ sơ điều phối việc dừng phần việc của A và giao phần việc còn lại cho B | Bấm gửi yêu cầu chưa có nghĩa việc chuyển đã hoàn tất |

Cần kiểm tra quan hệ thực tế giữa các đối tượng. Một đơn có thể được chia nhiều kiện, còn quan hệ giữa vận đơn và kiện phụ thuộc thiết kế của doanh nghiệp và đối tác. Không mặc định mỗi đơn chỉ có một kiện hoặc mọi kiện phải chuyển cùng lúc.

Ví dụ, đơn `DH-208` có ba kiện `K-208-1`, `K-208-2`, `K-208-3`. A mới nhận hai kiện đầu; kiện thứ ba còn ở kho xuất. Yêu cầu chuyển cả ba kiện phải được tách theo tình trạng: kiện thứ ba có thể đổi lệnh lấy hàng sau khi kiểm soát lệnh A, còn hai kiện đầu cần kế hoạch chuyển giao từ A. Một trạng thái chung “đã chuyển sang B” sẽ che khuất khác biệt quan trọng này.

### Ba câu hỏi phải trả lời riêng

1. **Ai đang giữ hàng?** Dựa trên lần bàn giao vật lý đã xác nhận gần nhất và các ngoại lệ đang mở.
2. **Ai được phép thực hiện việc tiếp theo?** Dựa trên phân công đang có hiệu lực cho từng kiện, từng chặng.
3. **Ai còn phải đối soát hàng, phí hoặc tiền?** Dựa trên nghĩa vụ còn mở, kể cả khi A không còn công việc giao nhận.

Ba câu trả lời không nhất thiết cùng là một đối tác. A có thể đang giữ hàng, B đã được chọn để tiếp nhận ở bước tiếp theo, trong khi kho vẫn đang chờ A xác nhận thời gian bàn giao. Không được hiển thị B là bên đang giữ hàng trong thời gian chờ đó.

## 2. Phân biệt chờ nhận lệnh và chờ nhận hàng

Trong vận hành, từ “đã nhận” dễ gây hiểu nhầm. Đối tác chấp nhận lệnh trên hệ thống khác với đối tác nhận kiện ngoài thực địa.

| Dấu hiệu quan sát | Kết luận được phép dùng | Kiểm tra thêm trước khi đổi |
|---|---|---|
| A chưa phản hồi yêu cầu lấy hàng | Chưa biết A có nhận thực hiện hay không | Có lệnh nào đã xuống ứng dụng tài xế, bảng kê hoặc tuyến lấy hàng không? |
| A báo đã nhận lệnh | A nhận trách nhiệm tổ chức công việc theo thỏa thuận | Hàng có còn ở vị trí kho và đã bị khóa xuất cho A chưa? |
| A báo đang đến lấy | Công việc lấy hàng đã được triển khai | Có thể dừng tài xế và thu hồi quyền lấy hàng bằng cách nào? |
| Có bản ghi quét “lấy hàng” nhưng thiếu đối chiếu | Có dấu hiệu nhận hàng cần xác minh | Quét ở đâu, ai quét, kiện nào, bên giao có xác nhận không? |
| Hai bên xác nhận bàn giao đúng kiện | Có căn cứ cập nhật A là bên giữ hàng | Có chênh lệch số lượng, tình trạng hoặc kiện bị từ chối không? |
| Không có cập nhật do mất kết nối | Chưa đủ thông tin về trạng thái hiện tại | Hàng còn tại kho không, nhật ký thiết bị và bảng kê giấy ghi nhận gì? |

Không lấy việc “chưa có quét mã” làm bằng chứng chắc chắn rằng hàng chưa được lấy. Ngược lại, một quét mã chuẩn bị bảng kê cũng không đủ để kết luận đã bàn giao. BA cần làm rõ loại sự kiện nào chỉ phản ánh chuẩn bị, loại nào xác nhận giao nhận và bằng chứng tối thiểu của từng loại.

Khi chưa xác định được bên giữ hàng, yêu cầu chuyển đi vào nhánh **chờ xác minh**, không tự động kích hoạt B đến lấy. Người điều phối cần đối chiếu vị trí kiện, bảng kê bàn giao và người phụ trách ca để chốt hiện trạng.

## 3. Nhánh thứ nhất: hàng vẫn ở kho, A chưa tiếp nhận vật lý

Nhánh này thường ít thao tác vật lý hơn, nhưng vẫn có nguy cơ hai tài xế cùng đến nhận. Trình tự dưới đây là một thiết kế kiểm soát tham khảo, cần được thống nhất với khả năng dừng lệnh của từng đối tác.

### Bước 1: Chốt phạm vi và điều kiện thay

Yêu cầu chuyển phải ghi rõ danh sách kiện, chặng, lý do, người yêu cầu và hạn cần xử lý. Kiểm tra B có thực sự nhận phục vụ tuyến, khối lượng, kích thước, yêu cầu giao và điều kiện COD còn lại hay không. Có vùng phục vụ không đồng nghĩa có năng lực nhận trong ca đang xét.

Nếu B chưa chấp nhận, chỉ ghi nhận là phương án dự kiến. Không hứa lịch giao mới cho khách khi chưa có căn cứ vận hành.

### Bước 2: Tạm giữ việc xuất cho A trong phạm vi chuyển

Kho nhìn thấy cảnh báo cụ thể trên các kiện được chọn. Lệnh đang chờ có thể được tạm dừng; mã lấy hàng cũ không được dùng để xác nhận xuất bình thường trong thời gian kiểm soát. Không khóa những kiện khác chỉ vì chúng cùng nằm trong một đơn nếu không thuộc phạm vi chuyển.

Việc tạm giữ phải có người phụ trách và thời hạn rà soát để tránh kiện bị nằm kho vô thời hạn. Nếu kiện đã rời vị trí, phải kiểm tra lại hiện trạng trước khi tiếp tục nhánh này.

### Bước 3: Dừng hoặc hủy phần việc của A và xác minh hiệu lực

Phản hồi “đã nhận yêu cầu hủy” chỉ xác nhận A nhận thông điệp. Nó chưa chắc xác nhận lệnh đã bị vô hiệu ở tài xế và điểm lấy hàng. Cần phân biệt:

- Đã gửi yêu cầu dừng.
- A tiếp nhận yêu cầu dừng.
- Dừng có hiệu lực cho đúng lệnh, kiện và chặng.
- A từ chối dừng hoặc báo đã nhận hàng.

Nếu tích hợp không cung cấp xác nhận dừng cuối cùng, doanh nghiệp phải có cơ chế được chấp thuận thay thế, chẳng hạn điều phối A xác nhận thu hồi lệnh và kho chặn xuất theo mã cũ. Không tự coi hết thời gian chờ phản hồi là hủy thành công.

### Bước 4: Kích hoạt công việc cho B sau kiểm tra cuối

Trước khi cho B lấy, kiểm tra lại kiện còn ở kho, không có bằng chứng A đã nhận, phạm vi dừng đã rõ và phân công hiện tại chưa bị người khác thay đổi. Tạo hoặc kích hoạt vận đơn B theo cách làm việc đã thống nhất; liên kết nó với vận đơn A và yêu cầu chuyển.

Nếu phải tạo vận đơn B sớm để giữ năng lực, vận đơn đó cần ở trạng thái chưa được phép lấy hàng. Không để việc tạo hồ sơ đồng nghĩa với mở quyền nhận kiện.

Kho cần xử lý nhãn cũ theo quy trình: làm nhãn A không còn được dùng để xuất nhầm, gắn nhãn B nếu cần và giữ được mã kiện gốc để truy vết. Không làm mất lịch sử chỉ vì thay nhãn.

### Bước 5: B nhận hàng và đối chiếu

Chỉ xác nhận B đang giữ những kiện đã bàn giao thực tế. Ghi người giao, người nhận, điểm giao nhận, thời gian nghiệp vụ, mã kiện, tình trạng và bằng chứng theo quy định. Nếu B chỉ nhận một phần, các kiện chưa nhận vẫn nằm ở kho và không được cập nhật đồng loạt theo vận đơn.

## 4. Nhánh thứ hai: A đã tiếp nhận hàng

Khi A đã nhận vật lý, thao tác đổi phân công không thể thay thế việc lấy lại hoặc bàn giao hàng. Trách nhiệm quản giữ được nối bằng các bàn giao có kiểm chứng.

Có hai cách vận hành thường cần phân tích:

- **A trả về điểm kiểm soát, sau đó kho giao cho B.** Có hai bàn giao riêng: A → kho và kho → B. Kho cần năng lực nhận, kiểm đếm, lưu tạm và xuất lại.
- **A bàn giao trực tiếp cho B tại điểm được duyệt.** Cần thống nhất bên tổ chức, điểm bàn giao, danh sách kiện, bằng chứng và cách xử lý chênh lệch. Không giả lập một lần “nhập kho” nếu hàng không qua kho.

Việc trả về điểm kiểm soát để chuyển đối tác không mặc nhiên là hoàn hàng về người bán hoặc hoàn tất yêu cầu trả hàng thương mại. Lý do luân chuyển phải được ghi đúng để không kích hoạt nhầm quy trình hoàn tiền hay kết thúc đơn.

### 4.1. Lập kế hoạch thu hồi hoặc bàn giao

Trước hết xác định hàng đang ở kho A, đang trên xe, đã chuyển qua trung tâm khác hay đã ra tuyến giao. Chọn điểm dừng thực tế và người chịu trách nhiệm điều phối. Nếu hàng đang di chuyển, không ghi nhận “đã thu hồi” chỉ vì đã gửi yêu cầu.

Kế hoạch phải trả lời:

- Những kiện nào A phải giao ra và những kiện nào không còn thuộc phạm vi chuyển?
- Ai được nhận thay cho B hoặc cho kho, và cách xác minh thẩm quyền nhận là gì?
- A phải giữ nguyên nhãn, niêm phong, chứng từ nào đến lúc đối chiếu?
- Nếu thiếu kiện, rách bao bì hoặc không khớp số lượng, phần nào được nhận và phần nào cần cách ly xử lý?
- Khi nào B được bắt đầu chặng tiếp theo, và ai xử lý nếu quá hạn bàn giao?

### 4.2. Đối chiếu tại điểm chuyển giao

Bảng kê dự kiến là danh sách phải kiểm tra, không phải bằng chứng mọi kiện đã được giao. Cần đối chiếu theo từng mã kiện và xác nhận kết quả:

| Kết quả đối chiếu | Ghi nhận đúng | Việc tiếp theo |
|---|---|---|
| Đúng mã, đủ kiện, tình trạng chấp nhận được | Bàn giao thành công cho các kiện đã nhận | Mở công việc của B trên đúng phạm vi |
| Thiếu một kiện | Chỉ xác nhận các kiện thực nhận; kiện thiếu còn ngoại lệ | Truy tìm và phân công người xử lý phần thiếu |
| Có kiện ngoài bảng kê | Ghi nhận kiện phát sinh, chưa gán nhầm vào yêu cầu | Xác minh nguồn và lệnh liên quan |
| Kiện hư hỏng hoặc niêm phong khác | Ghi tình trạng và bằng chứng, không dùng kết quả “nguyên vẹn” | Nhận có ghi chú hoặc từ chối theo thẩm quyền đã xác định |
| Hai bên không thống nhất kết quả | Giữ hồ sơ tranh chấp và người đang thực tế giữ kiện | Chặn bước không đủ căn cứ, yêu cầu xử lý ngoại lệ |

Không được chuyển trách nhiệm của kiện thiếu sang B chỉ vì B ký nhận một bảng kê tổng. Nếu thỏa thuận cho phép ký theo bao hoặc lồng hàng, BA phải mô tả rõ quan hệ bao chứa với kiện, điểm kiểm đếm bên trong và trách nhiệm khi phát hiện sai lệch. Không tự giả định ký nhận bao đồng nghĩa đã xác nhận đủ từng kiện bên trong.

### 4.3. Kích hoạt B và giữ nghĩa vụ còn lại của A

Sau bàn giao, cập nhật bên giữ hàng cho phần thực nhận; vận đơn B liên kết đến kiện và chặng còn lại. Vận đơn A có thể kết thúc với kết quả “chuyển đối tác” hoặc một mã tương đương được ánh xạ rõ, không phải “đã giao người nhận”.

A vẫn có thể còn nghĩa vụ đối soát phí phát sinh, giải trình kiện thiếu, cung cấp bằng chứng hoặc chuyển tiền COD đã thu. Vì vậy cần tách **kết thúc công việc vận chuyển** khỏi **đóng đối soát**. Không ép tất cả về một trạng thái “đã đóng”.

## 5. Mô hình trạng thái để tránh đổi nhầm trách nhiệm

Nên theo dõi riêng ba chiều trên từng kiện và chặng, thay vì dồn mọi ý nghĩa vào một cột trạng thái:

| Chiều theo dõi | Ví dụ giá trị | Câu hỏi nó trả lời |
|---|---|---|
| Công việc với đối tác | Chờ A nhận lệnh, A đang thực hiện, chờ dừng A, đã dừng A, B được phép nhận | Ai được thực hiện bước kế tiếp? |
| Quản giữ vật lý | Kho xuất đang giữ, A đang giữ, kho nhận lại, B đang giữ, đã giao người nhận, chưa xác minh | Hàng thực tế thuộc trách nhiệm quản giữ của ai? |
| Nghĩa vụ đối soát | Chưa có khoản thu, chờ đối soát A, chênh lệch đang xử lý, đã tất toán | Hàng và tiền còn vướng ở đâu? |

Tên trạng thái có thể khác giữa các hệ thống. Điều quan trọng là quy tắc chuyển phải nêu đủ điều kiện, sự kiện và phạm vi.

Một vòng đời yêu cầu chuyển tham khảo:

```mermaid
flowchart TD
    R["Đề nghị chuyển: chốt kiện và chặng"] --> V["Xác minh bên giữ và kiểm soát lệnh A"]
    V --> K{"Hiện trạng có đủ bằng chứng?"}
    K -->|Chưa rõ| X["Chờ xác minh; chặn lấy hoặc giao trùng"]
    X --> V
    K -->|Còn tại kho| C["Xác nhận dừng quyền lấy A có hiệu lực"]
    K -->|A đang giữ| H["Dừng phần việc cũ; duyệt kế hoạch bàn giao từ A"]
    C --> G["Kiểm tra lại hiện trạng; cho phép B nhận đúng phạm vi"]
    H --> G
    G --> N["Đối chiếu thực nhận theo từng kiện"]
    N -->|Nhận thiếu hoặc mâu thuẫn| E["Ghi kết quả từng kiện; mở ngoại lệ phần còn lại"]
    E --> N
    N -->|Đủ phạm vi đã chốt| F["Hoàn tất chuyển; giữ riêng đối soát còn mở"]
```

Sơ đồ mô tả vòng đời điều phối, không coi bước “cho phép B nhận” là bằng chứng B đã giữ hàng. Với nhánh A đang giữ, B chỉ được chạy chặng tiếp theo trên những kiện đã có xác nhận thực nhận; nếu B từ chối hoặc không đến thì vẫn giữ rõ bên đang quản giữ.

Các nhánh ngoại lệ gồm bị từ chối, chờ xử lý chênh lệch hoặc hủy yêu cầu chuyển. “Hoàn tất chuyển” phải chỉ rõ đây là hoàn tất đổi công việc khi chưa lấy hàng hay hoàn tất bàn giao vật lý. Không dùng cùng một nhãn mơ hồ cho cả hai mốc.

### Các quy tắc bất biến cần bảo vệ

- Với một kiện trên cùng một chặng đang thực hiện, không có hai quyền nhận hoặc giao hàng cùng có hiệu lực theo cách khiến hai bên cùng xử lý một việc. Phân công cho chặng kế tiếp có thể được chuẩn bị nhưng chưa được phép thực hiện trước điều kiện bàn giao.
- Mỗi thay đổi bên giữ hàng phải có căn cứ bàn giao; khi bằng chứng xung đột phải thể hiện ngoại lệ, không chọn tùy tiện một bên.
- Không ghi lùi hoặc xóa sự kiện đã xảy ra chỉ để làm khớp kế hoạch đổi đối tác. Điều chỉnh phải có lý do, người thực hiện và liên kết đến bản ghi bị điều chỉnh.
- Một kiện đã giao thành công không được tự quay về “chờ B nhận”. Phần hoàn trả hoặc giao bổ sung, nếu có, phải có công việc riêng đúng bản chất.
- Yêu cầu chuyển chỉ được hoàn tất theo danh sách kiện và kết quả đã xác nhận. Phần chưa chuyển không được che bởi trạng thái tổng.

## 6. Ma trận quyết định tại thời điểm yêu cầu chuyển

| Hiện trạng đã xác minh | Cách xử lý | Điều không được làm |
|---|---|---|
| Hàng còn ở kho, lệnh A chưa phát xuống tuyến | Dừng lệnh A, kiểm tra hiệu lực, phân công B | Tạo đồng thời hai quyền lấy hàng |
| Hàng còn ở kho, tài xế A đã nhận lệnh | Kiểm soát cả lệnh và cổng xuất, xác nhận thu hồi quyền lấy | Coi hủy trên màn hình là đủ để tài xế A biết |
| A đã lấy nhưng hệ thống chưa đồng bộ | Chuyển sang nhánh A đang giữ sau khi xác minh | Ghi hàng vẫn ở kho để tiếp tục đổi lệnh đơn giản |
| A đã giữ hàng, B đồng ý nhận thay | Tổ chức bàn giao có đối chiếu | Đổi tên bên giữ trước khi B thực nhận |
| Một phần ở kho, một phần A giữ | Tách phạm vi xử lý theo từng kiện | Áp một thao tác cho toàn bộ đơn |
| Một kiện đã giao, những kiện khác chưa giao | Giữ kết quả giao đã có; xét chuyển phần còn lại | Tạo yêu cầu giao lại kiện đã giao |
| A báo đã giao nhưng chưa có bằng chứng đủ điều kiện | Xác minh lần giao và khoản thu trước khi quyết định | Coi thiếu bằng chứng là chắc chắn chưa giao |
| A và kho khai khác nhau về bàn giao | Mở ngoại lệ trách nhiệm, bảo toàn nhật ký | Cho B đi lấy ở vị trí chưa xác minh |
| B từ chối nhận hoặc không đủ năng lực | Giữ rõ bên đang giữ và công việc bị dừng, chọn phương án khác theo thẩm quyền | Tự phục hồi lệnh A đã dừng mà không kiểm tra lại |

Nếu yêu cầu chuyển bị hủy sau khi hàng đã bàn giao cho B, không thể khôi phục A bằng cách “hoàn tác” dữ liệu. Muốn chuyển lại phải đánh giá hiện trạng mới và tạo một quy trình bàn giao phù hợp.

## 7. Nhật ký quét mã, sự kiện trễ và cập nhật trùng

Thay đối tác là lúc tích hợp dễ tạo ra sự thật khác nhau giữa kho, A và B. BA cần quy định cách xử lý sự kiện theo tác động đến vận hành, không chỉ yêu cầu hệ thống “đồng bộ thời gian thực”.

### 7.1. Dữ liệu tối thiểu để giải thích một sự kiện

Một sự kiện quét hoặc bàn giao nên đủ dữ liệu để xác định:

- Mã sự kiện nguồn, đối tác gửi và loại nghiệp vụ.
- Mã kiện, vận đơn, chặng và phiên bản phân công liên quan.
- Thời điểm nghiệp vụ xảy ra, thời điểm hệ thống nhận được và múi giờ sử dụng.
- Người hoặc thiết bị ghi nhận, điểm quét, bên giao và bên nhận nếu là bàn giao.
- Bằng chứng liên quan như bảng kê, chữ ký xác nhận, ảnh tình trạng hoặc bằng chứng giao hàng.
- Kết quả xử lý: đã áp dụng, trùng, chờ bổ sung, mâu thuẫn hoặc đã được điều chỉnh có kiểm soát.

Chỉ sử dụng dữ liệu theo dõi trong phạm vi được phép để điều phối, bàn giao và giải quyết sai lệch. Thông tin người nhận và bằng chứng giao hàng chỉ được cung cấp cho bên có vai trò cần thiết; A không tiếp tục nhận dữ liệu giao nhận mới ngoài phần việc, đối soát hoặc nghĩa vụ còn được phép truy cập.

### 7.2. Phân biệt sự kiện trùng và nghiệp vụ lặp thật

Một thiết bị gửi lại cùng mã sự kiện vì mất mạng không tạo thêm một lần bàn giao hay một khoản COD. Khi mã nguồn khác nhau nhưng nội dung có dấu hiệu trùng, cần quy tắc đối chiếu thêm theo kiện, loại nghiệp vụ, lần xử lý và chứng từ. Không chỉ dùng tiêu chí “hai quét gần nhau” vì có thể đó là hai thao tác hợp lệ khác nhau.

Ví dụ, quét vào điểm trung chuyển rồi quét xuất điểm đó là hai sự kiện khác nhau. Ngược lại, gửi lại ba lần cùng bằng chứng giao hàng của một lần giao không được tính thành ba lần giao thành công.

### 7.3. Không lấy thứ tự nhận thông điệp làm thứ tự thực tế

Giả sử yêu cầu chuyển được lập lúc 09:10 và hệ thống nhận sự kiện A lấy hàng lúc 09:18. Sự kiện cho biết việc lấy xảy ra lúc 09:05 khi thiết bị mất kết nối. Không được bỏ sự kiện chỉ vì nó đến sau yêu cầu chuyển. Cần kiểm tra tính xác thực, đối chiếu với kho và chuyển sang nhánh hàng đã được A nhận nếu bằng chứng phù hợp.

Ngược lại, nếu A ghi nhận lấy hàng sau thời điểm quyền lấy đã bị dừng có hiệu lực, đây là ngoại lệ cần xác minh, không phải lý do tự khôi phục lệnh cũ. Trong cả hai trường hợp:

1. Lưu sự kiện và thời điểm nhận để có dấu vết.
2. Đánh dấu xung đột với phiên bản phân công hiện tại.
3. Chặn công việc có nguy cơ lấy hoặc giao trùng trong phạm vi ảnh hưởng.
4. Xác minh vị trí và trách nhiệm với người phụ trách vận hành.
5. Áp dụng điều chỉnh có căn cứ, không âm thầm ghi đè lịch sử.

Thời gian thiết bị có thể sai. Khi đó cần dùng thêm bảng kê, xác nhận hai bên và chứng cứ tại điểm bàn giao; không mặc định đồng hồ thiết bị luôn quyết định đúng sai.

### 7.4. Hai điều phối viên cùng thay đối tác

Nếu hai người cùng mở một kiện, một người chuyển sang B và người kia chuyển sang C, chỉ yêu cầu dựa trên hiện trạng còn hiệu lực được phép tiếp tục. Khi phát hiện hiện trạng đã đổi, yêu cầu còn lại phải được kiểm tra lại. Không được để hai vận đơn đều có quyền lấy hàng chỉ vì hai thao tác cách nhau vài giây.

Tác động nghiệp vụ cần thấy rõ: kho có một danh sách được phép xuất hiện hành, bên điều phối biết yêu cầu nào thắng và yêu cầu nào phải xử lý lại. Các lần gửi lại cùng yêu cầu không được tạo thêm lệnh hoặc thêm phí như một nghiệp vụ mới.

## 8. Giữ đúng tiền COD và kết quả giao một phần

Đổi đối tác không làm mất nghĩa vụ COD đã phát sinh ở A và không tự chuyển khoản phải thu cũ thành khoản B phải thu. Cần tách:

- Tiền người nhận còn phải trả cho phần hàng chưa hoàn thành.
- Tiền A hoặc B đã thực tế thu.
- Tiền đối tác còn phải chuyển về theo bảng kê đối soát.
- Phí dịch vụ, khoản điều chỉnh và sai lệch đang chờ xử lý.

Số tiền giao cho B thu phải xuất phát từ chính sách phân bổ và số liệu đã xác nhận của đơn, không chỉ lấy tổng tiền đơn trừ một con số báo miệng. Đặc biệt cần làm rõ doanh nghiệp có cho phép giao và thu tiền theo phần hay không. Nếu không cho phép, không tự chia COD theo số kiện hoặc theo trọng lượng.

### Ví dụ đối soát khi một phần đã giao

Giả sử đơn `DH-640` có bốn kiện. Thỏa thuận trong ví dụ cho phép giao theo phần và phân bổ COD như sau, đơn vị là đồng:

| Kiện | COD được phân bổ | Hiện trạng tại lúc xét chuyển |
|---|---:|---|
| `K-640-1` | 250.000 | A đã giao thành công; bằng chứng giao và số tiền thu đã đối chiếu là 250.000 |
| `K-640-2` | 180.000 | A đang giữ, chưa giao |
| `K-640-3` | 120.000 | A đang giữ, chưa giao |
| `K-640-4` | 50.000 | Còn tại kho xuất, A chưa lấy |
| **Tổng** | **600.000** | Không có giảm giá, hoàn tiền hoặc thay đổi COD khác trong ví dụ |

Quyết định chuyển ba kiện chưa giao sang B tạo hai nhánh:

- `K-640-4`: kiểm soát và dừng lệnh lấy của A, sau đó kho giao cho B.
- `K-640-2`, `K-640-3`: A bàn giao có xác nhận cho B, hoặc trả về kho rồi kho giao B.

B chỉ được giao nhiệm vụ thu tổng cộng **350.000 đồng** cho ba kiện còn lại: 180.000 + 120.000 + 50.000. Không giao B thu lại 600.000 đồng. Kiện `K-640-1` không nằm trong yêu cầu chuyển và không sinh lần giao mới.

Khoản **250.000 đồng A đã thu** vẫn nằm trong đối soát A cho tới khi xác nhận chuyển tiền và phân bổ tương ứng. Nếu bảng kê A chỉ ghi 240.000 đồng, có chênh lệch **10.000 đồng** cần xử lý. Không đẩy chênh lệch này sang số tiền B phải thu, không đánh dấu A đã tất toán và không sửa bằng chứng giao hàng để làm khớp bảng kê.

Trong ví dụ này, 600.000 = 250.000 đã thu được xác nhận + 350.000 còn được giao B thu. Tiền A đã chuyển về là một chiều đối soát khác; không cộng tiền đã chuyển về thêm lần nữa vào tổng tiền khách đã trả.

Nếu A đã thu tiền nhưng chưa có bằng chứng giao phù hợp, hoặc người nhận khai số tiền khác, phần đó cần xác minh riêng. Có thể tiếp tục chuyển những kiện không bị ảnh hưởng nếu quy tắc cho phép, nhưng không dùng kết quả chuyển hàng để kết luận tranh chấp tiền đã được giải quyết.

## 9. Hồ sơ chuyển đối tác và chứng từ cần nối được với nhau

Không cần gom mọi dữ liệu vào một biểu mẫu duy nhất. Cần bảo đảm từ mã kiện có thể lần ra đầy đủ chuỗi quyết định và bàn giao.

| Nhóm dữ liệu | Nội dung cần lưu | Mục đích vận hành |
|---|---|---|
| Phạm vi | Mã yêu cầu chuyển, đơn, danh sách kiện, chặng, A, B | Tránh chuyển cả phần không được yêu cầu |
| Căn cứ quyết định | Lý do, người yêu cầu, người duyệt nếu cần, thời điểm, điều kiện áp dụng | Giải thích vì sao đổi và ai chịu trách nhiệm xử lý |
| Hiện trạng khi quyết định | Bên giữ gần nhất đã xác minh, lệnh đang mở, phiên bản phân công | Phát hiện thay đổi phát sinh trước khi thực hiện |
| Dừng công việc cũ | Lệnh A, trạng thái phản hồi, thời điểm có hiệu lực, phạm vi dừng | Kiểm soát quyền nhận hoặc giao cũ |
| Bàn giao | Bảng kê dự kiến, thực nhận theo kiện, tình trạng, bên giao/nhận, ngoại lệ | Chứng minh hàng đã chuyển đến đâu |
| Liên kết vận đơn | Vận đơn A, vận đơn B, quan hệ thay thế hoặc tiếp nối | Tra cứu lịch sử mà không xóa mã cũ |
| Giao hàng và COD | Lần giao đã có, bằng chứng giao, khoản thu, bảng kê, số dư và chênh lệch | Tránh giao trùng, thu trùng và đóng tiền sai |
| Kết thúc | Kết quả từng kiện, phần chưa xử lý, người phụ trách và hạn rà soát | Không để yêu cầu tổng che khuất ngoại lệ |

Đối với chứng từ giấy hoặc xử lý khi mất mạng, quy trình phải có cách nhập bù và đối chiếu sau khi kết nối lại. Bản ghi nhập bù cần giữ thời điểm nghiệp vụ gốc và nguồn chứng từ, không giả vờ mọi việc xảy ra tại thời điểm nhập hệ thống.

## 10. Tiêu chí nghiệm thu theo tình huống vận hành

Các tiêu chí dưới đây tập trung vào kết quả quan sát được tại kho, bộ phận điều phối và đối soát. Khi triển khai cần thay tên trạng thái, bằng chứng và thời hạn bằng quy tắc đã thống nhất với từng đối tác.

| Tình huống kiểm tra | Điều kiện và thao tác | Kết quả cần quan sát |
|---|---|---|
| Đổi khi chưa lấy hàng | Kiện còn tại kho; A đã nhận lệnh; yêu cầu chuyển B được duyệt | Kho chặn quyền lấy cũ; B chỉ được lấy sau kiểm tra điều kiện dừng; mã kiện và liên kết vận đơn được giữ |
| A mới tiếp nhận yêu cầu hủy | A trả phản hồi tiếp nhận nhưng chưa xác nhận dừng có hiệu lực | Yêu cầu còn chờ xử lý; không tự mở quyền lấy của B chỉ từ phản hồi này |
| A đã nhận hàng | Có bàn giao hợp lệ A nhận kiện; người dùng bấm chuyển B | Hệ thống yêu cầu kế hoạch bàn giao, vẫn hiển thị A đang giữ cho tới khi có kết quả thực tế |
| B chỉ nhận hai trong ba kiện | Bảng kê chuyển có ba kiện; chỉ hai kiện được xác nhận thực nhận | Chỉ hai kiện chuyển quản giữ sang B; kiện còn lại có ngoại lệ và người xử lý; yêu cầu không hiển thị nhận đủ |
| Quét trùng | Cùng sự kiện B nhận một kiện được gửi nhiều lần | Một kết quả nhận hiệu lực; không tăng số kiện, không thêm bàn giao, không tạo thêm nghĩa vụ tính theo lần nhận |
| Lần giao bị gửi lại | A gửi lại bằng chứng của một lần giao đã ghi nhận | Không phát sinh lần giao mới, không cộng lại tiền thu; vẫn tra cứu được các lần nhận thông điệp |
| Sự kiện lấy hàng đến muộn | Sự kiện A lấy trước yêu cầu chuyển đến sau khi đã chuẩn bị lệnh B | Sự kiện được lưu và kiểm tra; phạm vi rủi ro bị chặn, không xuất lần hai; kết quả xác minh quyết định nhánh xử lý |
| Cập nhật sai thứ tự | Sau khi B đã nhận, hệ thống nhận sự kiện A nhận hàng cũ thuộc chuỗi trước đó | Lịch sử được bổ sung đúng nguồn; không tự đưa bên giữ hiện tại về A hoặc mở lại lệnh A |
| Mất kết nối tại bàn giao | Hai bên dùng chứng từ theo quy trình dự phòng rồi nhập bù | Giữ thời điểm thực tế và bằng chứng; đối chiếu tránh ghi trùng; chỉ kết luận đủ khi phần bắt buộc đã xác nhận |
| Hai người điều phối đồng thời | Hai yêu cầu chọn B và C từ cùng hiện trạng ban đầu | Không có hai quyền thực hiện hiệu lực cho cùng kiện/chặng; yêu cầu dựa trên hiện trạng cũ phải kiểm tra lại |
| Đơn giao một phần | Dùng dữ liệu `DH-640`, chuyển ba kiện chưa giao | Kiện đã giao giữ nguyên kết quả; B có nhiệm vụ thu 350.000 đồng, không phải 600.000 đồng |
| Lệch COD ở A | A đã thu được xác nhận 250.000 đồng nhưng bảng kê ghi 240.000 đồng | Mở chênh lệch 10.000 đồng tại đối soát A; không cộng vào COD B và không tự tất toán A |
| Nhãn cũ còn trên kiện | B đến nhận một kiện đã được đổi phân công | Kho kiểm tra được phân công hiện hành và danh tính kiện; nhãn A không làm kiện xuất cho A lần nữa |
| B không đến nhận | A đã dừng; hàng vẫn ở kho hoặc đang chờ bàn giao theo kế hoạch | Hiển thị đúng bên giữ, có người xử lý và hạn rà soát; không tự ghi B đã nhận hoặc lặng lẽ mở lại A |

Ngoài kết quả đúng, cần kiểm tra kết quả bị chặn có thể hiểu và xử lý được. Thông báo “không thể chuyển” nên nêu rõ kiện nào đang do A giữ, đang chờ bằng chứng gì và ai phụ trách bước tiếp theo, thay vì buộc nhân viên đoán từ một lỗi chung.

## 11. Sản phẩm mẫu: hồ sơ chuyển đối tác đầu-cuối

### Kịch bản và dữ kiện đầu vào

Tiếp tục dữ liệu minh họa `DH-640` ở mục 8: tổng COD 600.000 đồng, cho phép giao theo phần theo đúng phân bổ đã nêu. Lúc 10:00, điều phối lập yêu cầu `CDP-640` chuyển ba kiện chưa giao sang B. `K-640-1` đã giao và thu 250.000 đồng có bằng chứng hợp lệ; A đang giữ `K-640-2`, `K-640-3`; kho xuất giữ `K-640-4`. B xác nhận đủ năng lực nhận ba kiện và thu 350.000 đồng còn lại. Bảng kê đối soát A mới ghi 240.000 đồng, chưa đủ để kết luận A đã tất toán.

Quy ước riêng của ví dụ: bàn giao phải có xác nhận hai bên theo mã kiện; B chỉ được giao chặng tiếp theo khi đã thực nhận. Thời điểm dưới đây cùng ngày, cùng múi giờ nghiệp vụ của kho. Đây là thiết kế minh họa cần được các bên phê duyệt trước vận hành, không phải thời hạn dịch vụ mặc định.

### Sản phẩm đầu ra: sổ quyết định và bàn giao

| Mốc | Sự kiện và bằng chứng | Kết quả công việc / bên giữ | Việc còn mở |
|---|---|---|---|
| 10:00 | Tạo `CDP-640`, lưu hiện trạng, danh sách ba kiện và liên kết vận đơn A; B nhận kế hoạch | Kho tạm khóa xuất `K-640-4` theo lệnh A; A vẫn giữ `K-640-2`, `K-640-3`; chưa ghi B đang giữ | Điều phối kiểm tra hiệu lực dừng A và tổ chức bàn giao |
| 10:15 | A xác nhận dừng quyền lấy `K-640-4` và dừng công việc giao hàng còn lại của `K-640-2`, `K-640-3`; kho đối chiếu `K-640-4` còn tại vị trí | Tạo/kích hoạt quyền B nhận đúng phạm vi; giữ liên kết vận đơn cũ, mới và mã kiện gốc | Quyền nhận không thay thế xác nhận thực nhận |
| 10:30 | Bảng kê `BG-640-AB` dự kiến hai kiện; A và B chỉ xác nhận thực nhận `K-640-2`; `K-640-3` chưa có tại điểm bàn giao | B giữ `K-640-2`; A vẫn là bên quản giữ gần nhất đã xác nhận của `K-640-3`, đồng thời hiển thị ngoại lệ chờ xác minh vị trí | Điều phối A chịu trách nhiệm tìm `K-640-3`, rà soát lúc 11:00; không mở giao chặng sau cho kiện này |
| 10:40 | Kho và B xác nhận giao `K-640-4` trên `BG-640-KB`; nhận lại bản tin quét này hai lần với cùng mã sự kiện | Một bàn giao có hiệu lực; B giữ `K-640-4`; không tăng số kiện hay COD | Yêu cầu chuyển mới nhận 2/3 kiện, chưa hoàn tất |
| 11:15 | A đưa `K-640-3` đến; đối chiếu mã/tình trạng và hai bên xác nhận bổ sung trên `BG-640-AB` | B giữ đủ ba kiện; hoàn tất chuyển phạm vi `CDP-640`; A không còn quyền giao các kiện đã chuyển | Đối soát A còn chênh lệch 10.000 đồng; người phụ trách đối soát tiếp tục xử lý |

Bản ghi phạm vi cuối cùng phải đủ để nhân viên tiếp tục làm việc mà không cần suy từ trạng thái tổng:

| Kiện | Phạm vi yêu cầu | Bên giữ / kết quả sau 11:15 | COD giao B thu | Hồ sơ nối được |
|---|---|---|---:|---|
| `K-640-1` | Không chuyển | Đã giao người nhận bởi A; giữ nguyên lần giao và bằng chứng | 0 đồng | Bằng chứng giao A, khoản đã thu 250.000 đồng và bảng kê A |
| `K-640-2` | A bàn giao B | B thực nhận lúc 10:30 | 180.000 đồng | `CDP-640`, vận đơn A/B, `BG-640-AB` theo kiện |
| `K-640-3` | A bàn giao B | B thực nhận lúc 11:15; ngoại lệ thiếu tại điểm hẹn đã có kết quả | 120.000 đồng | `CDP-640`, hồ sơ ngoại lệ và xác nhận bổ sung `BG-640-AB` |
| `K-640-4` | Đổi lệnh lấy tại kho | B thực nhận lúc 10:40 | 50.000 đồng | Xác nhận dừng A, vận đơn B, `BG-640-KB` và mã sự kiện chống trùng |
| **Tổng** | **Chuyển 3/3 kiện được chọn** | **Hoàn tất chuyển, không phải hoàn tất giao khách** | **350.000 đồng** | **Đối soát A vẫn mở riêng** |

Sau khi chuyển, B tiếp tục giao theo các lần giao của mình và cung cấp bằng chứng theo quy tắc hiện hành. Chưa có dữ kiện B đã giao khách hoặc đã thu tiền nên sản phẩm mẫu không ghi nhận hai kết quả đó. Chênh lệch ở A = 250.000 đồng đã thu được xác nhận − 240.000 đồng trên bảng kê = 10.000 đồng; phải xác minh đúng bản chất bảng kê và khoản thiếu, không tự biến chênh lệch thành tiền người nhận còn nợ.

### Ba quyết định thiết kế và lý do

1. **Chốt phạm vi bằng mã kiện và chặng, không bằng tên đơn:** cùng `DH-640` có kiện đã giao, kiện A giữ và kiện tại kho. Giữ nguyên `K-640-1` tránh tạo lại lần giao và thu lại tiền đã trả.
2. **Tách quyền thực hiện khỏi quản giữ vật lý:** mốc 10:15 chỉ cho B được nhận, còn các mốc 10:30, 10:40 và 11:15 mới đổi bên giữ theo từng xác nhận. Nhờ vậy kho không xuất nhầm và điều phối không tìm hàng ở B khi B chưa nhận.
3. **Tách hoàn tất chuyển hàng khỏi tất toán COD:** `CDP-640` có thể kết thúc khi đủ ba bàn giao dù hồ sơ tiền A chưa đóng. Nhờ đó không treo hàng chỉ để chờ khớp tiền, cũng không che khoản chênh lệch bằng trạng thái chuyển thành công.

Nhánh biên ở 10:30 không bị “chữa” bằng ký nhận toàn bộ bảng kê: chỉ `K-640-2` đổi quản giữ. Nếu hết hạn rà soát mà `K-640-3` vẫn chưa rõ, yêu cầu giữ kết quả một phần, lưu ngoại lệ, người xử lý và hạn mới; không tự đánh dấu B nhận đủ. Nếu sau 11:15 nhận lại sự kiện A tiếp nhận `K-640-3` thuộc chặng trước, bổ sung lịch sử và kiểm tra chứng cứ, không tự đưa bên giữ hiện tại về A.

### Tiêu chí nghiệm thu của sản phẩm mẫu

| Mã | Given — dữ kiện đã có | When — thao tác/sự kiện | Then — kết quả kiểm chứng được |
|---|---|---|---|
| AC-01 | Kho còn `K-640-4`, A mới báo tiếp nhận yêu cầu dừng | Điều phối yêu cầu mở quyền lấy của B | Chưa cho B lấy; chỉ mở sau khi xác nhận dừng có hiệu lực và kiểm tra lại hiện trạng |
| AC-02 | Bảng kê A → B có `K-640-2`, `K-640-3` | B chỉ xác nhận `K-640-2` | Chỉ kiện 2 đổi sang B; kiện 3 có ngoại lệ và người xử lý, không ghi nhận đủ |
| AC-03 | Bàn giao kho → B của `K-640-4` đã được áp dụng | Cùng mã sự kiện được gửi lại | Một lần nhận có hiệu lực; tổng kiện và COD không tăng |
| AC-04 | Đã có đủ ba bàn giao hợp lệ, A còn lệch COD 10.000 đồng | Điều phối hoàn tất `CDP-640` | Chuyển hàng hoàn tất; đối soát A vẫn mở, B chỉ được thu 350.000 đồng |
| AC-05 | `K-640-1` đã giao và thu tiền được xác nhận | Tạo hoặc hoàn tất yêu cầu chuyển ba kiện còn lại | Không tạo vận đơn/lần giao mới hay nghĩa vụ thu mới cho kiện 1 |

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| B đồng ý nhận việc thì cập nhật ngay “B đang giữ” | Nhầm cam kết năng lực với nhận hàng vật lý; điều phối tìm sai nơi và không xác định được trách nhiệm khi thiếu kiện | Giữ riêng “B được phép nhận” và “B thực nhận”; chỉ đổi quản giữ theo mã kiện có bàn giao đủ bằng chứng |
| A phản hồi nhận yêu cầu hủy thì mở ngay lệnh lấy B | Nhầm phản hồi tiếp nhận với dừng có hiệu lực; tài xế A vẫn có thể đến kho | Ghi riêng hai mốc; kho chặn xuất A và kiểm tra xác nhận dừng đúng phạm vi trước khi cho B lấy |
| Chuyển toàn bộ đơn trong khi chỉ một phần chưa giao | Dùng trạng thái tổng thay dữ kiện theo kiện; phát sinh giao lại kiện thành công hoặc B chịu trách nhiệm kiện chưa nhận | Chọn danh sách kiện/chặng; ví dụ chỉ chuyển `K-640-2/3/4`, giữ nguyên kết quả `K-640-1` |
| Ghi đè bên giữ bằng thông điệp nhận sau cùng | Coi thời gian nhận thông điệp là thứ tự nghiệp vụ; sự kiện A cũ làm lùi bên giữ từ B về A | Đối chiếu thời điểm nghiệp vụ, chuỗi bàn giao và phiên bản phân công; lưu sự kiện trễ, mở xung đột nếu cần, không ghi đè tự động |
| Mỗi lần gửi lại quét hoặc bằng chứng giao đều cộng thêm một lần nhận/thu | Thiếu định danh nghiệp vụ và quy tắc chống trùng; sai số kiện, phí hoặc COD | Cùng mã nguồn chỉ có một kết quả hiệu lực; mã khác nhưng nghi trùng phải đối chiếu kiện, lần xử lý và chứng từ trước khi cộng |
| Đóng cả hồ sơ A khi bàn giao đủ cho B | Gộp công việc vận chuyển với đối soát; mất dấu tiền A đã thu hoặc khoản thiếu | Tách trạng thái chuyển và trạng thái tiền; 10.000 đồng lệch ở A vẫn có hồ sơ xử lý riêng, không tăng COD B |
| B không nhận nên bấm khôi phục lệnh A đã dừng | Giả định hoàn tác dữ liệu có thể phục hồi quyền thực hiện an toàn; có thể A đã đổi tuyến hoặc hàng đã chuyển nơi | Kiểm tra lại bên giữ, năng lực và phân công hiện hành; chỉ tạo/khôi phục công việc theo phê duyệt mới, không xóa lịch sử dừng |

## Bài thực hành

Mỗi bài dưới đây là một tình huống độc lập; không cộng dồn hàng, tiền hoặc mốc sự kiện giữa các bài. Các chính sách cho phép nhận có ghi chú hoặc thu theo phần chỉ áp dụng trong đúng bài được nêu.

### Bài 1 — Kiểm soát đổi lệnh khi hàng còn tại kho

Đơn `DH-101` có `K-101-1` và `K-101-2`, đều đã được kho kiểm tra còn tại vị trí xuất. A đã nhận lệnh lấy cả hai kiện, chưa có bàn giao. B đồng ý nhận thay. A trả lời “đã tiếp nhận yêu cầu dừng”, chưa xác nhận dừng có hiệu lực; kho có khả năng chặn xuất theo lệnh cũ. Không có COD trong bài.

**Đầu ra:** lập bảng cho hai mốc: (a) hiện tại; (b) sau khi A xác nhận dừng có hiệu lực và kho kiểm tra lại hàng còn đủ. Ở mỗi mốc nêu bên giữ, quyền lấy của A/B, việc kho cần làm và căn cứ để cập nhật B thực nhận. Không được coi mốc (b) tự nó là bàn giao.

### Bài 2 — Nhận một phần và quét trùng tại điểm bàn giao

Yêu cầu `CDP-202` gồm ba kiện `K-202-1`, `K-202-2`, `K-202-3`, đều đã có xác nhận A tiếp nhận. A đã dừng công việc giao cũ, B được phép tiếp nhận tại điểm đã duyệt. Bảng kê có cả ba kiện. B và A cùng xác nhận B thực nhận kiện 1 và kiện 2; sự kiện nhận kiện 1 mang mã `EV-202-1` được gửi hai lần. Kiện 2 rách bao ngoài; người có thẩm quyền đã cho nhận có ghi chú và hai bên lưu ảnh/tình trạng. Kiện 3 không có mặt, chưa rõ vị trí. Không có COD.

**Đầu ra:** lập kết quả theo từng kiện, số kiện B thực nhận có hiệu lực, trạng thái yêu cầu tổng và hồ sơ còn thiếu để đóng ngoại lệ. Viết hai tiêu chí Given–When–Then cho gửi lại `EV-202-1` và nhận thiếu kiện 3.

### Bài 3 — Chọn nhánh khi sự kiện lấy hàng đến muộn

Đơn `DH-915` có ba kiện. Tại 14:00, điều phối yêu cầu chuyển công việc còn lại từ A sang B vì A không đáp ứng được kế hoạch xử lý tiếp theo.

- `K-915-1`: còn ở kho xuất; A đã nhận lệnh lấy nhưng chưa có bàn giao vật lý.
- `K-915-2`: bảng kê có xác nhận A nhận lúc 13:40; A báo đang giữ tại điểm tập kết.
- `K-915-3`: màn hình trung tâm còn ghi chờ lấy. Đến 14:08, thiết bị A đồng bộ một bản ghi lấy hàng có thời điểm nghiệp vụ 13:55. Kho chưa xác minh bản ghi này.
- B đồng ý nhận các kiện sau khi đủ điều kiện chuyển. Chưa có kiện nào được giao người nhận hoặc phát sinh COD.

Hãy xác định:

1. Kiện nào đi theo nhánh dừng lệnh lấy, kiện nào cần bàn giao vật lý, kiện nào phải xác minh trước?
2. Có thể đánh dấu cả đơn là “B đang giữ” ngay lúc B đồng ý nhận không?
3. Những bằng chứng nào cần kiểm tra cho `K-915-3`, và xử lý thế nào nếu xác nhận A đã nhận lúc 13:55?
4. Khi B chỉ nhận `K-915-1` và `K-915-2`, kết quả yêu cầu chuyển phải thể hiện gì?

### Bài 4 — Thiết kế chuyển phần còn lại và đối soát tiền

Đơn `DH-704` được phép giao/thu theo phần, phân bổ COD cố định: `K-704-1` = 360.000 đồng; `K-704-2` = 240.000 đồng; `K-704-3` = 100.000 đồng. Không có phí điều chỉnh, giảm giá hay hoàn tiền. A đã giao kiện 1 và thu đủ 360.000 đồng có bằng chứng hợp lệ; bảng kê chuyển tiền về mới xác nhận 350.000 đồng cho khoản này. Kiện 2 do A giữ, chưa giao; kiện 3 còn ở kho, A đã nhận lệnh nhưng chưa lấy. B đủ năng lực nhận hai kiện chưa giao; chưa có bàn giao nào cho B.

**Đầu ra:** (1) bảng phạm vi chuyển và nhánh thực hiện theo kiện; (2) phép tính COD B được giao thu và nghĩa vụ A còn mở; (3) ba tiêu chí Given–When–Then kiểm tra không giao lại kiện 1, không mở quyền B quá sớm và không đẩy lệch tiền A sang B.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Bài 1

| Mốc | Bên giữ / quyền thực hiện | Việc kho và điều phối phải làm |
|---|---|---|
| (a) A mới tiếp nhận yêu cầu dừng | Kho giữ cả hai kiện; chưa có căn cứ tuyên bố quyền A đã bị thu hồi toàn tuyến; B chưa được lấy | Chặn xuất lệnh A tại kho, theo dõi xác nhận dừng đúng hai kiện/chặng; không cho hai bên cùng nhận |
| (b) A xác nhận dừng có hiệu lực, kho kiểm tra lại đủ hàng | Kho vẫn giữ; quyền A đã dừng, B có thể được mở quyền nhận theo phân công hiện hành | Liên kết vận đơn A/B, kiểm soát nhãn cũ và mã kiện; đối chiếu khi B đến, chỉ ghi B giữ từng kiện sau bàn giao hợp lệ |

Lý do: xác nhận dừng xử lý xung đột quyền lấy, không chứng minh B đã đến lấy. Nếu hiện trạng đổi trước khi B nhận, phải kiểm tra lại thay vì dùng kết quả kiểm tra cũ.

### Bài 2

- `K-202-1`: B thực nhận một lần; hai thông điệp `EV-202-1` không tạo hai kiện hay hai bàn giao hiệu lực.
- `K-202-2`: B thực nhận có ghi chú tình trạng, liên kết quyết định cho nhận và ảnh; không ghi “nguyên vẹn” vì dữ kiện không cho phép.
- `K-202-3`: giữ A là bên quản giữ gần nhất đã xác nhận, đồng thời mở ngoại lệ chưa rõ vị trí. Không khẳng định đã tìm thấy tại kho A và không gán sang B.
- Tổng B nhận **2/3 kiện**; yêu cầu chuyển một phần. Cần người phụ trách A/điều phối, hạn rà soát, kết quả xác minh vị trí/tình trạng và xác nhận bàn giao bổ sung hoặc quyết định xử lý có thẩm quyền mới được kết thúc phần thiếu đúng bản chất.

**GWT-1:** Given `EV-202-1` đã áp dụng, When nhận lại cùng mã sự kiện, Then giữ một lần nhận hiệu lực và tổng B nhận vẫn là hai kiện; lý do là gửi lại thông điệp không phải nghiệp vụ nhận mới.

**GWT-2:** Given bảng kê có ba kiện, When chỉ hai kiện có xác nhận thực nhận, Then chỉ hai kiện đổi bên giữ và kiện 3 có ngoại lệ/người xử lý; lý do là bảng kê dự kiến không thay cho kiểm đếm thực tế.

### Bài 3

- `K-915-1` có thể đi theo nhánh hàng còn ở kho, nhưng phải kiểm soát quyền lấy của A và kiểm tra lại hiện trạng trước khi B nhận.
- `K-915-2` cần bàn giao A → B hoặc A → kho → B. Đồng ý nhận việc không thay thế xác nhận nhận hàng.
- `K-915-3` phải chờ đối chiếu nhật ký quét, người giao tại kho, bảng kê và vị trí kiện. Việc thông điệp đến lúc 14:08 không phủ nhận khả năng đã lấy lúc 13:55. Nếu được xác nhận, xử lý như A đang giữ, không tiếp tục nhánh hàng còn tại kho.
- Không cập nhật toàn đơn thành B đang giữ khi mới có cam kết nhận. Nếu B chỉ nhận hai kiện, chỉ hai kiện đó có kết quả chuyển quản giữ; kiện thứ ba phải giữ trạng thái đã xác minh hoặc ngoại lệ đang mở, với người phụ trách rõ ràng.

Lý do chung: dùng thời điểm và chứng cứ nghiệp vụ để phân nhánh, không dùng thời điểm B đồng ý hoặc thời điểm nhận thông điệp làm bằng chứng đổi quản giữ. Nếu `K-915-3` được xác nhận A đã nhận lúc 13:55 thì phải lập bàn giao từ A, không cho B lấy lần hai tại kho.

### Bài 4

| Kiện | Quyết định và nhánh chuyển | COD B được giao thu |
|---|---|---:|
| `K-704-1` | Loại khỏi phạm vi chuyển, giữ lần giao thành công của A | 0 đồng |
| `K-704-2` | Dừng phần việc A, bàn giao A → B hoặc A → kho → B có đối chiếu | 240.000 đồng |
| `K-704-3` | Chặn xuất A, xác nhận dừng có hiệu lực, kiểm tra lại rồi kho giao B | 100.000 đồng |

B được giao thu **340.000 đồng = 240.000 + 100.000**. Khách đã trả 360.000 đồng cho A; A mới chuyển về 350.000 đồng được xác nhận nên còn **10.000 đồng** cần đối soát theo dữ kiện bài. Tổng COD 700.000 = 360.000 đã thu + 340.000 còn thu; không cộng 350.000 đồng chuyển về thêm lần nữa vì đó là dịch chuyển của khoản đã thu.

**GWT-1:** Given kiện 1 đã giao và thu đủ có bằng chứng, When chuyển phần chưa giao sang B, Then kiện 1 không có công việc giao/thu mới. Điều này tránh thu lại tiền khách đã trả.

**GWT-2:** Given kiện 2 A đang giữ và kiện 3 ở kho nhưng chưa xác nhận dừng có hiệu lực, When B nhận kế hoạch, Then chưa ghi B đang giữ; kiện 3 chưa được B lấy, kiện 2 chỉ mở giao chặng sau khi B thực nhận. Đồng ý nhận kế hoạch không thay thế kiểm soát quyền cũ và bàn giao.

**GWT-3:** Given A đã thu 360.000 đồng và mới chuyển về 350.000 đồng, When hoàn tất chuyển hai kiện còn lại, Then B vẫn được giao thu 340.000 đồng và đối soát A còn mở 10.000 đồng. Trách nhiệm chuyển tiền A không trở thành khoản khách còn nợ B.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “bên giữ hàng”, “bên được thực hiện bước kế tiếp” và “bên còn nghĩa vụ đối soát” phải là ba thông tin riêng?
2. “A tiếp nhận yêu cầu hủy” khác “dừng quyền lấy A có hiệu lực” ở điểm nào đối với cổng xuất kho?
3. Vì sao B không đến nhận không đủ để tự mở lại lệnh A đã dừng?
4. Một sự kiện A nhận hàng đến sau khi B đã nhận có nhất thiết làm bên giữ hiện tại quay về A không? Cần đối chiếu gì?
5. Thu hồi từ A về kho để chuyển B có đồng nghĩa hoàn hàng thương mại cho người bán không?
6. Yêu cầu chuyển có thể hoàn tất trong khi đối soát A còn mở không, và điều kiện nào ngăn việc dùng trạng thái tổng che mất khoản tiền còn vướng?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Ba thông tin trả lời ba trách nhiệm khác nhau:** A có thể đang giữ, B được chuẩn bị nhận và A vẫn còn tiền chưa chuyển về. Gộp chung sẽ đổi bên giữ quá sớm hoặc đóng nhầm nghĩa vụ tiền.
2. **Tiếp nhận chỉ xác nhận thông điệp đã đến:** tài xế/lệnh cũ có thể còn hoạt động. Kho cần chặn xuất nhầm và kiểm tra bằng chứng dừng đúng phạm vi có hiệu lực trước khi cho B lấy.
3. **Hiện trạng và năng lực có thể đã thay đổi:** A có thể đã đổi kế hoạch, hàng có thể đã di chuyển. Phải kiểm tra lại và phân công theo thẩm quyền; không dùng hoàn tác dữ liệu như một bàn giao hay một xác nhận năng lực mới.
4. **Không nhất thiết:** đó có thể là sự kiện lịch sử đến muộn hoặc một sự kiện mâu thuẫn. Đối chiếu mã kiện/chặng, thời điểm nghiệp vụ và nhận tin, phiên bản phân công, chuỗi bàn giao và bằng chứng; chỉ điều chỉnh có căn cứ, không chọn bản tin đến cuối làm sự thật mới.
5. **Không:** đây có thể chỉ là luân chuyển vận hành để đổi nhà vận chuyển. Phải ghi đúng lý do và công việc để không kích hoạt nhầm hoàn tiền, trả hàng người bán hoặc kết thúc đơn thương mại.
6. **Có, nếu phần chuyển đã đủ điều kiện hoàn tất theo từng kiện:** đối soát phải có trạng thái riêng, số tiền còn mở, chứng từ, người phụ trách và hạn rà soát. Chuyển hàng xong không phải bằng chứng A đã tất toán tiền.

</details>

## Checklist nghiệm thu

- [ ] Danh sách chuyển chỉ rõ từng mã kiện, chặng, vận đơn A/B; kiện đã giao thành công không sinh lại công việc giao hoặc thu.
- [ ] Mỗi kiện được phân nhánh từ bằng chứng hiện trạng; trường hợp chưa rõ bên giữ có ngoại lệ và không tự mở quyền lấy trùng.
- [ ] Phản hồi tiếp nhận dừng và dừng có hiệu lực được phân biệt; kho có cách chặn xuất theo lệnh cũ trong thời gian chờ.
- [ ] Trước khi B nhận, có kiểm tra năng lực, thẩm quyền và hiện trạng còn hiệu lực; một kiện/cùng chặng không có hai quyền thực hiện xung đột.
- [ ] Mỗi đổi bên giữ truy được bên giao/nhận, thời điểm nghiệp vụ, điểm giao, mã kiện, tình trạng và bằng chứng bắt buộc.
- [ ] Thử nhận thiếu/hư hỏng/kiện ngoài bảng kê; chỉ phần thực nhận đổi quản giữ, phần chưa xử lý có người phụ trách và hạn rà soát.
- [ ] Gửi lại cùng quét và cùng bằng chứng giao không tăng số kiện, lần giao, phí theo lần hoặc tiền COD đã ghi nhận.
- [ ] Sự kiện trễ hoặc sai thứ tự được lưu/đối chiếu, không tự làm lùi bên giữ hay mở lại quyền A; đồng hồ thiết bị sai có cách xác minh bổ sung.
- [ ] Nhập bù sau mất mạng giữ thời điểm thực tế và nguồn chứng từ, được kiểm tra trùng trước khi cập nhật kết quả.
- [ ] COD B được tính từ phân bổ được phép và khoản đã thu có chứng cứ; khoản A đã chuyển về không bị cộng hai lần và lệch A không đẩy sang B.
- [ ] Hoàn tất chuyển kiểm tra đủ kết quả từng kiện; đối soát chưa xong vẫn có số dư, trạng thái, người xử lý và không bị tự tất toán.
- [ ] Quyền xem dữ liệu người nhận/bằng chứng của A và B chỉ bao phủ công việc hoặc nghĩa vụ còn được phép; nhãn cũ không làm mất mã kiện gốc hay tạo quyền xuất sai.

## 12. Điểm cần chốt trước khi đưa quy trình vào vận hành

Đối với từng tuyến và đối tác, BA cần làm rõ thời điểm dừng lệnh có hiệu lực, bằng chứng xác nhận tiếp nhận vật lý, phạm vi được giao một phần, phương thức phân bổ COD và cách giải quyết sự kiện đến muộn. Kho cần biết một kiện được phép giao cho ai ngay tại cổng xuất; điều phối cần thấy kiện nào còn mắc ở A; đối soát cần biết tiền nào vẫn thuộc nghĩa vụ của A.

Một quy trình thay đối tác đáng tin cậy giữ được ba đường liên tục: **lịch sử lệnh**, **chuỗi bàn giao hàng** và **dòng tiền thu hộ**. Nếu một đường chưa đủ căn cứ, phải hiển thị phần chờ xử lý thay vì dùng một trạng thái hoàn tất để che đi khoảng trống.

## Tài liệu tham khảo

1. [GS1 — EPCIS và Core Business Vocabulary](https://www.gs1.org/standards/epcis): tra cứu mô hình sự kiện quan sát hàng hóa, thời gian, địa điểm và ngữ nghĩa bước nghiệp vụ để nối nhật ký giữa các bên; chuẩn trao đổi sự kiện không tự quyết định bên nào chịu trách nhiệm theo hợp đồng.
2. [GS1 — Traceability và Global Traceability Standard](https://www.gs1.org/standards/traceability): tra cứu nhận diện đối tượng, sự kiện theo dõi và dữ liệu cần giữ qua các điểm chuyển giao; dùng để rà khoảng trống trong chuỗi bàn giao khi thay đối tác.
3. [GS1 — Serial Shipping Container Code (SSCC)](https://www.gs1.org/standards/id-keys/sscc): tra cứu định danh đơn vị logistics và cách nối nhận diện vật lý với dữ liệu. Không đồng nhất SSCC của bao/lồng hàng với bằng chứng đã kiểm đủ từng kiện bên trong hoặc với mã đơn hàng.

Các chuẩn trên hỗ trợ mô hình hóa dữ liệu và truy xuất; điều kiện hủy lệnh, chuyển trách nhiệm, giao một phần, phân bổ COD và thời hạn xử lý phải lấy từ quy trình/thỏa thuận đã được doanh nghiệp và đối tác chấp thuận.
