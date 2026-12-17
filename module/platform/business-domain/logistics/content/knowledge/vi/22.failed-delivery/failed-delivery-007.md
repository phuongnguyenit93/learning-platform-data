# Kết thúc ca với hàng chưa giao và kiểm đếm hàng mang về

> **Trọng tâm bài học:** Đối chiếu từng kiện chưa giao, bằng chứng chuyển trách nhiệm và tiền COD khi kết thúc ca, thay vì chỉ kiểm tổng số vận đơn. **Nguyên tắc cốt lõi:** Chỉ xác nhận điều đã kiểm chứng theo từng chiều hàng, dữ liệu và tiền; phần chưa khớp phải giữ mở với người phụ trách, không sửa lịch sử để làm ca có vẻ đã quyết toán.

## Mục tiêu học tập

- Phân biệt kết thúc công việc tuyến, nhận hàng về kho và quyết toán ca bằng điều kiện hoàn tất của từng bước.
- Lập tập mã kiện dự kiến và thực nhận để xác định mã khớp, mã thiếu và mã ngoài bảng kê.
- Thiết kế quy tắc chuyển trách nhiệm khi giao một phần, quét trùng, mất kết nối hoặc nhận bản tin sai thứ tự.
- Tính nghĩa vụ nộp COD theo kênh tiền và xác định chênh lệch mà không gộp khoản chưa thu vào tiền đang giữ.
- Viết kết quả bàn giao và tiêu chí nghiệm thu có bằng chứng, phiên bản và người theo dõi ngoại lệ.

Khi nhân viên giao nhận kết thúc ca, câu hỏi không chỉ là “còn bao nhiêu đơn chưa giao?”. Đơn vị vận hành phải biết **kiện nào còn tồn, đang ở đâu, ai giữ, tình trạng ra sao, tiền nào đã thu và phần việc nào còn mở**. Một lần quét “giao thất bại” không chứng minh hàng đã về kho. Một bảng kê đủ số dòng cũng không chứng minh đủ kiện thực tế.

Bài học tập trung vào việc phân tích nghiệp vụ bàn giao cuối ca trong logistics: từ hàng còn trên tuyến, tiếp nhận tại điểm khai thác, kiểm đếm và xử lý chênh lệch đến đối soát COD. Các mã, số tiền và quy trình dưới đây là dữ liệu minh họa cho hàng hóa thông thường. Doanh nghiệp cần xác nhận quy định thực tế về thời hạn xử lý, thẩm quyền và chứng từ trước khi áp dụng.

## 1. Kết thúc ca không đồng nghĩa với hoàn tất mọi nghĩa vụ

Cần tách ít nhất bốn kết quả có thể hoàn tất ở những thời điểm khác nhau:

| Kết quả | Điều phải xác nhận | Điều chưa thể suy ra |
|---|---|---|
| Kết thúc công việc trên tuyến | Nhân viên ngừng thực hiện các điểm giao trong ca, có danh sách phần việc còn lại | Hàng đã được kho nhận đủ |
| Bàn giao hàng mang về | Kiện thực tế đã được người có thẩm quyền tiếp nhận, có vị trí và bằng chứng | Tiền COD đã đủ hoặc mọi lần giao đều hợp lệ |
| Đối soát dữ liệu vận hành | Danh sách giao, chưa giao, ngoại lệ và bằng chứng đã khớp hoặc được ghi nhận rõ | Khoản thiếu tiền đã được xử lý |
| Quyết toán ca | Hàng, tiền và các ngoại lệ đã đáp ứng điều kiện đóng theo quy định | Tự động được phép chuyển hàng sang hoàn người gửi |

Doanh nghiệp có thể cho phép nhân viên kết thúc thời gian làm việc khi còn vụ việc đang xử lý. Khi đó phải phân công người theo dõi và giữ trạng thái như “chờ đối soát” hoặc “đóng công việc tuyến, còn ngoại lệ”, không ghi nhận “quyết toán đầy đủ”.

**Hàng mang về điểm khai thác không mặc nhiên là hàng hoàn người gửi.** Hàng có thể chờ giao lại, chờ xác minh địa chỉ, chờ chỉ dẫn của chủ hàng, hoặc chờ quyết định hoàn. Chuyển sang luồng hoàn là một quyết định nghiệp vụ riêng, có điều kiện và người phê duyệt riêng.

### Kết quả người phân tích cần làm rõ

Sau khi phân tích luồng cuối ca, cần trả lời được:

- Tập kiện phải mang về được lập từ nguồn nào, vào phiên bản nào?
- Một kiện được coi là đã bàn giao khi nào và cho ai?
- Thiếu, thừa, hư hỏng, mất tem hoặc trùng mã được ghi nhận thế nào?
- Các dữ liệu đến muộn có làm thay đổi kết quả đã ký nhận không?
- Khi nào chỉ được kết thúc công việc tuyến, khi nào được quyết toán ca?
- Ai tiếp tục xử lý phần hàng và tiền chưa khớp sau khi người giao nhận rời điểm khai thác?

## 2. Phân biệt đối tượng trước khi đếm

### 2.1. Đơn hàng, vận đơn, kiện hàng và lần giao

| Đối tượng | Ý nghĩa trong đối soát cuối ca | Ví dụ |
|---|---|---|
| Đơn hàng | Nhu cầu thương mại của người mua; có thể được tách thành nhiều lô vận chuyển | Đơn DH-42 gồm nhiều sản phẩm |
| Vận đơn | Hồ sơ vận chuyển và các điều kiện dịch vụ liên quan | VD-42 có hai kiện K-42A, K-42B |
| Kiện hàng | Đơn vị hàng hóa vật lý được nhận diện, kiểm đếm và chuyển trách nhiệm | K-42A đã giao, K-42B mang về |
| Lần giao | Một lần thực hiện giao trong một thời điểm, bởi người được phân công | LG-42-01 thất bại; ngày sau có thể tạo LG-42-02 |
| Ca/tuyến giao | Phạm vi phân công người, phương tiện, các điểm giao và tài sản được nhận | CA-16 của NV-07 |
| Bảng kê bàn giao | Danh sách có phiên bản làm căn cứ đối chiếu và ký nhận | BK-16 phiên bản 2 gồm sáu kiện |

Một vận đơn giao một phần có thể đồng thời chứa kiện đã giao và kiện mang về. Không được đưa toàn bộ vận đơn vào một trạng thái vật lý duy nhất rồi làm mất dấu các kiện con. Lý do thất bại phải gắn với lần giao và phạm vi kiện liên quan, không xóa kết quả phần đã giao thành công.

Nếu chỉ giao một phần hàng bên trong một kiện, phải làm rõ quy định mở kiện, kiểm đếm sản phẩm, đóng lại và nhận diện phần còn lại. Không tự coi nửa nội dung là “nửa kiện”. Nếu quy trình cho phép tạo kiện mới, phải lưu quan hệ kiện nguồn, kiện mới và bằng chứng đóng gói lại để không đếm hai lần.

### 2.2. Đếm theo cấp nào?

- **Số vận đơn tồn** giúp lập kế hoạch chăm sóc, giao lại hoặc hoàn.
- **Số kiện tồn** là chỉ tiêu chính để đối chiếu hàng vật lý trong ca.
- **Số sản phẩm** chỉ đối chiếu khi nghiệp vụ có kiểm đếm nội dung và đủ căn cứ mở kiểm.
- **Số bao/lồng/thùng gom** là chỉ tiêu vật chứa, không thay thế số kiện bên trong.

Ví dụ, một bao có bảng kê năm kiện nhưng chỉ đếm một bao thì chưa đủ kết luận đã nhận đủ năm kiện. Nếu nhận nguyên bao theo niêm phong, phải quy định rõ phạm vi trách nhiệm tại thời điểm nhận bao và tại thời điểm mở kiểm. Bảng kê cần phiên bản, mã bao, mã niêm phong, tình trạng niêm phong và danh sách kiện liên quan. Không dùng bảng kê cũ để mặc nhiên xác nhận nội dung bao mới đóng.

### 2.3. Các nhóm dữ liệu cần nối với nhau

| Nhóm dữ liệu | Trường thông tin tối thiểu cần phân tích |
|---|---|
| Phân công ca | Mã ca, người giao nhận, thời gian bắt đầu/kết thúc công việc, điểm xuất phát/nhận về |
| Nhận và chuyển hàng trên tuyến | Mã kiện, nguồn nhận, người giao/người nhận, thời điểm, chứng từ xác nhận |
| Kết quả lần giao | Mã lần giao, vận đơn, phạm vi kiện, kết quả, lý do, bằng chứng, số tiền liên quan |
| Nhật ký quét | Mã sự kiện, mã kiện, hành động, người/thiết bị, thời điểm thao tác, thời điểm máy chủ nhận, ca liên quan |
| Tiếp nhận cuối ca | Mã bảng kê và phiên bản, từng kiện thực nhận, tình trạng, vị trí, người kiểm và người nhận trách nhiệm |
| Bảng kê COD | Mã giao dịch, nguồn nghĩa vụ, số phải thu, số thực thu, kênh tiền, tham chiếu thanh toán, số đã nộp |
| Ngoại lệ | Mã vụ việc, kiện/giao dịch liên quan, chênh lệch, bằng chứng, người phụ trách, hạn xử lý, cách giải quyết |

Không cần xây một hệ thống mới cho mọi nhóm dữ liệu. Mục tiêu là xác định được nguồn có thẩm quyền và khóa liên kết, tránh nối nhầm hai ca hoặc hai lần giao cùng một vận đơn.

## 3. Luồng bàn giao cuối ca và các điểm chuyển trách nhiệm

Sơ đồ phân biệt việc nhận hàng đúng phạm vi với quyết định quyết toán toàn ca. Nhánh có chênh lệch vẫn cho phép bảo quản hàng và kết thúc công việc tuyến theo chính sách, nhưng không được bỏ qua phần chưa khớp.

```mermaid
flowchart TD
    A["Chốt phạm vi và mốc dữ liệu của ca"] --> B["Lập bảng kê dự kiến theo mã kiện"]
    B --> C["Kiểm vật lý và ghi tập mã thực thấy"]
    C --> D{"Khớp mã và tình trạng đủ điều kiện?"}
    D -->|Có| E["Bên nhận xác nhận đúng phạm vi nhận"]
    D -->|Không| F["Lập ngoại lệ và giữ hàng tại vị trí kiểm soát"]
    F --> G["Xác nhận phần thực nhận hoặc nhận giữ chờ xác minh"]
    E --> H["Đối soát COD theo kênh tiền và chứng từ"]
    G --> H
    H --> I{"Hàng, dữ liệu, tiền và ngoại lệ đều đạt điều kiện đóng?"}
    I -->|Có| J["Xác nhận quyết toán ca theo thẩm quyền"]
    I -->|Không| K["Kết thúc tuyến nếu được phép; giữ ca chờ đối soát"]
    K --> L["Giao người phụ trách và hạn xử lý từng phần mở"]
```

### Bước 1: Chốt phạm vi công việc tuyến

Nhân viên gửi yêu cầu kết thúc ca. Điều phối kiểm tra các điểm giao chưa có kết quả, hàng được nhận thêm trên tuyến, chuyển giao giữa nhân viên và các việc chưa đồng bộ.

Tại thời điểm lập bảng kê dự kiến, lưu mốc dữ liệu và phiên bản. Các sự kiện đến sau mốc này không bị bỏ đi, nhưng phải được đánh giá như dữ liệu bổ sung, không âm thầm thay đổi tài liệu hai bên đang kiểm.

Một kiện đang báo “đang giao” không được tự đổi thành “khách vắng” chỉ vì ca đã hết. Phải yêu cầu xác minh kết quả hoặc ghi ngoại lệ chưa rõ kết quả. “Chưa có dữ liệu” khác “đã giao thất bại”.

### Bước 2: Lập danh sách kiện dự kiến mang về

Từ sổ giao nhận có hiệu lực, lấy tất cả kiện vẫn thuộc trách nhiệm người giao nhận. Loại trừ các kiện đã có bàn giao ra hợp lệ như giao cho người nhận hoặc chuyển cho nhân viên khác đã xác nhận. Không chỉ lọc các vận đơn có trạng thái “thất bại”.

Danh sách dự kiến phải bao gồm cả kiện chưa thử giao, kiện chờ chỉ dẫn và kiện đang có tranh chấp bằng chứng. Những nhóm này cần lý do tồn riêng để xử lý tiếp.

### Bước 3: Tiếp nhận vật lý tại điểm khai thác

Người tiếp nhận đối chiếu người giao nhận, ca, bảng kê và các vật chứa. Quét từng mã kiện hoặc thực hiện nhận nguyên bao theo đúng cơ chế đã được duyệt. Kiểm tra khả năng đọc mã, tình trạng bao bì, niêm phong và các dấu hiệu bất thường.

Phải phân biệt:

- Nhân viên báo “đã mang về” trên ứng dụng.
- Nhân viên đặt hàng tại khu vực tiếp nhận.
- Người nhận tại điểm khai thác đã chấp nhận trách nhiệm giữ hàng.
- Kiện đã được xếp vào vị trí chờ giao lại hoặc khu cách ly.

Bốn sự kiện này không nhất thiết xảy ra cùng lúc. Nếu kho chưa xác nhận nhận, không tự giải phóng trách nhiệm của người đang giữ hàng theo sổ. Nếu chỉ nhận để giữ an toàn trong lúc tranh chấp, ghi rõ “nhận giữ chờ xác minh”, không xác nhận đủ/đúng một cách không có căn cứ.

### Bước 4: Lập biên bản chênh lệch ngay tại điểm nhận

Với từng kiện bất thường, ghi mã, loại chênh lệch, tình trạng, người liên quan, thời điểm và bằng chứng. Hai bên xác nhận điều thực sự quan sát được.

Ví dụ, “không thấy kiện K-11 khi kiểm tại quầy” là quan sát. “NV-07 đã làm mất kiện K-11” là kết luận trách nhiệm, cần điều tra và thẩm quyền riêng. Quy trình không nên buộc người tiếp nhận gán lỗi để hoàn thành thao tác nhận hàng.

### Bước 5: Bàn giao và phân loại xử lý tiếp

Kiện nhận đủ, đúng chuyển sang vị trí chờ xử lý phù hợp. Kiện hư hỏng, sai mã hoặc chưa rõ nguồn gốc được giữ ở khu ngoại lệ có quản lý, không trộn vào hàng sẵn sàng giao lại.

Việc tiếp nhận hàng và quyết định hành động tiếp theo cần tách riêng. Chẳng hạn kho có thể nhận một kiện khách từ chối, nhưng điều phối vẫn phải xác minh điều kiện giao lại hoặc hoàn, không tự phát sinh thêm một lần giao tại lúc quét nhập.

### Bước 6: Nộp tiền và đối soát chứng từ COD

Đối chiếu phần COD đã phát sinh thực tế, phương thức nhận tiền và các khoản đã nộp. Có người hoặc hệ thống xác nhận nhận tiền theo quy trình của doanh nghiệp. Kết quả bàn giao hàng không thay thế biên nhận tiền.

### Bước 7: Ghi kết quả ca và giao người theo dõi phần mở

Bảng kết thúc ca nên thể hiện riêng tình trạng hàng, dữ liệu, tiền và ngoại lệ. Nếu chưa quyết toán được, ghi chính xác phần còn thiếu, người phụ trách và thời hạn xử lý. Không để nhân viên phải mở một ca giao mới chỉ để hợp thức hóa chênh lệch của ca cũ.

## 4. Kiểm đếm bằng tập mã kiện, không chỉ bằng tổng số

### 4.1. Công thức kiểm soát tổng

Trong cùng một phạm vi ca và cùng mốc dữ liệu, có thể kiểm soát:

```text
Số kiện dự kiến còn thuộc trách nhiệm nhân viên
= Số kiện nhận đầu ca
+ Số kiện nhận thêm hợp lệ trong ca
- Số kiện đã giao có hiệu lực
- Số kiện chuyển ra cho bên khác đã xác nhận
```

Nếu một kiện có thể rời rồi quay lại cùng ca, phải tính cả luồng nhận lại và chuyển ra tương ứng trong sổ giao nhận, không cộng trừ các tổng lấy từ những báo cáo khác thời điểm. Mỗi biến động phải được ghi đúng một lần và đúng cấp kiện.

Để tránh che lấp lỗi bằng tổng bằng nhau, cần so sánh tập mã:

```text
E = Tập mã kiện dự kiến cần bàn giao về tại phiên bản bảng kê đang đối soát
A = Tập mã kiện thực tế được nhận diện khi kiểm

Khớp mã:       E ∩ A
Thiếu so với kê: E \ A
Ngoài bảng kê: A \ E
```

Tập `A` ghi nhận thực tế kiểm thấy; một kiện trong `A` có thể vẫn đang chờ chấp nhận nguồn gốc hoặc tình trạng. Bởi vậy cần thêm trạng thái tiếp nhận cho từng kiện, không coi mọi mã quét được là đã nhận đủ điều kiện.

### 4.2. Các loại chênh lệch và cách xử lý

| Hiện tượng | Ghi nhận đúng | Kiểm tra tiếp theo |
|---|---|---|
| Thiếu kiện có trong bảng kê | “Dự kiến có, chưa thấy khi kiểm” | Xe, túi phụ, khu chờ, bàn giao giữa tuyến, bằng chứng giao và nhật ký quét |
| Thừa kiện ngoài bảng kê | “Có thực tế, chưa thuộc phạm vi kê” | Đúng mã hay quét nhầm, ca khác, nhận thêm chưa ghi nhận, hàng thu hồi hợp lệ |
| Đủ số lượng nhưng sai mã | Một mã thiếu và một mã ngoài kê | Không bù trừ chỉ vì tổng bằng nhau |
| Quét nhiều lần một mã | Nhiều sự kiện quét, không mặc nhiên nhiều kiện | Cùng kiện bị quét lại hay hai vật thể dùng trùng nhãn |
| Không đọc được mã | Kiện chưa xác định danh tính | Tra cứu bằng tham chiếu được phép, đối chiếu tem phụ, ghi nhận và cách ly nếu chưa chắc chắn |
| Móp, rách, ướt, mất niêm phong | Có kiện nhưng tình trạng bất thường | Ảnh, niêm phong, lịch sử tình trạng, phạm vi kiểm được phép và nơi lưu giữ |
| Báo đã giao nhưng có kiện tại kho | Mâu thuẫn kết quả giao với thực tế | Phạm vi kiện giao một phần, nhãn sai, bằng chứng giao, thao tác cập nhật nhầm |

Không sửa mã kiện hoặc tạo kiện mới chỉ để làm cho số liệu khớp. Với hai vật thể cùng mã, quét chống trùng giúp tránh cộng sai số lượng nhưng **không giải quyết được việc nhận diện**. Cần kiểm riêng từng vật thể và xử lý theo luồng ngoại lệ.

### 4.3. Bằng chứng và giới hạn của bằng chứng

- Nhật ký quét cho biết một thao tác được ghi nhận, không tự chứng minh nội dung kiện.
- Bằng chứng giao hàng cần khớp vận đơn, kiện, lần giao và phạm vi được giao; ảnh không gắn đúng đối tượng chưa đủ để trừ toàn bộ hàng khỏi trách nhiệm tuyến.
- Biên bản bàn giao cần cho biết ai giao, ai nhận, nhận những gì, tình trạng nào và phần nào chưa được xác nhận.
- Ảnh chụp bảng kê không thay thế lịch sử sửa đổi có người duyệt.
- Với COD, ảnh chuyển khoản do người nhận đưa chỉ là đầu mối kiểm tra; chỉ coi là thanh toán đã xác nhận khi nguồn đối soát được doanh nghiệp chấp nhận xác thực giao dịch.

Chỉ lưu và chia sẻ thông tin người nhận, hình ảnh và chứng từ trong phạm vi cần thiết cho vận hành, xử lý khiếu nại và thẩm quyền truy cập.

## 5. Quy tắc trạng thái, quét trùng và dữ liệu đến muộn

### 5.1. Mô hình trạng thái theo từng chiều

Không nên dùng một trường “đã đóng” cho mọi kết quả:

| Chiều quản lý | Một số trạng thái minh họa |
|---|---|
| Kết quả lần giao | Chưa có kết quả, giao thành công, giao một phần, giao thất bại, chờ xác minh |
| Trách nhiệm giữ kiện | Nhân viên đang giữ, đang bàn giao, điểm khai thác đã nhận, nhận giữ chờ xác minh |
| Tình trạng kiện | Bình thường, bất thường bao bì, chờ kiểm theo thẩm quyền |
| Đối soát COD | Chưa đến bước nộp, chờ xác nhận, khớp, chênh lệch |
| Tình trạng ca | Đang thực hiện, kết thúc công việc tuyến, chờ đối soát, đã quyết toán |

Tên trạng thái có thể khác giữa các doanh nghiệp, nhưng điều kiện chuyển phải rõ. “Giao thất bại” thay đổi kết quả lần giao; “kho nhận về” thay đổi người giữ; “chờ giao lại” biểu thị hướng xử lý. Không để một thao tác thay cả ba mà không kiểm tra điều kiện của từng chiều.

### 5.2. Các quy tắc chuyển trạng thái cần chốt

1. **Xác nhận nhận hàng theo đúng phạm vi:** kho chỉ xác nhận những kiện thực nhận hoặc đơn vị niêm phong được nhận theo quy trình. Không xác nhận đủ cả vận đơn chỉ vì quét một kiện.
2. **Chuyển trách nhiệm có bên nhận:** sự kiện “bắt đầu bàn giao” của nhân viên không tương đương xác nhận nhận của kho. Thời điểm chuyển trách nhiệm phải gắn với mốc được hai bên hoặc quy trình được duyệt xác nhận.
3. **Giao một phần giữ nguyên phần thành công:** kiện đã giao có bằng chứng hợp lệ không bị đưa về “thất bại” khi kiện còn lại được nhận về.
4. **Không tự đóng ngoại lệ:** có đủ hàng sau khi tìm thấy không đồng nghĩa mọi hư hỏng hoặc thiếu tiền trước đó đã được xử lý.
5. **Không đổi lần giao cũ thành lần giao mới:** giao lại phải có lần giao và phân công mới theo quy định. Lịch sử thất bại cũ được giữ nguyên.
6. **Điều chỉnh có dấu vết:** kết quả giao hoặc số tiền bị nhập sai được sửa qua yêu cầu/ghi nhận điều chỉnh có lý do, người thực hiện, người duyệt nếu cần và liên kết sự kiện gốc.

### 5.3. Quét trùng không làm tăng số kiện hay số tiền

Cần phân biệt hai tình huống:

- **Gửi lại cùng một sự kiện:** thiết bị mất mạng gửi lại bản tin có cùng mã sự kiện. Hệ thống nhận biết đã xử lý, trả lại kết quả tương ứng và không tạo thêm chuyển trách nhiệm.
- **Quét lại tạo sự kiện mới:** người dùng thực hiện quét lần nữa cho cùng kiện. Nhật ký có thể giữ cả hai thao tác, nhưng danh sách nhận của cùng bảng kê vẫn chỉ có một dòng hiệu lực cho kiện đó. Nếu kiện thực sự ra rồi vào lại, phải có luồng bàn giao riêng để phân biệt.

Chống trùng dựa trên phạm vi nghiệp vụ và mã sự kiện, không chỉ dựa trên việc hai thời điểm gần nhau. Không xóa hàng loạt sự kiện cùng mã kiện vì có thể xóa cả lần chuyển hợp lệ khác.

### 5.4. Cập nhật sai thứ tự và mất kết nối

Giả sử nhân viên ghi nhận “mang về điểm nhận” lúc 16:58 khi mất mạng. Kho tiếp nhận kiện lúc 17:03 bằng thiết bị đang trực tuyến. Sự kiện 16:58 tới máy chủ lúc 17:06. Nếu lấy bản tin tới sau làm trạng thái mới nhất, hệ thống có thể kéo kiện từ “kho đã nhận” trở lại “nhân viên đang mang về”.

Cần lưu ít nhất thời điểm thao tác và thời điểm tiếp nhận bản tin, nhưng cũng không tuyệt đối tin đồng hồ thiết bị. Việc áp dụng sự kiện phải xét quan hệ nghiệp vụ, bên xác nhận, trạng thái hiện tại và bằng chứng. Bản tin đến muộn hợp lệ được bổ sung vào lịch sử; bản tin mâu thuẫn được đưa đi xác minh, không tự lùi trạng thái giữ hàng.

Khi thiết bị mất kết nối:

- Thể hiện rõ dữ liệu đang lưu cục bộ, chưa được máy chủ xác nhận.
- Theo dõi số bản tin đang chờ gửi và lỗi gửi liên quan đến ca.
- Nếu phải nhận hàng trong lúc hệ thống gián đoạn, dùng chứng từ dự phòng có mã tham chiếu, danh sách kiện, người giao/nhận và thời điểm; nhập bù sau đó với liên kết chứng từ, tránh ghi hai lần.
- Có thể bàn giao vật lý theo phương án được duyệt, nhưng không hiển thị “đã đồng bộ, đã đối soát đầy đủ” khi còn dữ liệu chờ gửi chưa được kiểm tra.
- Dữ liệu bổ sung làm đổi kết quả sau khi ký phải tạo phiên bản bổ sung hoặc hồ sơ điều chỉnh, chỉ rõ tác động đến hàng, tiền và người giữ. Không thay âm thầm bảng kê đã xác nhận.

### 5.5. Quy tắc COD cuối ca

Đối với từng vận đơn giao một phần, cần xác nhận dịch vụ có cho phép giao một phần hay không và số tiền áp dụng cho phần người nhận giữ. Không mặc định chia COD theo số kiện vì các kiện có thể mang giá trị khác nhau.

Có thể dùng kiểm soát sau, với từng khoản điều chỉnh đều có chứng từ được duyệt:

```text
Tiền mặt nhân viên phải nộp trong phạm vi ca
= Tiền mặt COD đã thu hợp lệ thuộc trách nhiệm nhân viên
- Tiền mặt đã nộp và được xác nhận trước đó trong cùng phạm vi
- Khoản giảm nghĩa vụ tiền mặt đã được phê duyệt theo quy trình

Chênh lệch nộp tiền mặt
= Tiền mặt được bên nhận xác nhận ở lần nộp cuối ca
- Tiền mặt còn phải nộp ở lần nộp đó
```

Số âm là nộp thiếu, số dương là nộp thừa. Tiền người nhận đã chuyển trực tiếp vào tài khoản thu hộ được xác nhận phải theo dõi ở kênh tương ứng, không bắt nhân viên nộp lại bằng tiền mặt. COD chưa thu do giao thất bại không phải tiền mặt nhân viên đang giữ, dù vẫn có thể là nghĩa vụ phải thu trong lần giao sau.

Chi phí xăng xe, tiền lẻ ứng trước, phí dịch vụ, hoàn tiền cho khách và công nợ ca trước không được tự trừ hoặc gộp vào COD ca hiện tại. Nếu quy trình cho phép bù trừ, phải có khoản mục riêng và thẩm quyền rõ ràng. Không dùng thiếu hàng để tự suy ra thiếu tiền, hoặc lấy thừa tiền để hợp thức hóa hàng thiếu.

## 6. Sản phẩm mẫu: đủ hàng nhưng chưa quyết toán được

### 6.1. Dữ kiện đầu vào

Trong ca minh họa CA-16, nhân viên NV-07 nhận 12 vận đơn với **15 kiện** đầu ca. Không có hàng nhận thêm, chuyển tuyến hay khoản nộp tiền trước đó. Chính sách dịch vụ của tình huống cho phép giao một phần VD-02; phần COD được chủ hàng xác nhận theo từng phần giao, không tính bình quân theo kiện.

Các kết quả dưới đây có bằng chứng hợp lệ, trừ những ngoại lệ được nêu riêng:

| Vận đơn | Kiện nhận đầu ca | Kết quả trong ca | Kiện phải mang về | COD thực thu đã xác nhận |
|---|---:|---|---:|---|
| VD-01 | 2 | Giao đủ cả hai kiện | 0 | 300.000 đồng tiền mặt |
| VD-02 | 2 | Giao một kiện; kiện còn lại khách chưa nhận | 1 | 200.000 đồng tiền mặt cho phần đã nhận |
| VD-03 | 2 | Giao thất bại, khách vắng | 2 | 0 |
| VD-04 | 1 | Giao thành công | 0 | 150.000 đồng tiền mặt |
| VD-05 | 1 | Giao thành công | 0 | 250.000 đồng chuyển trực tiếp vào tài khoản thu hộ, đã được nguồn đối soát xác nhận |
| VD-06 đến VD-09 | 4, mỗi vận đơn một kiện | Đều giao thành công, đã thanh toán trước | 0 | 0 |
| VD-10 | 1 | Giao thất bại | 1 | 0 |
| VD-11 | 1 | Giao thất bại; COD dự kiến 120.000 đồng chưa thu | 1 | 0 |
| VD-12 | 1 | Giao thất bại | 1 | 0 |
| **Tổng** | **15** | **9 kiện đã giao** | **6** | **900.000 đồng, gồm hai kênh tiền** |

COD gốc của VD-02 là 400.000 đồng. Thỏa thuận cho phần đã nhận là 200.000 đồng; 200.000 đồng của phần chưa nhận chưa được thu, không cộng vào tiền mặt phải nộp cuối ca.

Sáu mã kiện dự kiến mang về là:

```text
K-02B, K-03A, K-03B, K-10, K-11, K-12
```

### 6.2. Các phát sinh tại điểm nhận

- Lúc 17:10, người nhận kiểm thấy năm mã: K-02B, K-03A, K-03B, K-10, K-12. Không thấy K-11.
- K-03A bị quét hai lần do người nhận quét lại; chỉ có một vật thể K-03A thực tế.
- Sự kiện nhân viên ghi “mang K-12 về điểm nhận” lúc 16:58 được gửi muộn tới máy chủ lúc 17:06. Kho đã có xác nhận nhận K-12 lúc 17:03.
- Lúc 17:20, hai bên tìm thấy K-11 trong ngăn phụ trên xe. Kho kiểm đúng mã, tình trạng bình thường và ký nhận bổ sung.
- Tiền mặt NV-07 nộp được kiểm và xác nhận là 630.000 đồng. Chưa có chứng từ điều chỉnh, khoản giảm nghĩa vụ hoặc khoản nộp nào khác.

### 6.3. Đối chiếu hàng

Tại mốc 17:10:

```text
Dự kiến mang về = 15 - 9 = 6 kiện
Thực tế nhận diện = 5 mã kiện duy nhất
Thiếu so với bảng kê = {K-11}
Ngoài bảng kê = tập rỗng
```

Quét lặp K-03A không biến năm kiện thành sáu. Ngoại lệ của K-11 cần được ghi nhận, chưa kết luận mất hàng. Tại 17:20, ký nhận bổ sung làm cho sáu kiện đều được kho nhận, không xóa lịch sử kiểm thiếu lúc 17:10.

Sự kiện đến muộn của K-12 được nối vào lịch sử. Nó không hủy xác nhận kho đã nhận lúc 17:03 và không chuyển trách nhiệm trở lại NV-07 chỉ vì bản tin tới sau.

Theo cấp vận đơn, có bảy vận đơn giao đủ, một vận đơn giao một phần và bốn vận đơn giao thất bại. Có năm vận đơn còn phần hàng phải xử lý nhưng sáu kiện mang về. Hai con số năm và sáu phục vụ hai mục đích khác nhau, không phải lỗi báo cáo.

### 6.4. Đối chiếu tiền

```text
Tổng COD thực thu = 300.000 + 200.000 + 150.000 + 250.000
                  = 900.000 đồng

Tiền mặt phải nộp = 300.000 + 200.000 + 150.000
                  = 650.000 đồng

Tiền chuyển trực tiếp đã xác nhận = 250.000 đồng
Tiền mặt nhận thực tế = 630.000 đồng
Chênh lệch tiền mặt = 630.000 - 650.000 = -20.000 đồng
```

Không tính 250.000 đồng chuyển trực tiếp vào khoản NV-07 phải nộp tiền mặt. Không cộng 120.000 đồng chưa thu của VD-11 hoặc 200.000 đồng chưa thu của phần VD-02 mang về vào tiền đang giữ.

**Kết luận ca:** hàng đã được bàn giao đủ sau lần bổ sung lúc 17:20; dữ liệu K-12 phải được xử lý đúng thứ tự nghiệp vụ; còn chênh lệch tiền mặt thiếu 20.000 đồng. Ca chưa đủ điều kiện ghi “đã quyết toán khớp”. Có thể ghi kết thúc công việc tuyến và giao người xử lý chênh lệch theo chính sách, không tự quy trách nhiệm bồi hoàn hoặc bù sang ca sau.

### 6.5. Phiếu kết thúc ca mẫu và lý do thiết kế

Dưới đây là đầu ra phân tích cho CA-16 tại mốc đã nhận bổ sung K-11. Đây là mẫu nội dung cần ghi, không phải biên bản thực tế đã được doanh nghiệp ký.

| Thành phần phiếu | Kết quả cần lưu cho CA-16 |
|---|---|
| Phạm vi | NV-07; 15 kiện nhận đầu ca, 9 kiện đã giao, 6 kiện dự kiến mang về; không có nhận thêm hoặc chuyển ra khác |
| Danh sách nhận cuối cùng | K-02B, K-03A, K-03B, K-10, K-11, K-12; mỗi mã có một dòng nhận hiệu lực liên kết người nhận và vị trí lưu giữ |
| Kết quả kiểm ban đầu | Lúc 17:10 có 5 mã, thiếu K-11, ngoài kê bằng 0; quét lại K-03A không tăng số kiện |
| Dòng nhận bổ sung | K-11 được kiểm đúng mã, tình trạng bình thường và ký nhận lúc 17:20; liên kết ngoại lệ kiểm thiếu, không ghi đè biên bản ban đầu |
| Kết quả giao một phần | VD-02 giữ nguyên một kiện đã giao, COD tiền mặt được chấp thuận 200.000 đồng; K-02B nhận về, chưa tự tạo lần giao mới |
| Dữ liệu đến muộn | Giữ xác nhận kho nhận K-12 lúc 17:03; nối sự kiện thao tác 16:58, máy chủ nhận 17:06 vào lịch sử, không lùi người giữ |
| Đối soát tiền mặt | Phải nộp 650.000 đồng; thực nhận 630.000 đồng; chênh lệch -20.000 đồng; lưu tham chiếu chứng từ kiểm và nhận tiền |
| Kênh chuyển trực tiếp | 250.000 đồng đã được nguồn đối soát xác nhận; không tính lại vào nghĩa vụ nộp tiền mặt |
| Trạng thái cuối | Hàng đã bàn giao đủ; tiền còn chênh lệch; chưa được ghi quyết toán khớp. Chỉ ghi kết thúc công việc tuyến khi đúng chính sách được duyệt |
| Việc còn mở | Lập hồ sơ thiếu 20.000 đồng, gắn vai trò phụ trách đối soát và người phê duyệt xử lý; khi vận hành phải điền người cụ thể cùng hạn theo chính sách trước khi cho kết thúc tuyến |

Phiếu phải liên kết được bảng kê có phiên bản, từng dòng ký nhận và chứng từ COD; các vai trò ở dòng cuối là yêu cầu thiết kế, không phải giả định rằng đã có người nhận việc trong dữ kiện. Không tự ghi một người hoặc một hạn xử lý không được cung cấp.

**Các lựa chọn thiết kế và lý do:**

1. **Chốt ở cấp kiện, tổng hợp lên vận đơn:** bảo toàn phần thành công của VD-02 và giải thích được năm vận đơn tồn nhưng sáu kiện mang về. Một trạng thái chung cho cả vận đơn sẽ làm mất phạm vi bàn giao.
2. **Tách nhận hàng khỏi quyết toán tiền:** kho đã nhận đủ sáu kiện không được che khoản thiếu 20.000 đồng. Hai bên nhận hàng và nhận tiền phải có bằng chứng tương ứng, không dùng một chữ ký thay cả hai nếu quy trình chưa cho phép.
3. **Lưu bổ sung thay vì sửa ngược lịch sử:** giữ lần kiểm thiếu K-11 và lần nhận bổ sung giúp truy được ai đang giữ tại từng mốc. Bản tin K-12 đến muộn cũng không được đảo ngược bằng chứng nhận có hiệu lực.
4. **Tách tiền đã thu và khoản chưa thu theo kênh:** tránh bắt NV-07 nộp lại 250.000 đồng chuyển trực tiếp hoặc nộp COD phần chưa giao. Số tiền 200.000 đồng của VD-02 dựa trên thỏa thuận, không phải quy tắc chia đôi mặc định.

**Nhánh ngoại lệ của sản phẩm mẫu:** nếu tại mốc bổ sung không tìm thấy K-11 mà kiểm thấy K-X, đầu ra phải còn thiếu K-11 và có K-X ngoài kê dù tổng vật thể bằng sáu. K-X được quản lý riêng tại khu ngoại lệ với bên nhận giữ rõ ràng; không đổi nhãn thành K-11, không xác nhận đủ hàng và không tự chuyển sang hoàn người gửi. Việc kết thúc tuyến, nếu được phép, vẫn phải giao người theo dõi cả ngoại lệ hàng lẫn tiền.

## 7. Tiêu chí nghiệm thu cho luồng cuối ca

Các tiêu chí dưới đây là mẫu để chuyển thành kiểm thử theo quy trình của doanh nghiệp. Ngoài kết quả hiển thị, cần kiểm tra cả số kiện, người giữ hàng, lịch sử, bảng kê và khoản tiền bị tác động.

| Trường hợp | Điều kiện và thao tác | Kết quả phải quan sát được |
|---|---|---|
| Nhận đủ, dữ liệu sạch | Bảng kê sáu kiện; kho xác nhận đúng sáu mã, không bất thường | Sáu dòng tiếp nhận có hiệu lực, vị trí và bên nhận rõ; trạng thái hàng được hoàn tất, không tự xác nhận tiền |
| Thiếu một kiện | Chỉ nhận năm trong sáu mã dự kiến | Thiếu đúng mã còn lại; không cho xác nhận “nhận đủ”; có người theo dõi ngoại lệ |
| Đủ tổng nhưng sai mã | Nhận năm mã đúng và một mã lạ thay mã dự kiến | Ghi một mã thiếu, một mã ngoài kê; không chấp nhận là khớp chỉ vì đều có sáu kiện |
| Quét lặp một kiện | Cùng kiện được quét hai lần trên cùng bảng kê | Một kiện được tính nhận; giữ dấu vết thao tác theo chính sách, không tạo hai lần chuyển trách nhiệm |
| Gửi lại bản tin | Thiết bị gửi lại cùng mã sự kiện sau lỗi mạng | Không sinh thêm tiếp nhận hoặc thu tiền; trả kết quả đã ghi nhận hoặc thông báo trùng phù hợp |
| Giao một phần | Hai kiện cùng vận đơn, một đã giao và một được kho nhận | Chỉ kiện chưa giao được nhập về; phần đã giao và COD tương ứng được giữ đúng |
| Sự kiện đến muộn | Kho đã nhận; bản tin “đang mang về” tới sau | Không lùi người giữ; lịch sử thể hiện thời điểm thao tác, tiếp nhận và cách áp dụng |
| Chưa đồng bộ | Còn sự kiện liên quan đến ca chưa được xác nhận | Hiển thị phần đang chờ; không thông báo đã đối soát dữ liệu đầy đủ; hỗ trợ quy trình dự phòng có tham chiếu nếu được phép |
| Có kiện bất thường | Đúng mã nhưng bao bì rách khi nhận | Nhận diện đủ kiện không xóa bất thường; ghi chứng cứ và vị trí xử lý riêng |
| COD có nhiều kênh | Thu 650.000 đồng tiền mặt và 250.000 đồng trực tiếp đã xác nhận | Chỉ yêu cầu nộp 650.000 đồng tiền mặt, không yêu cầu nộp lại tiền chuyển trực tiếp |
| Nộp thiếu COD | Nghĩa vụ tiền mặt 650.000 đồng, thực nhận 630.000 đồng | Thiếu 20.000 đồng; hàng vẫn phản ánh đã nhận đủ; không ghi quyết toán khớp |
| Dữ liệu sửa sau ký nhận | Phát hiện thêm căn cứ làm thay đổi bảng kê đã ký | Có phiên bản/điều chỉnh liên kết bản gốc, lý do và người xác nhận; không sửa mất lịch sử |

Cũng cần kiểm tra thao tác đồng thời: hai người cùng quét một kiện không được tạo hai bản nhận có hiệu lực. Nếu một người đang xác nhận còn người khác đổi danh sách dự kiến, hệ thống phải phát hiện phiên bản đã thay đổi và yêu cầu đối chiếu lại phần bị ảnh hưởng, không ký nhầm một danh sách khác với danh sách đã xem.

## 8. Đầu ra phân tích cần bàn giao cho đội vận hành và triển khai

Một bộ đặc tả hữu ích cho nghiệp vụ này nên chứa:

- Luồng từ kết thúc công việc tuyến đến nhận hàng, tiền và xử lý phần còn mở, có bên chịu trách nhiệm ở mỗi điểm.
- Định nghĩa tập kiện dự kiến, mốc chốt dữ liệu, cách cập nhật phiên bản và cách phân biệt kiện với vận đơn.
- Bảng quy tắc chuyển trạng thái theo kết quả giao, người giữ, tiền và tình trạng ca; ghi rõ điều kiện nào không được tự động suy ra.
- Mẫu bảng kê và biên bản ngoại lệ đủ để truy lại từng kiện, từng lần giao và từng khoản COD.
- Quy tắc xử lý giao một phần, quét trùng, bản tin sai thứ tự, mất kết nối và điều chỉnh sau ký nhận.
- Tiêu chí nghiệm thu có dữ liệu mẫu cân bằng được số kiện và tiền, cùng các ca không khớp được giữ mở đúng cách.

Điểm cốt lõi là **không làm cho ca trông có vẻ đã khớp bằng cách thay đổi lịch sử hoặc bù trừ sai cấp**. Kết thúc ca tốt phải bảo toàn được ba đường đối chiếu: hàng vật lý, trách nhiệm qua bàn giao và tiền thực tế. Nếu một đường chưa khớp, hệ thống và quy trình phải chỉ ra đúng phần còn mở và người tiếp tục xử lý.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Đếm sáu lượt quét rồi ghi đã nhận đủ sáu kiện | Quét lặp một vật thể có thể che một kiện còn thiếu; không xác định đúng người giữ | So sánh tập mã duy nhất và tình trạng nhận. Sai: dùng lần quét thứ hai K-03A bù K-11 → Đúng: K-03A một kiện, K-11 vẫn thiếu |
| Đổi cả VD-02 thành giao thất bại khi nhận K-02B về | Dùng vận đơn thay cấp kiện làm mất bằng chứng phần đã giao và sai nghĩa vụ COD | Giữ kết quả lần giao theo phạm vi; chỉ nhận K-02B về, giữ phần đã giao và khoản thu đã được chấp thuận |
| Cho nhân viên hết trách nhiệm ngay khi bấm “mang về” | Tự khai báo không chứng minh kho đã nhận, có thể tạo khoảng trống trách nhiệm | Chỉ chuyển theo xác nhận của bên nhận có thẩm quyền; nếu nhận giữ chờ xác minh, ghi đúng phạm vi và nơi giữ |
| Dùng bản tin đến sau để lùi “kho đã nhận” về “đang mang về” | Đồng nhất thứ tự nhận bản tin với thứ tự nghiệp vụ, gây điều phối nhầm hàng đã nằm kho | Lưu hai mốc thời gian, kiểm quan hệ sự kiện và bằng chứng; bản tin muộn K-12 chỉ bổ sung lịch sử, mâu thuẫn phải xác minh |
| Yêu cầu nộp toàn bộ 900.000 đồng bằng tiền mặt | Gộp tiền chuyển trực tiếp với tiền nhân viên đang giữ khiến yêu cầu nộp trùng 250.000 đồng | Tách kênh: nghĩa vụ tiền mặt 650.000 đồng; kênh trực tiếp 250.000 đồng có tham chiếu xác nhận riêng |
| Ghi quyết toán khớp khi đủ hàng hoặc bù thiếu tiền sang ca sau | Dùng kết quả một chiều để che ngoại lệ chiều khác, khó truy nguồn nghĩa vụ | Giữ ca chờ đối soát với chênh lệch -20.000 đồng, chứng từ, người xử lý và hạn; chỉ điều chỉnh qua quy trình được duyệt |
| Sửa danh sách đã ký để không còn dấu vết kiểm thiếu | Làm mất căn cứ truy trách nhiệm tại mốc kiểm và có thể ký một nội dung khác nội dung đã xem | Giữ bảng kê gốc; lập dòng/phiên bản bổ sung cho K-11, liên kết biên bản cũ, người ký và thời điểm nhận bổ sung |

## Bài thực hành

Sáu bài dưới đây là **các tình huống độc lập**, không cộng dồn số kiện hay tiền giữa các bài. Các số tiền đều tính bằng đồng. Mỗi đề có đủ dữ kiện riêng; các mã trùng với ví dụ chỉ nhằm giữ cách đọc nhất quán.

1. **Lập biên bản đối chiếu cơ bản.** Một ca có tập dự kiến E = {K-02B, K-03A, K-03B, K-10, K-11, K-12}. Lúc 17:10 chỉ thấy A = {K-02B, K-03A, K-03B, K-10, K-12}. Tiền mặt phải nộp 650.000, thực nhận 630.000; chuyển trực tiếp 250.000 đã xác nhận riêng. Hãy lập biên bản tóm tắt gồm số dự kiến, số mã thực thấy, tập thiếu, tập ngoài kê, chênh lệch tiền mặt và kết luận được phép ghi.
2. **Phân biệt gửi lại và quét lại.** Một bảng kê chỉ có K-03A và K-11. Thực tế kiểm chỉ thấy một vật thể K-03A. Nhật ký gồm sự kiện EV-01 nhận K-03A, bản gửi lại cùng EV-01 sau lỗi mạng và lần quét mới EV-02 cũng cho K-03A; không có luồng chuyển kiện ra rồi nhận lại. Hãy nêu số kiện nhận hiệu lực, số kiện thiếu và cách xử lý từng loại lặp. Giải thích vì sao không được dùng chúng để bù K-11.
3. **Bổ sung sau lần kiểm thiếu.** Một ca dự kiến hai kiện K-11, K-12; lúc 17:10 kho mới ký nhận K-12 và lập ngoại lệ thiếu K-11. Lúc 17:20 tìm thấy K-11 trong ngăn phụ trên xe, kho kiểm đúng mã, tình trạng bình thường và ký nhận bổ sung. Tiền mặt phải nộp 650.000 nhưng chỉ nhận 630.000, chưa có điều chỉnh. Hãy xác định phần hoàn tất, phần còn mở và liệt kê chứng từ/dòng ghi nhận phải bổ sung mà không xóa lịch sử.
4. **Đủ tổng nhưng sai danh tính.** Một ca có E = {K-A, K-B, K-C, K-D, K-E, K-11}; thực kiểm sáu vật thể mang mã {K-A, K-B, K-C, K-D, K-E, K-X}, mỗi mã xuất hiện một lần. K-X chưa rõ nguồn gốc và không có chứng từ nhận thêm. Hãy tính tập thiếu, tập ngoài kê, quyết định có được nhận đủ hay không và đề xuất cách nhận giữ, quản lý vị trí cùng hồ sơ ngoại lệ cho K-X.
5. **Thiết kế kiểm thử bản tin sai thứ tự.** Nhân viên thao tác “mang K-12 về điểm nhận” lúc 16:58 khi mất mạng; kho xác nhận nhận K-12 lúc 17:03. Bản tin từ nhân viên tới máy chủ lúc 17:06, đồng hồ thiết bị chưa được bảo đảm hoàn toàn chính xác. Không có sự kiện giao kiện ra sau khi kho nhận. Hãy viết quy tắc áp dụng bản tin và một tiêu chí Given–When–Then kiểm cả người giữ, số lần nhận hiệu lực và lịch sử hai mốc thời gian.
6. **Phân tích giao một phần chưa được chấp thuận.** VD-02 có hai kiện, COD gốc 400.000. Người nhận giữ một kiện và đưa 200.000 tiền mặt; kiện còn lại được nhân viên mang về. Chưa có xác nhận dịch vụ cho phép giao một phần hoặc chấp thuận COD cho phần người nhận giữ. Nhân viên đề nghị ghi thu hợp lệ 200.000 vì đã giao một trong hai kiện. Hãy nêu vì sao chưa được chấp nhận lập luận đó, những dữ kiện phải xác minh và cách ghi nhận tạm thời phần hàng, tiền, kết quả lần giao.

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>

1. Dự kiến 6 kiện; thực thấy 5 mã; thiếu {K-11}; ngoài kê là tập rỗng. Chênh lệch tiền mặt = 630.000 - 650.000 = -20.000; 250.000 chuyển trực tiếp ghi ở kênh riêng, không yêu cầu nộp lại. Biên bản ghi “chưa thấy K-11 khi kiểm” và “thiếu tiền mặt 20.000”, không kết luận mất hàng hay quyết toán khớp vì còn hai chiều chưa đạt.
2. Có 1 kiện nhận hiệu lực, thiếu 1 kiện K-11. Bản gửi lại EV-01 không tạo bản nhận mới; EV-02 có thể được giữ như thao tác quét lại nhưng không tạo dòng nhận hiệu lực thứ hai trên cùng bảng kê. Số lần quét không phải số vật thể: K-03A đã có trong tập thực nhận, không có bằng chứng K-11 đã được giao cho kho.
3. Hàng đã được bàn giao đủ hai kiện sau 17:20; tiền còn thiếu 20.000 nên chưa quyết toán khớp. Bổ sung dòng nhận K-11 có thời điểm, người nhận, vị trí, tình trạng và liên kết ngoại lệ lúc 17:10; giữ biên bản kiểm thiếu gốc. Hồ sơ tiền cần chứng từ kiểm/nhận tiền cùng người phụ trách và hạn xử lý theo chính sách. Có thể kết thúc công việc tuyến nếu chính sách cho phép, không tự suy ra trách nhiệm bồi hoàn.
4. Thiếu {K-11}, ngoài kê {K-X}; không được xác nhận nhận đủ dù hai tổng đều bằng 6. Ghi riêng hai chênh lệch hoặc hai dòng phân biệt trong cùng hồ sơ; quản lý K-X tại vị trí ngoại lệ với người nhận giữ, tình trạng và bằng chứng kiểm. Tra nguồn giao nhận của K-X trước khi nhập vào phạm vi ca; không đổi K-X thành K-11 hoặc tự tạo dữ kiện nhận thêm để cân số.
5. Quy tắc: chỉ áp dụng sự kiện theo quan hệ nghiệp vụ và bằng chứng có hiệu lực; không dùng riêng thời điểm bản tin tới hoặc đồng hồ thiết bị để ghi đè người giữ. **Given** kho đã nhận K-12 lúc 17:03 và chưa giao ra, **When** xử lý bản tin mang về thao tác 16:58 được máy chủ nhận 17:06, **Then** người giữ vẫn là kho, chỉ một lần nhận có hiệu lực và lịch sử lưu đủ thời điểm thao tác/nhận bản tin cùng cách áp dụng. Nếu nội dung mâu thuẫn bằng chứng, mở xác minh chứ không âm thầm lùi trạng thái.
6. Không được tự phân bổ COD theo tỷ lệ kiện; giá trị của hai kiện có thể khác nhau và quyền giao một phần chưa được xác nhận. Phải kiểm điều kiện dịch vụ, phạm vi người nhận thực giữ, bằng chứng giao và khoản COD chủ hàng chấp thuận, cùng cách xử lý việc đã xảy ra. Ghi 200.000 là số tiền thực tế đã nhận chờ đối soát, không làm mất khoản tiền này nhưng cũng không tự coi là nghĩa vụ hợp lệ đã khớp. Giữ riêng kiện mang về theo xác nhận bên nhận, đánh dấu lần giao chờ xác minh/ngoại lệ theo mô hình trạng thái; chỉ điều chỉnh qua thẩm quyền và có dấu vết.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao số vận đơn còn phần chưa giao có thể nhỏ hơn số kiện mang về mà báo cáo vẫn đúng?
2. Trạng thái “giao thất bại” cho biết điều gì và vì sao chưa đủ chứng minh kho đang giữ kiện?
3. Khi nhận nguyên bao còn niêm phong, cần làm rõ những điều gì trước khi xác nhận trách nhiệm đối với kiện bên trong?
4. Kho đã nhận giữ một kiện khách từ chối có tự động được chuyển kiện sang hoàn người gửi không? Vì sao?
5. COD chưa thu vì giao thất bại khác nghĩa vụ nộp tiền mặt cuối ca ở điểm nào?
6. Một chứng từ ký nhận bị thay đổi sau khi ký sẽ ảnh hưởng đến trách nhiệm thế nào, và phải lưu dấu vết gì?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Một vận đơn có thể có nhiều kiện còn phải mang về. Báo cáo theo vận đơn dùng cho kế hoạch xử lý, còn theo kiện dùng kiểm hàng vật lý; chỉ mâu thuẫn khi cùng cấp, cùng phạm vi và cùng mốc dữ liệu mà không khớp.
2. Đó là kết quả của một lần giao, không phải sự kiện chuyển người giữ. Phải có xác nhận tiếp nhận đúng phạm vi của kho hoặc chứng từ dự phòng hợp lệ để chứng minh trách nhiệm đã chuyển, không chỉ thao tác khai báo của người giao.
3. Phải xác định mã bao, niêm phong, tình trạng, bảng kê có phiên bản và danh sách kiện, bên nhận cùng mốc trách nhiệm khi nhận bao và khi mở kiểm. Nhận một vật chứa không tự chứng minh đã kiểm đủ từng kiện bên trong; phạm vi xác nhận phải đúng cơ chế nhận niêm phong được duyệt.
4. Không. Nhận giữ là ghi nhận trách nhiệm bảo quản; quyết định hoàn phụ thuộc điều kiện dịch vụ, chỉ dẫn và thẩm quyền riêng. Gộp hai việc có thể đưa hàng còn chờ giao lại vào luồng hoàn sai.
5. Khoản chưa thu chưa phải tiền mặt nhân viên đang giữ. Nghĩa vụ nộp tiền mặt dựa trên tiền thực thu thuộc trách nhiệm nhân viên, trừ khoản đã nộp/điều chỉnh được xác nhận; vẫn theo dõi khoản chưa thu để xử lý ở lần giao sau nếu phù hợp.
6. Sửa ngầm có thể làm nội dung hiện tại khác điều hai bên đã xác nhận, khiến không truy được ai giữ gì tại mốc bàn giao. Phải giữ bản gốc, tạo phiên bản hoặc hồ sơ điều chỉnh liên kết, nêu thay đổi, lý do, người thực hiện/xác nhận và tác động đến hàng, tiền, người giữ.

</details>

## Checklist nghiệm thu

- [ ] Đặc tả phân biệt rõ đơn hàng, vận đơn, kiện và lần giao; giao một phần không xóa phần đã giao thành công.
- [ ] Tập kiện dự kiến truy được về sổ giao nhận có hiệu lực, mốc chốt và phiên bản; nhận thêm/chuyển ra có căn cứ.
- [ ] Đối chiếu được từng mã khớp, thiếu, ngoài kê và tình trạng bất thường; tổng bằng nhau không tự được đánh dấu khớp.
- [ ] Mỗi dòng nhận hiệu lực chỉ rõ bên nhận, phạm vi, thời điểm, bằng chứng và vị trí; nhận giữ chờ xác minh không bị ghi thành nhận đủ điều kiện.
- [ ] Kiểm thử gửi lại cùng sự kiện, quét lại và hai người quét đồng thời đều không tạo nhận/thu tiền trùng; hai vật thể trùng nhãn được mở ngoại lệ nhận diện.
- [ ] Mất kết nối hiển thị dữ liệu chờ; nhập bù liên kết chứng từ dự phòng và bản tin đến muộn không lùi trách nhiệm chỉ vì thứ tự nhận bản tin.
- [ ] Bảng kê COD tách tiền mặt, chuyển trực tiếp đã xác nhận và khoản chưa thu; giao một phần có căn cứ số tiền được chấp thuận.
- [ ] Điều chỉnh sau ký nhận giữ bản gốc cùng liên kết phiên bản, lý do và người xác nhận; người ký được kiểm đúng phiên bản trước khi xác nhận.
- [ ] Kết thúc tuyến và quyết toán ca có điều kiện riêng; mọi ngoại lệ hàng/tiền/dữ liệu còn mở có người cụ thể cùng hạn xử lý theo chính sách trước khi bàn giao theo dõi.
- [ ] Bằng chứng giao hàng, biên nhận và dữ liệu người nhận chỉ được truy cập/chia sẻ trong phạm vi cần thiết; nhận hàng về không tự kích hoạt hoàn người gửi.

## Tài liệu tham khảo

Các nguồn dưới đây hỗ trợ chuẩn hóa định danh và sự kiện bàn giao; chúng không thay thế chính sách doanh nghiệp về giao một phần, thời hạn xử lý chênh lệch hay quyết toán COD.

1. [GS1 — EPCIS (Electronic Product Code Information Services)](https://www.gs1.org/standards/epcis) — Tra mô hình ghi nhận sự kiện theo đối tượng, thời gian, địa điểm và ngữ cảnh nghiệp vụ để thiết kế nhật ký nhận hàng có thể truy vết.
2. [GS1 — Core Business Vocabulary (CBV), tra tại cổng tham chiếu tiêu chuẩn GS1](https://ref.gs1.org/) — Tra từ vựng bước nghiệp vụ và tình trạng sự kiện để phân biệt nhận, chuyển giao và trạng thái xử lý thay vì dùng một nhãn “đã đóng” cho mọi chiều.
3. [GS1 — General Specifications, tra tại danh mục tiêu chuẩn chính thức](https://www.gs1.org/standards) — Tra quy tắc định danh và mã vạch, đặc biệt SSCC cho đơn vị logistics; dùng để thống nhất đối tượng được quét, không đồng nhất mã vật chứa với mã từng kiện bên trong. SSCC là lựa chọn khi doanh nghiệp áp dụng GS1, không phải điều kiện bắt buộc cho các mã minh họa trong bài.
