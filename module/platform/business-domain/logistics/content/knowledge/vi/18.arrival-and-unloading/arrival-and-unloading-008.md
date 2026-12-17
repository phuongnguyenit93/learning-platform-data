# Phân luồng hàng đi tiếp, hàng giao tại địa bàn và hàng cần kiểm tra

> **Trọng tâm bài học:** Phân luồng từng kiện sau dỡ tải thành đi tiếp, giao tại địa bàn hoặc cần kiểm tra bằng dữ liệu nhận hàng, tuyến và lệnh giữ còn hiệu lực. **Nguyên tắc cốt lõi:** Quyết định luồng không thay thế bằng chứng vị trí hay bàn giao; một sự kiện quét cũ, trùng hoặc ngoại tuyến không được tự mở quyền xuất hay thay đổi tiền COD đã thu.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Xác định đơn vị được phân luồng và các điều kiện cần trước khi đưa kiện vào luồng thông thường.
- Thiết kế bảng quyết định có thứ tự ưu tiên, không để một kiện đồng thời thuộc hai luồng đang hiệu lực.
- Tách quyết định phân luồng khỏi vị trí vật lý, trạng thái bàn giao và kết quả giao hàng.
- Xác định cách xử lý quét trùng, sự kiện đến sai thứ tự, mất kết nối và ngoại lệ COD.
- Viết tiêu chí nghiệm thu dựa trên mã kiện, nhật ký quét, bằng chứng kiểm tra và biên bản bàn giao.

Khi chuyến xe đến điểm khai thác, việc dỡ được hàng xuống sàn chưa trả lời được câu hỏi quan trọng nhất: **mỗi kiện phải đi đâu tiếp theo, ai đang giữ kiện và vì sao được phép chuyển đi?** Nếu quyết định phân luồng chỉ dựa vào thói quen nhìn nhãn hoặc vị trí đặt hàng, một kiện có thể lên nhầm chuyến, lọt vào tuyến giao khi chưa đủ điều kiện hoặc nằm lại mà không ai chịu trách nhiệm.

Bài học tập trung vào quyết định nghiệp vụ ngay sau khi dỡ tải: phân biệt hàng đi tiếp, hàng giao tại địa bàn và hàng cần kiểm tra; ghi nhận quyết định đó thành dữ liệu có thể đối chiếu với hàng thực tế. Các tên trạng thái và mã trong bài là quy ước minh họa cho hàng hóa thông thường trong luồng vận hành được phép, không phải bộ mã bắt buộc cho mọi doanh nghiệp.

## 1. Ba luồng có ý nghĩa gì?

| Luồng | Câu hỏi quyết định | Điểm đến gần nhất | Không được suy diễn thành |
|---|---|---|---|
| Hàng đi tiếp | Kiện cần rời điểm hiện tại để đến một điểm khai thác khác theo hành trình hợp lệ nào? | Ô chờ tuyến trung chuyển hoặc khu chờ đi tiếp đã chỉ định | Đã được xếp lên xe, đã bàn giao hoặc đã đến điểm cuối |
| Hàng giao tại địa bàn | Điểm hiện tại có trách nhiệm tổ chức giao chặng cuối cho địa chỉ này và kiện đã đủ điều kiện đưa vào chuẩn bị giao chưa? | Khu chia tuyến giao tại điểm hiện tại | Đã xuất giao, đã có lần giao hoặc đã giao thành công |
| Hàng cần kiểm tra | Có điều kiện chưa rõ, sai lệch hoặc lệnh giữ nào cần được giải quyết trước khi tiếp tục không? | Khu chờ kiểm tra có người phụ trách và mã lý do | Mất hàng, hủy đơn hoặc kết luận lỗi thuộc bên đang giữ hàng |

“Hàng cần kiểm tra” là một **luồng kiểm soát ngoại lệ**, không nhất thiết là kiểm tra chất lượng hàng hóa. Nguyên nhân có thể là mất nhãn, không khớp bảng kê, bao bì hư hỏng, chưa xác định được tuyến, lệnh đổi địa chỉ chưa xác minh hoặc sai lệch dữ liệu thu hộ. Loại ngoại lệ quyết định người được xử lý, bằng chứng cần bổ sung và điều kiện giải phóng.

Ba luồng trên mô tả **hướng xử lý tiếp theo tại một điểm khai thác**. Chúng không thay thế toàn bộ vòng đời vận chuyển. Một kiện đi tiếp hôm nay có thể trở thành hàng giao tại địa bàn khi được nhận ở điểm đích ngày sau.

### Phân biệt đúng các đối tượng

- **Đơn hàng** thể hiện yêu cầu mua bán hoặc yêu cầu phục vụ của khách hàng. Một đơn có thể có nhiều kiện và nhiều kết quả xử lý khác nhau.
- **Kiện hàng** là đơn vị vật lý có mã nhận dạng riêng để quét, kiểm đếm, đặt vào ô và bàn giao. Đây thường là đơn vị phân luồng cần theo dõi.
- **Vận đơn** là hồ sơ vận chuyển theo quy ước của đơn vị logistics; có thể liên kết một hoặc nhiều kiện. Không mặc định mã vận đơn luôn là mã kiện duy nhất.
- **Lần giao** là một lần thực hiện giao tới người nhận, gắn với thời gian, người giao và kết quả/bằng chứng riêng. Việc đặt kiện vào khu giao địa bàn chưa tạo bằng chứng giao hàng.

Ví dụ, đơn `DH-201` có hai kiện `K01` và `K06` cùng liên kết vận đơn `VD-201`. `K01` đủ điều kiện đi tiếp, còn `K06` bị móp và cần kiểm tra. Hệ thống phải giữ được kết quả ở từng kiện. Không được ghi cả vận đơn “đã đi tiếp” chỉ vì đã quét `K01`, cũng không được tự tạo một lần giao thất bại cho `K06`.

Nếu hợp đồng hoặc cấu hình dịch vụ yêu cầu hai kiện luôn đi cùng nhau, quy tắc đó phải được biểu diễn rõ: giữ cả nhóm, ai được tách nhóm, bằng chứng và cách thông báo khi tách. Không dùng giả định “cùng đơn thì luôn đi cùng” thay cho một quy tắc đã được chấp thuận.

## 2. Ranh giới giữa dỡ tải, nhận hàng và phân luồng

Một lần quét tại cửa dỡ có thể phục vụ nhiều mục đích, nhưng các ý nghĩa nghiệp vụ vẫn cần tách biệt:

1. **Đã quan sát hoặc quét thấy kiện:** có một sự kiện nhận dạng tại một thiết bị/vị trí.
2. **Đã dỡ xuống:** kiện đã rời phương tiện theo bằng chứng khai thác.
3. **Đã nhận trách nhiệm giữ hàng:** bên nhận xác nhận phạm vi và điều kiện tiếp nhận, kể cả tiếp nhận có ngoại lệ.
4. **Đã quyết định luồng:** hệ thống hoặc người có quyền xác định hướng xử lý tiếp theo.
5. **Đã đặt đúng vị trí:** nhân viên xác nhận kiện thực tế đã vào ô tương ứng.
6. **Đã bàn giao sang công đoạn tiếp theo:** bên giao và bên nhận hoàn tất điều kiện bàn giao đã quy định.

Có thể gộp thao tác để giảm số lần quét, nhưng không được gộp các kết luận khi thiếu bằng chứng. Nếu quét tại cửa chỉ chứng minh “đã nhìn thấy”, báo cáo không được tự ghi “đã bàn giao cho đội giao địa bàn”.

Cần thống nhất với vận hành thời điểm bắt đầu được phân luồng chính thức. Trong mô hình minh họa của bài, kiện chỉ vào luồng đi tiếp hoặc giao địa bàn khi đã nhận trách nhiệm giữ hàng và đủ điều kiện nhận dạng, kiểm soát ngoại lệ. Kiện chưa hoàn tất nhận có thể được đặt ở khu chờ nhận hoặc khu kiểm tra theo quy trình, nhưng phải có người chịu trách nhiệm theo dõi tạm thời; không được biến nó thành hàng không có chủ quản.

Một kiện có bao bì hư hỏng vẫn có thể được bên nhận tiếp nhận **có ghi ngoại lệ**. Việc này không đồng nghĩa kiện được phép đi tiếp. Cần lưu riêng điều kiện nhận, tình trạng kiện và quyền được di chuyển.

## 3. Dữ liệu cần có để quyết định luồng

| Nhóm dữ liệu | Thông tin tối thiểu cần xác định | Nếu thiếu hoặc mâu thuẫn |
|---|---|---|
| Nhận dạng | Mã kiện chuẩn, quan hệ với vận đơn/đơn hàng, số kiện nếu có | Giữ mã tạm có kiểm soát; không tự gán vào một vận đơn gần giống |
| Chuyến đến và bảng kê | Chuyến nguồn, bảng kê dự kiến, phiên bản, kiện có thuộc phạm vi bàn giao không | Ghi nhận sai lệch thừa/khác bảng kê, xác minh nguồn trước khi xuất tiếp |
| Tiếp nhận | Sự kiện dỡ/nhận, đơn vị giữ hàng, điều kiện tiếp nhận | Chưa phát hành quyền bàn giao đi nếu chưa xác định được trách nhiệm |
| Đích phục vụ | Địa chỉ đã xác minh, vùng phục vụ, điểm đích, lệnh đổi địa chỉ còn hiệu lực | Chờ làm rõ thay vì chọn tuyến theo địa chỉ cũ hoặc đoán từ mã bưu chính |
| Hành trình | Điểm hiện tại, điểm kế tiếp hợp lệ, loại dịch vụ, phiên bản quy tắc và hiệu lực | Không có tuyến hoặc có nhiều tuyến chưa phân định thì chuyển kiểm tra |
| Tình trạng và lệnh giữ | Ngoại lệ bao bì, nhãn, chứng từ, yêu cầu giữ đang hiệu lực | Áp dụng mức hạn chế di chuyển tương ứng; giữ nguyên dấu vết ngoại lệ |
| Thu hộ | Số tiền phải thu theo nguồn được phép, các điều chỉnh đã duyệt, trạng thái khóa do lệch COD | Áp dụng chính sách đối soát; không tự sửa tiền để cho kiện đi |
| Vị trí và năng lực | Ô đích, luồng của ô, khả năng nhận kiện, tuyến/chuyến hoặc ca khai thác liên quan | Chờ chỗ trong đúng luồng hoặc dùng ô dự phòng được phép |

Không phải mọi kiện đều cần mang theo mọi bản chứng từ giấy. Điều cần xác định là **chứng cứ nào là bắt buộc đối với chính dịch vụ và bước vận hành này**. Thiếu một dữ liệu không bắt buộc không nên khiến toàn bộ hàng bị giữ; thiếu dữ liệu quyết định tuyến hoặc trách nhiệm thì không được bỏ qua để tăng năng suất.

### Dữ liệu định tuyến và năng lực khai thác là hai vấn đề khác nhau

Kiện đã xác định đi tới điểm B nhưng chuyến gần nhất hết tải vẫn là hàng đi tiếp. Nó cần một trạng thái chờ chuyến/đợi năng lực và vị trí phù hợp, không tự động trở thành hàng giao địa bàn. Ngược lại, chưa xác định được B có thực sự là điểm kế tiếp hợp lệ là vấn đề cần kiểm tra định tuyến.

Hết sức chứa một ô cũng không phải lý do đổi bản chất luồng. Quy tắc có thể cho phép chuyển sang ô dự phòng cùng luồng, với vị trí mới được ghi nhận và thông báo cho bên chuẩn bị nhận.

## 4. Xây dựng bảng quyết định có thứ tự ưu tiên

Trước khi vẽ màn hình hoặc yêu cầu máy quét, cần chốt cách giải quyết khi nhiều điều kiện cùng đúng. Một thứ tự minh họa:

1. Xác định kiện và quyền xử lý tại điểm hiện tại.
2. Kiểm tra các lệnh giữ hoặc ngoại lệ có tính chặn.
3. Kiểm tra đủ điều kiện tiếp nhận và khớp phạm vi bàn giao.
4. Xác định điểm hiện tại có trách nhiệm giao chặng cuối hay không.
5. Nếu không giao tại đây, tìm điểm kế tiếp theo hành trình hợp lệ.
6. Chọn vị trí thao tác trong luồng đã quyết định.

Lệnh giữ hợp lệ phải được xét trước sự thuận tiện của tuyến. Không để hai luật chạy độc lập rồi luật cuối cùng âm thầm ghi đè luật trước.

| Ưu tiên | Điều kiện | Quyết định | Thông tin cần ghi |
|---|---|---|---|
| 1 | Chưa nhận dạng chắc chắn hoặc một mã đang gắn với hai kiện vật lý | Cần kiểm tra nhận dạng | Mã quét thô, mã tạm, vị trí, bằng chứng và người nhận xử lý |
| 2 | Có lệnh giữ đang hiệu lực hoặc ngoại lệ chặn xuất tiếp | Cần kiểm tra theo loại ngoại lệ | Mã lý do, phạm vi chặn, người/nhóm có quyền giải phóng |
| 3 | Chưa khớp bảng kê hoặc chưa hoàn tất điều kiện nhận bắt buộc | Chờ xác minh/kiểm tra tiếp nhận | Chuyến, bảng kê, sai lệch và đơn vị đang giữ thực tế |
| 4 | Không có chặn; đích thuộc trách nhiệm giao của điểm hiện tại | Giao tại địa bàn | Vùng giao, ô chờ chia tuyến, phiên bản vùng phục vụ |
| 5 | Không có chặn; có đúng một lựa chọn điểm kế tiếp theo quy tắc | Đi tiếp | Điểm kế tiếp, tuyến, phiên bản quy tắc, ô chờ |
| 6 | Không khớp tuyến hoặc có nhiều lựa chọn chưa phân định | Cần kiểm tra định tuyến | Các lựa chọn xung đột, dữ liệu còn thiếu, người quyết định |

Bảng này là mẫu để phân tích, không phải chính sách mặc định cho mọi mạng lưới. Chẳng hạn, doanh nghiệp có thể cho phép nhận có ngoại lệ bảng kê nhưng chưa cho xuất tiếp. Khi đó cần mô tả đúng hai quyền riêng: **được tiếp nhận vào trách nhiệm của điểm** và **được bàn giao ra khỏi điểm**.

Mỗi quyết định phải trả lời được: áp dụng quy tắc nào, trên dữ liệu phiên bản nào, tại điểm nào, còn lệnh giữ nào chưa đóng? Chỉ lưu chuỗi “đi tiếp” là chưa đủ để truy lại vì sao kiện bị đưa đến một điểm sai.

## 5. Tách các chiều trạng thái thay vì tạo một nhãn bao trùm

Một mô hình thực dụng lưu riêng ít nhất các chiều sau:

| Chiều | Ví dụ giá trị | Ý nghĩa |
|---|---|---|
| Tiếp nhận/trách nhiệm | Chờ nhận; đã nhận; đã nhận có ngoại lệ | Ai đang chịu trách nhiệm giữ kiện và đã xác nhận điều gì |
| Luồng đang hiệu lực | Đi tiếp; giao địa bàn; cần kiểm tra | Hướng xử lý hiện tại của kiện tại điểm này |
| Vị trí | Cửa dỡ D1; ô T-B; ô L-02; khu Q-01 | Nơi cuối cùng được xác nhận có kiện |
| Hạn chế di chuyển | Không chặn; chặn xuất; chặn giao; chờ quyết định | Những hành động nào bị ngăn và vì lý do gì |
| Bàn giao công đoạn | Chưa chuẩn bị; chờ bàn giao; đã được bên nhận xác nhận | Mức hoàn tất chuyển trách nhiệm sang công đoạn sau |

Ví dụ: một kiện có thể “đã nhận có ngoại lệ”, luồng “cần kiểm tra”, vị trí `Q-01`, “chặn xuất” và “chưa bàn giao”. Không có mâu thuẫn giữa các giá trị này.

Để tránh số lượng bị đếm hai lần, tại một điểm khai thác và một thời điểm nghiệp vụ, mỗi kiện chỉ có **một luồng đang hiệu lực**. Lịch sử có thể chứa nhiều quyết định nối tiếp nhau. Khi chuyển từ kiểm tra sang đi tiếp, quyết định cũ được kết thúc hiệu lực, không bị xóa.

Luồng dự kiến cũng cần khác với luồng đang được phép thực hiện. Một kiện bị giữ vì mất nhãn có thể dự kiến đi điểm B, nhưng nhân viên không được nhìn trường dự kiến đó rồi đưa vào ô xuất B trước khi giải phóng.

## 6. Quy trình từ quét kiện đến xác nhận đúng ô

Sơ đồ dưới đây tách quyền phân luồng khỏi xác nhận vị trí và bàn giao. Nhánh kiểm tra vẫn phải có người giữ hàng; việc giải phóng luôn quay lại bước xét dữ liệu hiện hành.

```mermaid
flowchart TD
    A["Quét kiện và đối chiếu chuyến đến"] --> B{"Đủ nhận dạng và điều kiện nhận?"}
    B -->|Không| Q["Khu kiểm tra có lý do và người giữ"]
    B -->|Có| C{"Có lệnh giữ hoặc ngoại lệ chặn?"}
    C -->|Có| Q
    C -->|Không| D{"Thuộc trách nhiệm giao tại điểm này?"}
    D -->|Có| L["Quyết định giao địa bàn"]
    D -->|Không| E{"Có một điểm kế tiếp hợp lệ?"}
    E -->|Không| Q
    E -->|Có| T["Quyết định đi tiếp"]
    L --> F["Chọn ô đúng luồng còn khả năng nhận"]
    T --> F
    F --> G{"Đã xác nhận kiện tại ô hợp lệ?"}
    G -->|Chưa| W["Chờ xác minh hoặc chuyển đúng ô"]
    W --> G
    G -->|Rồi| H["Bên nhận xác nhận từng kiện bàn giao"]
    Q --> I{"Đủ bằng chứng và quyền giải phóng?"}
    I -->|Chưa| Q
    I -->|Rồi| R["Tính lại với phiên bản dữ liệu hiện hành"]
    R --> B
```

Nếu ô đầy nhưng tuyến đã rõ, tiếp tục chọn ô dự phòng được phép trong cùng luồng hoặc chờ năng lực, không đổi sang nhánh kiểm tra định tuyến chỉ vì thiếu chỗ. Bàn giao cho nhóm kiểm tra là bàn giao nội bộ để xử lý ngoại lệ, không phải cho phép xuất kiện khỏi điểm.

### Bước 1: Nhận diện tại cửa dỡ

Quét mã kiện và gắn sự kiện với chuyến đến, điểm hiện tại, cửa dỡ, nhân viên, thiết bị và thời gian. Đối chiếu bảng kê theo đúng phiên bản đang dùng. Không chỉ tăng một bộ đếm tổng, vì cần biết kiện nào đã xuất hiện và kiện nào còn thiếu.

Nếu nhãn không đọc được, tạo hồ sơ nhận dạng tạm theo quy trình. Quan hệ giữa mã tạm và mã chuẩn sau xác minh phải được lưu để không làm một kiện biến thành hai kiện trên báo cáo.

### Bước 2: Ghi nhận điều kiện tiếp nhận

Ghi đủ bằng chứng cần thiết cho kiện bất thường: tình trạng bao bì, dấu hiệu sai nhãn, số lượng thực tế, vị trí phát hiện và xác nhận của bên liên quan theo quy trình. Không tự kết luận hàng bên trong hư hỏng chỉ từ ảnh vỏ ngoài.

Xác định rõ kiện đã được nhận trách nhiệm hay còn chờ xác nhận. Nếu tiếp nhận có ngoại lệ, ngoại lệ phải theo kiện sang khu kiểm tra, không chỉ nằm trong ghi chú của chuyến.

### Bước 3: Tính hoặc đề xuất luồng

Áp dụng bảng quyết định. Kết quả gồm luồng, lý do, đích gần nhất, ô đề xuất, lệnh giữ còn hiệu lực và phiên bản quyết định. Nhân viên phải thấy rõ cảnh báo “chưa được xuất tiếp” nếu kiện còn bị giữ.

Nếu người dùng được phép ghi đè đề xuất, cần phân quyền theo loại thay đổi. Đổi ô trong cùng luồng không nên bị đánh đồng với bỏ lệnh giữ hoặc đổi điểm đến. Thay đổi có ảnh hưởng đến hành trình phải ghi lý do và người phê duyệt theo quy định nội bộ.

### Bước 4: Chuyển đến ô và xác nhận vị trí

Khi đặt kiện vào ô, đối chiếu mã kiện với mã ô. Ô phải phù hợp với luồng và điểm đến của quyết định còn hiệu lực. Quét vào ô không hợp lệ cần bị chặn hoặc yêu cầu xử lý ngoại lệ có kiểm soát, thay vì chỉ hiện cảnh báo có thể bỏ qua tùy ý.

Quyết định “đi tiếp tới B” chưa chứng minh kiện đã ở ô T-B. Có thể biểu diễn riêng “đã chỉ định ô T-B, chờ xác nhận đặt”. Khoảng chờ này giúp phát hiện kiện đã được hệ thống định tuyến nhưng còn nằm ở cửa dỡ.

### Bước 5: Bàn giao cho bên phụ trách luồng

Đội trung chuyển, đội chia tuyến giao hoặc nhóm kiểm tra xác nhận nhận danh sách kiện theo phạm vi thực tế. Đối chiếu bằng mã kiện, không chỉ bằng tổng số.

Nếu bàn giao một phần, danh sách đã nhận và chưa nhận phải tách rõ. Ví dụ bàn giao 7/8 kiện không cho phép đánh dấu toàn bộ bảng kê 8 kiện “đã xong”. Kiện còn lại vẫn có vị trí, người giữ và nguyên nhân chờ riêng.

### Bước 6: Xử lý và giải phóng ngoại lệ

Mỗi hồ sơ kiểm tra cần có người phụ trách, lý do, thời điểm bắt đầu, bằng chứng cần bổ sung, hạn xử lý theo quy ước và hành động được phép. Sau khi đủ điều kiện giải phóng, tính lại luồng bằng dữ liệu hiện hành. Không mặc định trả về tuyến được đề xuất từ lúc đầu nếu địa chỉ, hành trình hoặc phiên bản vùng phục vụ đã thay đổi.

Đóng hồ sơ kiểm tra và xác nhận di chuyển là hai việc khác nhau. Sau khi giải phóng, nếu kiện chưa rời Q-01 thì vị trí vẫn là Q-01 cho tới khi có bằng chứng di chuyển phù hợp.

## 7. Nhật ký sự kiện phải bảo vệ được tính đúng của luồng

### 7.1. Trường dữ liệu và ý nghĩa vận hành

Ví dụ cấu trúc một sự kiện phân luồng, chỉ nhằm làm rõ yêu cầu dữ liệu:

```json
{
  "eventId": "EV-K03-0042",
  "parcelId": "K03",
  "arrivalTripId": "CH-18",
  "facilityId": "H-A",
  "eventType": "ROUTE_ASSIGNED",
  "occurredAt": "2026-03-10T09:15:00+07:00",
  "receivedAt": "2026-03-10T09:15:02+07:00",
  "actorId": "NV-12",
  "deviceId": "MAY-07",
  "ruleVersion": "RV-12",
  "expectedDecisionVersion": 3,
  "decisionVersion": 4,
  "flow": "ONWARD",
  "nextFacilityId": "H-B",
  "targetLocationId": "T-B",
  "reasonCode": "VALID_NEXT_HOP"
}
```

Trong ví dụ này, `expectedDecisionVersion` là phiên bản quyết định mà thiết bị đã biết trước khi gửi yêu cầu thay đổi. Hệ thống phải kiểm tra phiên bản đó, không tin việc thiết bị tự khai một phiên bản mới là đủ. Mỗi sự kiện được chấp nhận, bị từ chối hay đang chờ đối chiếu cần có kết quả xử lý truy lại được.

Ngoài nhật ký quyết định, cần liên kết tới sự kiện đặt ô, lệnh giữ, hồ sơ kiểm tra và bàn giao. Không nhét mọi loại bằng chứng vào một trường ghi chú tự do duy nhất.

### 7.2. Quét trùng: giữ dấu vết, không tăng số lượng

Có hai tình huống khác nhau:

- **Gửi lại cùng sự kiện:** thiết bị chưa nhận phản hồi nên gửi lại cùng `eventId`. Nếu nội dung nhất quán, hệ thống trả lại kết quả đã xử lý và không áp dụng chuyển trạng thái lần hai.
- **Quét lại cùng kiện bằng một sự kiện mới:** có thể là thao tác trùng, nhưng cũng có thể là kiểm kê, di chuyển sang ô khác hoặc bàn giao thật. Phải xét loại thao tác, điểm, công đoạn và phiên bản đang hiệu lực, không loại bỏ mọi lần quét sau lần đầu.

Cùng một mã kiện không đủ để kết luận hai sự kiện là bản sao. Nếu cùng `eventId` nhưng nội dung khác nhau, cần đánh dấu xung đột để xác minh, không âm thầm nhận bản đến sau.

Báo cáo “số kiện đã nhận” đếm mã kiện hợp lệ duy nhất theo phạm vi tiếp nhận, không đếm số dòng quét. Dữ liệu quét thô vẫn cần giữ để truy vết lỗi thao tác và lỗi thiết bị.

### 7.3. Cập nhật sai thứ tự: không lấy bản đến cuối làm sự thật

Một yêu cầu phân luồng cũ có thể đến máy chủ sau khi quản lý đã đặt lệnh giữ mới. Chỉ so sánh `receivedAt` sẽ khiến quyết định cũ ghi đè quyết định mới. Chỉ so sánh đồng hồ trên thiết bị cũng không đủ vì đồng hồ có thể lệch.

Quy tắc cần dựa vào trạng thái hiện hành, quan hệ trước-sau của công đoạn, phiên bản quyết định và lệnh giữ còn hiệu lực. Sự kiện không còn hợp lệ có thể được lưu là đến muộn và không áp dụng, hoặc đưa vào hàng chờ đối chiếu. Không được xóa lệnh giữ chỉ vì một bản quét cũ vừa được đồng bộ.

Tương tự, sự kiện “đã đặt vào ô” đến trước dữ liệu nhận hàng không nhất thiết chứng minh nhân viên đã làm sai thứ tự tại hiện trường. Hệ thống phải phân biệt **thiếu dữ liệu do đồng bộ** với **thao tác nghiệp vụ không hợp lệ**, rồi áp dụng chính sách chờ/đối chiếu đã thống nhất.

### 7.4. Mất kết nối: phân biệt đã lưu tại máy với đã được chấp nhận

Giao diện cần cho nhân viên biết thao tác đang ở trạng thái nào: đã lưu cục bộ, chờ gửi, đã được chấp nhận, bị từ chối hoặc cần đối chiếu. Không hiện “hoàn tất bàn giao” chỉ vì máy quét lưu được một dòng ngoại tuyến.

Chính sách ngoại tuyến phải nêu rõ:

- Thao tác nào được phép làm với dữ liệu/quy tắc đã lưu và còn hiệu lực.
- Thao tác nào phải chờ kết nối, nhất là giải phóng lệnh giữ hoặc thay đổi có ảnh hưởng đến trách nhiệm.
- Kiện ngoại tuyến được đặt ở đâu, ai kiểm soát và có được đưa lên chuyến đi hay chưa.
- Khi kết nối lại, ai xử lý xung đột và kiểm tra lại vị trí vật lý.

Một phương án thận trọng là cho ghi nhận quan sát và đặt vào khu chờ có kiểm soát, nhưng chưa cho bàn giao ra khỏi điểm khi chưa xác minh quyền xuất. Nếu doanh nghiệp cho phép khai thác ngoại tuyến rộng hơn, cần mô tả điều kiện và trách nhiệm đó thành quy tắc cụ thể.

## 8. Ngoại lệ COD và bằng chứng giao hàng tác động thế nào?

Phân luồng sau dỡ tải thường diễn ra trước bước giao cho người nhận. Vì vậy:

- Số tiền **phải thu** chưa phải số tiền **đã thu**.
- Kiện được phân vào giao địa bàn chưa phải một lần giao thành công.
- Sự kiện quét ở kho không thay thế bằng chứng giao hàng.
- Không được chia đều tiền COD cho các kiện chỉ vì vận đơn có nhiều kiện.

Nếu nguồn lệnh vận chuyển ghi phải thu 850.000 đồng nhưng nhãn hiển thị 800.000 đồng, hệ thống phải xác định nguồn nào được quyền xác lập nghĩa vụ thu và kiểm tra điều chỉnh đã duyệt. Không để nhân viên chọn con số “có vẻ đúng” để cho kiện vào tuyến giao.

Tác động của lệch COD cần phân cấp theo chính sách: có sai lệch chỉ cần đối soát chứng từ, có sai lệch tạo lệnh chặn giao hoặc chặn xuất. Nếu đã có lệnh chặn giao đang hiệu lực, kiện không được lọt vào bàn giao cho tuyến giao như một kiện sẵn sàng giao. Việc có phải chuyển kiện vật lý sang khu kiểm tra hay được giữ tại ô kiểm soát riêng phải được quy định rõ.

Khi xử lý trường hợp từng giao một phần rồi quay lại điểm khai thác, cần đối chiếu ở từng lần giao:

1. Kiện nào đã giao và có bằng chứng giao hàng hợp lệ?
2. Tiền nào đã thu, được ghi cho nghĩa vụ nào và đã nằm trên bảng kê COD nào?
3. Kiện nào thực tế quay về và thuộc trách nhiệm ai?
4. Phần tiền còn phải thu đã được xác lập theo quy tắc dịch vụ nào?

Không khôi phục số tiền phải thu ban đầu cho toàn bộ vận đơn chỉ vì một kiện được quét nhận lại. Cũng không đóng nghĩa vụ COD vì một kiện trong vận đơn đã giao thành công. Mọi sửa sai cần giữ được liên kết với bằng chứng giao, bảng kê thu hộ và quyết định điều chỉnh được phép.

## 9. Ví dụ hoàn chỉnh: một chuyến, tám kiện, ba luồng

### 9.1. Dữ kiện

Điểm `H-A` nhận chuyến `CH-18`, bảng kê có tám kiện `K01` đến `K08`. Theo giả định tình huống, cả tám kiện đã được kiểm đếm và xác nhận nhận trách nhiệm tại H-A; kiện có bất thường được nhận có ghi ngoại lệ. Không có kiện ngoài bảng kê. Quy tắc cho phép xử lý độc lập từng kiện, không bắt buộc hai kiện cùng đơn luôn đi chung.

| Kiện | Hồ sơ liên quan | Đích hoặc điều kiện đã xác minh | Bất thường/lệnh giữ | Vị trí đích hợp lệ lúc này |
|---|---|---|---|---|
| K01 | DH-201 / VD-201 | Điểm kế tiếp H-B | Không | Ô T-B |
| K02 | DH-202 / VD-202 | Điểm kế tiếp H-C | Không | Ô T-C |
| K03 | DH-203 / VD-203 | Điểm kế tiếp H-B | Không | Ô T-B |
| K04 | DH-204 / VD-204 | Thuộc vùng giao của H-A | Không | Ô L-01 |
| K05 | DH-205 / VD-205 | Thuộc vùng giao của H-A; COD đã khớp tại thời điểm xét | Không | Ô L-02 |
| K06 | DH-201 / VD-201 | Dự kiến đi H-B | Bao bì móp; có lệnh chặn xuất để kiểm tra | Khu Q-01 |
| K07 | DH-207 / VD-207 | Chưa xác minh được địa chỉ | Chặn do thiếu dữ liệu định tuyến | Khu Q-02 |
| K08 | DH-208 / VD-208 | Dự kiến đi H-C | Nhãn kiện và hồ sơ chưa thống nhất; chặn xuất | Khu Q-02 |

Các kiện trong bảng đều là hàng hóa thông thường. “Dự kiến đi” không phải quyền được xếp vào ô xuất. `K06`, `K07`, `K08` có người phụ trách kiểm tra được chỉ định và chưa được phép bàn giao đi.

### 9.2. Quyết định ban đầu

- Đi tiếp: `K01`, `K02`, `K03`, tổng **3 kiện**.
- Giao địa bàn: `K04`, `K05`, tổng **2 kiện**.
- Cần kiểm tra: `K06`, `K07`, `K08`, tổng **3 kiện**.

Đối chiếu số lượng: `3 + 2 + 3 = 8` kiện duy nhất. Con số tám chỉ đối chiếu phạm vi đã nhận và phân luồng trong tình huống; chưa chứng minh cả tám đã được đặt đúng ô hoặc đã bàn giao sang công đoạn sau.

Với `VD-201`, hiển thị phải cho thấy `K01` đi tiếp và `K06` chờ kiểm tra. Nếu có trạng thái tổng hợp ở cấp vận đơn, phải thể hiện có phần đang bị giữ và cho mở chi tiết. Không ghi “tất cả kiện sẵn sàng xuất”.

### 9.3. Các biến cố độc lập để kiểm tra quy tắc

Những biến cố dưới đây được xét **độc lập từ trạng thái ban đầu**, không cộng dồn vào nhau:

**Biến cố A: gửi lại sự kiện quét K03.** Máy gửi cùng `eventId` và cùng nội dung hai lần. Kết quả đúng là trả lại cùng kết quả xử lý, số kiện đi tiếp vẫn bằng 3, tổng kiện vẫn bằng 8. Nhật ký có thể cho thấy lần gửi lại nhưng không có lần phân luồng hiệu lực thứ hai.

**Biến cố B: K05 có lệnh giữ COD sau quyết định ban đầu.** Nguồn có thẩm quyền phát hiện chênh lệch tiền và đặt lệnh chặn giao. Theo chính sách của riêng tình huống này, kiện phải chuyển vào luồng kiểm tra và được xác nhận đặt tại khu Q. Sau đó, máy quét mới gửi lên sự kiện ngoại tuyến cũ yêu cầu đưa K05 vào L-02 với phiên bản quyết định trước lệnh giữ. Sự kiện cũ không được xóa lệnh giữ hoặc đưa kiện trở lại trạng thái sẵn sàng giao. Khi việc chuyển luồng và đặt Q đã được xác nhận, cơ cấu là **3 đi tiếp, 1 giao địa bàn, 4 kiểm tra**, tổng vẫn bằng 8. Nếu chưa xác nhận di chuyển, hệ thống phải hiển thị vị trí thực tế cuối cùng và yêu cầu chuyển, không giả vờ kiện đã ở Q.

**Biến cố C: K06 được giải phóng hợp lệ.** Người có quyền hoàn tất kiểm tra, lưu bằng chứng, kết thúc lệnh chặn; hành trình hiện hành vẫn yêu cầu đi H-B. Sau khi quyết định mới được chấp nhận, số kiện theo luồng là **4 đi tiếp, 2 giao địa bàn, 2 kiểm tra**. Tuy vậy, K06 chỉ được coi đã đặt ô T-B sau xác nhận vị trí; chỉ được coi đã bàn giao sau xác nhận của công đoạn nhận.

### 9.4. Sản phẩm đầu ra khi hoàn tất công đoạn phân luồng

Để khép kín ví dụ từ nhận chuyến đến bàn giao nội bộ, xét **nhánh hoàn tất chuẩn từ quyết định ban đầu ở mục 9.2**, không cộng dồn biến cố A, B hoặc C. Bổ sung giả định minh họa: các ô nêu trong bảng còn chỗ; nhân viên đã đối chiếu mã kiện với mã ô, xác nhận vị trí; đội nhận đã xác nhận đúng danh sách dưới đây. Các mã chứng cứ là mã minh họa trong hồ sơ mẫu, không phải tài liệu có thật.

Hồ sơ đầu ra gồm: bảng kê nhận CH-18 chứa đủ tám mã kiện; tám quyết định phiên bản 1 theo quy tắc RV-12; nhật ký xác nhận ô; ba biên bản bàn giao nội bộ BG-T, BG-L, BG-Q. Mỗi biên bản lưu bên giao, bên nhận, thời điểm, danh sách mã kiện, điều kiện nhận và xác nhận hai bên theo chính sách của điểm. Không dùng một chữ ký tổng cho danh sách khác với thực tế nhận.

| Kiện | Luồng hiệu lực / lý do | Vị trí đã xác nhận / chứng cứ đặt ô | Bên nhận trách nhiệm / chứng cứ nhận | Quyền sau bàn giao |
|---|---|---|---|---|
| K01 | Đi tiếp / H-B hợp lệ | T-B / O-01 | Đội trung chuyển / BG-T nhận K01 | Chuẩn bị xuất H-B, chưa xác nhận lên xe |
| K02 | Đi tiếp / H-C hợp lệ | T-C / O-02 | Đội trung chuyển / BG-T nhận K02 | Chuẩn bị xuất H-C, chưa xác nhận lên xe |
| K03 | Đi tiếp / H-B hợp lệ | T-B / O-03 | Đội trung chuyển / BG-T nhận K03 | Chuẩn bị xuất H-B, chưa xác nhận lên xe |
| K04 | Giao địa bàn / thuộc vùng H-A | L-01 / O-04 | Đội chia tuyến giao / BG-L nhận K04 | Chuẩn bị giao, chưa tạo kết quả lần giao |
| K05 | Giao địa bàn / thuộc vùng H-A, COD khớp | L-02 / O-05 | Đội chia tuyến giao / BG-L nhận K05 | Chuẩn bị giao, không ghi nhận đã thu COD |
| K06 | Kiểm tra / móp, chặn xuất | Q-01 / O-06 | Nhóm kiểm tra, người phụ trách KT-01 / BG-Q nhận K06 có ngoại lệ | Chưa được xuất; hồ sơ kiểm tra còn mở |
| K07 | Kiểm tra / chưa rõ địa chỉ | Q-02 / O-07 | Nhóm kiểm tra, người phụ trách KT-02 / BG-Q nhận K07 có ngoại lệ | Chưa được giao hoặc xuất; chờ xác minh |
| K08 | Kiểm tra / mâu thuẫn nhãn | Q-02 / O-08 | Nhóm kiểm tra, người phụ trách KT-02 / BG-Q nhận K08 có ngoại lệ | Chưa được xuất; chờ đối chiếu nhận dạng |

Chuỗi kiểm chứng của mỗi dòng là **mã kiện trong bảng kê nhận → quyết định luồng và lý do → chứng cứ đặt ô → xác nhận nhận trách nhiệm của công đoạn sau**. Đối chiếu ba biên bản cho kết quả BG-T = {K01,K02,K03}, BG-L = {K04,K05}, BG-Q = {K06,K07,K08}; giao của ba tập rỗng, hợp đủ tám kiện. Công đoạn phân luồng đã kết thúc trong nhánh này, nhưng ba hồ sơ kiểm tra vẫn còn mở và chưa có kiện nào được kết luận giao thành công cho người nhận.

### 9.5. Vì sao chọn thiết kế này?

1. **Quyết định ở cấp kiện:** K01 và K06 cùng VD-201 nhưng khác điều kiện. Giữ chi tiết từng kiện ngăn việc xuất nhầm K06 do trạng thái tổng hợp của vận đơn.
2. **Tách ba loại chứng cứ:** Quyết định, đặt ô và nhận bàn giao có mã liên kết riêng để phát hiện kiện đã được chỉ định nhưng chưa tới ô, hoặc tới ô nhưng chưa có bên nhận. Không có O-06 thì không được sao chép vị trí Q-01 thành vị trí đã xác nhận.
3. **Giữ lệnh chặn cùng hồ sơ trách nhiệm:** BG-Q chuyển người giữ nội bộ, không đóng ngoại lệ. Nhóm kiểm tra chỉ giải phóng theo quyền và bằng chứng; hệ thống tính lại tuyến hiện hành thay vì dùng đích dự kiến cũ.
4. **Không để phân luồng ghi sổ tiền:** K05 đi giao địa bàn vẫn chỉ mang nghĩa vụ COD theo hồ sơ được phép. Chỉ bằng chứng thu và bảng kê tương ứng mới chứng minh tiền đã thu; biến cố B không tự sửa bảng kê thu hộ.

Trường hợp biên: nếu BG-T chỉ nhận K01 và K02, K03 vẫn có luồng đi tiếp và chứng cứ đặt T-B, nhưng chưa chuyển trách nhiệm sang đội nhận. Phải giữ tên bên đang giữ K03, mở phần bàn giao còn thiếu và đối chiếu mã kiện; không đổi tổng ba kiện đi tiếp thành hai chỉ để khớp số đã bàn giao.

## 10. Chuyển phân tích thành yêu cầu và tiêu chí nghiệm thu

Yêu cầu tốt phải mô tả điều kiện, kết quả quan sát được và bằng chứng đối chiếu. Tránh câu “hệ thống tự động phân luồng chính xác” mà không nói chính xác theo gì.

| Mã | Điều kiện kiểm thử | Kết quả phải quan sát được |
|---|---|---|
| PL-01 | Kiện đã nhận, không có chặn, đích thuộc vùng giao của điểm hiện tại | Gán luồng giao địa bàn và ô hợp lệ; không tạo lần giao hay kết quả giao thành công |
| PL-02 | Kiện đã nhận, không có chặn, có một điểm kế tiếp hợp lệ | Gán đi tiếp đúng điểm, lưu phiên bản quy tắc và lý do |
| PL-03 | Kiện có tuyến đi tiếp hợp lệ nhưng đang có lệnh chặn xuất | Giữ trong kiểm tra; lệnh đi tiếp hoặc quét ô xuất không được làm mất lệnh chặn |
| PL-04 | Không tìm được tuyến hoặc có hai lựa chọn chưa phân định | Không chọn ngẫu nhiên; có lý do kiểm tra và người/nhóm nhận việc |
| PL-05 | Một vận đơn có hai kiện; chỉ một kiện đủ điều kiện đi tiếp | Hai kết quả ở cấp kiện được giữ; trạng thái tổng hợp không nói cả vận đơn đã sẵn sàng |
| PL-06 | Gửi lại cùng mã sự kiện, cùng nội dung | Không tạo hiệu lực nghiệp vụ lần hai; số kiện và trách nhiệm không đổi |
| PL-07 | Cùng mã sự kiện nhưng nội dung khác nhau | Ghi nhận xung đột, không âm thầm thay nội dung đã chấp nhận |
| PL-08 | Sự kiện phân luồng cũ đến sau lệnh giữ mới | Không ghi đè quyết định mới; lưu kết quả không áp dụng/chờ đối chiếu với lý do |
| PL-09 | Mất kết nối khi đặt kiện vào ô | Thiết bị hiển thị chờ đồng bộ; quyền bàn giao theo đúng chính sách ngoại tuyến, không báo thành công giả |
| PL-10 | Quét kiện giao địa bàn vào ô trung chuyển | Chặn hoặc chuyển xử lý ngoại lệ theo quyền; không xác nhận vị trí hợp lệ như bình thường |
| PL-11 | Bàn giao chỉ xác nhận 7 trong 8 kiện | Bảy kiện có kết quả nhận riêng; một kiện còn lại có người giữ, vị trí và trạng thái chờ rõ ràng |
| PL-12 | Lệch COD tạo lệnh chặn giao đang hiệu lực | Không bàn giao kiện như hàng sẵn sàng giao; không tự sửa tiền và không tự sinh bằng chứng đã thu |
| PL-13 | Kiện giải phóng kiểm tra nhưng chưa xác nhận chuyển ô | Luồng mới và vị trí cuối cùng được hiển thị riêng; không báo đã nằm tại ô đích |
| PL-14 | Chuyến đi tiếp hết tải nhưng tuyến đã xác định | Kiện chờ năng lực trong đúng luồng; không đổi sang giao địa bàn chỉ vì chưa có xe |

Ví dụ viết chi tiết cho `PL-08`:

> **Cho trước:** K05 đã có quyết định phiên bản 4 đưa vào giao địa bàn. Sau đó phiên bản 5 đặt lệnh giữ COD đang hiệu lực. Thiết bị còn một sự kiện ngoại tuyến tham chiếu phiên bản 4.
>
> **Khi:** Sự kiện ngoại tuyến đó được đồng bộ.
>
> **Thì:** Hệ thống lưu được sự kiện và kết quả xử lý, không quay lại phiên bản 4, không hủy lệnh giữ, không xác nhận bàn giao cho tuyến giao; danh sách cần đối chiếu chỉ ra kiện, thiết bị, phiên bản xung đột và người phụ trách. Nếu vị trí thực tế chưa rõ, phát sinh yêu cầu xác minh vị trí thay vì tự sửa vị trí bằng suy đoán.

Kiểm thử cần đối chiếu cả dữ liệu lẫn thao tác thực tế. Một màn hình báo đúng nhưng kiện vẫn ở nhầm ô, hoặc một lần quét trùng làm tăng số tiền COD phải thu, đều là lỗi nghiệp vụ chưa được giải quyết.

## 11. Báo cáo kiểm soát và những dấu hiệu cần chú ý

Nên có ít nhất bốn danh sách vận hành riêng:

1. **Đã nhận nhưng chưa có luồng hiệu lực:** làm lộ khoảng trống xử lý sau dỡ tải.
2. **Có luồng nhưng chưa xác nhận đúng ô:** làm lộ kiện còn ở cửa dỡ hoặc đã đi nhầm vị trí.
3. **Đang kiểm tra theo tuổi chờ và người phụ trách:** tránh khu kiểm tra trở thành nơi lưu hàng không có hạn xử lý.
4. **Đã chỉ định bàn giao nhưng chưa được bên nhận xác nhận:** phân biệt hàng chờ với hàng đã chuyển trách nhiệm.

Một số chỉ số hữu ích:

| Chỉ số | Cách xác định | Lưu ý khi đọc |
|---|---|---|
| Tỷ lệ đã phân luồng | Số kiện có luồng hiệu lực / số kiện đã nhận trong phạm vi xét | Một kiện chỉ tính một lần; nêu rõ khoảng thời gian và điểm khai thác |
| Tỷ lệ đặt đúng ô | Số kiện đã xác nhận ô phù hợp với quyết định hiện hành / số kiện cần đặt ô trong phạm vi xét | Phải xác định cách xử lý quyết định đổi sau khi đặt ô |
| Thời gian từ nhận đến xác nhận ô | Chênh lệch giữa hai mốc của từng kiện | Dữ liệu ngoại tuyến hoặc thiếu mốc cần được đánh dấu, không tính thành số âm rồi bỏ qua |
| Số kiện kiểm tra quá hạn | Số kiện còn mở hồ sơ và vượt hạn của loại ngoại lệ | Tách theo nguyên nhân, người xử lý, thời gian chờ bổ sung dữ liệu |
| Số lần đổi luồng | Số thay đổi quyết định có hiệu lực, tách khỏi lần gửi lại | Đổi hợp lệ do cập nhật địa chỉ khác với sửa sai vì phân nhầm |
| Sai lệch bàn giao | Chênh lệch danh sách mã kiện giữa bên giao và bên nhận | Hai bên cùng đếm 20 vẫn có thể bàn giao nhầm một kiện |

Báo cáo cần có thời điểm chốt hoặc khả năng xem lịch sử. Không đối chiếu bảng kê chốt trước đồng bộ với màn hình hiện tại mà bỏ qua sự kiện đến muộn. Sự kiện đến muộn có thể làm dữ liệu được bổ sung, nhưng không được lặng lẽ viết lại bằng chứng bàn giao đã xác nhận; cần cơ chế điều chỉnh có dấu vết.

Không lấy số tiền COD của mọi kiện trong khu giao địa bàn rồi gọi là “tiền đã thu”. Đó có thể chỉ là tổng nghĩa vụ dự kiến, còn phải xét quy tắc nhiều kiện, giao một phần, các lần giao và bảng kê thu thực tế.

## Lỗi thường gặp và cách sửa

| Lỗi / biểu hiện sai | Nguyên nhân hoặc hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Một kiện đã đi tiếp làm cả vận đơn thành sẵn sàng xuất | Dùng vận đơn thay đơn vị vật lý; kiện đang bị giữ có thể lọt lên chuyến | Sai: VD-201 sẵn sàng toàn bộ. Đúng: K01 đi tiếp, K06 kiểm tra; tổng hợp hiển thị còn phần bị giữ và cho xem từng kiện. |
| Gán ô đích rồi coi như kiện đã ở đó | Trộn kế hoạch với quan sát; đội nhận tìm không thấy hàng dù báo cáo đã đặt đúng ô | Lưu riêng ô chỉ định và ô đã xác nhận. Chỉ cập nhật vị trí xác nhận sau bằng chứng quét kiện–ô hợp lệ; kiện chờ chuyển có danh sách theo dõi. |
| Chuyển hàng vào khu Q nhưng không chỉ định người giữ | Xem kiểm tra như trạng thái kết thúc; không ai nhận việc, không ai chịu trách nhiệm khi quá hạn | Gắn mã lý do, người/nhóm xử lý, đơn vị giữ thực tế, bằng chứng thiếu và hạn xử lý; bàn giao nội bộ theo danh sách mã kiện. |
| Chọn tuyến hợp lệ trước rồi bỏ qua lệnh giữ | Hai quy tắc độc lập hoặc ghi đè theo luật chạy cuối; hàng chặn xuất vẫn đi được | Xét chặn trước tuyến; kiểm thử K06 có H-B hợp lệ nhưng còn chặn phải ở kiểm tra. Chỉ quyền giải phóng đã quy định mới kết thúc chặn. |
| Loại mọi lần quét sau của cùng mã kiện | Nhầm mã kiện với mã sự kiện; mất chứng cứ đặt ô, kiểm kê hoặc bàn giao thật | Gửi lại cùng eventId và cùng nội dung thì không áp dụng lần hai; sự kiện mới phải xét loại thao tác/công đoạn. Cùng eventId khác nội dung đưa vào xung đột. |
| Bản đồng bộ đến cuối luôn thắng | Bỏ qua phiên bản quyết định và lệnh giữ; dữ liệu ngoại tuyến cũ làm sống lại quyền giao | Lưu cả thời điểm xảy ra và nhận; kiểm tra trạng thái hiện hành, phiên bản dự kiến và quan hệ công đoạn trước khi áp dụng. Giữ sự kiện cũ để đối chiếu, không xóa lệnh giữ mới. |
| Cộng tiền phải thu của ô giao thành tiền đã thu hoặc khôi phục COD gốc khi nhận lại một kiện | Không nối lần giao với bằng chứng thu và bảng kê; có thể thu lặp hoặc đóng nhầm nghĩa vụ | Đối chiếu từng kiện/lần giao, nguồn phân bổ COD được duyệt, POD và bảng kê thu. Nhận lại kiện chỉ cập nhật trách nhiệm và vị trí, không tự ghi tiền hay tạo lần giao thành công. |

## Bài thực hành

Bốn bài dưới đây là **bốn tình huống độc lập**, không dùng tiếp số lượng hoặc biến cố của mục 9 và không cộng dồn giữa các bài. Các mã và chính sách được nêu là dữ kiện giả định phục vụ thiết kế nghiệp vụ.

### Bài 1. Phân luồng cơ bản và chờ năng lực

**Dữ kiện:** H-M nhận đủ bốn kiện N11–N14 của CH-31; đã xác nhận trách nhiệm, không có sai lệch bảng kê. N11 có điểm kế tiếp duy nhất H-N; N12 thuộc vùng giao H-M; N13 chưa khớp nhãn, có chặn xuất; N14 cũng đi H-N nhưng ô chính T-N đã đầy. Quy tắc cho phép dùng ô dự phòng T-NP cùng luồng đi H-N; T-NP đủ chỗ cho cả N11 và N14. Ngoài N13, không kiện nào có ngoại lệ chặn. Ô địa bàn L-1 và khu kiểm tra Q-1 còn chỗ; N13 có nhóm KT-M phụ trách. Chưa có xác nhận đặt ô hay bàn giao nào.

**Đầu ra yêu cầu:** Lập bảng bốn dòng gồm mã kiện, luồng, ô chỉ định, điều kiện được chuyển; tính số kiện mỗi luồng. Nêu hai kết luận chưa được phép rút ra dù cả bốn đã có luồng.

### Bài 2. Gửi lại và sự kiện cũ đến sau lệnh giữ

**Dữ kiện:** N21 đã nhận tại H-M, vị trí xác nhận cuối D1; quyết định phiên bản 2 từng cho giao địa bàn. Sau đó nguồn được phép đặt chặn COD, quyết định hiện hành là phiên bản 3, luồng kiểm tra, ô yêu cầu Q-1; chưa xác nhận chuyển ô. Bốn dòng nhật ký dưới đây theo thứ tự nhận trên máy chủ: dòng 1 đã được chấp nhận trước lệnh giữ; dòng 2–4 đến sau khi phiên bản 3 có hiệu lực:

| Dòng | Mã sự kiện | Nội dung |
|---|---|---|
| 1 | E-R21 | Nhận N21 tại D1 |
| 2 | E-R21 | Gửi lại nguyên nội dung dòng 1 |
| 3 | E-R21 | Gửi cùng mã nhưng đổi mã kiện thành N22 |
| 4 | E-P21 | Xác nhận đặt N21 vào L-1, tham chiếu quyết định cũ phiên bản 2; gửi muộn sau phiên bản 3 |

**Đầu ra yêu cầu:** Ghi kết quả xử lý từng dòng; xác định số kiện được tiếp nhận hợp lệ, luồng và vị trí xác nhận còn hiệu lực của N21. Nêu công việc vận hành cần mở khi vị trí thực tế có khả năng khác D1.

### Bài 3. Mất kết nối tại khu chờ có kiểm soát

**Dữ kiện:** N31 và N32 đã nhận ở H-M, đủ điều kiện giao địa bàn phiên bản 1. Khi mất mạng, chính sách chỉ cho lưu quan sát vào khu chờ Q-C có người giữ CA-M, không cho hoàn tất bàn giao hay giải phóng chặn. Nhân viên đưa cả hai tới Q-C, tạo hai sự kiện quan sát khác mã, đều hiện “chờ gửi”; chưa có bên nhận mới xác nhận. Trong lúc đó máy chủ đặt chặn COD cho N32, chuyển quyết định sang phiên bản 2/kiểm tra. N31 không có thay đổi. Sau kết nối lại, giám sát đã đối chiếu thực tế và xác nhận cả hai đang ở Q-C.

**Đầu ra yêu cầu:** Lập bảng cho từng kiện gồm thông báo khi ngoại tuyến, cách đối chiếu sau kết nối, luồng hiện hành, vị trí, bên giữ và quyền bàn giao. Nêu điều kiện để N31 rời Q-C và lý do N32 không được xử lý giống N31.

### Bài 4. Thiết kế nghiệm thu cho kiện quay lại sau giao một phần

**Dữ kiện:** VD-440 gồm N41 và N42. Dịch vụ cho phép giao từng kiện, nghĩa vụ thu hộ đã được phê duyệt là N41 = 300.000 đồng, N42 = 200.000 đồng. Lần giao LG-1 đã giao N41, có POD hợp lệ và bảng kê BK-1 xác nhận đã thu 300.000 đồng; N42 chưa giao, đã quay về và được H-M nhận tại Q-2. N42 thuộc vùng giao H-M, nhãn vẫn in tổng cũ 500.000 đồng nhưng hồ sơ nghĩa vụ còn lại có thẩm quyền ghi 200.000 đồng; có chặn COD đang hiệu lực. Chính sách yêu cầu người được phân quyền đối chiếu BK-1/POD, phê duyệt điều chỉnh nhãn/chứng từ và kết thúc chặn trước khi chuẩn bị giao lại. Chưa có lần giao mới.

**Đầu ra yêu cầu:** Lập quy tắc phân luồng N42 trước và sau giải phóng, chỉ rõ số phải thu còn lại và bằng chứng dùng đối chiếu. Viết bốn tiêu chí Cho trước–Khi–Thì để kiểm tra nhận lại, sự kiện cũ tới muộn, giải phóng hợp lệ và hoàn tất lần giao mới; không tự tạo bằng chứng khách đã nhận hoặc tiền đã thu.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Bài 1:** Bảng quyết định là:

   | Kiện | Luồng | Ô chỉ định | Điều kiện chuyển |
   |---|---|---|---|
   | N11 | Đi tiếp | T-NP nếu T-N còn đầy | Ô dự phòng được phép, kiểm tra quyết định còn hiệu lực và xác nhận kiện–ô |
   | N12 | Giao địa bàn | L-1 | Không phát sinh chặn, xác nhận đúng ô trước bàn giao |
   | N13 | Kiểm tra | Q-1 | Nhóm KT-M nhận xử lý, giữ chặn xuất cho tới giải phóng đúng quyền |
   | N14 | Đi tiếp | T-NP | Dùng dự phòng cùng luồng, không đổi thành giao địa bàn |

   Có 2 đi tiếp, 1 giao địa bàn, 1 kiểm tra, tổng 4. T-N đầy là điều kiện chung tại lúc chọn ô nên N11 cũng không được mặc định đặt vào ô đầy. Chưa thể kết luận đã đặt đúng ô hoặc đã bàn giao, vì đầu vào chưa có hai loại xác nhận đó; cũng chưa có kết quả giao hàng.

2. **Bài 2:** Dòng 1 giữ kết quả nhận đã chấp nhận. Dòng 2 trả lại kết quả cũ, không phát sinh lần nhận mới. Dòng 3 là xung đột nội dung cùng eventId, không tạo N22 đã nhận. Dòng 4 lưu dấu vết đến muộn nhưng không áp dụng xác nhận ô theo phiên bản 2 và không mở chặn COD. Số kiện nhận hợp lệ là 1; N21 vẫn kiểm tra phiên bản 3, vị trí xác nhận cuối D1, ô yêu cầu Q-1. Mở việc xác minh vị trí tại D1/L-1 theo quan sát thực tế rồi chuyển Q-1 có xác nhận; không tự khẳng định kiện đã ở Q-1 chỉ từ quyết định.

3. **Bài 3:** Kết quả sau đối chiếu thực tế:

   | Kiện | Khi ngoại tuyến | Sau kết nối và đối chiếu | Luồng / vị trí / bên giữ | Quyền bàn giao |
   |---|---|---|---|---|
   | N31 | Đã lưu quan sát, chờ gửi; chưa hoàn tất bàn giao | Lưu sự kiện quan sát, kiểm tra lại dữ liệu không có chặn; ghi Q-C theo xác nhận giám sát | Giao địa bàn / Q-C / CA-M | Có thể chuẩn bị chuyển ô địa bàn theo quyết định hiện hành; chưa coi đội giao đã nhận |
   | N32 | Cùng thông báo chờ gửi, không tự biết đã được chấp nhận | Giữ quan sát hợp lệ về Q-C nhưng không dùng phiên bản 1 để bỏ chặn phiên bản 2 | Kiểm tra / Q-C / CA-M cho tới bàn giao nội bộ hợp lệ | Không bàn giao như hàng sẵn sàng giao; phải có người nhận hồ sơ kiểm tra |

   N31 chỉ rời Q-C khi xác minh quyền di chuyển hiện hành, chỉ định ô địa bàn phù hợp và ghi bằng chứng chuyển/nhận theo quy trình. N32 còn chặn COD cần người có quyền giải quyết; đồng bộ vị trí không đồng nghĩa đồng bộ quyết định cũ là được giải phóng.

4. **Bài 4:** Trước giải phóng, N42 thuộc kiểm tra tại Q-2, còn phải thu 200.000 đồng theo nguồn đã duyệt nhưng chưa được xuất giao; N41 vẫn có kết quả LG-1 và BK-1 đã thu 300.000 đồng. Sau khi người có quyền đối chiếu, sửa chứng từ, kết thúc chặn và tính lại với vùng giao hiện hành, N42 có thể chuyển giao địa bàn; vẫn ở Q-2 cho đến khi xác nhận chuyển ô. Không chia lại 500.000 đồng cho hai kiện và không dùng ảnh nhãn cũ làm nguồn thắng hồ sơ được phép.

   - **Tiêu chí 1:** Cho trước N41 có POD/BK-1 và N42 chưa giao; khi nhận lại N42 tại H-M; thì chỉ ghi nhận trách nhiệm/vị trí N42, giữ nguyên kết quả N41, còn phải thu N42 là 200.000 đồng, không tái lập nghĩa vụ 500.000 đồng hay tự tạo lần giao mới.
   - **Tiêu chí 2:** Cho trước N42 có chặn COD còn hiệu lực; khi sự kiện ngoại tuyến cũ yêu cầu đưa vào tuyến giao đến sau; thì lưu kết quả xung đột/không áp dụng, không bỏ chặn, không ghi tăng tiền đã thu và không làm mất dấu vết sự kiện.
   - **Tiêu chí 3:** Cho trước người có quyền đã đối chiếu BK-1, POD và nghĩa vụ còn lại; khi phê duyệt chứng từ đúng 200.000 đồng và kết thúc chặn; thì lưu người/bằng chứng quyết định, tính lại luồng giao địa bàn bằng dữ liệu hiện hành, chưa tự xác nhận đặt ô hoặc bàn giao.
   - **Tiêu chí 4:** Cho trước lần giao mới được tạo hợp lệ cho N42 với phải thu 200.000 đồng; khi có xác nhận giao hợp lệ và chứng cứ thu được đối chiếu vào bảng kê mới; thì cập nhật kết quả lần giao và tiền thực thu đúng chứng cứ, không ghi lại 300.000 đồng của BK-1. Nếu thiếu chứng cứ thu thì chưa kết luận đã thu đủ, dù quét kiện đã hoàn tất.

</details>

## Câu hỏi tự kiểm tra

Dùng dữ kiện ban đầu ở mục 9.1 và riêng biến cố được chỉ định ở mục 9.3, không dùng giả định hoàn tất ở mục 9.4; các câu về biến cố được xét độc lập:

1. Lập danh sách ba luồng và đối chiếu với tổng kiện đã nhận. Có thể kết luận cả tám kiện đã bàn giao chưa?
2. Vì sao không được đưa K06 vào T-B dù đã biết điểm kế tiếp dự kiến là H-B?
3. Nếu nhân viên quét lại K03 để xác nhận đặt ô, có được tự coi đó là bản sao của sự kiện nhận tại cửa dỡ không?
4. Trong biến cố B, một sự kiện ngoại tuyến cũ tới sau lệnh giữ COD cần tác động thế nào tới luồng và bảng kê thu hộ?
5. Nếu bên chia tuyến chỉ xác nhận nhận K04, còn K05 vẫn ở khu chờ, trạng thái cấp nhóm “giao địa bàn” và trách nhiệm từng kiện phải thể hiện gì?
6. Cần những dữ kiện nào trước khi giải phóng K08 sang luồng đi tiếp?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Ba kiện đi tiếp, hai kiện giao địa bàn, ba kiện kiểm tra, tổng tám. Chưa đủ bằng chứng về vị trí thực tế và xác nhận nhận của công đoạn sau để kết luận đã bàn giao.
2. Lệnh chặn xuất còn hiệu lực có ưu tiên hơn tuyến dự kiến. Cần xử lý ngoại lệ, người có quyền giải phóng và quyết định mới hợp lệ.
3. Không. Xác nhận đặt ô là công đoạn khác với quét nhận. Cần đối chiếu loại sự kiện, phiên bản, vị trí và điều kiện chuyển; chỉ loại bản sao khi đủ căn cứ.
4. Lưu vết đến muộn/xung đột, không khôi phục quyền giao và không bỏ lệnh giữ. Sự kiện phân luồng không tự ghi tăng hoặc giảm tiền đã thu trên bảng kê COD. Điều chỉnh tiền phải theo nguồn, quyền và bằng chứng thu hộ riêng.
5. Cả hai có thể vẫn thuộc hướng giao địa bàn ban đầu, nhưng chỉ K04 có bằng chứng chuyển trách nhiệm sang bên nhận. K05 phải còn người giữ và vị trí riêng; không đóng toàn bộ nhóm như đã bàn giao hết.
6. Cần xác minh đúng mã kiện và quan hệ hồ sơ, giải quyết mâu thuẫn nhãn theo nguồn được phép, lưu bằng chứng/quyết định, kết thúc lệnh chặn và kiểm tra lại hành trình hiện hành. Biết H-C là đích dự kiến chưa đủ để giải phóng.

</details>

## Checklist nghiệm thu

- [ ] Mỗi kiện đã nhận được đối chiếu bằng mã duy nhất với bảng kê đúng phiên bản; thừa/thiếu có danh sách riêng, không chỉ chốt tổng.
- [ ] Phân biệt được đơn hàng, vận đơn, mã kiện và lần giao; tổng hợp không che kiện còn bị giữ.
- [ ] Một kiện tại một điểm/thời điểm chỉ có một luồng hiệu lực; lịch sử đổi luồng và phiên bản không bị xóa.
- [ ] Quy tắc kiểm tra lệnh giữ trước quyền xuất/giao, có mã lý do, người xử lý và điều kiện giải phóng được phép.
- [ ] Đã thử tình huống tuyến rõ nhưng hết chỗ; ô dự phòng cùng luồng không làm đổi trách nhiệm vùng giao hay điểm kế tiếp.
- [ ] Ô chỉ định, vị trí xác nhận và kết quả bàn giao là ba dữ liệu riêng, có liên kết đến chứng cứ tương ứng.
- [ ] Gửi lại cùng sự kiện không tăng số kiện; cùng mã sự kiện khác nội dung tạo xung đột; lần quét mới hợp lệ không bị loại theo mã kiện đơn thuần.
- [ ] Sự kiện đến muộn không ghi đè lệnh giữ mới; lưu được lý do không áp dụng và việc xác minh vị trí nếu cần.
- [ ] Ngoại tuyến hiển thị chờ gửi/chờ đối chiếu; quyền di chuyển và bên giữ tại khu chờ được nêu rõ, không báo bàn giao thành công giả.
- [ ] Bàn giao một phần giữ được danh sách bên nhận đã xác nhận và phần còn lại với vị trí, người giữ; nhóm kiểm tra có hồ sơ còn mở sau nhận nội bộ.
- [ ] Giao một phần/nhận lại được đối chiếu POD, lần giao và bảng kê COD; số phải thu, đã thu và còn phải thu không bị tự khôi phục hoặc chia đều.
- [ ] Đã thử giải phóng ngoại lệ bằng dữ liệu hiện hành: đổi luồng không tự đổi vị trí, không tự kết thúc bàn giao hoặc tạo kết quả giao hàng.

## Kết luận

Phân luồng sau dỡ tải là quyết định kiểm soát dòng hàng, không chỉ là chọn một ô trên sàn. Quyết định đáng tin cậy phải gắn với **đúng kiện, đúng trách nhiệm tiếp nhận, đúng điều kiện được đi, đúng phiên bản quy tắc và bằng chứng vị trí**.

Khi phân tích, luôn kiểm tra ba khoảng cách: giữa luồng dự kiến và luồng được phép; giữa quyết định trên hệ thống và vị trí kiện thực tế; giữa chuẩn bị bàn giao và bên nhận đã xác nhận. Làm rõ ba khoảng cách này giúp phát hiện hàng chờ vô chủ, tránh cập nhật sai sau đồng bộ và giữ được trách nhiệm khi chỉ một phần hàng hoặc tiền thu hộ đã được xử lý.

## Tài liệu tham khảo

1. [GS1 — EPCIS and Core Business Vocabulary (CBV)](https://www.gs1.org/standards/epcis)
   Tra cứu mô hình sự kiện theo đối tượng, thời điểm, địa điểm và ngữ cảnh nghiệp vụ; dùng khi xác định dữ liệu quét nhận, đặt ô và chuyển công đoạn để truy lại từng kiện.
2. [GS1 — Global Traceability Standard, tại cổng tiêu chuẩn GS1](https://www.gs1.org/standards)
   Tra theo tên tài liệu và các nội dung Critical Tracking Events/Key Data Elements để kiểm tra dữ liệu nhận dạng, bằng chứng và trách nhiệm cần nối qua các lần bàn giao trong phân luồng.
3. [GS1 — GS1 Logistic Label Guideline, tại cổng tiêu chuẩn GS1](https://www.gs1.org/standards)
   Tra theo tên tài liệu, phần SSCC và nhãn đơn vị logistics để phân tích nhận dạng vật lý và quét đối chiếu; không mặc định SSCC, mã vận đơn và mã đơn hàng là một mã.

Các liên kết tới cổng tiêu chuẩn ở mục 2–3 là điểm tra cứu theo tên tài liệu, không khẳng định một đường dẫn phiên bản cụ thể. Các chuẩn giúp thiết kế nhận dạng và truy vết; thứ tự ưu tiên phân luồng, quyền giải phóng và chính sách COD trong bài là thiết kế minh họa cần thống nhất với doanh nghiệp, không phải yêu cầu do GS1 áp đặt.
