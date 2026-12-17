# Xác nhận xe rời điểm đi và cập nhật thời gian đến dự kiến

> **Trọng tâm bài học:** Xác nhận đúng lần khởi hành của chặng, đúng tập kiện thực sự rời kho và đúng bằng chứng trước khi cập nhật thông tin cho điểm nhận. **Nguyên tắc cốt lõi:** Khởi hành là sự kiện thực tế cần truy vết, còn ETA là dự báo phải có mốc đích, nguồn và thời điểm quan sát; không dùng dự báo thay bằng chứng hoặc kéo trạng thái toàn vận đơn theo một phần hàng.

## Mục tiêu học tập

- Phân biệt giờ kế hoạch, giờ thực tế, giờ tiếp nhận sự kiện và ETA của từng chặng.
- Xác định điều kiện cấp phép xuất bến, bằng chứng khởi hành và phạm vi kiện được cập nhật.
- Tính ETA đến cổng từ thời điểm quan sát, thời gian di chuyển và các khoảng dừng không bị tính lặp.
- Thiết kế quy tắc xử lý quét trùng, mất kết nối, bản tin trái thứ tự và hàng đi một phần mà vẫn giữ lịch sử.
- Viết tiêu chí nghiệm thu kiểm chứng được việc thông báo điểm nhận, hiệu chỉnh sự kiện và tách biệt COD với trạng thái vận chuyển.

## 1. Mục đích nghiệp vụ

Trong vận tải và trung chuyển, một chuyến xe được gán giờ xuất phát chưa có nghĩa xe đã rời điểm đi. Xe có thể đang chờ xếp nốt hàng, chờ chứng từ, đổi tài xế hoặc chưa qua cổng. Nếu hệ thống ghi nhận “đang trung chuyển” quá sớm, điểm đến có thể bố trí nhân sự sai giờ, bộ phận chăm sóc khách hàng đưa thông tin không đúng, còn việc truy trách nhiệm khi thiếu kiện trở nên khó khăn.

Bài học tập trung vào hai quyết định nghiệp vụ:

- **Khi nào được xác nhận một chặng vận chuyển thực sự đã khởi hành?** Xác nhận này áp dụng cho chuyến, chặng và tập kiện nào, dựa trên bằng chứng gì?
- **Khi nào và bằng cách nào phải cập nhật thời gian đến dự kiến?** Điểm đến cần biết dự báo mới đáng tin đến đâu, thay đổi vì lý do nào và phải điều chỉnh kế hoạch ra sao.

Đầu ra cần phân tích không chỉ là hai ô “giờ đi” và “giờ đến”. Đó là tập quy tắc nối lịch chạy xe, bảng kê hàng, nhật ký quét mã, sự kiện ra cổng, bằng chứng bàn giao và các phiên bản dự báo thời gian đến.

Phạm vi ở đây là hàng hóa thông thường giữa các điểm khai thác logistics. Không đồng nhất nghiệp vụ này với giao hàng chặng cuối, thu tiền khách hoặc xác nhận khách đã nhận hàng.

## 2. Xác định đúng đối tượng được cập nhật

### 2.1. Đơn hàng, kiện hàng, vận đơn và lần giao

| Đối tượng | Ý nghĩa trong bài toán | Điều không được suy diễn từ việc xe khởi hành |
|---|---|---|
| Đơn hàng | Yêu cầu thương mại hoặc yêu cầu dịch vụ, có thể gồm nhiều mặt hàng và nhiều kiện | Tất cả hàng của đơn đều đi trên cùng xe |
| Kiện hàng | Đơn vị vật lý có mã để quét và theo dõi qua các điểm | Một kiện được quét lên xe nghĩa là xe đã đi |
| Vận đơn | Hồ sơ vận chuyển liên kết hàng hóa, điểm nhận, điểm giao và các điều kiện dịch vụ theo mô hình của doanh nghiệp | Mọi kiện thuộc vận đơn cùng khởi hành nếu thực tế chỉ một phần được xếp |
| Lần giao | Một lần thực hiện giao cho người nhận ở chặng giao hàng, có kết quả và bằng chứng riêng | Xe trung chuyển rời kho tạo ra một lần giao thành công hoặc một lần giao thất bại |
| Chuyến xe | Đơn vị điều phối vận tải, gắn phương tiện, nhân sự và lịch trình | Mọi chặng của chuyến đã khởi hành ngay khi chặng đầu bắt đầu |
| Chặng | Phần hành trình từ một điểm đi đến một điểm đến xác định | ETA của một chặng tự động là giờ giao hàng cho người nhận |
| Bảng kê chặng | Danh sách kiện được chốt cho lần vận chuyển cụ thể trên chặng | Danh sách dự kiến ban đầu chính là hàng thực tế đã rời kho |

Một vận đơn có ba kiện, trong đó chỉ hai kiện thực tế lên xe, phải thể hiện được việc đi một phần. Không được dùng một trạng thái cấp vận đơn để che mất kiện còn nằm tại điểm đi.

### 2.2. Chuyến nhiều điểm phải được tách theo chặng

Ví dụ chuyến `CX-260815-07` đi từ kho `KHO-A` qua điểm trung chuyển `HUB-B`, rồi đến `HUB-C`:

```text
Chặng C1: KHO-A → HUB-B
Chặng C2: HUB-B → HUB-C
```

Khi xe rời `KHO-A`, chỉ `C1` có giờ khởi hành thực tế. `C2` vẫn chưa khởi hành. Một kiện đi tới `HUB-C` có thể nằm trên cả hai chặng, nhưng sự kiện rời `KHO-A` không chứng minh kiện đã qua `HUB-B`.

Mỗi ETA phải nói rõ đích của nó. “Đến dự kiến 11:10” là chưa đủ nếu không biết đó là đến cổng `HUB-B`, hoàn thành dỡ hàng tại `HUB-B` hay đến `HUB-C`.

## 3. Phân biệt thời gian kế hoạch, thực tế và dự báo

| Mốc thời gian | Câu hỏi được trả lời | Đặc điểm cần giữ |
|---|---|---|
| Giờ rời điểm đi kế hoạch | Theo lịch xe nên đi lúc nào? | Dùng làm mốc đánh giá đúng giờ; việc điều chỉnh lịch cần lưu phiên bản |
| Giờ rời dự kiến mới nhất | Khi chưa đi, xe có khả năng đi lúc nào? | Có thể thay đổi khi xếp hàng hoặc chuẩn bị bị chậm |
| Giờ khởi hành thực tế | Xe thực sự qua mốc khởi hành được doanh nghiệp công nhận lúc nào? | Là sự kiện thực tế, phải có bằng chứng và lịch sử hiệu chỉnh |
| Giờ tiếp nhận sự kiện | Hệ thống nhận thông báo khởi hành lúc nào? | Có thể muộn hơn thực tế do mất kết nối |
| Giờ đến kế hoạch | Theo lịch xe nên đến điểm nào, lúc nào? | Không tự thay bằng ETA mới để làm đẹp chỉ số đúng giờ |
| ETA hiện hành | Với thông tin hiện có, xe được dự báo đến lúc nào? | Luôn gắn với thời điểm tính, nguồn và phạm vi đích đến |
| Giờ đến thực tế | Xe thực sự đến mốc tiếp nhận được công nhận lúc nào? | Không được sinh ra chỉ vì đồng hồ đã chạy qua ETA |

**ETA** là thời gian đến dự kiến. Trong bài này, nếu không nói khác, ETA được hiểu là **thời điểm xe đến cổng điểm nhận của chặng**. Thời gian chờ bến, dỡ hàng, kiểm đếm và sẵn sàng phân loại là các mốc tiếp theo, không gộp ngầm vào ETA.

Cần lưu đầy đủ ngày, giờ và múi giờ. Ví dụ `2026-08-15 09:12 +07:00`, không chỉ lưu `09:12`. Các số liệu trong ví dụ của bài là dữ liệu giả định để học, không phải lịch vận hành thực tế.

## 4. Thế nào là “xe đã rời điểm đi”?

### 4.1. Thống nhất mốc xác nhận với vận hành

Doanh nghiệp cần chốt một mốc nghiệp vụ có thể kiểm chứng, chẳng hạn: xe qua cổng ra đã đăng ký của kho và sự kiện được bộ phận có thẩm quyền xác nhận. Không để mỗi đội dùng một nghĩa khác nhau:

- Tài xế bấm “sẵn sàng đi” có thể chỉ là đề nghị xuất bến.
- Nhân viên kho hoàn tất quét xếp hàng chứng minh khâu xếp hàng, không tự chứng minh xe ra cổng.
- Vị trí phương tiện rời khu vực kho có thể là tín hiệu hỗ trợ. Sai số vị trí hoặc xe di chuyển trong bãi không mặc nhiên là xác nhận chính thức.
- Bằng chứng ra cổng có thể xác nhận phương tiện đã đi, nhưng không thay thế bằng chứng từng kiện thực sự nằm trên xe.

Cần quy định rõ nguồn nào được quyền xác nhận, nguồn nào chỉ tạo cảnh báo cần kiểm tra. Nếu nhiều nguồn cùng gửi, chỉ tạo một sự kiện khởi hành nghiệp vụ cho đúng lần khởi hành của chặng, không đếm thành nhiều chuyến.

### 4.2. Điều kiện sẵn sàng và sự kiện thực tế là hai việc khác nhau

Trong luồng bình thường, bốn điều kiện đầu được kiểm tra trước khi cấp phép xe đi; điều kiện cuối dùng để xác nhận khởi hành thực tế:

1. Xác định đúng chuyến, chặng, điểm đi, điểm đến, phương tiện và người phụ trách.
2. Chốt bảng kê có số phiên bản, chỉ rõ kiện nào có bằng chứng xếp xe và kiện nào được loại khỏi chuyến.
3. Xử lý hoặc phê duyệt các chênh lệch so với kế hoạch: thiếu kiện, dư kiện, sai điểm đến, đổi xe.
4. Hoàn tất chứng từ và xác nhận bàn giao cần thiết theo quy trình của đơn vị.
5. Có bằng chứng khởi hành hợp lệ tại mốc đã thống nhất.

Tuy nhiên, nếu xe **đã thực sự rời kho khi điều kiện chưa đủ**, hệ thống không được xóa bỏ sự thật bằng cách giữ nguyên trạng thái “chưa đi”. Cần ghi nhận khởi hành kèm ngoại lệ, giữ bằng chứng, đánh dấu phần hàng chưa xác minh và chuyển người có trách nhiệm xử lý.

Đây là khác biệt quan trọng giữa **chặn việc cấp phép xuất bến** và **ghi nhận một sự kiện đã xảy ra**. Một quy trình có thể không cho phát lệnh đi khi thiếu bảng kê; nhưng khi xe vẫn ra cổng, phải phản ánh đúng thực tế và vi phạm quy trình.

### 4.3. Chốt phạm vi hàng và trách nhiệm

Tại thời điểm khởi hành, cần giữ được ảnh chụp nghiệp vụ của bảng kê đã chốt:

- Mã và phiên bản bảng kê.
- Danh sách mã kiện thực tế được xác nhận xếp lên chặng.
- Số kiện dự kiến, số kiện xác nhận đi, các mã kiện không đi hoặc đang tranh chấp.
- Bằng chứng xếp xe, xác nhận bàn giao và người chịu trách nhiệm.
- Những ngoại lệ được duyệt, người duyệt và lý do.

Không sửa âm thầm bảng kê cũ sau khi xe đã đi. Nếu phát hiện sai, lập điều chỉnh có liên kết với bản gốc. Như vậy khi tra soát có thể phân biệt “lúc xe rời đi đã biết gì” với “sau đó mới phát hiện gì”.

Trách nhiệm đối với hàng có thể được chuyển khi ký bàn giao cho người vận chuyển, tại cổng ra hoặc tại mốc khác do doanh nghiệp quy định. **Không mặc định giờ khởi hành luôn là giờ chuyển trách nhiệm.** Cần lưu riêng mốc bàn giao nếu hai mốc khác nhau. Bằng chứng giao hàng cho người nhận cuối không thể dùng thay bằng chứng giao nhận nội bộ giữa kho và vận tải.

## 5. Luồng nghiệp vụ từ chốt hàng đến thông báo điểm nhận

```mermaid
flowchart TD
    A["Đối chiếu hàng xếp thực tế với bảng kê"] --> B{"Đủ điều kiện cấp phép?"}
    B -->|Có| C["Chốt bảng kê và bàn giao theo quy định"]
    B -->|Không| D["Xử lý chênh lệch hoặc xin duyệt ngoại lệ"]
    D --> C
    C --> E["Tiếp nhận bằng chứng xe rời điểm đi"]
    E --> F["Xác minh đúng chuyến, chặng và lần khởi hành"]
    F --> G["Ghi giờ đi thực tế và nguồn bằng chứng"]
    G --> H["Cập nhật các kiện thuộc phạm vi được xác nhận"]
    H --> I["Tính ETA mới với thời điểm dự báo"]
    I --> J["Thông báo điểm nhận và các bên bị ảnh hưởng"]
```

Sơ đồ mô tả luồng bình thường. Xe rời đi khi thiếu điều kiện là luồng ngoại lệ, vẫn cần ghi nhận sự kiện thực tế và mở xử lý chênh lệch như mục 4.2.

### 5.1. Cập nhật những gì sau khi xác nhận?

| Cấp dữ liệu | Cập nhật hợp lệ | Giới hạn |
|---|---|---|
| Chặng | Đã khởi hành, giờ thực tế, nguồn, bằng chứng, ngoại lệ | Không ghi đã đến hoặc hoàn tất chặng |
| Chuyến | Đang thực hiện nếu đây là chặng đang chạy | Không coi toàn chuyến đã hoàn thành |
| Kiện được xác nhận trên xe | Đang vận chuyển trên chặng tương ứng | Không cập nhật cho kiện còn ở kho hoặc chưa đủ bằng chứng |
| Vận đơn | Thể hiện mức độ đã xuất phát theo các kiện liên quan | Có thể là đi một phần, không gom tất cả thành cùng trạng thái |
| Điểm nhận | ETA hiện hành, số kiện được xác nhận, phần thiếu hoặc chưa rõ | Không coi số kiện trên bảng kê là số kiện đã kiểm nhận |
| Công nợ, COD | Giữ các nghĩa vụ tài chính đã có; bổ sung dấu vết vận chuyển nếu cần | Không đánh dấu đã thu hoặc đã nộp COD chỉ vì xe đã rời kho |

Nếu chặng đã khởi hành nhưng thông tin kiện có tranh chấp, cần có cách biểu diễn “xe đã đi, hàng trên xe đang cần đối soát”. Không bắt buộc mọi đối tượng phải có cùng mức độ chắc chắn.

### 5.2. Thông tin điểm nhận thực sự cần

Thông báo hữu ích cho điều phối điểm nhận nên gồm:

- Chuyến và chặng, điểm đi và điểm đến, phương tiện nhận diện được.
- Giờ rời thực tế và ETA đến cổng mới nhất.
- Số kiện đã xác nhận đi; chênh lệch có thể ảnh hưởng kiểm nhận hoặc kế hoạch chia chọn.
- Mức chậm so với kế hoạch và mức thay đổi so với ETA trước.
- Thời điểm dự báo, nguồn dự báo và cảnh báo nếu thông tin đã cũ.
- Người hoặc bộ phận đang phụ trách ngoại lệ; lần cập nhật tiếp theo nếu có cam kết.

Với hàng đi một phần, điểm nhận không nên phải mở từng vận đơn mới biết xe thiếu bao nhiêu kiện so với kế hoạch.

## 6. Cập nhật ETA theo đúng diễn biến vận hành

### 6.1. Dự báo trước và sau khi khởi hành

**Trước khi xe đi:** ETA có thể dựa trên giờ rời dự kiến mới nhất cộng thời gian hành trình dự kiến. Phải thể hiện đây là dự báo khi xe chưa khởi hành, không dùng nó làm bằng chứng đã đi.

**Ngay sau khi xác nhận khởi hành:** lấy giờ rời thực tế làm cơ sở, kết hợp thời gian hành trình dự kiến và các khoảng dừng chưa được tính trong thời gian đó.

**Khi đang chạy:** cập nhật từ vị trí hoặc mốc hành trình đã xác minh, thời gian còn lại, dừng chờ phát sinh và điều kiện tiếp nhận có liên quan đến đúng mốc ETA. Không cộng lại toàn bộ thời gian hành trình ban đầu vào giờ hiện tại.

Cách diễn đạt quy tắc tổng quát:

```text
ETA đến cổng = Thời điểm quan sát dùng để dự báo
             + Thời gian di chuyển còn lại
             + Thời gian dừng còn lại chưa được tính ở trên
```

Khi vừa xuất phát, thời điểm quan sát là giờ rời thực tế. Nếu một nguồn đã trả về thời gian còn lại gồm cả thời gian dừng thì không cộng các khoảng dừng đó lần nữa. Nếu dữ liệu vị trí cũ, không giả vờ rằng đó là quan sát tại thời điểm hiện tại.

### 6.2. Những tác nhân làm ETA cần thay đổi

| Tác nhân | Dữ kiện cần kiểm tra | Cách phản ánh |
|---|---|---|
| Khởi hành muộn | Giờ đi thực tế so với lịch | Tạo ETA sau khởi hành, giữ nguyên mốc kế hoạch để so sánh |
| Dừng ngoài dự kiến | Đã dừng từ lúc nào, dự kiến tiếp tục khi nào, độ chắc chắn | Cập nhật thời gian còn lại hoặc chuyển sang khoảng dự kiến nếu chưa rõ |
| Ùn tắc hoặc thay đổi thời gian hành trình | Thông tin mới có áp dụng cho chặng hiện tại không? | Chỉ sửa dự báo tương lai, không sửa giờ thực tế đã xảy ra |
| Đổi điểm nhận đã được duyệt | Điểm đến mới, phạm vi hàng và kế hoạch tiếp nhận mới | Tạo dự báo cho đích mới, lưu lịch sử thay đổi đích, không ghi đè ngữ nghĩa ETA cũ |
| Phân công lại phương tiện | Hàng đã chuyển sang xe mới hay chỉ mới đổi kế hoạch? | Dựa trên bàn giao thực tế; không đổi liên kết kiện chỉ vì đổi lịch |
| Mất nguồn quan sát | Thời điểm dữ liệu cuối, ngưỡng quá cũ | Giữ dự báo cuối kèm cảnh báo hoặc trạng thái chưa đủ dữ liệu |
| Xe đến thực tế | Bằng chứng đến đúng điểm | Chốt giờ đến thực tế; không tiếp tục phát hành ETA như thể xe còn đang chạy |

Thay đổi điểm đến, đổi phương tiện hay chuyển hàng không phải thao tác sửa một con số ETA. Đó là thay đổi vận hành cần được xác nhận trước, rồi mới tính lại dự báo theo phạm vi mới.

### 6.3. Giờ đến dự kiến không đồng nghĩa giờ sẵn sàng khai thác

Giả sử ETA đến cổng là 11:50, dự kiến chờ bến 15 phút và dỡ hàng 25 phút. Thời điểm dự kiến hoàn tất dỡ là 12:30, chưa tính kiểm đếm nếu hoạt động đó thực hiện sau dỡ.

Điểm nhận cần cả hai mốc có thể xem:

```text
ETA đến cổng:                 11:50
Dự kiến hoàn tất dỡ hàng:     12:30
```

Không đổi ETA đến cổng thành 12:30 rồi tiếp tục gọi chung là “ETA”. Nếu lịch đóng cửa hoặc giờ tiếp nhận ảnh hưởng việc vào cổng, phải xác định mốc đang đo: đến hàng chờ ngoài cổng hay được tiếp nhận qua cổng.

### 6.4. Chọn dự báo hiện hành và giữ lịch sử

Mỗi phiên bản ETA tối thiểu cần biết: chặng, điểm đến, loại mốc đến, giá trị thời gian, thời điểm quan sát, thời điểm tạo dự báo, nguồn, lý do thay đổi và người can thiệp nếu có.

Không chỉ chọn “bản tin đến hệ thống sau cùng”. Một dự báo tính từ quan sát lúc 09:25 nhưng gửi muộn lúc 09:48 không được tự động thay bản dự báo dựa trên quan sát lúc 09:40 đã nhận lúc 09:42.

Nếu người điều phối nhập tay, cần biết dự báo đó còn hiệu lực đến khi nào hoặc khi nào được thay bởi nguồn mới. Không để nhập tay khóa dự báo vĩnh viễn, cũng không để nguồn tự động xóa ngay một điều chỉnh có căn cứ mà vận hành vừa phê duyệt. Quy tắc ưu tiên phải được thống nhất và có thể giải thích qua lịch sử.

ETA có thể sớm hơn hoặc muộn hơn bản trước. Không áp quy tắc “ETA chỉ được tăng” nếu thực tế xe có thể bù thời gian. Điều cần bảo vệ là sự phù hợp của nguồn và thời điểm quan sát, không phải chiều tăng của con số.

Khi không còn cơ sở dự báo đủ tin cậy, có thể hiển thị “chưa xác định” kèm ETA cuối và thời điểm cập nhật. Nếu dùng khoảng, cần nêu rõ ví dụ “dự kiến 11:40–12:00, đánh giá của điều phối”, không trình bày như một khoảng xác suất đã được kiểm chứng.

## 7. Dữ liệu và bằng chứng cần truy vết

Không nhất thiết mọi trường đều phải do người dùng nhập tay. Yêu cầu cốt lõi là các quyết định và điều chỉnh có thể được giải thích khi vận hành hoặc tra soát cần đến.

| Nhóm dữ liệu | Nội dung cần phân tích | Giá trị nghiệp vụ |
|---|---|---|
| Định danh | Mã chuyến, chặng, lần khởi hành, phương tiện, điểm đi, điểm đến | Không gán nhầm sự kiện cho lượt vận chuyển khác |
| Bảng kê | Mã phiên bản, mã kiện, số kiện, trạng thái đối chiếu | Xác định chính xác tập hàng được xác nhận đi |
| Khởi hành | Thời điểm thực tế, thời điểm tiếp nhận, nguồn xác nhận, người xác nhận | Phân biệt đi muộn với báo tin muộn |
| Bàn giao | Người giao, người nhận, thời điểm, liên kết bằng chứng, ngoại lệ | Xác định trách nhiệm theo quy trình đã chọn |
| Nhật ký quét | Mã kiện, loại quét, vị trí, thời điểm xảy ra và tiếp nhận, mã sự kiện | Nhận diện quét trùng, quét sai thứ tự và đối chiếu có mặt trên xe |
| ETA | Đích và mốc đến, giá trị dự báo, thời điểm quan sát, nguồn, phiên bản | Chọn đúng dự báo hiện hành và đánh giá chất lượng dự báo |
| Điều chỉnh | Bản gốc bị sửa, giá trị mới, lý do, người có quyền phê duyệt | Không mất lịch sử khi nhập sai giờ hoặc sai chuyến |
| Cảnh báo | Loại chênh lệch, bên xử lý, trạng thái xử lý | Không biến ngoại lệ chưa giải quyết thành dữ liệu bình thường |

Bằng chứng có thể là bản ghi ra cổng, xác nhận trên phiếu điều xe hoặc chứng từ được số hóa theo quy trình. Việc chọn hình thức cần xét khả năng kiểm chứng tại hiện trường, thời gian thao tác của nhân viên và cách hoạt động khi mất kết nối. Không yêu cầu tài xế cập nhật thủ công khi đang điều khiển xe; bố trí người điều phối hoặc cập nhật tại điểm dừng an toàn theo quy định vận hành.

## 8. Quy tắc chuyển trạng thái và xử lý ngoại lệ

### 8.1. Trạng thái chặng không thay thế lịch sử sự kiện

Một mô hình nghiệp vụ đơn giản có thể gồm:

```text
Đã lập kế hoạch → Đang chuẩn bị → Sẵn sàng → Đã khởi hành → Đã đến
```

“Đã đến” chưa đồng nghĩa “đã nhận đủ hàng”. Kiểm nhận, thiếu thừa và kết thúc trách nhiệm bàn giao có thể tiếp tục sau đó.

Không bắt buộc mọi chặng phải đi qua đủ trạng thái bằng thao tác tay. Nếu sự kiện thực tế đến muộn, có thể bổ sung lịch sử còn thiếu sau khi xác minh. Trạng thái đang hiển thị không được lùi về “đã khởi hành” khi chặng đã có sự kiện đến hợp lệ.

### 8.2. Bảng quy tắc vận hành

| Tình huống | Xử lý cần có | Điều không được làm |
|---|---|---|
| Nhận lại cùng mã sự kiện khởi hành | Nhận diện đã xử lý; giữ một lần khởi hành nghiệp vụ | Tạo thêm chuyến, cộng số kiện hoặc gửi lặp thông báo khởi hành |
| Hai nguồn báo cùng một lần xe đi | Hợp nhất bằng chứng theo quy tắc; giữ nguồn và chênh lệch giờ để kiểm tra | Tự coi là hai lần xe rời kho |
| Một kiện được quét xếp hai lần | Đếm một mã kiện hợp lệ trong cùng bảng kê; giữ dấu vết quét | Tăng số kiện lên hai |
| Xe rời kho nhưng còn kiện chưa xếp | Xác nhận chặng đã đi; chỉ xác nhận những kiện có bằng chứng; mở ngoại lệ phần còn lại | Ghi toàn bộ vận đơn đã đi hoặc tự báo mất hàng |
| Sự kiện khởi hành đến sau sự kiện đến | Xác minh giờ thực tế; bổ sung lịch sử và giữ trạng thái hiện hành đã đến | Lùi trạng thái; thay giờ đến thực tế bằng ETA |
| Thiết bị mất kết nối khi xe đi | Lưu giờ xảy ra và bằng chứng; khi đồng bộ, xác minh và tính ảnh hưởng theo thực tế hiện hành | Lấy giờ đồng bộ làm giờ xe đi mà không ghi rõ |
| Nguồn dự báo cũ gửi muộn | Lưu lịch sử, không thay dự báo mới hơn chỉ vì nhận sau | Gửi một ETA lùi về nguồn quan sát cũ như tin cập nhật mới |
| Nhập sai giờ khởi hành | Điều chỉnh có quyền, lý do và liên kết bản gốc; tính lại các dự báo hoặc chỉ số bị ảnh hưởng | Xóa sự kiện cũ không dấu vết |
| Xe đã đi rồi quay về kho | Ghi nhận việc quay lại và lý do; xác định hàng còn trên xe hay đã dỡ; nhận diện lượt đi lại nếu có | Xóa giờ đi đầu hoặc dùng quy tắc chống trùng để nuốt mất lượt đi thật tiếp theo |
| Bấm nhầm khởi hành khi xe chưa đi | Xác minh và vô hiệu hóa bằng quy trình hiệu chỉnh; thông báo các bên đã nhận tin sai | Dùng thao tác hủy kế hoạch để che một sự kiện sai |
| ETA đã qua nhưng chưa có tin đến | Hiển thị trễ dự báo hoặc cần kiểm tra, cập nhật khi có căn cứ | Tự xác nhận xe đã đến vì đã hết thời gian |

Một xe quay lại rồi đi tiếp có thể được doanh nghiệp coi là lượt khởi hành mới của chặng cũ hoặc chặng được lập lại. Cần chốt mô hình trước khi thiết kế chống trùng, để vừa không tạo trùng sự kiện vừa không làm mất hành trình thật.

### 8.3. COD và chứng từ ở chặng trung chuyển

Tiền COD gắn với nghĩa vụ thu, nộp và đối soát của vận đơn hoặc lần giao theo mô hình doanh nghiệp. Việc xe trung chuyển rời kho chỉ chứng minh một sự kiện vận chuyển, không chứng minh đã thu được tiền.

Nếu bảng kê chặng mang thông tin COD để hỗ trợ điểm nhận, cần phân biệt:

- Tổng nghĩa vụ COD tham chiếu của các vận đơn liên quan.
- Tiền mặt thực tế được bàn giao trong một quy trình tài chính riêng, nếu có.
- Số tiền đã đối soát và xác nhận nộp theo bảng kê thu hộ.

Một vận đơn nhiều kiện đi hai xe không được làm tổng nghĩa vụ COD bị nhân đôi do cộng lặp theo từng kiện. Cách phân bổ nghĩa vụ khi giao một phần phải theo quy tắc dịch vụ đã được chốt, không suy ra từ số kiện xe chở. Nếu phát hiện số COD trên thông tin đi kèm không khớp bảng kê thu hộ, ghi nhận chênh lệch cho bộ phận đối soát; không tự sửa số tiền hoặc xác nhận “đã thu” để hoàn tất khởi hành.

## 9. Sản phẩm mẫu: đi thiếu một kiện và thay đổi ETA

### 9.1. Dữ kiện ban đầu

Dữ liệu giả định ngày `15/08/2026`, toàn bộ thời gian theo `+07:00`:

| Thuộc tính | Giá trị |
|---|---|
| Chuyến / chặng | `CX-260815-07` / `C1`, `KHO-A → HUB-B` |
| Giờ đi kế hoạch | 09:00 |
| Giờ đến cổng kế hoạch | 11:00 |
| Bảng kê dự kiến | `BK-07` phiên bản 1, 100 kiện, mã từ `K001` đến `K100` |
| Thời gian dự kiến sau khi rời kho | 110 phút di chuyển và 10 phút dừng đã lên kế hoạch, hai phần chưa bao gồm nhau |
| Ngưỡng thông báo trong ví dụ | ETA thay đổi từ 15 phút so với bản đã thông báo gần nhất thì báo điểm nhận |

Ngưỡng 15 phút là quy ước riêng của tình huống này, không phải chuẩn bắt buộc cho mọi doanh nghiệp. Cảnh báo đặc biệt vẫn có thể phát sinh dưới ngưỡng nếu ảnh hưởng chuyến nối hoặc giờ nhận hàng.

### 9.2. Các sự kiện và kết quả đúng

**08:55:** Kho xác nhận thực tế đã xếp 99 mã kiện khác nhau. Kiện `K100` vẫn ở khu chờ. `K099` bị quét hai lần nhưng chỉ được đếm một kiện. Một người có thẩm quyền duyệt xuất phát với 99 kiện và lập `BK-07` phiên bản 2, có lý do giữ lại `K100`.

Tập 99 kiện phải truy vết được bằng mã; không chỉ sửa tổng từ 100 thành 99. `K100` tiếp tục có trạng thái tại kho và cần kế hoạch vận chuyển khác. Nếu thuộc cùng vận đơn với một kiện đã lên xe, vận đơn đó thể hiện đã xuất phát một phần.

**09:12:** Xe thực sự qua cổng ra. Hệ thống nhận sự kiện lúc 09:13 với bằng chứng hợp lệ, liên kết `BK-07` phiên bản 2.

Kết quả:

- Giờ khởi hành thực tế: 09:12; chậm 12 phút so với kế hoạch.
- Chặng `C1`: đã khởi hành; 99 kiện xác nhận đang vận chuyển trên chặng.
- ETA phiên bản 1 sau khởi hành: `09:12 + 110 phút + 10 phút = 11:12`.
- ETA đến cổng chậm 12 phút so với kế hoạch. Điểm nhận được thông báo xe đã đi kèm ETA ban đầu, dù chưa vượt ngưỡng thay đổi ETA 15 phút.
- Không cập nhật kết quả lần giao hoặc tiền COD.

**09:40:** Có quan sát mới đã xác minh. Thời gian di chuyển còn lại là 70 phút, thời gian dừng còn lại là 10 phút. Phát sinh chờ thêm 30 phút và khoản này chưa nằm trong hai giá trị trên.

```text
ETA mới = 09:40 + 70 phút + 10 phút + 30 phút = 11:30
```

ETA phiên bản 2 là 11:30, muộn 18 phút so với ETA đã thông báo 11:12 và muộn 30 phút so với kế hoạch 11:00. Cần thông báo điểm nhận theo ngưỡng ví dụ. Hai độ lệch này phục vụ hai mục đích khác nhau, không dùng lẫn.

**09:45:** Hệ thống nhận dự báo gửi muộn, dùng quan sát lúc 09:25 và cho kết quả 11:18. Bản này được giữ trong lịch sử nhưng không thay ETA 11:30 chỉ vì nó được nhận sau.

**11:28:** Xe được xác nhận đến cổng `HUB-B`. Giờ đến thực tế là 11:28. Chặng chuyển sang đã đến; 99 kiện vẫn cần kiểm nhận. Không tự xác nhận nhận đủ 99 kiện chỉ từ sự kiện xe đến.

Nếu bản tin khởi hành được gửi lại lúc 11:35 với cùng mã sự kiện, đó là bản trùng. Nó không làm chặng lùi về đang vận chuyển và không tạo thêm một lần xuất bến.

### 9.3. Nếu hệ thống chỉ biết xe đi sau khi xe đã đến

Một biến thể độc lập: thiết bị tại điểm đi mất kết nối và sự kiện khởi hành thực tế 09:12 chỉ đồng bộ lúc 11:35, trong khi sự kiện đến 11:28 đã hợp lệ.

Sau xác minh, bổ sung giờ đi 09:12 vào lịch sử và giữ trạng thái đã đến. Không phát hành ETA 11:12 như một dự báo hiện hành ở 11:35. Nếu tính lại dự báo lịch sử để phân tích, phải ghi rõ đó là giá trị tính hồi cứu, không phải ETA mà vận hành đã nhìn thấy lúc 09:12. Phân biệt này ngăn chỉ số chất lượng dự báo bị cải thiện giả tạo bằng dữ liệu biết sau.

### 9.4. Hồ sơ đầu ra hoàn chỉnh cho nhánh chính

Bảng sau là sản phẩm nghiệp vụ để kho, điều phối và điểm nhận cùng đối chiếu tại 11:35, theo nhánh chính ở mục 9.2; không cộng dồn với biến thể mất kết nối ở mục 9.3.

| Thành phần hồ sơ | Giá trị và quyết định đã chốt |
|---|---|
| Đối tượng | Chuyến `CX-260815-07`, chặng `C1`, `KHO-A → HUB-B`; không xác nhận khởi hành `C2` |
| Phạm vi bảng kê | `BK-07` phiên bản 2: các mã `K001` đến `K099` được xác nhận đi; `K100` giữ tại khu chờ, liên kết lý do và phê duyệt ngoại lệ |
| Nhật ký quét | Hai lượt quét `K099` vẫn truy vết được nhưng chỉ tính một kiện; tổng đi là 99, không phải 100 |
| Sự kiện khởi hành | Xảy ra 09:12, nhận 09:13 ngày 15/08/2026 `+07:00`, liên kết bằng chứng ra cổng và phiên bản bảng kê 2; bản gửi lại 11:35 không sinh lần đi mới |
| Trạng thái hiện tại | `C1` đã đến cổng lúc 11:28; 99 kiện chờ kiểm nhận; `K100` vẫn tại điểm đi; vận đơn có hàng nằm ở cả hai nhóm thể hiện đi một phần |
| Lịch sử ETA | Bản sau khởi hành 11:12; bản từ quan sát 09:40 là 11:30; bản từ quan sát 09:25 là 11:18 được lưu nhưng không chọn; sau khi đến, không hiển thị một ETA còn hiệu lực |
| Thông báo cho điểm nhận | Lần đầu: đã đi 09:12, 99 kiện, ETA đến cổng 11:12. Lần cập nhật: ETA 11:30, tăng 18 phút so với lần báo trước, trễ 30 phút so với kế hoạch; giữ lý do chờ phát sinh |
| Trách nhiệm và phần chưa hoàn tất | Dẫn liên kết xác nhận bàn giao theo mục 4.3, không tự suy ra mốc chuyển trách nhiệm từ giờ đi; kho xử lý kiện giữ lại, điểm nhận thực hiện kiểm nhận và mở chênh lệch nếu có |
| Giao hàng và tài chính | Không tạo kết quả lần giao, không sinh bằng chứng giao cho người nhận cuối, không ghi đã thu/nộp COD từ các sự kiện trung chuyển |

Các lựa chọn thiết kế cần giải thích khi bàn giao yêu cầu:

1. **Chốt bằng mã kiện và phiên bản bảng kê**, không chỉ bằng tổng số: nếu chỉ lưu 99, điểm nhận không biết `K100` bị giữ lại hay `K099` bị đếm thiếu; phiên bản cũ còn nguyên để tra soát.
2. **Tách thời điểm xảy ra khỏi thời điểm tiếp nhận**: 09:12 quyết định giờ đi thực tế, còn 09:13 đo độ kịp thời của thông tin. Bản gửi lại 11:35 chỉ bổ sung dấu vết, không thay cả hai mốc.
3. **Chọn ETA theo quan sát có giá trị và quy tắc nguồn**, không theo thứ tự nhận: bản 11:18 đến sau nhưng dựa trên dữ liệu cũ; giữ nó trong lịch sử giúp giải thích vì sao không phát thông báo mới.
4. **Tách đã đến, đã kiểm nhận và đã giao khách**: bằng chứng xe đến 11:28 chưa chứng minh số kiện thực nhận hoặc số tiền thu hộ. Nhánh mất kết nối cũng phải bảo vệ sự tách biệt này, đồng thời không phát ETA hồi cứu như dự báo đang có hiệu lực.

## 10. Tiêu chí nghiệm thu có thể kiểm chứng

Các tiêu chí dưới đây là ví dụ để BA thống nhất với kho, điều phối vận tải và điểm nhận. Khi áp dụng thực tế, phải chốt nguồn xác nhận, quyền điều chỉnh, ngưỡng cảnh báo và cách biểu diễn trạng thái theo doanh nghiệp.

| Mã | Điều kiện và hành động | Kết quả cần quan sát |
|---|---|---|
| NT-01 | Chặng sẵn sàng, bảng kê hợp lệ; tiếp nhận bằng chứng ra cổng đúng chuyến | Có một lần khởi hành, lưu cả giờ thực tế lẫn giờ tiếp nhận, liên kết đúng phiên bản bảng kê |
| NT-02 | 99 mã kiện đã xếp, một mã bị quét hai lần, một kiện chưa xếp | Tổng kiện đi là 99; bản quét trùng có dấu vết; kiện chưa xếp không chuyển sang đang vận chuyển |
| NT-03 | Nhận lại sự kiện khởi hành đã xử lý | Không tạo thêm lần đi, không tăng số kiện, không gửi lại thông báo nghiệp vụ giống hệt |
| NT-04 | Một vận đơn có hai kiện, chỉ một kiện nằm trong bảng kê đã chốt | Hiển thị được đi một phần; không đánh dấu kiện còn lại đã rời điểm đi |
| NT-05 | Xe thực sự đã đi nhưng chưa chốt đủ điều kiện xuất bến | Ghi nhận sự thật có bằng chứng và ngoại lệ; không tự coi bảng kê đã hoàn tất hoặc toàn bộ hàng đã đi |
| NT-06 | Bằng chứng đi 09:12 đồng bộ 11:35, sau sự kiện đến hợp lệ 11:28 | Giữ giờ đi 09:12, giờ nhận 11:35; không lùi trạng thái đã đến; không gửi ETA như tin hiện hành |
| NT-07 | ETA cũ 11:12, ETA mới hợp lệ 11:30; ngưỡng ví dụ là 15 phút | ETA hiện hành là 11:30; điểm nhận nhận thay đổi 18 phút, kèm độ trễ 30 phút so với kế hoạch |
| NT-08 | Sau đó nhận dự báo từ quan sát cũ hơn | Lưu lịch sử, không tự ghi đè dự báo hiện hành; có thể giải thích lý do không chọn |
| NT-09 | Mất nguồn quan sát quá ngưỡng đã thống nhất | Hiển thị thời điểm dữ liệu cuối và cảnh báo chất lượng; không giả nhận dữ liệu mới |
| NT-10 | Người không có quyền sửa giờ đi thực tế | Không áp dụng thay đổi; người có quyền phải cung cấp lý do và giữ được bản gốc khi sửa |
| NT-11 | Đồng hồ vượt ETA nhưng không có bằng chứng đến | Không sinh sự kiện đến, không xác nhận nhận đủ hàng; chuyển sang cảnh báo cần kiểm tra theo quy tắc |
| NT-12 | Xe đã đến cổng nhưng chưa dỡ và kiểm nhận | Phân biệt được đã đến, hoàn tất dỡ và nhận đủ; không đóng chênh lệch chỉ vì xe đã đến |
| NT-13 | Chuyến nhiều điểm xác nhận đi chặng đầu | Chỉ chặng tương ứng khởi hành; ETA mỗi đích có nhãn riêng; chặng sau chưa bị coi là đã đi |
| NT-14 | Bảng thông tin COD có chênh lệch khi xe xuất bến | Có ngoại lệ chuyển đối soát; nghĩa vụ COD không nhân đôi theo kiện, không đánh dấu đã thu hoặc đã nộp |

## 11. Chỉ số theo dõi và câu hỏi cần chốt

### 11.1. Chỉ số phải giữ đúng mốc so sánh

- **Độ lệch giờ khởi hành:** giờ đi thực tế trừ giờ đi kế hoạch theo phiên bản kế hoạch được chọn để đo. Nếu đổi lịch, phải thống nhất dùng lịch cam kết ban đầu hay lịch điều chỉnh và vẫn giữ lịch sử.
- **Độ trễ báo tin:** giờ tiếp nhận sự kiện trừ giờ xảy ra thực tế. Chỉ số này đo độ kịp thời của thông tin, không đồng nghĩa xe chạy trễ.
- **Tỷ lệ khởi hành có chênh lệch hàng:** số lần khởi hành còn chênh lệch được định nghĩa rõ chia cho tổng lần khởi hành hợp lệ trong cùng kỳ. Không đếm bản tin trùng thành lượt đi mới.
- **Sai số ETA tại mốc đánh giá:** trị tuyệt đối của giờ đến thực tế trừ ETA đã có tại mốc được chọn, chẳng hạn ETA đầu tiên sau khởi hành. Không dùng ETA tính lại sau khi xe đã đến.
- **Độ bao phủ dự báo:** bao nhiêu chặng có ETA hợp lệ tại mốc đánh giá. Cần xem cùng sai số để tránh loại hết các chuyến khó dự báo rồi kết luận dự báo tốt.

Trong ví dụ, giờ đến 11:28 so với ETA đầu sau khởi hành 11:12 có sai số tuyệt đối 16 phút; so với ETA 11:30 có sai số tuyệt đối 2 phút. Hai phép đo đều có ý nghĩa nếu ghi rõ phiên bản và mốc đánh giá, nhưng không được trộn thành một chỉ số không tên.

### 11.2. Câu hỏi BA cần làm rõ trước khi chốt yêu cầu

1. Mốc khởi hành chính thức là gì? Ai xác nhận và nguồn nào chỉ mang tính tham khảo?
2. Kho phải chốt những gì trước khi cấp phép xe đi? Khi xe đã đi sai quy trình, ai tiếp nhận ngoại lệ?
3. Bàn giao trách nhiệm diễn ra lúc nào? Bằng chứng nào liên kết được với từng kiện và phiên bản bảng kê?
4. Khi đi thiếu hàng, ai quyết định giữ kiện lại, tách vận đơn hay chuyển sang chuyến khác? Người dùng thấy phạm vi đi một phần như thế nào?
5. ETA nói đến cổng, vào bến hay sẵn sàng khai thác? Mỗi bộ phận thực sự cần mốc nào?
6. Bao lâu không có quan sát mới thì ETA bị coi là cũ? Ai phải kiểm tra và bằng cách nào an toàn cho người đang vận hành?
7. Chậm bao nhiêu hoặc ảnh hưởng điều kiện nào thì phải thông báo? So với kế hoạch hay so với lần thông báo gần nhất?
8. Nhập tay có ưu tiên trong bao lâu? Sự kiện muộn, trùng hoặc trái thứ tự được xử lý theo giờ xảy ra và bằng chứng ra sao?
9. Xe quay về rồi đi lại được nhận diện thế nào để vừa không trùng vừa không mất lượt thật?
10. Ai được sửa giờ thực tế, sửa phạm vi hàng và đổi điểm nhận? Lịch sử nào phải được giữ để tra soát thiếu kiện hoặc chênh lệch COD?

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Vừa hoàn tất quét xếp hàng đã ghi xe khởi hành | Nhầm bằng chứng kiện lên xe với bằng chứng phương tiện ra cổng; điểm nhận bố trí ca quá sớm | Giữ trạng thái sẵn sàng sau đối chiếu hàng; chỉ ghi giờ đi khi có nguồn xác nhận tại mốc khởi hành đã chốt |
| Đổi trạng thái toàn vận đơn dù còn một kiện ở kho | Chỉ nhìn trạng thái tổng hợp; điểm nhận chờ kiểm một kiện chưa từng rời kho | Chốt tập mã kiện thực đi và tập giữ lại trên phiên bản bảng kê; hiển thị vận đơn đi một phần, giao đầu mối xử lý kiện giữ lại |
| Lấy giờ đồng bộ làm giờ đi, hoặc cộng độ trễ đồng bộ vào ETA | Không tách giờ xảy ra và giờ nhận; chỉ số đi muộn bị sai và dự báo bị đẩy trễ hai lần | Lưu cả hai mốc; đi 21:50, nhận 22:05, hành trình 150 phút thì ETA là 00:20 hôm sau, không phải 00:35 |
| Dự báo gửi đến sau luôn ghi đè bản hiện hành | Sắp thứ tự theo giờ nhận thay vì thời điểm quan sát và quy tắc ưu tiên; tin cũ làm điều phối đổi kế hoạch vô ích | Kiểm tra đúng chặng, đích, mốc đến và tuổi quan sát; lưu bản cũ vào lịch sử, ghi lý do không chọn |
| Quét lặp làm tăng số kiện, còn bản khởi hành muộn làm trạng thái lùi | Nhầm bản tin với sự kiện nghiệp vụ; tạo số lượng và hành trình không có thật | Đếm mã kiện duy nhất trong đúng bảng kê/lượt chặng; chống trùng sự kiện; sự kiện thật đến muộn chỉ bổ sung lịch sử, không lùi trạng thái đã đến |
| Qua ETA thì tự ghi đã đến và nhận đủ | Biến dự báo thành bằng chứng; che mất xe chậm và chênh lệch kiểm nhận | Khi quá ETA chỉ cảnh báo theo ngưỡng; xác nhận đến bằng bằng chứng riêng và xác nhận số kiện nhận qua kiểm nhận riêng |
| Cộng COD theo từng kiện hoặc coi xuất bến là đã thu tiền | Một nghĩa vụ vận đơn bị sao chép vào nhiều dòng kiện; báo cáo tiền phải thu hoặc đã thu bị sai | Đối chiếu nghĩa vụ theo khóa vận đơn và quy tắc dịch vụ; so với bảng kê thu hộ, mở chênh lệch thay vì sửa tiền để đóng chuyến |

## Bài thực hành

Các bài độc lập, dùng dữ liệu giả định, không cộng dồn kết quả giữa các bài. Mọi thời điểm đều theo múi giờ `+07:00`; các ngưỡng chỉ áp dụng cho bài tương ứng.

### Bài 1. Khởi hành qua ngày và thông tin gửi chậm

Một chặng có giờ đi kế hoạch 21:30 ngày 15/08/2026 và giờ đến cổng kế hoạch 00:00 ngày 16/08/2026, múi giờ `+07:00`. Xe đi thực tế lúc 21:50 nhưng thiết bị chỉ đồng bộ lúc 22:05. Bảng kê dự kiến 60 kiện, thực tế xác nhận xếp 59 mã kiện; một kiện thuộc vận đơn hai kiện vẫn ở kho. Thời gian hành trình dự kiến sau khởi hành là 150 phút, đã bao gồm mọi điểm dừng theo lịch. Chưa có dữ liệu hành trình mới hơn tại 22:05. Ngưỡng quá cũ của dữ liệu chưa bị vượt theo quy ước của bài tập.

Hãy xác định:

1. Giờ đi thực tế, độ lệch khởi hành và độ trễ báo tin.
2. ETA dựa trên khởi hành, có cần cộng thêm 15 phút do đồng bộ muộn không?
3. Những đối tượng nào được chuyển trạng thái và phần nào không được xác nhận?
4. Sự kiện quét lên xe của một trong 59 kiện gửi lại có làm tăng số kiện không?
5. Nếu xe chưa được ghi nhận đến lúc 00:20, có được tự chuyển sang đã đến không?

<details>
<summary>Đáp án gợi ý Bài 1, câu 1–5</summary>

1. Giờ đi thực tế là 21:50 ngày 15/08; đi muộn 20 phút so với kế hoạch. Độ trễ báo tin là 15 phút, từ 21:50 đến 22:05. Đây là hai độ lệch khác nhau.
2. ETA theo cơ sở đã cho là 00:20 ngày 16/08: `21:50 + 150 phút`. Không cộng thêm 15 phút đồng bộ vào hành trình. Khi công bố lúc 22:05, phải ghi cơ sở dự báo và thời điểm dữ liệu; thời gian còn lại theo cơ sở này là 135 phút, không phải 150 phút mới bắt đầu từ 22:05.
3. Chặng được xác nhận đã khởi hành; 59 kiện có bằng chứng được xác nhận đang vận chuyển. Kiện còn lại ở kho không chuyển theo xe. Vận đơn có hai kiện phải biểu diễn được đi một phần. Không xác nhận lần giao, bằng chứng giao cho người nhận hoặc thu COD.
4. Không tăng số kiện. Giữ dấu vết bản quét gửi lại và xử lý trùng trong đúng phạm vi kiện, bảng kê, chặng và lần vận chuyển.
5. Không. ETA là dự báo, không phải bằng chứng đến. Cần kiểm tra hoặc phát cảnh báo theo quy tắc, chờ bằng chứng hợp lệ để xác nhận đến thực tế.

</details>

### Bài 2. Quét trùng, kiện giữ lại và COD tham chiếu

Chặng `B2` ngày 17/08/2026 có bảng kê dự kiến phiên bản 1 gồm `Q1`, `Q2`, `Q3`, `Q4`. `Q1` và `Q2` cùng vận đơn `VD-A`, nghĩa vụ COD duy nhất 600.000 đồng; `Q3` thuộc `VD-B`, COD 200.000 đồng; `Q4` thuộc `VD-C`, COD 900.000 đồng. Không có bằng chứng thu hoặc nộp tiền. Kho xác nhận `Q1`, `Q2`, `Q3` lên xe, riêng `Q2` quét hai lần; `Q4` vẫn ở kho. Người có quyền duyệt phiên bản 2 chỉ gồm ba kiện đã xếp. Sự kiện ra cổng `S-B2` xảy ra 06:48, được nhận 06:49 rồi gửi lại nguyên mã lúc 06:52. Chưa có sự kiện đến.

1. Lập bảng đầu ra cho chặng, bốn kiện và hai phiên bản bảng kê; nêu tổng số kiện đi.
2. Viết quy tắc xử lý hai bản quét `Q2` và hai lần nhận `S-B2`, phân biệt số bản ghi cần giữ với số sự kiện nghiệp vụ cần tính.
3. Tính tổng nghĩa vụ COD tham chiếu của các vận đơn có hàng trên xe; giải thích có được ghi đã thu hoặc cộng thêm `VD-C` không.

<details>
<summary>Đáp án gợi ý Bài 2, câu 1–3</summary>

1. Bảng đầu ra:

   | Đối tượng | Kết quả |
   |---|---|
   | Chặng `B2` | Đã khởi hành 06:48, nhận tin đầu 06:49 |
   | `Q1`, `Q2`, `Q3` | Đang vận chuyển trên `B2` |
   | `Q4` | Vẫn tại kho, cần kế hoạch vận chuyển khác |
   | Bảng kê phiên bản 1 | Giữ bốn mã dự kiến, không sửa âm thầm |
   | Bảng kê phiên bản 2 | Ba mã thực đi `Q1`, `Q2`, `Q3`, liên kết duyệt giữ lại `Q4` |

   Tổng đi là 3 vì đơn vị đếm là mã kiện hợp lệ, không phải lượt quét.
2. Giữ nhật ký hai lượt quét `Q2` để kiểm tra nhưng chỉ tính một `Q2` trong phạm vi bảng kê/chặng/lượt vận chuyển. Giữ dấu vết hai lần tiếp nhận `S-B2` nhưng chỉ có một lần khởi hành nghiệp vụ; bản gửi lại không tăng số kiện hoặc gửi thêm một thông báo khởi hành giống hệt.
3. Tổng tham chiếu là `600.000 + 200.000 = 800.000 đồng`, mỗi vận đơn tính một nghĩa vụ, không nhân đôi `VD-A` theo `Q1` và `Q2`. `VD-C` không có hàng trên xe này nên không cộng vào phạm vi tham chiếu đó; nghĩa vụ của nó không bị xóa. Chưa có bằng chứng thu/nộp nên không ghi nhận tiền đã thu hay đã nộp; tổng tham chiếu không phải tiền mặt đang bàn giao.

</details>

### Bài 3. ETA cũ và khởi hành đến sau sự kiện đến

Chặng `R3` ngày 18/08/2026 có ETA đến cổng hiện hành 14:20, được tạo và nhận lúc 13:10 từ quan sát 13:00 đã xác minh. Lúc 13:15 nhận một bản từ cùng nguồn và cùng mốc đến, dựa trên quan sát 12:40, ETA 14:05; không có quyền ưu tiên hay hiệu chỉnh đặc biệt. Nguồn vẫn đủ tin cậy tại 13:15 theo quy ước bài. Xe đến cổng thực tế 14:17, sự kiện đến đã được xác minh lúc nhận 14:18. Bằng chứng khởi hành thực tế 12:10 bị mất kết nối, chỉ đồng bộ lúc 14:25; sau kiểm tra xác định đúng lần chặng, không có mâu thuẫn. Việc kiểm nhận hàng chưa hoàn tất.

1. Chọn ETA hiện hành lúc 13:15 và cách lưu bản còn lại.
2. Lập kết quả xử lý lúc 14:25 gồm giờ đi, giờ nhận tin đi, giờ đến, trạng thái chặng và hiệu lực ETA; có phát ETA hồi cứu như tin mới không?
3. Viết hai tiêu chí Given–When–Then, một cho dự báo cũ gửi muộn và một cho khởi hành đồng bộ sau khi đến.

<details>
<summary>Đáp án gợi ý Bài 3, câu 1–3</summary>

1. Giữ ETA 14:20 từ quan sát 13:00. Bản 14:05 dựa trên quan sát 12:40 được lưu lịch sử với lý do không chọn; nhận muộn hơn không làm dữ liệu quan sát mới hơn.
2. Lưu giờ đi 12:10, giờ nhận tin đi 14:25 và giờ đến thực tế 14:17. Giữ chặng đã đến, chưa xác nhận nhận đủ hàng. ETA không còn hiệu lực dự báo hiện hành; nếu phục dựng dự báo lịch sử phải gắn nhãn hồi cứu và không phát như tin vận hành mới, vì xe đã đến trước lúc nhận thông tin đi.
3. Tiêu chí thứ nhất: **Given** ETA từ quan sát 13:00 đang hợp lệ, **When** nhận bản cùng nguồn từ quan sát 12:40, **Then** ETA vẫn 14:20, lưu bản 14:05 và lý do không chọn. Tiêu chí thứ hai: **Given** chặng đã đến hợp lệ 14:17, **When** xác minh khởi hành 12:10 nhận lúc 14:25, **Then** bổ sung lịch sử cùng cả hai mốc giờ, không lùi trạng thái, không phát ETA mới và không tự xác nhận số kiện nhận. Mỗi tiêu chí bảo vệ một loại sai thứ tự khác nhau.

</details>

### Bài 4. Thiết kế bộ quy tắc và thông báo điều phối

Ngày 19/08/2026, chuyến `L4` có `C1: A → B` rồi `C2: B → C`. Bảng kê `C1` đã chốt hai kiện `Z1`, `Z2`, đều thuộc `VD-Z`; cả hai có bằng chứng xếp xe. Xe rời `A` lúc 18:20, sự kiện hợp lệ nhận 18:21; `C2` chưa khởi hành. Kế hoạch đến cổng `B` là 20:10. Điểm nhận đã được báo ETA ban đầu 20:20. Lúc 19:20 có quan sát hợp lệ: còn 65 phút di chuyển, 10 phút dừng theo lịch và 20 phút chờ phát sinh, ba khoản không bao gồm nhau. Ngưỡng thông báo thay đổi ETA là từ 15 phút so với lần đã báo gần nhất. Quá 20 phút không có quan sát mới thì đánh dấu dữ liệu cũ; đến 19:50 vẫn chưa có quan sát mới. Nhóm điều phối chịu trách nhiệm kiểm tra nguồn và phát cập nhật khi có căn cứ.

Nghĩa vụ duy nhất của `VD-Z` trên bảng kê thu hộ là 300.000 đồng, nhưng tổng COD tham chiếu trên bảng kê chặng hiển thị 600.000 đồng do cộng hai dòng kiện. Chưa có bằng chứng thu/nộp, không có sự kiện đến.

1. Lập bảng năm quy tắc cho xác nhận `C1`, giới hạn trạng thái `C2`, cập nhật ETA 19:20, cảnh báo dữ liệu cũ 19:50 và chênh lệch COD. Mỗi dòng nêu điều kiện, hành động và bằng chứng/kết quả cần giữ.
2. Tính ETA mới và hai độ lệch; soạn nội dung thông báo điểm nhận tại 19:20 đủ để họ bố trí tiếp nhận.
3. Viết ba tiêu chí nghiệm thu cho: đúng phạm vi chặng, dữ liệu quá cũ và không làm sai tài chính. Không dùng thông tin biết ở 19:50 để viết lại lịch sử bản thông báo 19:20.

<details>
<summary>Đáp án gợi ý Bài 4, câu 1–3</summary>

1. Một bảng quy tắc đạt yêu cầu:

   | Điều kiện | Hành động | Bằng chứng / kết quả cần giữ |
   |---|---|---|
   | Ra cổng `A` đúng `C1`, bảng kê đã chốt | Ghi `C1` đã khởi hành, `Z1` và `Z2` đang vận chuyển | Giờ thực tế 18:20, giờ nhận 18:21, bảng kê và bằng chứng xếp/ra cổng |
   | Chỉ có sự kiện đi từ `A` | Giữ `C2` chưa khởi hành | Không tạo sự kiện đi từ `B`, không gắn ETA `B` thành ETA `C` |
   | Quan sát 19:20 hợp lệ, các khoảng thời gian không trùng | Chọn ETA mới và thông báo vì vượt ngưỡng | Lưu nguồn, quan sát, phép tính, phiên bản dự báo và lần thông báo |
   | Lúc 19:50, quan sát cuối 19:20 đã cũ 30 phút | Gắn cảnh báo, giữ ETA cuối 20:55 có nhãn cũ và giao điều phối kiểm tra | Không giả tạo quan sát mới, không tự ghi đã đến |
   | Tổng tham chiếu 600.000 khác nghĩa vụ 300.000 đồng | Mở chênh lệch để đối soát, sửa cách tổng hợp theo nghĩa vụ vận đơn qua quy trình có dấu vết | Giữ bản sai, lý do sửa, người xử lý; không tự ghi đã thu/nộp |

   Các dòng tách sự kiện vận hành, dự báo và đối soát để một sai lệch COD không bị che bằng việc đóng trạng thái chặng.
2. ETA là `19:20 + 65 + 10 + 20 phút = 20:55`, tăng 35 phút so với ETA đã báo 20:20 và trễ 45 phút so với kế hoạch 20:10. Thông báo mẫu: “Chuyến L4, C1 từ A đến B, đã đi 18:20; 2 kiện Z1, Z2 đã xác nhận trên xe. Theo quan sát đã xác minh lúc 19:20, ETA đến cổng B là 20:55, tăng 35 phút so với lần báo trước, trễ 45 phút so với kế hoạch do thời gian còn lại và chờ phát sinh 20 phút. Điều phối theo dõi và phát cập nhật khi có căn cứ mới. Đây chưa phải thời điểm hoàn tất dỡ/kiểm nhận.” Thông báo không dùng cảnh báo 19:50 vì tại 19:20 chưa có dữ kiện đó.
3. **Given** chỉ có bằng chứng rời A của C1, **When** xác nhận, **Then** chỉ C1 khởi hành và C2 vẫn chưa đi. **Given** quan sát cuối 19:20 và ngưỡng quá 20 phút, **When** kiểm tra lúc 19:50 chưa có tin mới, **Then** hiện tuổi dữ liệu 30 phút, cảnh báo và đầu mối điều phối, không ghi giờ đến thực tế. **Given** hai kiện cùng một nghĩa vụ 300.000 đồng nhưng tham chiếu là 600.000 đồng, **When** đối chiếu, **Then** mở chênh lệch, giữ dấu vết và không ghi đã thu/nộp. Ba tiêu chí bảo vệ lần lượt phạm vi, chất lượng thông tin và tính độc lập của tài chính.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao quét xếp kiện, xác nhận xe ra cổng và chuyển trách nhiệm bàn giao không nên được coi là cùng một sự kiện?
2. Khi điều phối cần giờ hàng sẵn sàng phân loại, vì sao chỉ cung cấp ETA đến cổng là chưa đủ?
3. Khởi hành trung chuyển có tạo lần giao thành công hoặc bằng chứng người nhận cuối đã nhận hàng không? Vì sao?
4. Nếu xe thực tế đã đi trái điều kiện xuất bến, tại sao giữ trạng thái “chưa đi” cũng là sai?
5. ETA mới sớm hơn bản trước có nhất thiết là dữ liệu sai không? Cần kiểm tra điều gì trước khi chọn?
6. Vì sao không được dùng ETA tính lại sau khi xe đã đến để chấm chất lượng dự báo lúc khởi hành?
7. Vì sao một ETA nhập tay cần quy tắc hết hiệu lực hoặc thay thế, thay vì luôn thắng nguồn tự động?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra, câu 1–7</summary>

1. Quét xếp chứng minh kiện được ghi nhận trên xe; ra cổng chứng minh phương tiện khởi hành; chuyển trách nhiệm phụ thuộc thỏa thuận và bằng chứng bàn giao. Chúng có thể khác thời điểm và khác phạm vi nên phải liên kết, không thay thế nhau.
2. Sau đến cổng còn có thể chờ bến, dỡ và kiểm đếm. Cần dự báo riêng mốc sẵn sàng khai thác với các khoảng việc còn lại, nếu không nhân sự phân loại có thể phải chờ hoặc bỏ lỡ ca nhận.
3. Không. Chặng trung chuyển là vận chuyển giữa các điểm khai thác, không phải một lần giao cho người nhận cuối; chỉ sự kiện giao tương ứng cùng bằng chứng hợp lệ mới chứng minh kết quả đó.
4. Điều kiện cấp phép là kiểm soát trước hành động, còn xe đã đi là sự thật vận hành. Phải ghi sự thật có bằng chứng kèm ngoại lệ và người xử lý, nếu không điểm nhận và truy vết hàng đều bị sai.
5. Không nhất thiết; xe có thể giảm thời gian chờ hoặc có thông tin hành trình tốt hơn. Kiểm tra đúng chặng, mốc đến, thời điểm quan sát, nguồn và quy tắc ưu tiên; không chọn chỉ vì con số tăng hoặc giảm.
6. Tính hồi cứu dùng thông tin chưa sẵn có tại thời điểm cần dự báo, làm sai số đẹp giả. Phải chấm phiên bản thực sự đã có và giữ cả mốc đánh giá lẫn độ bao phủ dự báo.
7. Thông tin thủ công cũng có thể cũ; ưu tiên vĩnh viễn sẽ chặn cập nhật có căn cứ. Cần lý do, người có quyền và điều kiện thay thế để không xóa ngay quyết định hợp lệ nhưng cũng không khóa một dự báo đã mất giá trị.

</details>

## Checklist nghiệm thu

- [ ] Mỗi xác nhận khởi hành chỉ rõ chuyến, chặng, lần khởi hành, điểm đi và điểm đến; không cập nhật nhầm chặng sau.
- [ ] Mốc khởi hành, nguồn được quyền xác nhận và bằng chứng hợp lệ đã được kho và điều phối thống nhất.
- [ ] Bảng kê chốt có phiên bản và tập mã kiện thực đi; kiện giữ lại hoặc chưa rõ được biểu diễn và giao đầu mối xử lý.
- [ ] Giờ xảy ra, giờ tiếp nhận, ngày và múi giờ được lưu riêng; phép tính qua ngày và trường hợp mất kết nối đã được thử.
- [ ] Quét trùng và sự kiện gửi lại không tăng số kiện, số lần đi hay tạo thông báo lặp; nhật ký gốc vẫn truy vết được.
- [ ] Khởi hành đồng bộ sau khi đến chỉ bổ sung lịch sử, không lùi trạng thái và không phát ETA hồi cứu như tin hiện hành.
- [ ] ETA nêu rõ đến cổng hay mốc khác; các khoảng di chuyển/dừng không cộng lặp và không gộp ngầm thời gian dỡ, kiểm nhận.
- [ ] Quy tắc chọn ETA xét thời điểm quan sát, nguồn, ưu tiên nhập tay và ngưỡng dữ liệu cũ; bản không được chọn vẫn có lý do trong lịch sử.
- [ ] Ngưỡng thông báo phân biệt thay đổi so với lần đã báo và trễ so với kế hoạch; điểm nhận thấy số kiện, lý do và thời điểm dữ liệu.
- [ ] Xe đã đi thiếu điều kiện, bấm nhầm và quay về đi lại có luồng ngoại lệ/hiệu chỉnh giữ bản gốc, quyền duyệt và trách nhiệm rõ ràng.
- [ ] Quá ETA không tự sinh sự kiện đến; xe đến không tự xác nhận nhận đủ, giao khách thành công hoặc hoàn tất bàn giao trách nhiệm.
- [ ] Tổng COD không nhân đôi theo kiện; lệch bảng kê thu hộ được mở đối soát, không dùng khởi hành để xác nhận đã thu/nộp tiền.

## Ghi nhớ

Điểm mấu chốt: **khởi hành là sự thật cần bằng chứng và phạm vi hàng rõ ràng; ETA là dự báo có nguồn, tuổi dữ liệu và lịch sử**. Hai loại thông tin hỗ trợ nhau nhưng không được dùng thay thế nhau.

## Tài liệu tham khảo

Các nguồn sau giúp chuẩn hóa cách mô tả dữ liệu và trao đổi sự kiện; không tự thay thế quy trình bàn giao, quyền phê duyệt hoặc ngưỡng ETA riêng của doanh nghiệp trong bài.

1. [GS1 — EPCIS và Core Business Vocabulary](https://www.gs1.org/): tra cứu hai tiêu chuẩn EPCIS/CBV trên trang chính thức để mô tả đối tượng, thời điểm, địa điểm và bước nghiệp vụ của sự kiện truy vết hàng, phục vụ đối chiếu quét xếp, rời điểm đi và nhận hàng.
2. [UNECE — UN/CEFACT và UN/EDIFACT](https://unece.org/): tra cứu thông điệp **IFTSTA — International multimodal status report message** trong danh mục UN/EDIFACT để tham khảo cách trao đổi trạng thái vận chuyển gắn với lô hàng, địa điểm và thời gian; đối chiếu khi xây bản tin khởi hành/đến giữa các bên.
3. [RFC Editor — RFC 3339: Date and Time on the Internet: Timestamps](https://www.rfc-editor.org/rfc/rfc3339): tra cứu biểu diễn ngày, giờ và độ lệch múi giờ cho giờ sự kiện, giờ tiếp nhận và ETA, tránh nhập nhằng khi chặng chạy qua ngày.
