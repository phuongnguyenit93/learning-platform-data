# Chốt bảng kê và xác nhận trách nhiệm trước giờ xuất phát

> **Trọng tâm bài học:** Chốt bảng kê phải nối được danh sách kiện thực xuất, phiên bản hồ sơ và bên nhận trách nhiệm trước khi cho xe rời kho. **Nguyên tắc cốt lõi:** Không dùng đủ số lượt quét hay đủ chữ ký để thay cho đối soát từng mã kiện; thay đổi nội dung bàn giao phải được đánh giá lại và xác nhận trên đúng phiên bản hiệu lực.

## Mục tiêu học tập

- Phân biệt kế hoạch, thực xếp, bảng kê chốt và bằng chứng chuyển trách nhiệm theo từng kiện, chuyến và chặng.
- Tính tập kiện thực xuất và các tổng kiểm soát sau khi loại quét trùng, xử lý dỡ hàng và giữ kiện hợp lệ.
- Thiết kế điều kiện chặn, quyền mở lại và xác nhận lại khi thay đổi bảng kê đã ký.
- Xử lý sự kiện đến sai thứ tự, dữ liệu chưa đồng bộ và chỉ dẫn COD mâu thuẫn mà không làm sai lịch sử.
- Viết tiêu chí nghiệm thu để kiểm chứng bàn giao một phần, hiệu lực phiên bản và sự kiện rời kho thực tế.

Một xe đã xếp đầy hàng chưa có nghĩa là chuyến đã đủ điều kiện rời kho. Trước giờ xuất phát, vận hành phải trả lời được bốn câu hỏi: **thực tế có những kiện nào trên xe; bảng kê nào đang có hiệu lực; ai nhận trách nhiệm đối với từng kiện; còn sai lệch nào chưa được phép mang đi**. Đây là điểm kiểm soát cuối của gom chuyến và xếp tải, đồng thời là điểm bắt đầu của một chặng vận chuyển có thể truy vết.

Trong phân tích nghiệp vụ logistics, mục tiêu không chỉ là thiết kế nút “Chốt bảng kê”. Cần mô tả điều kiện chốt, cách đối soát, thời điểm chuyển trách nhiệm và cách xử lý thay đổi sau chốt. Bài học này xét hàng hóa thông thường trong quy trình vận chuyển hợp lệ; các yêu cầu an toàn, tải trọng và điều kiện phương tiện vẫn là điều kiện chặn độc lập của đơn vị vận hành.

## 1. Chốt điều gì, và không được hiểu nhầm điều gì?

### 1.1. Phân biệt các đối tượng trước khi đếm

| Đối tượng | Ý nghĩa trong bước chốt chuyến | Sai lầm cần tránh |
|---|---|---|
| Đơn hàng | Yêu cầu thương mại hoặc yêu cầu phục vụ của khách hàng; có thể được tách thành nhiều lần gửi | Một đơn hàng không nhất thiết tương ứng một kiện trên xe |
| Vận đơn | Hồ sơ vận chuyển của một lần gửi theo mô hình của doanh nghiệp; có thể bao gồm nhiều kiện | Số vận đơn không phải tổng số kiện |
| Kiện hàng | Đơn vị vật lý được định danh và quét khi bàn giao, xếp xe | Đếm số dòng quét thay cho số kiện duy nhất |
| Chuyến/chặng | Đợt vận chuyển trên phương tiện, từ điểm đi đến điểm nhận tiếp theo | Một vận đơn có thể đi qua nhiều chặng; đã lên chặng trước không có nghĩa đã lên chặng này |
| Lần giao | Một lần thực hiện giao đến người nhận cuối, thành công hoặc không thành công | Đưa hàng lên xe trung chuyển không tạo ra một lần giao thành công |
| Bảng kê | Danh sách hàng và thông tin bàn giao gắn với một chuyến/chặng, có phiên bản | Bảng kê dự kiến không phải bằng chứng đã nhận đủ hàng |

Ví dụ, đơn hàng `DH-501` được gửi bằng vận đơn `VD-501`, gồm ba kiện `K501-1`, `K501-2`, `K501-3`. Nếu chỉ hai kiện được phép đi trước trên chuyến `CX-08`, bảng kê thực xuất ghi đúng hai mã kiện. Không ghi “1 vận đơn, đủ hàng” rồi để bên nhận tự tìm kiện còn thiếu. Bản thân sự kiện này cũng không được đổi trạng thái khách hàng thành “đã giao một phần”: đó là bàn giao trung chuyển chưa đủ kiện, không phải bằng chứng giao cho người nhận cuối.

### 1.2. Bốn lớp thông tin cần nhất quán

1. **Kế hoạch:** danh sách hàng dự kiến cho chuyến, có thể thay đổi trong lúc gom hàng.
2. **Thực xếp:** danh sách kiện đã được xác nhận trên đúng phương tiện, đúng chuyến và đúng chặng.
3. **Bảng kê chốt:** ảnh chụp dữ liệu có phiên bản, phản ánh danh sách thực xuất đã được kiểm tra và phê duyệt.
4. **Bàn giao trách nhiệm:** xác nhận của bên giao và bên nhận đối với đúng phiên bản, danh sách kiện và ngoại lệ đã thỏa thuận.

Bốn lớp có liên quan nhưng không thay thế nhau. Một bản in có chữ ký trên bảng kê cũ không đủ để xác nhận những kiện vừa bổ sung. Tương tự, một lần quét “xếp xe” không tự chứng minh bên vận chuyển đã đồng ý nhận trách nhiệm theo quy tắc bàn giao.

## 2. Phạm vi và đầu ra của điểm kiểm soát trước xuất phát

### 2.1. Đầu vào tối thiểu

- Chuyến/chặng đã có điểm đi, điểm đến, phương tiện, người nhận bàn giao và giờ dự kiến xuất phát.
- Danh sách kế hoạch cùng các ràng buộc: tuyến nhận, dịch vụ, hàng phải đi cùng nhau nếu có, hạn chế tải và điều kiện vận chuyển.
- Nhật ký quét xếp/dỡ và kết quả kiểm đếm tại khu xuất hàng.
- Thông tin ngoại lệ như thiếu kiện, bao bì hư hỏng, đổi nhãn, hàng phải giữ lại.
- Phiên bản dữ liệu vận đơn, thông tin COD và chỉ dẫn giao nhận có liên quan.

Thông tin COD trên chuyến là nghĩa vụ thu ở khâu phù hợp, **không phải tiền mặt đã được bàn giao cho tài xế**. Nếu chuyến thực sự mang một túi tiền hoặc hồ sơ quyết toán thì phải có đối tượng bàn giao riêng, không gộp vào tổng COD dự kiến của hàng đang vận chuyển.

### 2.2. Đầu ra phải kiểm chứng được

Một chuyến sẵn sàng xuất phát có:

- Bảng kê hiệu lực với mã, phiên bản, tổng kiện, danh sách mã kiện và các tổng kiểm soát đã thống nhất.
- Kết quả đối soát kế hoạch, thực xếp và thực xuất; từng sai lệch có quyết định rõ ràng.
- Xác nhận bên giao, bên nhận và người cho phép xuất phát theo phân quyền.
- Bằng chứng bàn giao gắn đúng phiên bản; các ngoại lệ được dẫn chiếu, không chỉ ghi chú rời.
- Thời điểm hoàn tất bàn giao và thời điểm xuất phát được ghi nhận riêng.
- Danh sách hàng giữ lại đã được tách trách nhiệm và đưa về luồng xử lý tiếp theo.

Chốt không phải là thao tác làm cho báo cáo “đẹp số”. Nếu kiểm đếm không khớp, phải giải quyết nguyên nhân hoặc áp dụng luồng ngoại lệ đã được cho phép, thay vì sửa số lượng kỳ vọng để khớp dữ liệu quét.

## 3. Luồng nghiệp vụ từ kiểm đếm đến cho phép rời kho

```mermaid
flowchart TD
    A["Gom hàng và xếp tải"] --> B["Đối soát kế hoạch, thực xếp và hàng giữ lại"]
    B --> C{"Sai lệch đã được giải quyết?"}
    C -->|Chưa| D["Kiểm tra, giữ chuyến hoặc giữ hàng có người quản lý"]
    D --> B
    C -->|Rồi| E["Lập phiên bản bảng kê thực xuất"]
    E --> F{"Đã qua kiểm tra chặn và đủ xác nhận cùng phiên bản?"}
    F -->|Chưa| G["Xử lý điều kiện còn thiếu, đánh giá lại thay đổi"]
    G --> B
    F -->|Đủ| H["Cho phép xuất phát trên phiên bản hiệu lực"]
    H --> I{"Có thay đổi nội dung trước khi đi?"}
    I -->|Có| J["Thu hồi phép cũ, mở lại theo quyền"]
    J --> B
    I -->|Không| K["Ghi nhận xe thực tế rời kho"]
```

### Bước 1: Kết thúc cửa sổ thay đổi thông thường

Điều phối thông báo thời điểm ngừng bổ sung hàng theo quy trình của kho. Mốc này phục vụ kế hoạch, không phải bằng chứng rằng tất cả kiện đã được xếp. Sau mốc ngừng bổ sung, kiện đến muộn chỉ được đưa vào chuyến qua luồng thay đổi có kiểm soát.

### Bước 2: Đối soát từng mã kiện

So sánh tập kiện dự kiến với tập kiện thực xếp hợp lệ. Kết quả phải phân loại ít nhất:

- Đúng kế hoạch và đã xếp.
- Có kế hoạch nhưng chưa xếp.
- Đã quét xếp nhưng ngoài kế hoạch.
- Đã xếp rồi dỡ xuống.
- Có xung đột vị trí, chẳng hạn cùng kiện đang được ghi nhận trên hai chuyến.
- Có ngoại lệ về tình trạng hoặc thông tin cần xử lý trước khi nhận.

Kiểm đếm tổng số là bước kiểm soát phụ. Hai xe đều đủ 20 kiện vẫn có thể đổi nhầm một kiện cho nhau. Cần đối soát theo mã, chuyến và chặng trước khi so tổng.

### Bước 3: Quyết định đối với từng sai lệch

Ví dụ: kiện đến muộn được giữ kho chờ chuyến sau; kiện ngoài kế hoạch được chuyển về đúng tuyến; kiện rách bao bì được kiểm tra và lập ngoại lệ; kiện thiếu được tìm lại hoặc xác nhận tách chuyến nếu dịch vụ cho phép. Quyết định phải chỉ ra người chịu trách nhiệm theo dõi phần còn lại.

### Bước 4: Tạo phiên bản chốt

Hệ thống tạo một phiên bản bảng kê từ danh sách thực xuất được chấp nhận. Nội dung hiển thị để xác nhận phải trùng nội dung lưu trữ và bản in/xuất nếu có. Người xác nhận cần nhìn thấy tổng kiện, các kiện bị giữ lại và những ngoại lệ liên quan, không chỉ một nút đồng ý.

### Bước 5: Xác nhận bàn giao và cấp phép

Bên giao xác nhận đã giao đúng danh sách; bên nhận xác nhận đã tiếp nhận phạm vi trách nhiệm. Người cấp phép xuất phát kiểm tra các điều kiện chặn còn lại. Cách tổ chức vai trò có thể khác nhau giữa các kho, nhưng không được bỏ mất chức năng kiểm soát chỉ vì một người đang kiêm nhiệm.

### Bước 6: Ghi nhận thực tế xuất phát

Sự kiện rời kho chỉ được ghi sau khi kiểm tra chuyến đang đủ điều kiện. Nếu xe vẫn đỗ tại bãi, hệ thống không được suy ra “đã xuất phát” từ việc đủ hai chữ ký. Ngược lại, nếu xe đã rời kho nhưng thiếu hồ sơ, phải ghi nhận sự cố thật, không tạo chữ ký lùi thời gian để làm hồ sơ có vẻ hợp lệ.

## 4. Quy tắc đối soát và tính số liệu

Gọi:

- `P`: tập mã kiện dự kiến của chuyến.
- `L`: tập mã kiện thực xếp đang có hiệu lực, đã xử lý quét trùng và các lần dỡ hợp lệ.
- `H`: tập mã kiện trong kế hoạch được quyết định giữ lại.
- `A`: tập mã kiện ngoài kế hoạch được duyệt bổ sung.
- `M`: tập mã kiện trên bảng kê thực xuất.

Với quy trình cho phép điều chỉnh kế hoạch có phê duyệt:

```text
M = (P trừ H) hợp A
M phải bằng L
Số kiện thực xuất = số mã kiện duy nhất trong M
```

Công thức không cho phép hợp thức hóa dữ liệu quét sai. Nếu `L` còn chứa một lần quét chưa xác định được xe, chưa thể kết luận `M = L` theo nghĩa nghiệp vụ. Trước hết phải kiểm tra tính hợp lệ của sự kiện và vị trí thực tế.

Các tổng cần được định nghĩa trước:

| Tổng kiểm soát | Cách hiểu cần thống nhất |
|---|---|
| Tổng kiện | Số mã kiện duy nhất trên phiên bản bảng kê |
| Tổng vận đơn | Số mã vận đơn khác nhau có ít nhất một kiện trong bảng kê |
| Tổng đơn hàng | Chỉ hiển thị nếu có liên kết đủ tin cậy; không dùng thay tổng kiện |
| Tổng khối lượng | Tổng khối lượng theo nguồn đã chọn, ghi rõ cân thực tế hay khối lượng khai báo |
| Tổng thể tích/vị trí tải | Theo đơn vị và quy tắc vận hành; không trộn đơn vị hoặc coi dữ liệu thiếu bằng 0 |
| Tổng COD dự kiến | Tổng nghĩa vụ thu không bị đếm lặp theo mô hình COD của doanh nghiệp |

Nếu một vận đơn có ba kiện, COD ở cấp vận đơn là 900.000 đồng, việc hiển thị cùng số tiền trên ba dòng kiện không được làm tổng thành 2.700.000 đồng. Khi tách chuyến, cần quy tắc xác định chuyến nào mang chỉ dẫn thu, hoặc cách phân bổ được cho phép. Không tự chia đều COD chỉ vì có ba kiện. Nếu chưa xác định được quy tắc, đánh dấu cần xử lý trước khi cho phép luồng giao có thể phát sinh thu tiền.

## 5. Xác nhận trách nhiệm phải cụ thể đến đâu?

### 5.1. Nội dung của một xác nhận hợp lệ

Một bản ghi bàn giao nên trả lời được:

- Ai giao, ai nhận, thuộc đơn vị nào, có quyền xác nhận trong vai trò đó không?
- Xác nhận chuyến/chặng nào, phương tiện nào và phiên bản bảng kê nào?
- Nhận những mã kiện nào; tình trạng hàng và ngoại lệ đi kèm ra sao?
- Bên nhận đồng ý toàn bộ hay chỉ một phần đã được cho phép?
- Thời điểm xác nhận thực tế, thời điểm hệ thống nhận dữ liệu và nguồn xác nhận là gì?
- Bằng chứng nào chứng minh việc giao nhận, và bằng chứng đó gắn với hồ sơ nào?

Một ảnh chụp chung khoang xe có thể hỗ trợ kiểm tra tình trạng, nhưng không tự chứng minh danh tính mọi kiện. Cần kết hợp mã kiện, kiểm đếm, nhật ký quét và xác nhận theo quy trình. Không yêu cầu thu thập thông tin cá nhân không cần thiết chỉ để tăng số lượng bằng chứng.

### 5.2. Phân biệt bàn giao nội bộ và POD

Bằng chứng giao hàng cho người nhận cuối thường được gọi là POD. Bước xuất kho trung chuyển có **bằng chứng bàn giao giữa các bên vận hành**, không nên tái sử dụng nhãn “POD thành công” cho nó. Hai loại bằng chứng có thể cùng là chữ ký, ảnh hoặc mã xác nhận nhưng chứng minh hai sự kiện khác nhau.

Bàn giao lên xe chứng minh bên vận chuyển đã tiếp nhận trong phạm vi được thống nhất. POD ở khâu cuối chứng minh kết quả của một lần giao và, khi có quy trình thu tiền, phải được đối chiếu thêm với bảng kê COD. Không dùng bằng chứng bàn giao tại kho để kết luận người nhận đã nhận hàng hoặc COD đã thu đủ.

### 5.3. Trách nhiệm vận hành và trách nhiệm bồi thường

Trạng thái hệ thống nên ghi rõ bên đang giữ hàng và nghĩa vụ tác nghiệp: vận chuyển đến đâu, báo cáo sự cố cho ai, bàn giao cho bên nào tiếp theo. Không tự suy ra mọi trách nhiệm bồi thường chỉ từ một mã trạng thái; vấn đề đó còn phụ thuộc hợp đồng và chính sách được doanh nghiệp phê duyệt.

Nếu kiện đang được kiểm tra tại khu xuất nhưng chưa được bên nhận chấp thuận, trách nhiệm giữ hàng vẫn phải được chỉ ra. “Đang chờ xử lý” không được trở thành một khoảng trống không ai quản lý.

## 6. Phân vai và điều kiện chặn

### 6.1. Ma trận trách nhiệm tham khảo

| Công việc | Kho/bên giao | Tài xế hoặc bên nhận vận chuyển | Điều phối/người cấp phép |
|---|---|---|---|
| Kiểm đếm, xác minh kiện thực xếp | Thực hiện và xác nhận kết quả | Cùng kiểm tra theo quy trình nhận | Theo dõi sai lệch ảnh hưởng kế hoạch |
| Quyết định giữ hoặc chuyển chuyến | Thực thi quyết định, quản lý hàng giữ | Không tự nhận hàng ngoài hồ sơ | Phê duyệt theo thẩm quyền |
| Xác nhận tình trạng và số kiện bàn giao | Xác nhận phần đã giao | Xác nhận phần đã nhận và ngoại lệ | Kiểm tra tính đầy đủ |
| Mở lại bảng kê | Đề nghị, nêu lý do | Xác nhận lại nếu phạm vi nhận thay đổi | Cho phép theo phân quyền |
| Cho phép xuất phát | Cung cấp hồ sơ đủ điều kiện | Kiểm tra sẵn sàng nhận chuyến | Quyết định theo các điều kiện chặn |
| Ghi nhận rời kho | Ghi nhận hoặc phối hợp với bộ phận cổng | Xác nhận thực tế khi quy trình yêu cầu | Theo dõi sự kiện thực tế |

Đây là mẫu để làm rõ chức năng, không phải mặc định mọi doanh nghiệp có đúng ba chức danh. BA phải xác nhận ai có quyền thay ai, trong ca nào và cần lưu dấu phê duyệt gì khi kiêm nhiệm.

### 6.2. Phân biệt chặn bắt buộc và cảnh báo

**Điều kiện chặn tham khảo:**

- Chưa xác định được danh sách kiện thực xếp, hoặc còn kiện có xung đột vị trí.
- Bảng kê hiện tại khác phiên bản đã được bên nhận xác nhận.
- Có kiện sai tuyến hoặc tách kiện trái điều kiện dịch vụ chưa được giải quyết.
- Thiếu người nhận hợp lệ, thiếu xác nhận bắt buộc hoặc bằng chứng chưa lưu thành công.
- Còn vi phạm điều kiện an toàn, tải trọng hoặc phương tiện theo quy trình.
- Còn xung đột COD làm chưa xác định được chỉ dẫn thu được phép áp dụng.

**Cảnh báo có thể được chấp nhận theo thẩm quyền:**

- Chuyến đạt tỷ lệ lấp đầy thấp hơn mục tiêu nhưng vẫn được phép chạy.
- Một kiện trong kế hoạch đã được quyết định giữ lại, có người quản lý và đã thông báo ảnh hưởng.
- Bao bì có vết xước nhẹ đã được kiểm tra, chấp nhận và ghi nhận ngoại lệ theo chính sách.

Không gọi mọi sai lệch là cảnh báo có thể bỏ qua. Một lý do “gấp giờ” không tự cấp quyền vượt chặn. Nếu cho phép ngoại lệ, phải định nghĩa loại ngoại lệ, người duyệt, bằng chứng và tác động cụ thể đến từng kiện.

## 7. Trạng thái và quản lý phiên bản

### 7.1. Tách trạng thái chuyến khỏi trạng thái hàng

Một mô hình tham khảo cho hồ sơ chuyến:

| Trạng thái chuyến | Ý nghĩa | Điều kiện chuyển tiếp chính |
|---|---|---|
| Đang xếp | Còn được thay đổi theo luồng thông thường | Kết thúc xếp, có đủ dữ liệu đối soát |
| Chờ xử lý sai lệch | Chưa đạt điều kiện lập bản chốt | Tất cả sai lệch có kết quả xử lý hợp lệ |
| Chờ xác nhận | Phiên bản thực xuất đã được lập | Các bên cần thiết xác nhận cùng phiên bản |
| Đã chốt | Bảng kê và bàn giao đã hoàn tất theo chính sách | Đạt điều kiện cấp phép xuất phát |
| Được phép xuất phát | Hồ sơ và điều kiện vận hành đủ | Có sự kiện rời kho thực tế |
| Đã xuất phát | Phương tiện đã rời điểm đi | Theo dõi chặng tiếp theo |

Tên trạng thái có thể gộp hoặc tách, nhưng ý nghĩa phải không nhập nhằng. Ở cấp kiện, có thể cần phân biệt `đã xếp`, `đã bàn giao chặng`, `đang vận chuyển chặng`, `giữ tại kho`. Không cập nhật toàn bộ vận đơn thành “đang vận chuyển” mà làm mất dấu kiện còn nằm lại.

### 7.2. Nguyên tắc phiên bản

- Chốt tạo ra một phiên bản không được sửa âm thầm.
- Mọi thay đổi ảnh hưởng hàng thực xuất, người nhận trách nhiệm, phương tiện hoặc chỉ dẫn vận hành quan trọng phải đi qua luồng đánh giá lại.
- Khi nội dung bàn giao thay đổi, các xác nhận cũ không được tự áp sang phiên bản mới.
- Phiên bản cũ được giữ để truy vết và đánh dấu đã bị thay thế; chỉ có một phiên bản đang có hiệu lực cho cùng phạm vi chuyến/chặng.
- Bản in hoặc tệp xuất phải hiện mã bảng kê, phiên bản, thời điểm phát hành; người sử dụng có cách đối chiếu bản hiệu lực.

Nếu sửa một lỗi trình bày không đổi nghĩa, doanh nghiệp có thể có luồng riêng. Nhưng BA phải định nghĩa rõ thế nào là không đổi nghĩa. Sửa mã kiện, số COD, điểm đến hay người nhận không phải lỗi trình bày.

### 7.3. Hàng đến muộn sau khi chốt

Giả sử bảng kê `BK-08/v1` đã được hai bên xác nhận. Một kiện đến muộn không được chỉ quét thêm rồi giữ chữ ký `v1`. Có hai hướng:

1. **Giữ nguyên v1:** kiện ở lại kho, được đưa vào kế hoạch chuyến tiếp theo và vẫn có bên giữ chịu trách nhiệm.
2. **Mở lại trước khi xe đi:** người có quyền phê duyệt; tạo `v2`; xếp và đối soát lại; các bên xác nhận `v2`; thu hồi hoặc đánh dấu bản `v1` hết hiệu lực; chỉ sau đó cấp phép lại.

Nếu xe đã rời kho, không “mở lại” để làm như kiện đã có từ đầu. Phải xử lý theo luồng sự cố hoặc điều chỉnh hồ sơ sau xuất phát, bảo toàn lịch sử và xác minh thực tế hàng đang ở đâu.

## 8. Xử lý nhật ký quét và dữ liệu bất thường

### 8.1. Quét trùng

Một kiện được thiết bị gửi lại cùng sự kiện do mạng chập chờn không được tăng số kiện. Cần phân biệt:

- **Trùng kỹ thuật:** cùng định danh sự kiện gửi nhiều lần; ghi nhận xử lý một lần.
- **Quét lặp nghiệp vụ:** người dùng quét cùng kiện thêm lần nữa; hệ thống cảnh báo đã xếp, không tự tạo thêm kiện.
- **Dỡ rồi xếp lại:** là hai thao tác khác nhau có thứ tự, người thực hiện và lý do; không được xóa cả hai như “dữ liệu trùng”.

Việc đếm chỉ dựa trên tập mã kiện chưa đủ giải quyết mọi trường hợp. Nếu cùng kiện được quét cho hai xe, không thể đơn giản giữ bản ghi đến sau; phải giữ xung đột để xác minh vị trí trước khi chốt.

### 8.2. Sự kiện đến sai thứ tự

Có thể phát sinh chuỗi thực tế: xếp lúc 15:10, dỡ lúc 15:14, nhưng hệ thống nhận bản ghi dỡ trước rồi mới nhận bản ghi xếp. Nếu lấy bản ghi đến sau làm trạng thái mới nhất, kiện có thể bị đưa trở lại danh sách xe dù thực tế đã dỡ.

Hồ sơ sự kiện cần phân biệt thời điểm tác nghiệp và thời điểm tiếp nhận, kèm nguồn, chuyến/chặng và định danh sự kiện. Cách khôi phục thứ tự phải được quy định, có xét độ tin cậy của thiết bị; không chỉ tin tuyệt đối vào đồng hồ thiết bị. Khi không xác định được chuỗi hợp lệ, tạm giữ trạng thái cần đối soát thay vì cho phép chốt bằng phỏng đoán.

### 8.3. Mất kết nối

BA cần chốt một trong các cơ chế vận hành được doanh nghiệp cho phép:

- **Chờ đồng bộ:** chưa cho phép chốt hoặc rời kho khi còn thiết bị chưa gửi đủ dữ liệu của chuyến.
- **Quy trình dự phòng được duyệt:** dùng danh sách kiểm đếm và bằng chứng bàn giao kiểm soát được, xác định ai được cho phép xuất phát, cách đánh số hồ sơ và thời hạn đối soát khi có mạng.

Không mặc định “offline vẫn được chốt” chỉ vì ứng dụng lưu tạm thành công. Lưu cục bộ chưa chứng minh kho, điều phối và bên nhận cùng biết một phiên bản. Nếu dùng dự phòng, cần lưu cả thời điểm bàn giao thực tế và thời điểm nhập bổ sung; mọi chênh lệch sau đồng bộ phải tạo ngoại lệ, không âm thầm thay bảng kê đã ký.

### 8.4. Lệch COD

Nếu bảng kê xếp xe hiển thị COD 800.000 đồng nhưng vận đơn đang có chỉ dẫn hợp lệ 750.000 đồng, phải xác định nguồn hiệu lực và thẩm quyền sửa. Không cho tài xế tự chọn con số thuận tiện. Bản chốt phải gắn số tiền, loại tiền và phiên bản chỉ dẫn đã thống nhất.

Một khoản COD chỉ được đánh dấu đã thu khi có sự kiện thu hợp lệ trong luồng giao nhận, không phải khi xuất kho. Sau này, POD, kết quả lần giao, nghĩa vụ COD và bảng kê tiền nộp phải đối chiếu được với nhau. Khi phát hiện lệch ở bước chốt, cần xử lý ngay phần chỉ dẫn đang mâu thuẫn, không sửa ngược lịch sử tiền đã thu của các chặng trước.

## 9. Sản phẩm mẫu: chốt chuyến có một vận đơn thiếu kiện

Đây là dữ liệu minh họa, không phải số liệu của một đơn vị thực tế. Chuyến `CX-08` chuyển hàng từ kho A đến trung tâm B. Mỗi kiện trong ví dụ thuộc một vận đơn; COD được quản lý ở cấp vận đơn. Chính sách minh họa cho phép một số dịch vụ tách chuyến, nhưng vận đơn COD chỉ được giải phóng sang luồng giao cuối sau khi các kiện bắt buộc đã hội đủ tại điểm phân phối.

### 9.1. Dữ liệu kế hoạch

| Đơn hàng | Vận đơn | Kiện | Khối lượng từng kiện | COD vận đơn |
|---|---|---|---|---|
| DH-501 | VD-501 | K501-1, K501-2, K501-3 | 4 kg, 3 kg, 3 kg | 600.000 đồng |
| DH-502 | VD-502 | K502-1 | 5 kg | 0 đồng |
| DH-503 | VD-503 | K503-1, K503-2 | 2 kg, 3 kg | 400.000 đồng |

Kế hoạch có **3 vận đơn, 6 kiện, 20 kg**. Tổng COD ở cấp ba vận đơn là **1.000.000 đồng**, không phải tổng số tiền lặp trên sáu dòng kiện.

Kết quả kiểm tra thực tế:

- Đã xếp `K501-1`, `K501-2`, `K502-1`, `K503-1`, `K503-2`.
- `K501-2` bị quét hai lần, trong đó lần sau là quét lặp, không phát sinh kiện mới.
- `K501-3` vẫn ở khu giữ hàng của kho A, chưa lên xe.
- Không có kiện ngoài kế hoạch, không có sự kiện dỡ, các cân nặng đã được xác nhận như bảng trên.

Nhật ký có sáu lượt quét nhưng chỉ **năm kiện thực xếp**, tổng **17 kg**. Số vận đơn có mặt trên xe vẫn là ba, vì `VD-501` có hai trong ba kiện đi chuyến này.

### 9.2. Quyết định được phép trong tình huống

Điều phối kiểm tra dịch vụ của `VD-501` cho phép tách chặng này và duyệt giữ `K501-3` tại kho A. Bên giữ kho được chỉ định quản lý kiện còn lại; hệ thống ghi nhận hai trong ba kiện của vận đơn đã được bàn giao chặng. Trung tâm B nhận được thông tin chưa đủ bộ và chưa được giải phóng vận đơn này sang giao cuối theo chính sách minh họa.

Bảng kê `BK-08/v1` ghi năm mã kiện thực xuất, 17 kg, ba vận đơn có hàng trên xe; `VD-501` được thể hiện là 2/3 kiện của vận đơn trên chuyến. Chỉ dẫn COD của `VD-501` vẫn là 600.000 đồng ở cấp vận đơn, chưa phát sinh quyền thu ở lần bàn giao trung chuyển này. Nếu hiển thị tổng 1.000.000 đồng, tên trường phải nói rõ đó là **COD tham chiếu của các vận đơn có mặt**, không phải tiền đã thu, tiền bàn giao hay khoản độc lập để cộng với chuyến sau.

Kho A và bên vận chuyển cùng xác nhận đúng `v1`, kèm danh sách kiện và ghi nhận thiếu bộ đã được duyệt. Sau khi hoàn tất các điều kiện khác, người có quyền cho phép xe đi. Kiện `K501-3` không bị đổi thành đã xuất phát chỉ vì vận đơn của nó xuất hiện trong bảng kê.

Nếu chính sách không cho tách `VD-501`, hướng đúng là giữ cả ba kiện của vận đơn hoặc chờ đủ theo quyết định điều phối. Không được dùng chính ví dụ này làm quy tắc mặc định cho mọi loại dịch vụ.

### 9.3. Thay đổi ngay trước lúc rời kho

Sau khi `v1` đã ký, nhân viên tìm được `K501-3`. Xe chưa đi. Nếu quyết định bổ sung:

1. Khóa hiệu lực cấp phép đang dựa trên `v1` theo quy trình mở lại.
2. Xếp và xác nhận `K501-3` vào đúng xe, đối soát lại sáu kiện, 20 kg.
3. Tạo `BK-08/v2` có đủ sáu kiện; đánh dấu `v1` đã bị thay thế.
4. Bên giao và bên nhận xác nhận `v2`; kiểm tra lại các điều kiện cấp phép.
5. Ghi nhận rời kho sau khi `v2` đã đủ điều kiện.

Nếu không đủ thời gian làm lại đúng quy trình, giữ kiện ở kho còn tốt hơn việc đưa thêm hàng lên xe mà không xác định được ai đã nhận nó.

### 9.4. Hồ sơ đầu ra hoàn chỉnh và lý do thiết kế

Với nhánh **đã bổ sung được K501-3 trước khi xe đi** ở mục 9.3, hồ sơ kết thúc kỳ vọng dưới đây là sản phẩm phân tích có thể dùng để nghiệm thu. Đây là dữ liệu mẫu về kết quả cần lưu, không phải bằng chứng ký nhận thực tế.

| Thành phần hồ sơ | Giá trị hoặc kết quả bắt buộc |
|---|---|
| Phạm vi | Chuyến `CX-08`, chặng kho A → trung tâm B, đúng phương tiện và bên vận chuyển đã được phân công trong hồ sơ chuyến |
| Bảng kê hiệu lực | `BK-08/v2`; `BK-08/v1` được lưu lịch sử và đánh dấu bị thay thế |
| Tập thực xuất M và thực xếp L | Cùng gồm `K501-1`, `K501-2`, `K501-3`, `K502-1`, `K503-1`, `K503-2`; không có mã ngoài danh sách |
| Đối soát kế hoạch | `P` có 6 kiện; `H` và `A` rỗng ở v2; quét lặp K501-2 không làm tăng số kiện |
| Tổng kiểm soát v2 | 6 kiện duy nhất; 3 vận đơn; 20 kg; COD tham chiếu 1.000.000 đồng tính một lần mỗi vận đơn |
| Lịch sử chênh lệch | v1 có 5 kiện, 17 kg, giữ K501-3 ở kho A theo phê duyệt tách; v2 bổ sung đúng kiện đó sau xác nhận thực xếp |
| Bên giao | Vai trò kho A xác nhận đủ 6 mã kiện và tình trạng kèm theo; bản ghi xác nhận dẫn chiếu `BK-08/v2` và bằng chứng bàn giao của v2 |
| Bên nhận | Vai trò bên vận chuyển được phân công xác nhận nhận đủ 6 mã kiện ở v2; xác nhận v1 vẫn lưu nhưng không đủ cho v2 |
| Cấp phép | Quyền xuất phát dựa trên v1 đã bị thu hồi; người có quyền cấp phép lại trên v2 sau khi không còn điều kiện chặn |
| Kết thúc chặng đi | Ghi sự kiện rời kho thực tế gắn v2; cập nhật 6 kiện sang đang vận chuyển chặng, không tạo POD hay lần giao cuối thành công |
| Hàng giữ lại và COD | K501-3 không còn trong danh sách giữ sau khi đã xếp và bàn giao lại; chưa ghi nhận COD đã thu, không có tiền mặt được coi là đã bàn giao |

Một bộ tiêu chí nghiệm thu tối thiểu cho hồ sơ này:

1. **Cho trước** v1 đã ký và xe chưa đi, **khi** yêu cầu thêm K501-3 được duyệt, **thì** phép dựa trên v1 bị vô hiệu và v1 không bị sửa tại chỗ.
2. **Cho trước** v2 đã được đối soát đủ 6 mã, **khi** chỉ có chữ ký v1 hoặc chỉ một bên ký v2, **thì** chưa được cấp phép theo v2.
3. **Cho trước** hai bên đã xác nhận v2 và điều kiện chặn đều đạt, **khi** người có quyền cấp phép lại, **thì** lưu người cấp phép và phiên bản v2 nhưng chưa ghi xe đã đi.
4. **Cho trước** phép v2 còn hiệu lực, **khi** có bằng chứng xe rời kho thực tế, **thì** ghi xuất phát cho đúng 6 kiện; số lần giao cuối thành công và số tiền COD đã thu không thay đổi.

Ba điểm phân tích thiết kế:

1. **Định danh đến từng kiện:** Hai bản cùng có 3 vận đơn vẫn khác nhau ở 5 hay 6 kiện. Lưu tập mã giúp chỉ đúng K501-3 đang do kho hay bên vận chuyển giữ, thay vì chỉ lưu một số tổng.
2. **Ràng buộc xác nhận với phiên bản:** Giữ cả v1 và v2 giải thích được vì sao phép cũ bị thu hồi. Không chuyển chữ ký sang v2, vì bên nhận chưa từng xác nhận kiện bổ sung khi ký v1.
3. **Tách ba mốc nghiệp vụ:** Chốt hồ sơ, cho phép xuất phát và xe rời kho có bằng chứng khác nhau. Tách mốc tránh báo hàng đang vận chuyển khi xe còn ở bãi và tránh tạo nhầm POD hoặc nghĩa vụ nộp tiền.

**Nhánh biên:** Nếu K501-3 chưa được xác minh thực xếp, không thể chỉ sửa M thành 6 kiện để đạt M = L trên màn hình. Giữ kiện ở kho có người quản lý và dùng phương án v1 nếu v1 vẫn đúng thực tế, còn hiệu lực và được cấp phép lại khi cần. Nếu dịch vụ không cho tách, phải giữ cả bộ hoặc chờ đủ; không được dùng phê duyệt tách của ví dụ để vượt quy tắc dịch vụ.

## 10. Chuyển yêu cầu thành tiêu chí nghiệm thu

Các tiêu chí dưới đây kiểm chứng kết quả vận hành, không phụ thuộc một thiết kế màn hình cụ thể.

| Mã | Tình huống kiểm tra | Kết quả cần đạt |
|---|---|---|
| AC-01 | Kế hoạch và thực xếp khớp; các bên đủ quyền xác nhận cùng phiên bản | Chốt thành công; bảng kê lưu đúng mã kiện, tổng kiểm soát, bên giao/nhận và bằng chứng |
| AC-02 | Một kiện được gửi lại cùng sự kiện quét | Không tăng tổng kiện; vẫn truy ra việc tiếp nhận lặp; không sinh bàn giao thứ hai |
| AC-03 | Một kiện xuất hiện trên hai chuyến đang mở | Chặn chốt phạm vi có xung đột; không tự chọn xe theo thời điểm nhận dữ liệu cuối |
| AC-04 | Thiếu một trong ba kiện, dịch vụ không cho tách | Không cho chốt theo phương án chỉ gửi hai kiện; yêu cầu phương án hợp lệ |
| AC-05 | Thiếu một kiện, được phép tách và đã có quyết định giữ | Bảng kê chỉ có kiện thực xuất; kiện giữ không bị xuất phát theo; có người quản lý phần còn lại |
| AC-06 | Bổ sung kiện sau khi các bên đã ký v1 | Không sửa v1 âm thầm; tạo phiên bản mới theo quyền; yêu cầu xác nhận lại nội dung thay đổi |
| AC-07 | Người nhận đang mở v1 khi người khác đã phát hành v2 | Không chấp nhận chữ ký v1 như chữ ký v2; hiển thị phiên bản đã thay đổi và yêu cầu kiểm tra lại |
| AC-08 | Sự kiện xếp đến sau sự kiện dỡ do chậm đồng bộ | Không tự suy ra kiện còn trên xe; áp dụng quy tắc thứ tự đã duyệt hoặc đưa vào đối soát |
| AC-09 | Thiết bị còn dữ liệu offline chưa đồng bộ | Chưa coi hồ sơ điện tử là đầy đủ; chỉ tiếp tục nếu đủ điều kiện dự phòng được duyệt |
| AC-10 | COD ở bảng kê khác chỉ dẫn hiệu lực | Không chốt mâu thuẫn như không có vấn đề; xác minh nguồn, quyền sửa và lưu chỉ dẫn được chấp nhận |
| AC-11 | Đã chốt và được phép đi nhưng xe chưa rời bãi | Chưa có thời điểm xuất phát thực tế, không báo đang vận chuyển chỉ từ chữ ký |
| AC-12 | Chỉ hoàn tất bàn giao lên xe trung chuyển | Không tạo POD giao cuối, không ghi COD đã thu và không tăng số lần giao thành công |

Nên kiểm tra thêm trường hợp hai người đồng thời thao tác chốt hoặc mở lại. Kết quả phải là một phiên bản hiệu lực nhất quán; không có hai bảng kê cùng được coi là cuối cùng cho một danh sách chuyến/chặng.

## 11. Những câu hỏi BA cần chốt với vận hành

- Điểm nào là kết thúc xếp, điểm nào là chuyển trách nhiệm, điểm nào là xe rời kho? Ai ghi nhận từng điểm?
- Có dịch vụ nào bắt buộc các kiện cùng vận đơn đi cùng nhau? Nếu tách được thì giới hạn ở chặng nào?
- Khi tài xế nhận hàng thay một đơn vị vận chuyển, tư cách xác nhận và người được ủy quyền được kiểm tra thế nào?
- Sai lệch nào bắt buộc giữ chuyến, sai lệch nào chỉ cần giữ một phần hàng? Ai có quyền quyết định?
- Dữ liệu cân nặng, số kiện và COD lấy từ nguồn nào; khi khác nhau thì ai phân xử?
- Những trường nào làm mất hiệu lực xác nhận cũ? Làm sao thu hồi bản in đã phát hành?
- Khi mất mạng, kho dừng hay dùng quy trình dự phòng? Căn cứ nào đủ để đi, và ai chịu trách nhiệm đối soát sau đó?
- Bên nhận ở trung tâm tiếp theo có biết trước ngoại lệ, phiên bản và phần kiện còn thiếu không?
- Kiện bị giữ lại đang ở vị trí nào, thuộc ca nào quản lý và đã được đưa vào kế hoạch xử lý tiếp theo chưa?

Đầu ra hữu ích của phân tích gồm một bảng định nghĩa số liệu, sơ đồ trạng thái chuyến và kiện, bảng quyền quyết định ngoại lệ, quy tắc phiên bản, mẫu bằng chứng bàn giao và các tiêu chí nghiệm thu. Chúng phải khớp nhau. Không thể vừa quy định chữ ký gắn với phiên bản, vừa cho phép sửa số kiện sau chữ ký mà không tái xác nhận.

## Lỗi thường gặp và cách sửa

| # | Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|---|
| 1 | Lấy 6 lượt quét làm 6 kiện thực xuất dù một mã được quét lặp | Nhầm nhật ký sự kiện với danh sách vật lý; bảng kê nhận thừa kiện không có thật | Nhận diện sự kiện gửi lại, xử lý quét lặp và dỡ/xếp; chỉ đếm mã kiện thực xếp có hiệu lực. Ví dụ CX-08 trước khi bổ sung: 6 lượt quét → 5 kiện, 17 kg |
| 2 | Tổng kiện khớp nên bỏ qua đối soát mã | Hai xe có thể đổi nhầm kiện mà vẫn đủ số lượng; sai tuyến chỉ lộ ở trung tâm sau | So sánh tập mã, chuyến và chặng; chặn kiện ngoài kế hoạch hoặc xung đột vị trí trước khi xét tổng |
| 3 | Thêm kiện vào v1 đã ký, giữ nguyên chữ ký và phép đi | Chữ ký không bao phủ hàng bổ sung; khi mất hàng không xác định được bên đã nhận | Thu hồi phép dựa trên nội dung cũ, mở lại có quyền, tạo v2, đối soát và xác nhận lại; v1 chỉ còn là lịch sử |
| 4 | Sự kiện nào đến máy chủ sau thì thắng | Gói tin chậm có thể đưa kiện đã dỡ trở lại xe trên hồ sơ | Dùng chuỗi tác nghiệp đã kiểm chứng, phân biệt thời điểm tác nghiệp/tiếp nhận; nếu chuỗi không tin cậy thì giữ đối soát, không tự đoán |
| 5 | Thiết bị báo đã lưu cục bộ nên cho xuất phát ngay | Kho và bên nhận chưa chắc cùng thấy đủ dữ liệu; dữ liệu đồng bộ muộn có thể thay danh sách đã ký | Kiểm tra dữ liệu còn chờ; dừng chốt theo cơ chế chờ đồng bộ hoặc dùng đúng hồ sơ dự phòng đã được duyệt, không tự tạo quyền đi offline |
| 6 | Cộng COD theo từng dòng kiện rồi coi đó là tiền tài xế đã nhận | Một vận đơn nhiều kiện bị tính lặp; vừa sai chỉ dẫn thu vừa phát sinh nghĩa vụ tiền mặt không có thật | Tổng hợp theo khóa nghĩa vụ COD và nguồn hiệu lực; ghi rõ COD tham chiếu, chưa thu. Tiền mặt thực bàn giao phải có hồ sơ riêng |
| 7 | Đổi cả vận đơn thành đã xuất phát hoặc giao thành công khi chỉ bàn giao một phần lên xe | Trạng thái cấp vận đơn che mất kiện giữ kho và nhầm bàn giao chặng với giao cuối | Cập nhật từng kiện; tổng hợp vận đơn thể hiện phần đã đi/phần giữ. Chỉ tạo kết quả lần giao và POD từ luồng giao cuối hợp lệ |

## Bài thực hành

1. **Đếm đúng và giữ vận đơn không được tách.** Một chuyến có kế hoạch bốn kiện `A1`, `A2`, `B1`, `C1`; `A1`, `A2` cùng thuộc vận đơn A. Dịch vụ A không cho tách ở chặng này. Nhật ký có năm lượt quét: A1 xếp, A1 quét lặp, B1 xếp, C1 xếp, C1 dỡ. Chưa tìm thấy A2; không có dữ liệu đồng bộ nào khác đang chờ. **Đầu ra:** Ghi tập kiện thực xếp hiện tại; kết luận có được chốt A1, B1, C1 hay không; mô tả thao tác vật lý và hồ sơ nếu quyết định giữ vận đơn A, chỉ cho B1 đi; nêu điều kiện để bổ sung C1 sau khi bảng kê B1 đã được bên nhận ký.

2. **Khôi phục thứ tự và chờ đồng bộ.** Chuyến `CX-22` có kế hoạch X1, X2, cho phép giữ riêng từng kiện. Thiết bị duy nhất đang hoạt động có chuỗi đã được kho kiểm chứng: e21/101 xếp X1, e22/102 dỡ X1, e23/103 xếp X2; số sau dấu gạch chéo là thứ tự tác nghiệp liên tục của thiết bị trong phiên làm việc. Máy chủ nhận e22, rồi e21, rồi bản gửi lại cùng mã e21; e23 vẫn chờ trên thiết bị. Không có quét khác; kiểm tra vật lý cuối phiên xác nhận chỉ X2 ở xe, X1 ở khu giữ. Kho bắt buộc chờ đồng bộ, không cho phép dự phòng offline. **Đầu ra:** Lập kết luận trước/sau khi e23 đồng bộ, phân biệt sự kiện gửi lại với sự kiện dỡ; xác định L cuối cùng, phần giữ lại cần duyệt, điều kiện cho phép lập bản chốt. Không dùng thứ tự nhận mạng để sắp chuỗi.

3. **Đối soát COD và phiên bản.** Chuyến `CX-30` đã xếp đủ V7-1, V7-2 thuộc vận đơn V7 và V8-1 thuộc V8. COD cấp vận đơn hiệu lực: V7 là 450.000 đồng; V8 là 250.000 đồng theo chỉ dẫn r2, thay r1 là 300.000 đồng. Bảng kê `BK-30/v1` đã được hai bên ký nhưng lấy r1, hiển thị 450.000 đồng trên mỗi dòng V7 và 300.000 đồng trên V8-1, cộng thành 1.200.000 đồng. Xe chưa đi; chưa thu tiền; không có hàng thêm/bớt, điều phối có quyền mở lại. **Đầu ra:** Tách hai lỗi tính/nguồn; tính tổng đúng; đề xuất trường tổng và cách sửa hồ sơ, xác nhận, phép đi mà không sửa âm thầm v1.

4. **Thiết kế kiểm soát thay đổi đồng thời.** Chuyến `CX-44` có R1, R2 trên `BK-44/v1`, đã đủ hai xác nhận và được cấp phép nhưng xe còn ở bãi. Người kho được điều phối cho bổ sung R3 và đang chuẩn bị v2; cùng lúc bộ phận cổng yêu cầu ghi rời kho dựa trên v1. R3 chưa được xác minh ở trên xe. Mọi kiện đều là hàng thông thường đúng tuyến, không có COD; quy trình chỉ cho một phiên bản hiệu lực. **Đầu ra:** Đề xuất tối thiểu 8 trường hồ sơ, quy tắc phân xử hai yêu cầu, 5 tiêu chí nghiệm thu và phương án nếu cổng báo xe đã rời thật trong khi hồ sơ chưa đủ. Không giả định thao tác mở lại luôn thắng yêu cầu ở cổng.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Bài 1:** Thực xếp là `{A1, B1}`: quét lặp không tạo kiện mới, C1 đã dỡ. Không được chốt A1, B1, C1 vì vừa có C1 không trên xe vừa tách vận đơn A trái điều kiện dịch vụ. Nếu cho B1 đi, phải dỡ A1 thật, xác nhận về khu giữ, chỉ định bên quản lý A1 và A2, duyệt giữ cả vận đơn A rồi đối soát L = M = `{B1}`. Sau khi ký danh sách B1, muốn thêm C1 phải xác minh C1, xếp lại hợp lệ, mở lại theo quyền, tạo phiên bản mới, lấy xác nhận tương ứng và kiểm tra cấp phép; chữ ký cũ không bao phủ danh sách mới.

2. **Bài 2:** Trước khi nhận e23, máy chủ chưa có đủ chuỗi nên chưa được chốt theo chính sách chờ đồng bộ, dù đã kiểm đếm thấy X2 ở xe. Bản gửi lại e21 chỉ được xử lý một lần; e22 là thao tác dỡ độc lập, không phải bản trùng. Sau đồng bộ, chuỗi tin cậy 101 → 102 → 103 cho L = `{X2}`; X1 đã dỡ và phải có quyết định giữ cùng người quản lý. Khi duyệt H = `{X1}`, A rỗng, M = P trừ H = `{X2}` khớp L. Chỉ lập bản chốt khi xác nhận không còn dữ liệu chờ và các sai lệch đã được giải quyết; hai bên vẫn phải xác nhận bản đó trước khi có phép xuất phát. Kết quả đúng dựa cả chuỗi đã kiểm chứng lẫn kiểm tra vật lý, không dựa riêng số thứ tự từ mọi thiết bị bất kỳ.

3. **Bài 3:** Lỗi thứ nhất là cộng 450.000 đồng hai lần theo hai kiện V7; lỗi thứ hai là dùng chỉ dẫn V8 r1 đã hết hiệu lực. Tổng đúng là 450.000 + 250.000 = **700.000 đồng**, gắn nhãn “COD tham chiếu của các vận đơn có mặt”, không phải tiền đã thu. Vô hiệu phép v1 nếu đã cấp; mở lại có phê duyệt, tạo `BK-30/v2` vẫn đủ 3 kiện, dẫn chiếu V7 và r2 của V8, lưu quy tắc tổng hợp một lần mỗi nghĩa vụ COD. Đánh dấu v1 bị thay thế, yêu cầu hai bên xem và xác nhận v2 rồi xét cấp phép lại. Không ghi bút toán đã thu hoặc bàn giao tiền mặt, vì thay bảng kê không phải sự kiện thu tiền.

4. **Bài 4:** Một hồ sơ đủ dùng gồm mã chuyến/chặng, phương tiện, mã/phiên bản bảng kê, tập kiện, trạng thái hiệu lực phiên bản, trạng thái xếp của R3, bên giao/nhận và xác nhận gắn phiên bản, quyết định mở lại/người duyệt, phép xuất phát gắn phiên bản, sự kiện rời kho với thời điểm thực tế/tiếp nhận, liên kết bằng chứng và lịch sử xử lý yêu cầu. Phải kiểm tra điều kiện và ghi kết quả như một bước nhất quán cho cùng chuyến, không chỉ ẩn nút trên màn hình. Năm tiêu chí:
   - **AC1:** Nếu yêu cầu mở lại v1 được chấp nhận trước, phép v1 bị thu hồi cùng lúc; yêu cầu rời kho đang dựa trên v1 phải bị từ chối và trả lý do phiên bản thay đổi.
   - **AC2:** Nếu yêu cầu rời kho v1 hợp lệ đã được ghi nhận trước khi mở lại, v1 là bản xuất phát; từ chối bổ sung bằng cách mở lại trước xuất phát. R3 ở lại kho có người giữ, hoặc phát sinh sự cố nếu thực tế khác hồ sơ.
   - **AC3:** Khi chưa xác minh R3 thực xếp, không cho chốt v2 có R3; kế hoạch bổ sung không thay thế chứng cứ trên xe.
   - **AC4:** Khi v2 có đủ R1, R2, R3 và đã đối soát, chỉ hai xác nhận gắn v2 cùng phép mới hợp lệ mới cho chuyển tiếp; chữ ký v1 không đủ.
   - **AC5:** Sau xử lý hai yêu cầu đồng thời, chỉ một phiên bản được hiệu lực tại thời điểm xuất phát và mỗi yêu cầu đều có kết quả truy vết; không thể vừa ghi xe đi theo v1 vừa hoàn tất v2 như bản trước xuất phát.
   Nếu cổng báo xe đã rời thật khi hồ sơ chưa đủ, ghi sự kiện thực tế và sự cố với thời điểm riêng; đối soát R3 đang ở đâu và bên giữ từng kiện. Không tạo chữ ký hoặc phép đi lùi thời gian để làm mất vi phạm. Sự cố được xử lý theo thẩm quyền, không bị che bằng trạng thái “chờ ở bãi”.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai chuyến cùng báo đủ 20 kiện vẫn có thể chưa đủ điều kiện chốt?
2. Bằng chứng bàn giao lên xe trung chuyển khác POD ở khâu giao cuối ở điểm nào?
3. Nếu một người kiêm cả kho và điều phối, có thể bỏ kiểm tra quyền mở lại và cấp phép không? Vì sao?
4. Những thay đổi nào khiến chữ ký trên phiên bản cũ không đủ cho bản mới? Một bản in cũ cần được xử lý thế nào?
5. Tổng COD tham chiếu trên bảng kê khác tiền mặt bàn giao cho tài xế như thế nào?
6. Vì sao chỉ sắp sự kiện theo giờ đồng hồ thiết bị cũng chưa chắc khôi phục được trạng thái đúng?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Câu 1:** Tổng bằng nhau không chứng minh đúng tập mã; hai xe có thể đổi nhầm kiện. Phải đối soát từng mã theo chuyến/chặng, giải quyết xung đột vị trí và các điều kiện chặn khác trước khi chốt.
2. **Câu 2:** Bàn giao trung chuyển chứng minh bên vận hành tiếp nhận kiện trên một chặng; POD chứng minh kết quả một lần giao đến người nhận cuối. Vì khác sự kiện và bên nhận, bàn giao lên xe không làm lần giao cuối thành công hoặc COD đã thu.
3. **Câu 3:** Không. Kiêm nhiệm không xóa các chức năng kiểm soát; phải kiểm tra chính sách cho phép kiêm vai nào, quyền trong ca đó và dấu phê duyệt tương ứng. Nếu chính sách yêu cầu người kiểm tra độc lập thì vẫn phải có người đó.
4. **Câu 4:** Đổi mã/tập kiện, người nhận trách nhiệm, phương tiện hay chỉ dẫn quan trọng như COD làm thay đổi nội dung đã cam kết nên cần đánh giá và xác nhận lại theo quy tắc. Bản in cũ phải được thu hồi hoặc đánh dấu hết hiệu lực, kèm cách kiểm tra bản hiện hành, để không tiếp tục dùng chữ ký cũ cho hàng mới.
5. **Câu 5:** COD tham chiếu là nghĩa vụ/chỉ dẫn thu liên quan vận đơn, chưa phải khoản đã thu. Tiền mặt thực giao có số tiền, người giao/nhận và bằng chứng riêng; chỉ cộng tham chiếu trên bảng kê không tạo nghĩa vụ nộp tiền đã nhận.
6. **Câu 6:** Đồng hồ có thể lệch hoặc bị chỉnh; nhiều thiết bị còn có chuỗi không thống nhất. Cần kết hợp nguồn, định danh sự kiện, thứ tự đáng tin cậy, thời điểm tiếp nhận và kiểm tra thực tế. Không xác định được chuỗi thì giữ đối soát, không chọn bản đến sau hoặc giờ lớn nhất theo phỏng đoán.

</details>

## Checklist nghiệm thu

- [ ] Đối soát theo tập mã kiện, chuyến và chặng; M bằng L sau các quyết định giữ/bổ sung có thẩm quyền.
- [ ] Tổng kiện đếm mã duy nhất; quét gửi lại, quét lặp và dỡ/xếp lại có kết quả phân biệt được.
- [ ] Thiếu bộ hoặc sai tuyến có quyết định theo đúng dịch vụ; mỗi kiện giữ có vị trí và bên quản lý.
- [ ] Bảng kê có mã/phiên bản, danh sách kiện, nguồn khối lượng, tổng vận đơn và định nghĩa tổng COD không đếm lặp.
- [ ] Bên giao/nhận đúng quyền, xác nhận cùng phiên bản và dẫn chiếu được bằng chứng bàn giao, ngoại lệ.
- [ ] Mở lại làm mất hiệu lực phép/chữ ký theo quy tắc; bản cũ còn lịch sử nhưng không được dùng như bản mới.
- [ ] Dữ liệu sai thứ tự hoặc xung đột vị trí chưa xác minh phải chặn chốt; kiểm thử cả trường hợp giờ thiết bị không tin cậy.
- [ ] Không còn dữ liệu cần đồng bộ hoặc có đầy đủ điều kiện dự phòng đã duyệt; nhập bổ sung không sửa âm thầm bản đã ký.
- [ ] Chỉ dẫn COD thống nhất nguồn hiệu lực; bàn giao chặng không tạo tiền đã thu, POD hay lần giao thành công.
- [ ] Kiểm thử mở lại đồng thời với ghi rời kho: chỉ một phiên bản xuất phát hợp lệ, hai yêu cầu đều có kết quả truy vết.
- [ ] Cấp phép và rời kho là hai sự kiện riêng; xe rời thật khi thiếu hồ sơ phải tạo sự cố, không ký lùi thời gian.
- [ ] Bên nhận chặng sau truy được phiên bản, ngoại lệ, phần thiếu và người theo dõi; bản in cũ có cách nhận biết hết hiệu lực.

## Kết luận

Chốt bảng kê là tạo một cam kết có thể kiểm chứng giữa **hàng thực tế, danh sách có phiên bản và người nhận trách nhiệm**. Số lượt quét, số vận đơn và số kiện không thể thay thế nhau; đã ký bàn giao không đồng nghĩa đã rời kho; hàng đã lên xe trung chuyển không đồng nghĩa giao cuối thành công hay COD đã thu. Một quy trình tốt giữ được những ranh giới đó ngay cả khi thiếu kiện, quét trùng, mất mạng hoặc thay đổi sát giờ xuất phát.

## Tài liệu tham khảo

1. [GS1 — GS1 General Specifications](https://www.gs1.org/standards): Tra cứu tài liệu General Specifications về định danh đơn vị logistics, SSCC và dữ liệu nhãn; hỗ trợ thống nhất mã đối soát kiện/đơn vị xếp tải, không lấy số lượt quét thay danh tính vật lý.
2. [GS1 — EPCIS và Core Business Vocabulary](https://www.gs1.org/standards/epcis): Tra cứu mô hình sự kiện truy vết, thời điểm sự kiện/ghi nhận, địa điểm và ngữ cảnh bước nghiệp vụ để đặc tả nhật ký xếp, dỡ, bàn giao. Chuẩn không tự quyết định điều kiện chốt hay người chịu bồi thường.
3. [UNECE — UN/CEFACT, Multimodal Transport Reference Data Model](https://unece.org/trade/uncefact): Tra cứu mô hình dữ liệu vận tải đa phương thức và quan hệ giữa lô gửi, chặng vận chuyển, phương tiện/thiết bị và các bên, làm nền cho phạm vi bảng kê cùng trách nhiệm bàn giao.

Các quy tắc ký lại, cho phép tách kiện, dự phòng mất mạng và xử lý COD trong bài là thiết kế nghiệp vụ minh họa cần được doanh nghiệp phê duyệt; không suy ra đó là nghĩa vụ pháp lý chung từ các tài liệu chuẩn trên.
