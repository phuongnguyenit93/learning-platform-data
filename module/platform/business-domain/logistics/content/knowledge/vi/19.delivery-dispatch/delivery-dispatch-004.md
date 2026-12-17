# Tổ chức giao bằng đội nội bộ hoặc giao cho đối tác chặng cuối

> **Trọng tâm bài học:** Chọn đội nội bộ hay đối tác chặng cuối phải đồng thời xác định bên nhận việc, bên giữ từng kiện và bên giữ tiền COD. **Nguyên tắc cốt lõi:** Chỉ chuyển quyền giữ hàng theo bàn giao được xác nhận, chỉ công nhận kết quả giao trong phạm vi POD chứng minh và không dùng trạng thái giao hàng để thay cho đối soát tiền.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Xác định khi nào nên giao bằng đội nội bộ, giao cho đối tác chặng cuối hoặc kết hợp hai mô hình.
- Phân định quyền điều phối, đơn vị thực hiện, quyền giữ hàng và trách nhiệm thu hộ ở từng điểm bàn giao.
- Mô tả luồng nghiệp vụ từ chọn nguồn lực đến giao hàng, xử lý thất bại, hoàn hàng và đối soát.
- Đặt quy tắc chuyển trạng thái và tiêu chí nghiệm thu dựa trên nhật ký quét mã, bằng chứng giao hàng và bảng kê COD.

Bài học tập trung vào hàng hóa thông thường trong một mạng lưới giao nhận hợp pháp. Các ngưỡng năng suất, thời gian và đơn giá dưới đây là dữ liệu minh họa, không phải định mức chung cho thị trường.

## 1. Chọn ai đi giao là chọn một mô hình chịu trách nhiệm

Sau khi hàng được phân loại tại điểm phát, điều phối cần biến nhu cầu giao thành công việc có người nhận, có năng lực thực hiện và có bằng chứng kết thúc. Có ba cách tổ chức thường gặp:

| Mô hình | Cách thực hiện | Điểm cần kiểm soát |
|---|---|---|
| Đội nội bộ | Đơn vị logistics trực tiếp quản lý nhân sự giao hàng, phân tuyến và giám sát công việc | Ca làm, tải tuyến, tiền COD, bàn giao hàng và thiết bị, hàng tồn cuối ca |
| Đối tác chặng cuối | Đơn vị logistics chuyển công việc giao cho một đơn vị cung cấp dịch vụ khác | Phạm vi dịch vụ, đối tác nhận việc, bàn giao thực tế, chất lượng sự kiện và đối soát |
| Kết hợp | Đội nội bộ phụ trách một phần địa bàn hoặc sản lượng; đối tác nhận phần còn lại theo quy tắc | Ranh giới phân công, thời điểm chuyển nguồn lực và ngăn hai bên cùng đi giao |

Đối tác có thể nhận hàng tại điểm phát hoặc nhận tại một điểm trung chuyển đã thỏa thuận. Việc có nhiều trạm hoặc có bên giao phụ không tự làm thay đổi đầu mối chịu trách nhiệm đã thống nhất. Nếu cho phép giao tiếp cho bên khác, cần quy định rõ khả năng truy vết, nghĩa vụ cung cấp bằng chứng và cách xử lý sự cố.

**Không đồng nhất việc thuê giao với việc chuyển hết trách nhiệm cho đối tác.** Đơn vị ký cam kết dịch vụ với khách hàng vẫn phải có đầu mối tiếp nhận khiếu nại, theo dõi hoàn thành và thực hiện nghĩa vụ theo thỏa thuận của mình. Phân bổ bồi thường, giới hạn trách nhiệm và quyền thuê lại cần được xác lập trong hợp đồng phù hợp; hệ thống vận hành không tự quyết định các nghĩa vụ đó chỉ bằng một trạng thái.

### Bốn câu hỏi phải trả lời riêng

1. **Ai có quyền điều phối?** Ai được giao việc, thay người, đổi đối tác hoặc thu hồi công việc?
2. **Ai đang thực hiện?** Đội hoặc đối tác nào đang chịu trách nhiệm tổ chức lần giao hiện tại?
3. **Ai đang giữ hàng?** Hàng đã được bên nào nhận thực tế, ở đâu, có chênh lệch gì?
4. **Ai đang giữ tiền?** Tiền COD đã thu hay chưa, do ai giữ, đã nộp và đối soát đến đâu?

Ví dụ: đối tác đã chấp nhận danh sách giao nhưng chưa đến nhận hàng. Khi đó bên thực hiện dự kiến là đối tác, còn quyền giữ hàng vẫn thuộc điểm phát. Nếu hệ thống lập tức ghi “đã bàn giao đối tác”, điểm phát sẽ mất hàng trên sổ trong khi hàng vẫn nằm tại kho.

## 2. Giữ đúng đơn vị nghiệp vụ trước khi chia việc

Một sai lầm phổ biến là gọi mọi đối tượng là “đơn”. Khi tổ chức nhiều bên giao hàng, sự nhập nhằng này dễ gây giao trùng, giao thiếu hoặc thu sai tiền.

| Đối tượng | Ý nghĩa trong bài học | Ví dụ |
|---|---|---|
| Đơn hàng | Nhu cầu mua bán hoặc yêu cầu dịch vụ từ khách hàng | Đơn ĐH-2401 gồm ba sản phẩm |
| Kiện hàng | Đơn vị vật lý được đóng gói, gắn mã để kiểm đếm và bàn giao | K-01 và K-02 thuộc cùng một lô gửi |
| Vận đơn | Hồ sơ quản lý một yêu cầu vận chuyển; liên kết hàng, địa chỉ, dịch vụ và nghĩa vụ liên quan | VĐ-801 liên kết K-01, K-02 |
| Lần giao | Một lượt thực hiện giao hàng cụ thể theo quy tắc xác định trước | LG-01 thất bại; LG-02 giao lại |
| Phân công | Quyết định giao công việc cho một người hoặc đối tác, có phiên bản và hiệu lực | PC-801 phiên bản 2 giao cho đối tác P |
| Bảng kê bàn giao | Danh sách đối tượng vật lý hai bên phải kiểm đếm, xác nhận khi chuyển quyền giữ hàng | BK-510 liệt kê từng mã kiện |

Một đơn hàng có thể tách thành nhiều vận đơn; một vận đơn có thể gồm nhiều kiện và có nhiều lần giao. Quan hệ cụ thể phải được xác định theo mô hình của doanh nghiệp, không suy ra rằng “một mã vận đơn luôn bằng một kiện”.

Một vận đơn có thể đi qua đội nội bộ rồi chuyển sang đối tác, nhưng lịch sử các lần giao trước vẫn được giữ lại. Việc đổi bên thực hiện không phải lý do để xóa số lần giao thất bại hoặc tạo vận đơn mới một cách tùy tiện.

### Giao một phần cần được định nghĩa ở hai tầng

- **Giao một phần số kiện:** người nhận đã nhận K-01 nhưng K-02 còn trên tuyến hoặc cần giao lại.
- **Giao một phần hàng trong kiện:** cần quy trình mở kiện, kiểm đếm, chấp thuận và xác định lại nghĩa vụ thu tiền riêng. Không thể suy ra từ việc quét một mã kiện.

Không phải dịch vụ nào cũng cho phép giao một phần. Nếu không cho phép, điều phối không được tách một nhóm kiện bắt buộc đi cùng chỉ để lấp đầy tuyến. Nếu cho phép, phải biết phần nào được giao, phần nào còn lại, tiền phải thu tương ứng và bằng chứng cho từng phần.

## 3. Thiết kế quy tắc chọn đội nội bộ hay đối tác

### 3.1. Lọc điều kiện bắt buộc trước, tối ưu sau

Không nên chỉ so giá cước thấp nhất. Trước tiên cần loại các phương án không đủ điều kiện thực hiện:

| Nhóm điều kiện | Câu hỏi nghiệp vụ cần chốt |
|---|---|
| Địa bàn và khả năng tiếp cận | Có phục vụ đúng khu vực, địa chỉ và loại điểm giao không? |
| Đặc tính hàng | Có chấp nhận kích thước, khối lượng, số kiện và yêu cầu bảo quản thông thường của lô hàng không? |
| Dịch vụ | Có đáp ứng cửa sổ giao, kiểm đếm, giao một phần hoặc yêu cầu chứng từ đã cam kết không? |
| COD | Có hỗ trợ phương thức thu, giới hạn số tiền đang giữ và chu kỳ nộp tiền cần thiết không? |
| Năng lực | Còn đủ người, thời gian, tải trọng, thể tích và khả năng hoàn tất công việc trong ca không? |
| Bàn giao | Có thể nhận đủ kiện trước hạn tiếp nhận và còn thời gian thực hiện sau khi nhận không? |
| Bằng chứng | Có cung cấp sự kiện, mã kiện, mã lần giao, lý do thất bại và POD theo yêu cầu không? |
| Hàng chưa giao được | Có quy trình lưu giữ, giao lại, chuyển lại điểm phát hoặc hoàn hàng đã được thống nhất không? |

Một phương án rẻ nhưng không cung cấp bằng chứng giao theo kiện không đáp ứng được dịch vụ cần kiểm soát giao một phần theo kiện. Khi đó đây là phương án **không đủ điều kiện**, không chỉ là một điểm trừ về chất lượng.

### 3.2. Đánh giá chi phí cùng chất lượng và khả năng kiểm soát

Sau khi lọc điều kiện bắt buộc, có thể so sánh:

- Chi phí tăng thêm để nhận lô hàng, gồm giao, lấy hàng, giao lại, chuyển hoàn và phụ phí có điều kiện.
- Mật độ điểm giao, quãng đường và thời gian phục vụ tại điểm.
- Tỷ lệ hoàn thành đúng cam kết của nhóm địa bàn, loại hàng và dịch vụ tương đương.
- Khả năng theo dõi hàng tồn, xử lý ngoại lệ và hỗ trợ người nhận.
- Thời gian tiền COD bị giữ, mức phơi nhiễm tiền đang thu hộ và công sức đối soát.
- Độ tin cậy của bằng chứng, không chỉ tốc độ cập nhật trạng thái.

Khi quyết định cho một ca, chi phí cần so thường là **chi phí có thể thay đổi do quyết định đó**. Khi quyết định quy mô đội nội bộ dài hạn, phải xét cả nhân sự, phương tiện, thời gian nhàn rỗi và các chi phí nền khác. Trộn hai góc nhìn dễ làm đội nội bộ lúc nào cũng có vẻ miễn phí hoặc lúc nào cũng đắt hơn.

Mô hình kết hợp có thể được thiết kế theo các hướng:

- Nội bộ giữ các tuyến mật độ cao; đối tác phục vụ vùng thưa hoặc vùng chưa có đội.
- Nội bộ giữ nhóm dịch vụ cần kiểm soát chặt; đối tác nhận nhóm hàng chuẩn hóa.
- Đối tác nhận phần vượt tải theo hạn chốt trước, thay vì chờ nội bộ giao thất bại mới chuyển.
- Hai bên dự phòng cho nhau nhưng phải hoàn tất thu hồi phân công và xác nhận quyền giữ hàng trước khi chuyển việc.

Không có mô hình nào mặc định tốt hơn. Quyết định đúng là phương án đáp ứng điều kiện dịch vụ và có tổng tác động vận hành chấp nhận được.

### 3.3. Ví dụ chọn nguồn lực cho một ca

Giả sử điểm phát có 92 vận đơn, 108 kiện đủ điều kiện xuất giao. Tất cả là dịch vụ giao nguyên vận đơn, nên các kiện của cùng vận đơn phải đi cùng một bên trong ca này.

| Nhóm nhu cầu | Vận đơn | Kiện | Điều kiện và năng lực khả dụng |
|---|---:|---:|---|
| Tuyến lõi | 60 | 68 | Đội nội bộ đã được xác nhận đủ người, thời gian và tải cho đúng nhóm này |
| Tuyến ngoài | 20 | 24 | Đối tác P phục vụ được; đội nội bộ không còn đủ thời gian chạy thêm tuyến |
| Giao theo khung hẹn | 12 | 16 | Đối tác Q hỗ trợ khung hẹn; P không hỗ trợ |
| **Tổng** | **92** | **108** | |

Phương án ban đầu là nội bộ nhận 60 vận đơn, P nhận 20 và Q nhận 12. Đây chưa phải kết luận “đã xuất giao”: cần P, Q xác nhận nhận việc và thực hiện bàn giao đúng số kiện.

Nếu Q chỉ nhận được 10 vận đơn gồm 13 kiện, còn 2 vận đơn gồm 3 kiện chưa có nguồn lực phù hợp. Không được tự đưa 2 vận đơn này sang P vì P không hỗ trợ khung hẹn. Điều phối cần tìm năng lực đáp ứng khác hoặc mở ngoại lệ xử lý cam kết theo thẩm quyền. Hai vận đơn chưa phân công vẫn phải hiện trong danh sách tồn, không biến mất khỏi báo cáo vì phần lớn ca đã được giao việc.

Các con số vận đơn và kiện trong bảng không thay thế kiểm tra khối lượng, thể tích hoặc thời gian phục vụ. Năng lực của tuyến lõi được giả định là đã kiểm tra theo các chiều đó.

## 4. Luồng nghiệp vụ chung và hai nhánh thực hiện

### 4.1. Luồng chung

```mermaid
flowchart TD
    A["Chốt hàng đủ điều kiện xuất giao"] --> B["Kiểm tra địa chỉ, dịch vụ, số kiện, COD và hạn giao"]
    B --> C{"Nguồn lực đủ điều kiện và năng lực?"}
    C -->|Nội bộ| D["Phân công đội nội bộ"]
    C -->|Đối tác| E["Đề nghị đối tác nhận việc"]
    C -->|Chưa có| X["Giữ danh sách chưa phân công và xử lý cam kết"]
    D --> F["Bên thực hiện chấp nhận công việc"]
    E --> F
    E -->|Từ chối| X
    F --> G["Kiểm đếm, chốt bàn giao thực tế theo mã kiện"]
    G --> H["Thực hiện từng lần giao và ghi POD"]
    H --> I{"Kết quả đã đủ bằng chứng?"}
    I -->|Đủ| J["Ghi nhận đúng phạm vi giao được"]
    I -->|Thiếu hoặc mâu thuẫn| K["Mở ngoại lệ, xác minh hàng và kết quả"]
    J --> L["Bàn giao hàng tồn, nộp tiền, đối soát phí và COD"]
    K --> L
```

Không phải mọi bước đều do cùng một người thực hiện. Điều quan trọng là mỗi bước có đầu vào đủ điều kiện, người có quyền quyết định và bằng chứng xác nhận đầu ra.

### 4.2. Nhánh đội nội bộ

1. Điều phối chốt danh sách đủ điều kiện, phân tuyến và giao việc cho nhân viên trong ca.
2. Nhân viên kiểm tra danh sách nhận, năng lực mang hàng và nghĩa vụ COD đang giữ. Các giới hạn là quy định vận hành của doanh nghiệp, cần được cấu hình rõ.
3. Điểm phát và nhân viên quét đối chiếu từng kiện; lập biên bản cho thiếu, thừa hoặc hư hỏng phát hiện tại bàn giao.
4. Khi nhận hàng được xác nhận, quyền giữ hàng chuyển từ điểm phát sang nhân viên hoặc nhóm chịu trách nhiệm được chỉ định.
5. Nhân viên thực hiện lần giao, ghi kết quả theo kiện và thu đúng khoản được phép thu.
6. Cuối ca hoặc theo đợt, nhân viên nộp tiền, trả hàng chưa giao được và xác nhận các chênh lệch. Công việc chưa xong tiếp tục nằm trong danh sách cần xử lý, không được đóng chỉ vì ca đã kết thúc.

Đội nội bộ dễ điều chỉnh tuyến hơn nhưng vẫn cần kiểm soát bàn giao. Quan hệ cùng công ty không thay thế được bằng chứng ai đang giữ kiện nào hoặc đã nộp bao nhiêu tiền.

### 4.3. Nhánh đối tác chặng cuối

1. Gửi đề nghị giao việc trong phạm vi dữ liệu cần thiết và phiên bản phân công xác định.
2. Nhận kết quả chấp nhận, từ chối hoặc chấp nhận một phần; làm rõ đơn vị nào được phép chấp nhận một phần: vận đơn hay kiện.
3. Lập bảng kê hàng thực tế được chuẩn bị bàn giao, không mặc định bằng toàn bộ danh sách đã đề nghị.
4. Hai bên quét đối chiếu và xác nhận kiện được nhận, kiện bị từ chối cùng nguyên nhân. Bảng kê chốt phản ánh thực nhận và liên kết các chênh lệch chưa giải quyết.
5. Đối tác thực hiện giao; gửi sự kiện, POD và dữ liệu thu hộ theo thỏa thuận.
6. Đơn vị logistics đối chiếu kết quả, xử lý sự kiện thiếu hoặc mâu thuẫn, tổ chức giao lại hoặc nhận hoàn.
7. Đối soát phí, tiền COD và hàng hoàn trên các sổ liên quan, không lấy một trạng thái chung thay cho tất cả.

**Đối tác nhận việc không đồng nghĩa đối tác đã nhận hàng.** Phản hồi kỹ thuật rằng hệ thống đã nhận yêu cầu cũng không đồng nghĩa đối tác đã chấp nhận dịch vụ. Cần có trạng thái và mốc thời gian riêng cho cả ba việc này.

### 4.4. Điểm bàn giao cần ghi gì?

Bảng kê và xác nhận bàn giao cần liên kết được:

- Mã bảng kê, phiên bản, địa điểm, bên giao, bên nhận và người xác nhận.
- Từng mã kiện, vận đơn liên quan, tình trạng bao gói, số lượng thực nhận.
- Thời điểm xảy ra bàn giao và thời điểm hệ thống nhận dữ liệu.
- Chênh lệch thiếu, thừa, hư hỏng hoặc nhầm tuyến cùng cách xử lý.
- Phân công hiện hành và mã đối chiếu của đối tác nếu có.

Một mã bảng kê không nên chỉ là tổng “100 kiện”. Nếu một kiện thất lạc, phải truy ngược được kiện đó có nằm trong bản chốt hai bên xác nhận hay không. Chữ ký tổng trên một danh sách sai không thay thế được quy trình giải quyết chênh lệch.

## 5. Phân công, trạng thái và quyền chuyển việc

### 5.1. Đừng dồn mọi thứ vào một cột trạng thái

| Trục theo dõi | Ví dụ trạng thái hoặc dữ liệu |
|---|---|
| Phân công | Chưa phân công, chờ chấp nhận, đã chấp nhận, đã thu hồi |
| Quyền giữ hàng | Tại điểm phát, nhân viên nội bộ đang giữ, đối tác đang giữ, đang xác minh bàn giao |
| Thực hiện giao | Chưa xuất giao, đang thực hiện lần giao, giao một phần, giao đủ, chờ quyết định sau thất bại |
| Tiền thu hộ | Chưa thu, đã thu, đã nộp một phần, đã nộp đủ, chênh lệch đang xử lý |
| Đối soát dịch vụ | Chưa đối soát, đang tranh chấp, đã chốt phí |

Một vận đơn có thể “giao đủ” nhưng “COD chưa nộp”. Một phân công có thể “đã thu hồi” nhưng hàng vẫn đang ở đối tác chờ bàn giao trả. Các trạng thái này không mâu thuẫn nếu chúng mô tả những trục khác nhau.

### 5.2. Các quy tắc chuyển trạng thái cốt lõi

| Mã | Quy tắc nghiệp vụ | Bằng chứng cần thiết |
|---|---|---|
| R01 | Một phạm vi công việc không có hai phân công đang có hiệu lực đồng thời | Lịch sử phân công theo vận đơn hoặc theo tập kiện được phép tách |
| R02 | Chấp nhận công việc không tự chuyển quyền giữ hàng | Phản hồi chấp nhận tách biệt với xác nhận bàn giao thực tế |
| R03 | Chỉ chuyển quyền giữ những kiện đã được hai bên xác nhận nhận | Bảng kê chốt, quét mã và hồ sơ chênh lệch |
| R04 | Một lần quét không đủ chứng minh đã giao thành công | Kết quả lần giao và POD đạt yêu cầu cho phạm vi đã nhận |
| R05 | Vận đơn nhiều kiện chỉ được giao đủ khi toàn bộ kiện bắt buộc đã có kết quả hợp lệ | Danh sách kiện kỳ vọng và kết quả từng kiện |
| R06 | Đổi bên thực hiện không xóa lịch sử và nghĩa vụ của bên cũ | Phiên bản phân công, các lần giao, lịch sử hàng và tiền |
| R07 | Giao thất bại không tự động trở thành hoàn về người gửi | Lý do thất bại, chính sách giao lại, chỉ thị xử lý và bàn giao hoàn |
| R08 | Giao hàng thành công không tự chốt COD hoặc phí dịch vụ | Bảng kê thu hộ, nộp tiền, đối soát và chứng từ tương ứng |
| R09 | Cập nhật hiệu chỉnh không được xóa âm thầm bằng chứng cũ | Hồ sơ điều chỉnh, lý do, người có quyền duyệt và liên kết dữ liệu trước/sau |

Trường hợp cho phép chia kiện của cùng vận đơn cho nhiều bên, R01 được áp dụng trên **tập kiện không giao nhau** và phạm vi công việc đã định nghĩa. Cần một đầu mối điều phối chung và quy tắc thu tiền tránh thu lặp. Nếu chưa thiết kế được hai điều này, lựa chọn an toàn về vận hành là không cho chia phân công theo kiện.

### 5.3. Đổi từ nội bộ sang đối tác hoặc đổi giữa hai đối tác

Không nên cho phép nút “đổi đối tác” chỉ sửa tên đơn vị. Quy trình cần phân biệt:

- **Chưa bàn giao thực tế:** thu hồi phân công cũ, xác nhận bên cũ không còn thực hiện, sau đó phát hành phân công mới. Nếu chưa xác nhận thu hồi, giữ công việc ở trạng thái chờ xử lý, không coi đã chuyển thành công.
- **Đã bàn giao thực tế:** phải có điểm chuyển quyền giữ hàng. Có thể nhận về điểm phát rồi giao bên mới, hoặc bàn giao trực tiếp nếu quy trình cho phép và có đủ xác nhận.
- **Đang có lần giao chưa rõ kết quả:** xác minh hàng và kết quả trước khi phát hành việc mới, tránh hai bên cùng giao hoặc cùng thu tiền.

Yêu cầu thu hồi cần có mốc hiệu lực. Sự kiện gửi muộn từ bên cũ phải được đối chiếu với thời điểm thực tế xảy ra và hồ sơ thu hồi. Không mặc định mọi sự kiện đến sau đều sai, cũng không tự chấp nhận tất cả vì chúng có thời gian khai báo sớm hơn.

## 6. Dữ liệu tối thiểu để vận hành được cả hai mô hình

### 6.1. Hồ sơ giao việc

| Nhóm dữ liệu | Nội dung và mục đích |
|---|---|
| Định danh | Mã vận đơn, mã kiện, mã phân công, phiên bản, mã lần giao và mã tương ứng của đối tác |
| Phạm vi giao | Danh sách kiện phải đi cùng, địa chỉ, thông tin liên hệ cần thiết, cửa sổ nhận và chỉ dẫn được phép cung cấp |
| Điều kiện dịch vụ | Có được giao một phần không, cần chứng từ gì, lý do được từ chối, điều kiện giao lại và hoàn |
| COD | Số tiền dự kiến phải thu, đồng tiền, phạm vi phân bổ, phương thức được phép và phiên bản nghĩa vụ thu |
| Vận hành | Điểm nhận, hạn nhận, hạn giao, kích thước hoặc tải cần thiết và đầu mối xử lý ngoại lệ |

Chỉ cung cấp thông tin cá nhân cần thiết cho phần việc được giao. Không cần đưa toàn bộ lịch sử mua sắm hoặc dữ liệu không liên quan cho tài xế hay đối tác. Quyền xem, tải xuống và thời gian lưu bằng chứng cũng cần được xác định theo chính sách áp dụng.

### 6.2. Nhật ký sự kiện

Một sự kiện hữu ích cần trả lời được: **ai làm gì, với đối tượng nào, ở đâu, khi nào và dựa trên bằng chứng nào**. Các trường thường cần:

- Mã sự kiện ổn định từ nguồn gửi và tên nguồn.
- Loại sự kiện, mã kiện hoặc phạm vi vận đơn được tác động.
- Mã phân công, phiên bản và mã lần giao liên quan.
- Thời điểm nghiệp vụ thực sự xảy ra và thời điểm hệ thống nhận sự kiện.
- Người hoặc đơn vị thực hiện, điểm bàn giao nếu có.
- Kết quả, mã lý do, số tiền cùng đồng tiền khi có giao dịch thu hộ.
- Liên kết POD, bảng kê hoặc hồ sơ ngoại lệ cần đối chiếu.

Không ghép vận đơn bằng số điện thoại hoặc địa chỉ khi đã có định danh rõ ràng. Hai vận đơn có thể cùng người nhận, cùng địa chỉ và cùng số tiền.

### 6.3. Bằng chứng giao hàng không chỉ là một tấm ảnh

POD có thể gồm xác nhận của người nhận, mã xác nhận, thông tin kiểm đếm, chữ ký hoặc ảnh theo dịch vụ đã thống nhất. Cần biết POD chứng minh **kiện nào, trong lần giao nào, do ai thực hiện và kết quả gì**.

Ảnh để trước cửa không tự chứng minh người nhận đã chấp thuận nếu dịch vụ yêu cầu giao trực tiếp. Vị trí hoặc thời gian từ thiết bị chỉ là yếu tố hỗ trợ, không thay thế toàn bộ bộ bằng chứng. Việc ghi nhận người nhận thay, giao tại điểm được ủy quyền hoặc không có chữ ký cần có quy tắc rõ ngay từ khi thiết kế dịch vụ.

## 7. Xử lý những ca dễ gây lệch hàng và lệch tiền

### 7.1. Giao một phần của vận đơn nhiều kiện

Giả sử VĐ-801 gồm K-01, K-02; tổng COD là 1.200.000 đồng. Dịch vụ cho phép giao riêng từng kiện và có phân bổ được phê duyệt: K-01 là 700.000 đồng, K-02 là 500.000 đồng. Phân bổ này là dữ kiện đã thỏa thuận, không được tự chia đều hoặc tính theo cân nặng.

| Sự kiện | Kết quả hàng hóa | Kết quả COD |
|---|---|---|
| LG-01 giao K-01, người nhận xác nhận; K-02 chưa được nhận | K-01 đã giao; K-02 còn do bên giao giữ; vận đơn giao một phần | Thu 700.000 đồng nếu bằng chứng thu hợp lệ; còn 500.000 đồng chưa thu |
| Bên giao nộp lại 700.000 đồng, được đối chiếu đủ | Không thay đổi trạng thái K-02 | Khoản thu 700.000 đồng đã nộp; không kết luận toàn vận đơn đã tất toán |
| LG-02 giao K-02, thu thêm 500.000 đồng và có POD hợp lệ | Vận đơn đủ điều kiện giao đủ | Tổng đã thu 1.200.000 đồng; vẫn phải kiểm tra nộp tiền đợt hai |

Nếu không có quy tắc phân bổ COD cho phần được nhận, nhân viên không được tự giảm tiền tại cửa. Cần xác nhận nghĩa vụ thu mới theo thẩm quyền trước khi thực hiện giao một phần. Nếu khách không nhận phần còn lại, luồng hoàn cho phần đó và điều chỉnh nghĩa vụ thu phải được xử lý riêng, có lịch sử, không sửa ngược kết quả phần đã giao.

### 7.2. Quét trùng hoặc gửi lại cùng kết quả

Mất phản hồi khiến ứng dụng có thể gửi lại sự kiện đã gửi. Hệ thống cần bảo đảm một sự kiện được gửi nhiều lần không tạo nhiều bàn giao, nhiều lần giao hoặc nhiều khoản thu.

- Trùng mã sự kiện trong cùng nguồn và cùng nội dung: giữ dấu vết gửi lại nếu cần, nhưng chỉ áp dụng nghiệp vụ một lần.
- Cùng mã sự kiện nhưng khác nội dung: đưa vào ngoại lệ xung đột, không âm thầm ghi đè.
- Khác mã nhưng có cùng kiện, phân công, lần giao và kết quả: kiểm tra trùng về nghiệp vụ; không kết luận chỉ vì hai lần gửi cách nhau ngắn.
- Hai lần quét cùng kiện có thể là hai bước hợp lệ khác nhau, như nhận vào điểm phát rồi xuất giao. Không được loại trùng chỉ theo mã kiện.

Với COD, ngoài kiểm soát trùng sự kiện còn cần mã giao dịch thu riêng. “POD gửi lại” không phải một lần thu tiền mới.

### 7.3. Sự kiện đến sai thứ tự

Đối tác gửi “đã giao” trước khi hệ thống nhận được sự kiện “đã nhận hàng”. Có thể do mạng chậm hoặc gửi theo lô, nhưng cũng có thể là sai phân công hoặc nhầm mã.

Cách xử lý nghiệp vụ:

1. Giữ nguyên sự kiện gốc và đánh dấu thiếu chuỗi bằng chứng.
2. Đối chiếu bảng kê bàn giao, phân công hiện hành, mã kiện và POD.
3. Nếu có bằng chứng bàn giao hợp lệ nhưng thông báo bị chậm, bổ sung liên kết và tính lại trạng thái theo trình tự nghiệp vụ hợp lệ.
4. Nếu chưa đủ bằng chứng, hiển thị kết quả đang xác minh; không tự xác nhận giao đủ hoặc chốt tiền.
5. Ghi nhận nguyên nhân để phân biệt chậm dữ liệu với sai vận hành.

Sự kiện “đang giao” đến sau “đã giao” không được kéo trạng thái kiện đã giao hợp lệ về đang giao. Tuy vậy, vẫn phải lưu sự kiện để tra cứu. Thời điểm nhận dữ liệu không phải thứ tự vận hành duy nhất, còn thời gian từ thiết bị cũng cần được kiểm tra nếu bất thường.

### 7.4. Mất kết nối khi nhân viên đang giao

Nếu cho phép làm việc ngoại tuyến, ứng dụng cần giữ định danh sự kiện ổn định, lần giao và bằng chứng để gửi lại. Trên góc độ nghiệp vụ, cần chốt:

- Danh sách nào được phép tiếp tục giao khi không có mạng và trong bao lâu.
- Có cho thu COD không; giới hạn tiền đang giữ được kiểm soát bằng cách nào.
- Xử lý ra sao nếu nghĩa vụ thu hoặc phân công đã thay đổi trong khi thiết bị chưa nhận được thông tin.
- Thời hạn phải đồng bộ, đầu mối xác minh và tình trạng hiển thị cho điều phối.

Trong thời gian chưa đồng bộ, điều phối có thể thấy “chưa có kết quả mới nhất”, không nên coi là chắc chắn chưa giao. Không tự chuyển công việc sang một bên khác chỉ vì thiếu tín hiệu trực tuyến. Khi dữ liệu về, kiểm tra mốc hiệu lực của phân công và thay đổi COD; trường hợp xung đột cần xác minh trước khi chốt.

### 7.5. Thất bại, giao lại và hoàn hàng

Lý do thất bại phải đủ cụ thể để quyết định bước tiếp theo. “Khách không nghe máy”, “sai địa chỉ”, “người nhận hẹn lại”, “từ chối nhận” và “thiếu kiện” không có cùng hướng xử lý.

- Thất bại của một lần giao được ghi trên lần giao đó, không xóa khi giao lại.
- Một cuộc liên hệ không mặc định được tính là một lần giao hợp lệ. Phải chốt tiêu chí tính lần giao và bằng chứng tương ứng.
- Chính sách giao lại cần xác định số lần, thời gian lưu, điều kiện đổi địa chỉ và ai được phê duyệt.
- Quyết định hoàn và việc đã nhận hàng hoàn là hai mốc khác nhau.
- Khi đối tác trả hàng, kiểm đếm từng kiện và tình trạng hàng trước khi chuyển quyền giữ về điểm phát.

Ghi “đã hoàn” trong khi đối tác mới yêu cầu hoàn sẽ làm sai tồn kho, quyền giữ hàng và thời gian chịu trách nhiệm.

### 7.6. Lệch tiền COD

Cần theo dõi ít nhất bốn đại lượng: **phải thu đã được phê duyệt, thực thu có bằng chứng, đã nộp/đã nhận vào tài khoản được chỉ định, và số còn phải giải trình hoặc nộp**.

Ví dụ: tổng COD hợp lệ thực thu trong một bảng kê là 5.400.000 đồng; số tiền được xác nhận đã nhận là 5.200.000 đồng. Khoản chênh lệch là 200.000 đồng, cần truy về giao dịch và bên đang giữ tiền. Không tự sửa doanh thu thu hộ hoặc giảm nghĩa vụ xuống 5.200.000 đồng để bảng kê “khớp”.

Nếu đối tác được phép bù trừ 200.000 đồng phí dịch vụ theo thỏa thuận, phải có khoản phí được duyệt và dòng bù trừ riêng. Khi đủ chứng từ, bảng kê có thể đối chiếu 5.200.000 đồng tiền chuyển cộng 200.000 đồng phí được bù trừ với 5.400.000 đồng đã thu. Không mặc định mọi thiếu tiền đều là phí.

Tiền chuyển khoản của người nhận chỉ được đánh dấu đã nhận theo nguồn xác nhận đã quy định. Một ảnh chụp màn hình do người giao tải lên không mặc định bằng một khoản tiền đã vào tài khoản.

## 8. Phân vai và xử lý ngoại lệ

| Công việc | Đầu mối vận hành | Kiểm soát cần có |
|---|---|---|
| Chọn nguồn lực, phát hành và thu hồi phân công | Điều phối | Phân công duy nhất, năng lực và phạm vi dịch vụ phù hợp |
| Chuẩn bị, kiểm đếm và xuất hàng | Điểm phát | Đúng kiện, đúng bảng kê, phát hiện chênh lệch trước bàn giao |
| Nhận giữ hàng, giao và thu hộ | Nhân viên nội bộ hoặc đầu mối đối tác | Chuỗi quyền giữ hàng, kết quả lần giao và bằng chứng thu |
| Xác minh POD, xử lý yêu cầu người nhận | Bộ phận vận hành hoặc chăm sóc khách hàng được phân quyền | Không cam kết giao lại khi chưa có hàng hoặc nguồn lực |
| Đối soát COD, nhận tiền và xử lý lệch | Bộ phận tài chính/đối soát theo mô hình doanh nghiệp | Đối chiếu từng giao dịch, bảng kê và chứng từ nộp |
| Phê duyệt điều chỉnh ngoại lệ | Vai trò được ủy quyền tương ứng | Lý do, phạm vi tác động, dữ liệu trước/sau và lịch sử duyệt |

Tên phòng ban có thể khác, nhưng không nên để cùng một thao tác vừa sửa nghĩa vụ thu, vừa xác nhận đã thu và tự duyệt chênh lệch mà không có kiểm soát phù hợp.

Một ngoại lệ cần có mã hồ sơ, đối tượng bị ảnh hưởng, bằng chứng, người xử lý, hạn xử lý và hành động tạm thời. Ví dụ: “POD thiếu cho K-02; giữ trạng thái đang xác minh; đầu mối P bổ sung bằng chứng; chưa chốt phí giao thành công cho phần đang tranh chấp”. Chỉ ghi “đang xử lý” mà không có người nhận việc sẽ tạo tồn đọng giữa các đơn vị.

## 9. Chỉ số theo dõi phải so sánh được

| Chỉ số | Cách hiểu cần thống nhất |
|---|---|
| Hoàn thành đúng cam kết | Số vận đơn hoàn thành trong hạn trên tập vận đơn đến hạn; nêu rõ tiêu chí giao đủ và các loại trừ được phê duyệt |
| Thành công lần đầu | Số vận đơn giao đủ ở lần giao hợp lệ đầu tiên chia số vận đơn có lần giao hợp lệ đầu tiên trong tập đo |
| Chấp nhận và nhận hàng | Tách tỷ lệ nhận việc, thời gian chấp nhận và thời gian bàn giao thực tế |
| Tuổi hàng chưa giao | Thời gian hàng tồn tại điểm phát hoặc do bên giao giữ, theo đúng mốc nhận trách nhiệm |
| Độ trễ dữ liệu | Chênh lệch thời điểm nhận sự kiện và thời điểm nghiệp vụ đã được xác minh |
| POD đạt yêu cầu | Số kết quả giao có bộ bằng chứng hợp lệ trên số kết quả được khai báo giao thành công |
| COD quá hạn nộp | Giá trị đã thu nhưng chưa nộp/đối soát theo hạn áp dụng; phân biệt tiền chưa đến hạn và khoản đang tranh chấp |
| Chi phí hoàn tất | Chi phí của một tập vận đơn đã theo dõi đủ vòng đời, gồm giao lại và hoàn khi áp dụng |

Không so tỷ lệ thành công nội bộ ở tuyến lõi với đối tác ở vùng khó rồi kết luận trực tiếp về năng suất. Nên phân nhóm theo địa bàn, dịch vụ, mật độ, COD và loại hàng tương đương. Đồng thời báo cáo số hàng bị từ chối hoặc không được nhận việc, tránh tối ưu tỷ lệ giao bằng cách chỉ chọn hàng dễ.

Tỷ lệ theo kiện và tỷ lệ theo vận đơn phải ghi nhãn khác nhau. Giao 9 trong 10 kiện không có nghĩa hoàn thành 90% vận đơn nếu cả 10 kiện thuộc một vận đơn phải giao nguyên bộ.

## 10. Tiêu chí nghiệm thu cho quy trình phối hợp giao hàng

Các tiêu chí dưới đây có thể áp dụng cho cả ứng dụng đội nội bộ và kết nối với đối tác. Kết quả mong đợi mô tả điều kiện vận hành, không phụ thuộc một công nghệ tích hợp cụ thể.

| Ca kiểm tra | Dữ kiện và thao tác | Kết quả cần quan sát |
|---|---|---|
| Chưa nhận hàng | P chấp nhận phân công nhưng chưa ký nhận bảng kê | Hiển thị P nhận việc; hàng vẫn do điểm phát giữ; không tự xuất đủ kiện |
| Bàn giao thiếu | Bảng kê dự kiến 10 kiện, P thực nhận 9 | Chỉ 9 kiện được chuyển quyền giữ; kiện thiếu có ngoại lệ; nếu dịch vụ không cho tách bộ thì bộ liên quan chưa được xuất giao |
| Hai bên cùng nhận việc | Điều phối gửi phân công mới khi phân công cũ còn hiệu lực | Chặn hoặc giữ chờ theo quy trình thu hồi; không tạo hai công việc hiệu lực cho cùng phạm vi |
| Giao một phần | VĐ-801 giao K-01, K-02 chưa giao; thu 700.000 đồng đúng phân bổ | Vận đơn giao một phần; K-02 vẫn có người giữ; chưa thu thêm 500.000 đồng và chưa chốt cả vận đơn |
| Giao đủ nhưng chưa nộp tiền | Hai kiện của VĐ-801 có POD hợp lệ, tổng đã thu 1.200.000 đồng; mới nộp 700.000 đồng | Hàng giao đủ; COD còn 500.000 đồng chưa nộp, không tự đánh dấu tất toán |
| Quét trùng | Cùng mã sự kiện bàn giao được gửi ba lần | Quyền giữ chỉ chuyển một lần, tồn không giảm ba lần; giữ dấu vết gửi lại nếu cần |
| Trùng giao dịch thu | Cùng mã giao dịch 700.000 đồng được gửi lại cùng POD | Tổng thực thu vẫn 700.000 đồng, không thành 1.400.000 đồng |
| Sai thứ tự | Sự kiện giao thành công đến trước xác nhận nhận hàng | Giữ bằng chứng, đánh dấu thiếu chuỗi; chỉ chốt khi đối chiếu đủ, không bỏ mất sự kiện |
| Trạng thái cũ đến muộn | “Đang giao” đến sau “Đã giao” đã được xác minh | Không lùi kết quả hợp lệ; vẫn tra được sự kiện đến muộn |
| Ngoại tuyến và đổi phân công | Thiết bị bên cũ đồng bộ kết quả sau một yêu cầu thu hồi | Kiểm tra thời điểm thực tế và mốc hiệu lực; xung đột vào xác minh, không ghi đè hoặc tạo giao/thu lần hai |
| Thiếu POD theo kiện | P khai giao đủ vận đơn hai kiện, bằng chứng chỉ xác định K-01 | Chưa tự xác nhận K-02 giao đủ; yêu cầu bổ sung hoặc xử lý ngoại lệ |
| Lệch COD | Đã thu 5.400.000 đồng, xác nhận nhận 5.200.000 đồng, chưa có bù trừ được duyệt | Hiện chênh lệch 200.000 đồng, có đầu mối xử lý; không sửa số phải thu để làm khớp |
| Yêu cầu hoàn | P báo đã khởi tạo hoàn nhưng chưa trả kiện | Hiển thị chờ nhận hoàn; quyền giữ vẫn ở P cho đến bàn giao được xác nhận |

Khi nghiệm thu, cần kiểm tra cả màn hình điều phối, nhật ký kiện, lịch sử phân công, báo cáo tồn và bảng kê tiền. Một màn hình “đã giao” đúng nhưng tồn kho giảm hai lần hoặc sổ COD bị nhân đôi vẫn là quy trình chưa đạt.

## Sản phẩm mẫu: Hồ sơ điều phối kết hợp từ phân công đến đối soát

### Bối cảnh và đầu vào

Đây là ca minh họa độc lập với các ví dụ trước. Điểm phát M có hai vận đơn đã kiểm tra địa chỉ, tải, hạn giao và khả năng thu hộ. Thỏa thuận giả định cho phép P giao một phần **theo kiện**, nhưng không mở kiện; POD phải xác định từng kiện. Không có bù trừ phí vào COD.

| Vận đơn và kiện | Nhu cầu | COD được phê duyệt | Phương án đủ điều kiện |
|---|---|---:|---|
| VĐ-M11: K-M11 | Tuyến lõi, giao nguyên kiện | 300.000 đồng | Nội bộ đủ năng lực cho tuyến này |
| VĐ-M12: K-M12A, K-M12B | Vùng ngoài, cho phép giao riêng từng kiện | 900.000 đồng: A 600.000, B 300.000 | P đủ địa bàn, tải và POD theo kiện; nội bộ không còn năng lực phục vụ vùng này |

Đầu ra cần bàn giao cho nhóm vận hành là danh sách phân công, bảng kê nhận thực tế, nhật ký kết quả và bảng đối chiếu COD. Điều phối giữ quyền thay đổi công việc; điểm phát xác nhận xuất/nhận lại kiện; người giao hoặc P cung cấp POD; bộ phận đối soát xác nhận nhận tiền.

### Bộ hồ sơ đầu ra hoàn chỉnh

| Bước | Hồ sơ đã chốt và kết quả nghiệp vụ |
|---|---|
| 1. Giao việc | PC-M11/v1 cho nội bộ, phạm vi K-M11; PC-M12/v1 cho P, phạm vi K-M12A và K-M12B. Hai bên xác nhận nhận việc; chưa có chuyển quyền giữ hàng tại bước này. |
| 2. Bàn giao | BK-MN xác nhận nội bộ thực nhận K-M11; BK-MP xác nhận P thực nhận K-M12A và K-M12B. Nhật ký quét đủ mã, người giao/nhận và mốc bàn giao; điểm phát không còn giữ ba kiện này. |
| 3. Giao ngày thứ nhất | LG-M11-1 giao K-M11 với POD hợp lệ, thu TM-M11 300.000 đồng. LG-M12-1 giao K-M12A với POD hợp lệ, thu TM-M12A 600.000 đồng; người nhận hẹn K-M12B sang ngày thứ hai theo chính sách đã duyệt. K-M12B vẫn do P giữ; VĐ-M12 giao một phần. |
| 4. Nộp tiền đợt một | Phiếu nhận NM-M11 xác nhận đủ 300.000 đồng từ nội bộ. NM-M12-1 xác nhận 550.000 đồng từ P so với 600.000 đồng thực thu; mở CL-M12 cho 50.000 đồng còn phải nộp, không đổi nghĩa vụ thu của K-M12B. |
| 5. Giao ngày thứ hai | LG-M12-2 giao K-M12B, POD hợp lệ và TM-M12B thu 300.000 đồng. Kết quả tạm chờ xác minh do dữ liệu bước xuất giao của lần này đến chậm; sau khi đối chiếu phân công, BK-MP và thời điểm nghiệp vụ, xác nhận giao đủ VĐ-M12. |
| 6. Khép COD | NM-M12-2 xác nhận P nộp 350.000 đồng, phân bổ 300.000 đồng cho TM-M12B và 50.000 đồng bổ sung cho TM-M12A. P đã nộp tổng 900.000 đồng, CL-M12 được đóng với liên kết hai phiếu nhận; COD của cả ca đã đối chiếu đủ 1.200.000 đồng. |
| 7. Khép ca | Hai vận đơn giao đủ, không còn kiện do người giao giữ và không còn COD chưa nộp trong phạm vi ca. Kết quả dịch vụ được đối chiếu theo danh sách giao hợp lệ; phí theo thỏa thuận được theo dõi riêng, không trừ âm thầm vào COD. |

Sổ COD cuối ca có thể kiểm tra lại mà không suy từ nhãn “đã giao”:

| Phạm vi | Phải thu | Thực thu duy nhất | Tiền đã xác nhận nhận | Còn chưa thu | Còn phải nộp |
|---|---:|---:|---:|---:|---:|
| Nội bộ: K-M11 | 300.000 | 300.000 | 300.000 | 0 | 0 |
| P: K-M12A | 600.000 | 600.000 | 550.000 + 50.000 | 0 | 0 |
| P: K-M12B | 300.000 | 300.000 | 300.000 | 0 | 0 |
| **Tổng, đồng** | **1.200.000** | **1.200.000** | **1.200.000** | **0** | **0** |

### Quy tắc nghiệm thu dùng được cho hồ sơ mẫu

| Mã | Given — Điều kiện | When — Sự kiện | Then — Kết quả quan sát được |
|---|---|---|---|
| M-AC1 | P đã nhận việc PC-M12/v1 nhưng chưa có BK-MP được hai bên xác nhận | Nhận phản hồi chấp nhận | Phân công được chấp nhận; quyền giữ hai kiện vẫn ở điểm phát. |
| M-AC2 | BK-MP hợp lệ; chỉ K-M12A có POD và TM-M12A | Ghi kết quả LG-M12-1 | VĐ-M12 giao một phần; K-M12B do P giữ, còn phải thu 300.000 đồng. |
| M-AC3 | TM-M12A là một giao dịch thu 600.000 đồng đã được ghi nhận | P gửi lại cùng mã sự kiện, cùng nội dung và cùng mã giao dịch | Giữ một kết quả và một khoản thu 600.000 đồng; tra được lần gửi lại, không cộng tiền lần hai. |
| M-AC4 | P thực thu 600.000 đồng, NM-M12-1 xác nhận 550.000 đồng, chưa có bù trừ | Đối soát đợt một | Hiện còn phải nộp 50.000 đồng, gán hồ sơ CL-M12 cho đầu mối P và đối soát; không tự chốt COD đủ. |
| M-AC5 | POD K-M12B đến trước dữ liệu xuất giao của LG-M12-2 | Các bằng chứng thiếu được bổ sung và xác minh khớp PC-M12/v1, BK-MP, lần giao và thời điểm thực tế | Công nhận kết quả hợp lệ theo trình tự nghiệp vụ; sự kiện “đang giao” đến muộn không làm lùi kiện về đang giao. |

### Vì sao thiết kế như vậy và xử lý biên

1. **Chọn nguồn lực theo điều kiện dịch vụ trước:** P không được chọn chỉ vì đơn giá; P phải giữ được phạm vi theo kiện và cung cấp POD tương ứng. Nội bộ giữ tuyến đã đủ năng lực, không nhận thêm vùng ngoài chỉ để tránh dùng đối tác.
2. **Tách phân công khỏi bàn giao:** PC chứng minh ai nhận việc; BK chứng minh ai nhận hàng. Nhờ đó không giảm tồn điểm phát ngay khi P mới chấp nhận danh sách.
3. **Tách hàng khỏi tiền:** POD của K-M12A không chứng minh P đã nộp 600.000 đồng. Khoản thiếu 50.000 đồng được truy tới giao dịch và phiếu nhận cụ thể, còn 300.000 đồng của K-M12B là chưa thu chứ không phải thiếu nộp ngày thứ nhất.
4. **Giữ phạm vi và định danh ổn định:** Mã lần giao, mã giao dịch và mã kiện giúp gửi lại dữ liệu mà không tạo thêm lần giao/thu. Không xóa LG-M12-1 khi mở LG-M12-2.

**Nhánh ngoại lệ:** Nếu ngày thứ hai P chỉ gửi ảnh không xác định được K-M12B, hồ sơ không chuyển sang giao đủ dù P khai đã giao. Đầu mối P bổ sung POD hoặc mở xác minh; tiền thu được theo dõi theo bằng chứng riêng. Nếu sau đó có quyết định nhận hoàn K-M12B, phải kiểm đếm và xác nhận bàn giao hoàn, điều chỉnh nghĩa vụ thu được phê duyệt theo phần chưa giao, không sửa ngược kết quả K-M12A. Nhánh hoàn là phương án thay thế, không cộng vào tổng của kịch bản giao đủ ở trên.

## Lỗi thường gặp và cách sửa

| # | Biểu hiện / cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|---|
| 1 | Chọn bên có giá thấp nhất dù không hỗ trợ khung hẹn hoặc POD theo kiện | Trộn điều kiện bắt buộc với tiêu chí tối ưu; công việc được phân nhưng không thể hoàn thành đúng dịch vụ | Sai: “P rẻ nhất nên nhận mọi nhóm”. Đúng: loại phương án không đủ điều kiện trước, giữ danh sách chưa phân công và tìm nguồn lực phù hợp. |
| 2 | Đối tác bấm nhận việc là điểm phát giảm tồn toàn bộ bảng kê dự kiến | Nhầm phân công với nhận hàng; kiện còn trong kho nhưng sổ đã chuyển trách nhiệm | Tách mốc chấp nhận và bàn giao. Chỉ chuyển các mã kiện trong bản chốt hai bên xác nhận; nhóm phải đi nguyên bộ còn thiếu thì chưa xuất giao. |
| 3 | Sửa tên P thành nội bộ khi P mất tín hiệu | Không thu hồi việc cũ và chưa biết ai giữ hàng; hai bên có thể cùng giao, cùng thu tiền | Giữ phân công mới chờ hiệu lực; xác minh kết quả, mốc thu hồi và bàn giao vật lý trước khi giao lại. Không coi mất mạng là từ chối công việc. |
| 4 | Một ảnh của K-01 làm vận đơn K-01/K-02 thành giao đủ | Kiểm chứng POD ở sai phạm vi; kiện K-02 biến mất khỏi hàng tồn hoặc hàng cần xử lý | Liên kết POD tới kiện và lần giao; chỉ tổng hợp giao đủ khi toàn bộ kiện bắt buộc có kết quả hợp lệ. |
| 5 | Gửi lại POD hoặc quét lại làm phát sinh thêm lần giao và COD | Thiếu nhận diện sự kiện/giao dịch trùng; sổ tiền và chỉ số số lần giao bị nhân đôi | Cùng nguồn, cùng mã, cùng nội dung chỉ áp dụng một lần; mã giao dịch thu riêng. Cùng mã khác nội dung phải mở ngoại lệ thay vì ghi đè. |
| 6 | Lấy sự kiện đến sau cùng làm trạng thái mới nhất, hoặc tự đóng thất bại khi thiết bị ngoại tuyến | Nhầm thứ tự nhận dữ liệu với thứ tự nghiệp vụ; kết quả đã giao bị lùi hoặc sinh việc giao trùng | Giữ cả thời điểm thực tế và nhận dữ liệu, đối chiếu phân công/POD/bàn giao; thiếu chuỗi thì đang xác minh, không tự phân lại khi chưa rõ kết quả. |
| 7 | Giảm thực thu cho khớp tiền nộp, hoặc mặc định thiếu tiền là phí đối tác | Trộn sổ COD với phí dịch vụ; che mất khoản tiền còn do bên giao giữ | Giữ nguyên phải thu, thực thu, đã nhận và chênh lệch. Chỉ bù trừ bằng dòng riêng có thỏa thuận và phê duyệt; giao đủ không tự thành tất toán. |

## Bài thực hành

Bốn bài dưới đây độc lập; không cộng số kiện hoặc COD giữa các bài. Trả lời theo số bài và đánh số các đầu ra tương ứng.

### Bài 1. Lọc nguồn lực và giữ danh sách chưa phân công

Điểm phát có 18 vận đơn, 21 kiện: tuyến lõi 10 vận đơn/12 kiện; tuyến ngoài 6 vận đơn/6 kiện; khung hẹn 2 vận đơn/3 kiện. Mọi vận đơn phải đi nguyên bộ. Nội bộ chỉ đủ năng lực cho nhóm lõi; P đủ năng lực nhóm ngoài nhưng không hỗ trợ khung hẹn; Q hỗ trợ khung hẹn nhưng đã từ chối ca này. Chưa bàn giao thực tế kiện nào.

1. Lập bảng nguồn lực dự kiến cho ba nhóm, tổng đã có phương án và tổng chưa phân công theo cả vận đơn lẫn kiện.
2. Xác định ai đang giữ 21 kiện và điều kiện nào còn thiếu để chuyển quyền giữ.

### Bài 2. Giao một phần, gửi lại dữ liệu và lệch tiền

VĐ-T22 gồm K-X và K-Y, cho phép giao riêng theo kiện; nghĩa vụ COD đã duyệt là K-X 450.000 đồng, K-Y 250.000 đồng. P đã nhận đủ hai kiện theo bảng kê hợp lệ. LG-T22-1 chỉ giao K-X với POD hợp lệ, thu 450.000 đồng bằng giao dịch TH-X. Cùng sự kiện và TH-X được gửi lại nguyên nội dung hai lần. K-Y chưa được người nhận nhận, vẫn do P giữ. Phiếu nhận tiền xác nhận P nộp 400.000 đồng; không có bù trừ phí và chưa có dữ kiện về hạn nộp.

1. Lập trạng thái hai kiện, vận đơn và sổ COD gồm phải thu, thực thu duy nhất, đã nhận, còn chưa thu và còn phải nộp.
2. Viết hai tiêu chí Given–When–Then: chống ghi trùng TH-X và ngăn tất toán khi còn chênh lệch.

### Bài 3. Ngoại tuyến trong lúc yêu cầu thu hồi

VĐ-T33 có một kiện K-Z, không COD; P đã nhận hàng hợp lệ lúc 09:00 theo PC-T33/v1. Thiết bị P mất mạng. Điều phối gửi yêu cầu thu hồi lúc 11:30, chưa có xác nhận hoặc quyết định làm thu hồi có hiệu lực; PC-T33/v2 cho nội bộ mới ở trạng thái dự kiến. Đến 12:10, dữ liệu chứng minh K-Z đã giao lúc 11:20, POD và thời điểm thực tế đã được kiểm chứng; sự kiện “đang giao” thực tế lúc 11:00 lại đến lúc 12:15. Không có bằng chứng nào cho thấy nội bộ đã nhận kiện.

1. Dựng thứ tự nghiệp vụ và thứ tự nhận dữ liệu, xác định kết quả của K-Z sau kiểm chứng.
2. Quyết định có kích hoạt PC-T33/v2 không; nêu cách giữ lịch sử yêu cầu thu hồi và sự kiện đến muộn để tránh giao lần hai.

### Bài 4. Tổng hợp xung đột nhận hàng, POD và COD

#### Tình huống

Điểm phát chuẩn bị chuyển VĐ-920 cho đối tác P. Vận đơn gồm K-A và K-B, COD 900.000 đồng. Dịch vụ hiện tại yêu cầu giao nguyên vận đơn, chưa cho giao một phần.

Các dữ kiện độc lập với ví dụ trước:

1. P chấp nhận phân công PC-920 phiên bản 1.
2. Khi nhận hàng, nhân viên P chỉ quét K-A; K-B vẫn ở khu chờ của điểm phát. Chưa có bảng kê chốt bàn giao cả bộ.
3. Điều phối thấy thiếu tín hiệu nên tạo yêu cầu chuyển sang đội nội bộ, nhưng P chưa xác nhận thu hồi.
4. P gửi sự kiện “đã giao VĐ-920”, kèm ảnh chỉ thể hiện K-A, rồi gửi lại cùng mã sự kiện một lần nữa.
5. P báo đã thu 900.000 đồng. Bảng kê tiền chưa có xác nhận khoản nộp nào.

#### Yêu cầu

1. Xác định điểm đủ bằng chứng, điểm mâu thuẫn và đầu mối cần xử lý.
2. Quyết định có công nhận giao đủ hoặc phát hành công việc nội bộ có hiệu lực không.
3. Liệt kê dữ liệu cần kiểm tra thêm về hàng, phân công, POD và COD.
4. Viết ba tiêu chí nghiệm thu ngăn giao trùng, mất dấu kiện và ghi trùng tiền.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4</summary>

#### Đáp án Bài 1

1. Nội bộ: 10 vận đơn/12 kiện; P: 6 vận đơn/6 kiện; nhóm khung hẹn: chưa phân công 2 vận đơn/3 kiện. Có phương án cho 16 vận đơn/18 kiện, không có nghĩa đã xuất giao. Không đưa nhóm khung hẹn sang P vì P không đáp ứng dịch vụ; cần tìm nguồn lực khác hoặc xử lý cam kết theo thẩm quyền.
2. Cả 21 kiện vẫn do điểm phát giữ vì chưa có bàn giao thực tế. Cần xác nhận nhận việc rồi kiểm đếm, chốt bảng kê từng kiện với bên nhận; việc Q từ chối không làm hàng rời danh sách tồn.

#### Đáp án Bài 2

1. K-X đã giao, K-Y do P giữ và chưa giao; VĐ-T22 giao một phần. Phải thu 700.000 đồng, thực thu duy nhất 450.000 đồng, đã nhận 400.000 đồng; còn chưa thu 250.000 đồng, còn phải nộp 50.000 đồng. Gửi lại không tăng số tiền đã thu, và 250.000 đồng chưa thu không được gộp thành tiền P đã thu nhưng chưa nộp. Chưa đủ dữ kiện để kết luận 50.000 đồng quá hạn.
2. **AC chống trùng:** Given TH-X 450.000 đồng đã ghi nhận, When nhận lại cùng sự kiện/cùng nội dung/cùng TH-X, Then tổng thực thu vẫn 450.000 đồng và chỉ một giao dịch có hiệu lực. **AC chênh lệch:** Given thực thu 450.000 đồng, nhận 400.000 đồng, không có bù trừ, When chốt đợt đối soát, Then ghi còn phải nộp 50.000 đồng và hồ sơ xử lý; chưa tất toán COD. Cả hai AC dựa vào giao dịch và chứng từ nhận tiền chứ không dựa vào trạng thái giao một phần.

#### Đáp án Bài 3

1. Thứ tự nghiệp vụ: nhận hàng 09:00 → đang giao 11:00 → giao thành công 11:20 → yêu cầu thu hồi 11:30. Thứ tự nhận kết quả: giao thành công 12:10 → đang giao 12:15. Sau khi POD và thời điểm đã được kiểm chứng như đề bài, K-Z đã giao thành công dưới PC-T33/v1; sự kiện cũ không làm lùi trạng thái.
2. Không kích hoạt PC-T33/v2 cho kiện đã giao. Lưu yêu cầu thu hồi với kết quả không chuyển việc do công việc đã hoàn tất, giữ v2 như dự kiến đã hủy theo quy trình, không sửa v1 thành chưa từng tồn tại. Lưu sự kiện “đang giao” đến muộn kèm hai mốc thời gian để giải thích độ trễ; không tạo lần giao mới từ sự kiện đó. Lý do là yêu cầu thu hồi chưa có hiệu lực và nội bộ chưa nhận hàng.

#### Đáp án Bài 4

1. P đã chấp nhận PC-920/v1 nên có thể ghi nhận **đã nhận việc**, nhưng chưa chứng minh nhận đủ bộ. K-B được kiểm soát tại điểm phát; vị trí và quyền giữ thực tế của K-A cần xác minh, không suy từ một lần quét. Thông báo giao đủ và ảnh chỉ có K-A mâu thuẫn với yêu cầu nguyên bộ. Đầu mối P phối hợp điểm phát xác minh hàng/POD; điều phối kiểm soát phân công; đối soát xác minh khoản P báo thu.
2. Chưa công nhận VĐ-920 giao đủ và không kích hoạt công việc nội bộ chồng lên PC-920/v1. Phải hoàn tất thu hồi có hiệu lực hoặc xử lý ngoại lệ có kiểm soát, làm rõ hàng và kết quả trước khi tái giao. Không xóa dữ liệu gốc để làm chuỗi sự kiện có vẻ liền mạch.
3. Cần truy danh sách hai kiện kỳ vọng, bảng kê chốt và xác nhận hai bên, nhật ký quét, thời điểm thực tế, phiên bản phân công/mốc thu hồi, mã lần giao, POD theo kiện, mã giao dịch thu 900.000 đồng, bảng kê tiền và chứng từ nhận tiền. P báo thu chưa đủ để ghi đã nộp; nếu thực thu được kiểm chứng thì theo dõi 900.000 đồng đã thu/chưa nộp, còn khi chưa kiểm chứng phải giữ mức khai báo chờ xác minh. Sự kiện gửi lại cùng mã/cùng nội dung không tạo thêm kết quả hoặc khoản thu.
4. Ba tiêu chí mẫu:
   - Given PC-920/v1 chưa được thu hồi có hiệu lực, When tạo việc nội bộ cho cùng phạm vi, Then việc mới chỉ được giữ chờ và không đồng thời có hai phân công hiệu lực.
   - Given K-B vẫn tại điểm phát và chưa có bàn giao nguyên bộ, When nhận thông báo đã giao VĐ-920 cùng POD chỉ có K-A, Then không công nhận giao đủ; tạo ngoại lệ truy K-A và vẫn hiển thị K-B trong tồn điểm phát.
   - Given một sự kiện thu đã kiểm chứng có mã giao dịch duy nhất, When P gửi lại cùng mã/cùng nội dung, Then chỉ ghi một khoản thu; trạng thái nộp tiền chỉ thay đổi khi có chứng từ nhận tiền hợp lệ. Nếu thiếu mã hoặc bằng chứng thu thì yêu cầu bổ sung, không tự sinh hai giao dịch.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao đơn hàng, vận đơn, kiện hàng và lần giao không thể dùng thay tên cho nhau khi phối hợp nội bộ với đối tác?
2. Đối tác đã chấp nhận công việc nhưng chưa nhận bảng kê thực tế. Có thể ghi đối tác đang giữ toàn bộ hàng không? Vì sao?
3. Khi nào một phân công theo tập kiện có thể đồng thời tồn tại với phân công khác của cùng vận đơn mà không vi phạm nguyên tắc duy nhất?
4. Hai sự kiện có cùng mã kiện nhưng khác mã sự kiện có chắc là trùng không? Cần kiểm tra gì?
5. Vì sao vận đơn giao đủ vẫn có thể còn COD chưa nộp và phí dịch vụ chưa chốt?
6. Đối tác thông báo đã khởi tạo hoàn thì quyền giữ kiện đã chuyển về điểm phát chưa? Bằng chứng nào quyết định?

### Đáp án gợi ý câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án Câu 1–6</summary>

1. **Không thể thay thế:** đơn hàng là nhu cầu thương mại/dịch vụ; vận đơn quản lý yêu cầu vận chuyển; kiện là vật thể kiểm đếm; lần giao là một lượt thực hiện có kết quả riêng. Tổng hợp nhầm sẽ làm một ảnh của một kiện đóng toàn vận đơn hoặc một lần gửi lại tăng số lần giao.
2. **Chưa thể:** chấp nhận xác định bên nhận việc, không xác nhận di chuyển vật lý. Quyền giữ chỉ chuyển theo phạm vi kiện trong bàn giao hợp lệ; trước đó điểm phát vẫn phải chịu trách nhiệm kiểm soát hàng mình giữ.
3. **Chỉ khi dịch vụ cho phép chia và hai tập kiện không giao nhau:** phải có đầu mối điều phối, quy tắc thu tiền không lặp và phạm vi hiệu lực rõ. Nếu cùng một kiện còn hai phân công hiệu lực thì vi phạm, dù hai bên cùng nói đã nhận việc.
4. **Không chắc trùng:** một kiện có thể được quét nhận, xuất giao rồi giao thành công. Cần đối chiếu loại sự kiện, nguồn, phân công, lần giao, thời điểm và mã giao dịch nếu có tiền; cùng mã khác nội dung lại là xung đột phải xử lý.
5. **Vì là các trục độc lập:** POD xác nhận hàng đã được nhận, không xác nhận tiền đã vào nơi được chỉ định hoặc phí đã được hai bên đối chiếu. Phải so giao dịch thu với chứng từ nộp/nhận tiền, còn phí theo bảng kê và thỏa thuận riêng.
6. **Chưa:** khởi tạo hoàn mới là quyết định hoặc yêu cầu xử lý. Cần kiểm đếm và xác nhận thực nhận từng kiện tại bàn giao hoàn để chuyển quyền giữ, tránh làm tăng tồn điểm phát khi hàng vẫn ở đối tác.

</details>

## Checklist nghiệm thu

- [ ] Đã lọc địa bàn, dịch vụ, tải, COD và bằng chứng trước khi chọn nguồn lực; báo cáo vẫn hiện số vận đơn/kiện chưa có nguồn lực phù hợp.
- [ ] Tra từ đơn hàng đến vận đơn, danh sách kiện, các lần giao và phiên bản phân công mà không đổi định danh để xóa lịch sử.
- [ ] Thử đổi bên khi bên cũ chưa thu hồi có hiệu lực: không có hai phân công hiệu lực cho cùng phạm vi công việc.
- [ ] Chấp nhận công việc chưa làm giảm tồn; bảng kê thiếu/thừa chỉ chuyển quyền giữ theo phạm vi được xác nhận và không xuất nhóm nguyên bộ còn thiếu.
- [ ] Ca giao một phần chỉ công nhận đúng kiện có POD, giữ rõ người giữ phần còn lại và dùng phân bổ COD đã duyệt thay vì tự chia tiền.
- [ ] Gửi lại quét/POD/giao dịch thu cùng định danh không nhân tồn, số lần giao hoặc COD; cùng mã khác nội dung có hồ sơ xung đột.
- [ ] Sự kiện sai thứ tự hoặc ngoại tuyến không tự kéo lùi kết quả hợp lệ và không tự phân lại việc; truy được mốc thực tế, mốc nhận và kết quả xác minh.
- [ ] Đối chiếu riêng phải thu, thực thu, đã nhận tiền, còn chưa thu và còn phải nộp; mọi bù trừ phí có dòng và phê duyệt, chênh lệch có người xử lý.
- [ ] Ca giao thất bại, quyết định hoàn và nhận hoàn là các mốc riêng; tồn chỉ tăng về điểm phát khi thực nhận được kiểm đếm, xác nhận.
- [ ] Chỉ người đúng quyền được điều chỉnh phân công, COD hoặc kết quả; lịch sử trước/sau và POD được truy xuất theo phạm vi công việc, không lộ dữ liệu khách hàng không cần thiết cho đối tác.

## Kết luận

Tổ chức giao bằng đội nội bộ hay đối tác không chỉ là chọn người có giá giao thấp nhất. Một phương án vận hành tốt phải trả lời được: công việc thuộc về ai, kiện đang ở đâu, kết quả nào đã đủ bằng chứng và tiền đang do ai giữ.

Giữ riêng phân công, quyền giữ hàng, lần giao và COD giúp thay đổi nguồn lực mà không làm đứt lịch sử. Dù người giao thuộc nội bộ hay đối tác, nguyên tắc vẫn giống nhau: chỉ chuyển trách nhiệm theo bằng chứng bàn giao, chỉ công nhận kết quả trong phạm vi đã được chứng minh và không dùng trạng thái hàng hóa để thay thế đối soát tiền.

## Tài liệu tham khảo

1. [GS1 — EPCIS Standard](https://www.gs1.org/standards/epcis)
   - Tra mô hình sự kiện chia sẻ giữa các bên: đối tượng, thời điểm, địa điểm và ngữ cảnh nghiệp vụ để thiết kế nhật ký nhận hàng, bàn giao và giao theo kiện.
2. [GS1 — Core Business Vocabulary (CBV)](https://www.gs1.org/standards/cbv)
   - Tra từ vựng chuẩn cho bước nghiệp vụ và tình trạng đối tượng khi ánh xạ sự kiện nội bộ với đối tác; không dùng một nhãn “đã giao” cho mọi mốc nhận việc, giữ hàng và thu tiền.
3. [GS1 — GS1 Logistic Label Guideline, tra tại cổng tiêu chuẩn GS1](https://www.gs1.org/)
   - Tìm tài liệu theo đúng tên để tra nhận dạng đơn vị logistics và cách dùng mã nhận dạng trong quét, kiểm đếm, đối chiếu bàn giao; mã kiện nội bộ trong ví dụ không mặc định là mã chuẩn GS1.

Các tài liệu trên hỗ trợ chuẩn hóa nhận dạng và trao đổi bằng chứng giữa các bên trong chuỗi logistics. Quy tắc chọn đối tác, hiệu lực thu hồi, POD, giao một phần và COD trong bài là thiết kế minh họa theo thỏa thuận giả định, không phải nghĩa vụ áp dụng chung do các tiêu chuẩn này quy định.
