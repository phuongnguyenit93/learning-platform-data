# Mở, đóng và niêm phong đơn vị gom hàng

> **Trọng tâm bài học:** Phân tích việc mở, đóng và niêm phong như các cam kết riêng về danh sách kiện, bằng chứng vật lý và quyền thay đổi. **Nguyên tắc cốt lõi:** Chỉ chuyển trạng thái khi có đủ điều kiện và bằng chứng cho đúng vòng sử dụng, đúng phiên bản; không sửa ngầm danh sách đã chốt để khớp hàng hoặc hợp thức hóa một lần quét đến muộn.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt đơn hàng, kiện hàng, vận đơn, đơn vị gom và lần giao khi mô tả kết quả đóng bao.
2. Thiết kế điều kiện mở, chốt, niêm phong và mở lại gắn với quyền hạn, trách nhiệm và bằng chứng cụ thể.
3. Kiểm chứng tính nhất quán giữa danh sách kiện có phiên bản, niêm phong, nhãn và hồ sơ bàn giao.
4. Xử lý quét trùng, yêu cầu đến sai thứ tự và thao tác ngoại tuyến mà không tạo thêm thành viên hoặc sửa lịch sử âm thầm.
5. Viết tiêu chí nghiệm thu cho vận chuyển một phần và đối soát COD mà không suy diễn kết quả giao từ trạng thái đơn vị gom.

## 1. Vì sao vòng đời đơn vị gom hàng cần được phân tích riêng?

Trong kho trung chuyển, nhiều kiện được gom vào một bao, lồng, thùng luân chuyển hoặc cụm pallet để xử lý và bàn giao cùng nhau. **Đơn vị gom hàng** là đối tượng vận hành có định danh riêng, chứa một tập kiện tại một thời điểm và có vòng đời riêng. Mã của nó không thay thế mã từng kiện.

Ba thao tác thường được gọi gộp là “đóng bao” thực ra tạo ra ba cam kết khác nhau:

- **Mở:** cho phép bổ sung hoặc lấy kiện ra theo phạm vi tuyến, điểm đến và ca xử lý đã xác định.
- **Đóng:** chốt danh sách kiện và số liệu đối chiếu thành một phiên bản có thể bàn giao.
- **Niêm phong:** ghi nhận biện pháp kiểm soát việc tiếp cận hàng sau khi đóng, gắn với đúng đơn vị và đúng phiên bản danh sách.

Nếu hệ thống chỉ có nút “Hoàn tất”, nhân viên có thể không biết danh sách đã bị khóa hay chưa, hàng đã được niêm phong thực tế hay chỉ mới nhập mã niêm phong, và ai chịu trách nhiệm khi phát hiện chênh lệch. Phân tích nghiệp vụ phải làm rõ từng cam kết, bằng chứng và cách xử lý ngoại lệ thay vì chỉ mô tả giao diện.

Phạm vi bài này là hàng hóa thông thường trong mạng lưới logistics hợp pháp. Trọng tâm là gom kiện, kiểm đếm, kiểm soát niêm phong và trách nhiệm kho vận; không đi sâu vào cấu tạo thiết bị hay tối ưu công nghệ.

## 2. Phân biệt đúng các đối tượng

| Đối tượng | Ý nghĩa trong quy trình | Không được suy diễn |
|---|---|---|
| Đơn hàng | Nhu cầu giao hàng của khách, có thể gồm nhiều mặt hàng và nhiều kiện | Một đơn hàng không nhất thiết nằm trọn trong một đơn vị gom |
| Kiện hàng | Đơn vị vật lý được nhận dạng và quét mã trong kho | Quét một kiện không xác nhận đã nhận đủ các kiện còn lại của đơn |
| Vận đơn | Hồ sơ vận chuyển và các thông tin dịch vụ, có thể liên kết một hoặc nhiều kiện theo mô hình doanh nghiệp | Mã vận đơn không mặc nhiên tương đương mã kiện |
| Đơn vị gom hàng | Tập hợp vật lý có mã riêng dùng để chứa hoặc gộp các kiện cho một chặng xử lý | Không phải đơn hàng mới, cũng không phải bằng chứng giao thành công |
| Chuyến vận chuyển | Hoạt động đưa hàng giữa các điểm theo một hành trình | Gán đơn vị gom vào chuyến không đồng nghĩa đã xếp lên xe hoặc đã bàn giao |
| Lần giao | Một lần thực hiện giao tới người nhận cuối | Đóng hoặc mở bao tại kho không tạo lần giao và không quyết định kết quả giao |
| Niêm phong | Phương tiện hoặc dấu hiệu kiểm soát việc mở đơn vị gom, có định danh hoặc bằng chứng theo quy định | Niêm phong nguyên vẹn không chứng minh mọi kiện bên trong đều đúng nếu khâu đóng sai |

Ví dụ, đơn hàng `DH-840` có hai kiện `K-841` và `K-842`, cùng thuộc vận đơn `VD-840`. Kiện thứ nhất nằm trong bao `G-601`, kiện thứ hai đang chờ bổ sung tại kho. Việc đóng `G-601` chỉ xác nhận danh sách thực tế của bao. Không được từ đó đánh dấu đơn hàng đã đi đủ, vận đơn đã giao đủ hoặc đã thu đủ COD.

Trong bài này, giả định **mỗi kiện chỉ thuộc tối đa một đơn vị gom đang hoạt động tại cùng cấp chứa**. Nếu doanh nghiệp cho phép lồng bao trong lồng hoặc xếp nhiều bao trên pallet, cần quản lý riêng từng cấp. Không cộng đồng thời số kiện trực tiếp và số kiện suy ra từ bao con thành hai lần sản lượng.

## 3. Bốn bất biến nghiệp vụ cần giữ

### 3.1. Một danh sách hiện hành có chủ sở hữu rõ ràng

Ở mỗi cấp chứa, một kiện không thể đồng thời thuộc hai đơn vị gom đang hoạt động. Chuyển kiện phải kết thúc quan hệ với đơn vị nguồn và ghi nhận quan hệ với đơn vị đích, không để hai danh sách cùng nhận là đang giữ kiện đó.

### 3.2. Đã chốt thì không sửa âm thầm

Danh sách sau khi đóng là một bản chụp có phiên bản. Thêm hoặc lấy kiện ra sau đó phải qua quy trình mở lại hoặc xử lý ngoại lệ được phê duyệt. Báo cáo lịch sử phải còn xem được bản danh sách đã dùng khi đóng, niêm phong hoặc bàn giao trước đó.

### 3.3. Niêm phong gắn với một lần đóng cụ thể

Mã niêm phong phải liên kết với mã đơn vị gom, phiên bản danh sách, người thực hiện, địa điểm và thời điểm ghi nhận. Thay niêm phong không được ghi đè mã cũ. Một mã đang có hiệu lực không được đồng thời đại diện cho hai đơn vị gom khác nhau.

### 3.4. Trạng thái phải có bằng chứng phù hợp

Quét mã tạo ra một sự kiện quan sát hoặc yêu cầu thao tác. Chỉ sự kiện đã vượt qua kiểm tra nghiệp vụ mới được làm thay đổi quan hệ chứa hoặc trạng thái. Quét lại mã bao không tự xác nhận số kiện bên trong; ảnh nhãn bao không thay thế bằng chứng kiểm đếm nếu quy trình yêu cầu kiểm từng kiện.

## 4. Mô hình trạng thái tham chiếu

Tên trạng thái có thể khác giữa doanh nghiệp. Điều quan trọng là không nhập nhằng ý nghĩa và quyền thao tác.

```mermaid
flowchart TD
    MoMoi["Mở mới đúng phạm vi"] --> DangMo["Đang mở: cho phép thay đổi thành viên"]
    DangMo -->|Yêu cầu đóng| DangChot["Đang chốt: khóa thay đổi để đối chiếu"]
    DangChot --> KiemTra{"Đối soát đạt và không còn cập nhật chờ?"}
    KiemTra -->|Chưa đạt hoặc hủy chốt| DangMo
    KiemTra -->|Đạt| DaDong["Đã đóng: giữ nguyên danh sách có phiên bản"]
    DaDong -->|Có bằng chứng niêm phong hợp lệ| DaNiemPhong["Đã niêm phong: gắn đúng phiên bản"]
    DaDong -->|Yêu cầu mở lại| Quyen{"Đúng thẩm quyền và trách nhiệm hiện tại?"}
    DaNiemPhong -->|Yêu cầu mở lại| Quyen
    Quyen -->|Không| GiuNguyen["Giữ trạng thái; trả lý do hoặc chuyển hồ sơ xử lý"]
    Quyen -->|Có| XuLy["Ghi phê duyệt; xử lý hiệu lực niêm phong nếu có"]
    XuLy --> DangMo
```

Sơ đồ chỉ mô tả vòng đời nội dung. **Bàn giao, nhận tại điểm đến và kết thúc vòng luân chuyển** cần hồ sơ hoặc trạng thái riêng, vì chúng thể hiện việc chuyển trách nhiệm, không phải trạng thái khóa danh sách.

| Trạng thái | Ý nghĩa | Thao tác chính được phép |
|---|---|---|
| Đang mở | Có thể thay đổi thành viên trong phạm vi được giao | Thêm, lấy ra, đối chiếu, yêu cầu đóng |
| Đang chốt | Đang khóa phạm vi để đối soát và tạo danh sách cuối | Hoàn thành kiểm tra, hủy chốt; không nhận thêm kiện âm thầm |
| Đã đóng, chưa niêm phong | Danh sách đã chốt nhưng chưa đủ bằng chứng niêm phong | Kiểm tra, niêm phong, mở lại có quyền |
| Đã niêm phong | Đã ghi nhận niêm phong cho đúng phiên bản danh sách | Kiểm tra niêm phong, lập bàn giao nếu đủ điều kiện |

“Đang chốt” có thể là trạng thái được người dùng nhìn thấy hoặc chỉ là bước kiểm soát ngắn. Dù triển khai thế nào, một yêu cầu thêm kiện đến đồng thời với lệnh đóng phải có kết quả xác định: kiện được tính vào bản chốt, hoặc bị từ chối và đưa về luồng xử lý tiếp theo.

Nên tách **cờ tạm giữ/xử lý bất thường** khỏi các trạng thái trên. Chẳng hạn, bao đã niêm phong nhưng phát hiện sai điểm đến vẫn là bao đã niêm phong, đồng thời bị chặn xuất. Đổi nó thành “đang mở” khi chưa thực sự mở sẽ che khuất tình trạng vật lý.

Không phải loại đơn vị gom nào cũng bắt buộc dùng niêm phong có số. Nếu doanh nghiệp có loại được miễn, cần quy tắc theo loại đơn vị, chặng và quyền phê duyệt. “Được miễn có lý do” khác với “quên nhập mã”.

## 5. Mở đơn vị gom hàng

### 5.1. Xác lập phạm vi trước khi nhận kiện

Khi mở, cần xác định tối thiểu:

- Mã đơn vị gom và loại vật chứa; nếu mã vật chứa được tái sử dụng, thêm mã vòng sử dụng để không trộn lịch sử.
- Kho, khu vực hoặc cửa gom; điểm đến/chặng tiếp theo và tiêu chí được phép đưa kiện vào.
- Ca xử lý, người hoặc nhóm phụ trách; giới hạn sức chứa áp dụng nếu có.
- Trạng thái ban đầu, thời điểm mở và quy tắc hủy đơn vị gom chưa sử dụng.

Tuyến ghi trên nhãn phải có cùng ý nghĩa với tuyến được dùng để kiểm tra kiện. Nếu “đích” lúc thì là kho trung chuyển tiếp theo, lúc lại là địa chỉ người nhận cuối, cùng một kiện có thể bị chấp nhận sai chỉ vì hai bộ phận dùng hai cách hiểu.

### 5.2. Mở mới khác với mở lại

Mở mới tạo một vòng gom chưa có lịch sử đóng. Mở lại là sự kiện phá vỡ hoặc hủy hiệu lực cam kết đã chốt trước đó. Hai thao tác không nên chung quyền hạn, chung lý do mặc định hoặc làm mất dấu vết của nhau.

Nếu tái sử dụng mã lồng `LC-07` cho ngày tiếp theo, phải tra được vòng cũ đã kết thúc và vòng mới bắt đầu khi nào. Một màn hình chỉ hiển thị “LC-07 đang mở” là chưa đủ để phân biệt các lần sử dụng.

## 6. Nhận kiện vào và lấy kiện ra

### 6.1. Một lần quét hợp lệ cần trả lời điều gì?

Trước khi nhận kiện, quy trình kiểm tra:

1. Có nhận diện được duy nhất kiện hay cần chọn kiện khi người dùng quét mã vận đơn?
2. Kiện có đang được ghi nhận tại kho và đủ điều kiện đi chặng này không?
3. Điểm đến, dịch vụ và hạn chế vận hành có phù hợp với đơn vị gom không?
4. Đơn vị gom có đang mở, đúng vòng sử dụng và chưa bị tạm giữ không?
5. Kiện có đang nằm trong đơn vị gom khác hoặc đã được bàn giao đi nơi khác không?
6. Việc thêm kiện có vượt giới hạn đã cấu hình về số lượng, khối lượng hoặc khả năng xử lý không?

Kết quả phải rõ: **đã thêm**, **đã có trong đơn vị này nên không cộng lại**, hoặc **không chấp nhận và nêu lý do**. Không chỉ phát cùng một âm báo “quét thành công” cho cả ba trường hợp.

Khối lượng cần được phân biệt: khối lượng từng kiện, tổng khối lượng hàng và khối lượng cả vật chứa. Nếu dùng cân tổng để đối chiếu, phải biết phần bì và dung sai được doanh nghiệp phê duyệt. Không tự đặt một dung sai chung cho mọi loại bao.

### 6.2. Lấy kiện ra cũng là nghiệp vụ có trách nhiệm

Lấy kiện ra khỏi đơn vị đang mở cần mã kiện, đơn vị nguồn, lý do, người thao tác và nơi nhận tiếp theo hoặc khu vực chờ xác định. Kết quả không được biến kiện thành “đã xuất kho” nếu nó chỉ được đưa ra bàn xử lý ngay trong kho.

Chuyển kiện từ `G-601` sang `G-602` phải kiểm tra cả hai đầu. Nếu nguồn đã niêm phong thì không được “chuyển trên hệ thống trước, mở bao sau” để vượt quyền. Nếu đích không nhận được, hệ thống phải thể hiện kiện đang ở khu vực chờ hoặc nguồn thực tế, không để mất dấu vì thao tác dở dang.

### 6.3. Mức độ hoàn tất phải theo từng kiện

Một vận đơn có ba kiện nhưng mới có hai kiện vào bao vẫn phải thể hiện phần còn thiếu. Có thể cho phép xuất hai kiện theo chính sách giao/vận chuyển một phần, nhưng đó là một quyết định nghiệp vụ riêng, không phải hệ quả tự động của việc đóng bao.

Nếu không cho phép tách, điều kiện đóng phải phát hiện nhóm kiện bắt buộc đi cùng còn thiếu. Nếu có cho phép, danh sách bao chỉ ghi hai kiện thực tế; báo cáo vận đơn phải tiếp tục ghi nhận kiện thứ ba đang chờ ở đâu.

## 7. Đóng: chốt danh sách trước khi cam kết

Một luồng đóng có thể gồm:

1. Người phụ trách yêu cầu chốt một đơn vị gom đang mở.
2. Ngừng nhận thay đổi thành viên trong phạm vi đang chốt.
3. Đối chiếu kiện thực tế với danh sách sự kiện đã được chấp nhận.
4. Giải quyết thiếu, thừa, sai tuyến và các thao tác chưa đồng bộ.
5. Xác nhận số lượng, khối lượng theo quy trình và điều kiện vận chuyển một phần nếu có.
6. Tạo phiên bản danh sách đã đóng; ghi người chịu trách nhiệm và thời điểm.
7. In hoặc xác nhận nhãn/bảng kê đúng phiên bản; chuyển sang bước niêm phong.

### 7.1. Số nào được dùng để chốt?

Cần phân biệt ba loại số:

- **Dự kiến:** từ kế hoạch phân loại hoặc danh sách phải đi.
- **Đã ghi nhận hợp lệ:** từ các sự kiện thêm/lấy ra đã được chấp nhận.
- **Đã kiểm tra thực tế:** từ hình thức kiểm đếm được quy trình cho phép.

Ba số có thể khác nhau. Ví dụ kế hoạch có 40 kiện, danh sách hợp lệ có 39, kiểm thực tế có 39. Điều này không phải “đủ 40” chỉ vì quét trùng một kiện thêm lần nữa. Nếu được phép đóng thiếu kế hoạch, phải ghi rõ một kiện chưa đi và nơi xử lý tiếp; không tạo kiện giả trong danh sách để khớp chỉ tiêu.

### 7.2. Bảng kiểm điều kiện đóng

| Điều kiện | Kết quả khi chưa đạt |
|---|---|
| Mọi thành viên đều có nhận dạng kiện rõ ràng | Yêu cầu xử lý nhãn hoặc tra cứu, không thêm bằng số lượng tổng vô danh |
| Không trùng quan hệ chứa đang hoạt động | Chặn chốt và xác minh đơn vị đang giữ kiện |
| Danh sách phù hợp phạm vi chặng | Loại/điều chỉnh kiện sai tuyến theo quy trình |
| Kiểm đếm đạt quy tắc đối chiếu | Tạm giữ để tìm thiếu, thừa hoặc lập biên bản chênh lệch |
| Các thay đổi đang chờ đã có kết quả | Chờ xử lý hoặc chuyển sang quy trình ngoại lệ được phê duyệt |
| Không vượt giới hạn vận hành áp dụng | Chia lại hoặc đổi vật chứa, không sửa số cân để qua kiểm tra |
| Yêu cầu đi cùng/cho phép tách đã được kiểm tra | Chặn hoặc phê duyệt vận chuyển một phần có dấu vết |

“Chặn” cần kèm hướng giải quyết và người chịu trách nhiệm. Một cảnh báo có thể bỏ qua không được dùng thay cho điều kiện bắt buộc mà doanh nghiệp đã xác nhận.

## 8. Niêm phong: nối bằng chứng vật lý với danh sách đã đóng

### 8.1. Thông tin tối thiểu của một lần niêm phong

Hồ sơ nên thể hiện:

- Mã đơn vị gom, vòng sử dụng và phiên bản danh sách đã đóng.
- Loại niêm phong theo quy định, mã niêm phong hoặc bằng chứng thay thế được phép.
- Người thực hiện, thời điểm thực hiện/ghi nhận và địa điểm.
- Kết quả kiểm tra gắn đúng, còn nguyên vẹn, có đọc được mã hay không.
- Người kiểm tra hoặc bằng chứng kèm theo nếu quy trình yêu cầu.
- Tình trạng hiệu lực của niêm phong: đang hiệu lực, đã tháo, hỏng hoặc bị thay thế.

Không đồng nhất **được cấp mã**, **đã gắn ngoài thực tế** và **đã kiểm tra**. Việc in nhãn hay nhập trước số niêm phong chỉ là chuẩn bị, chưa đủ để đổi trạng thái thành đã niêm phong.

### 8.2. Các lỗi phải xử lý được

| Tình huống | Cách xử lý nghiệp vụ |
|---|---|
| Quét lại đúng mã niêm phong đã gắn cho cùng phiên bản | Trả lại kết quả hiện có, không tạo thêm một lần niêm phong hiệu lực |
| Mã đang được dùng cho đơn vị gom khác | Không chấp nhận; kiểm tra nhầm mã hoặc nhầm vật chứa |
| Mã nhập sai nhưng niêm phong vật lý chưa đổi | Xác minh bằng chứng, sửa qua sự kiện hiệu chỉnh có quyền; giữ giá trị cũ trong lịch sử |
| Niêm phong hỏng trong quá trình gắn | Ghi hỏng, không đưa vào bàn giao như niêm phong hợp lệ; cấp/gắn mã khác theo quy trình |
| Niêm phong hỏng sau khi đã xác nhận | Tạm giữ, kiểm tra hàng và xác định có cần mở lại, kiểm đếm, thay niêm phong |
| Mã không đọc được khi bàn giao | Không đoán mã; xác minh bằng chứng hoặc đi theo luồng bất thường |

Một số doanh nghiệp quản lý tồn kho niêm phong và người nhận cấp phát. Nếu có, hồ sơ sử dụng phải đối chiếu được với cấp phát, nhưng chức năng này không được làm thay đổi danh sách kiện của bao.

### 8.3. Nhãn và bảng kê phải cùng một phiên bản

Nhãn cũ còn dán trên bao sau khi mở lại dễ tạo bàn giao sai. Cần quy tắc thu hồi/đánh dấu hết hiệu lực nhãn cũ và phát hành nhãn mới. Quét nhãn cũ phải cho biết nó không còn đại diện cho danh sách hiện hành, không âm thầm dẫn tới bản mới khiến người nhận tưởng mình đang xác nhận hồ sơ cũ.

## 9. Mở lại và thay niêm phong

Mở lại có thể cần khi phát hiện sai tuyến, cần lấy một kiện ra, bổ sung kiện theo phê duyệt, kiểm tra chênh lệch hoặc xử lý niêm phong bất thường. Không nên cung cấp quyền mở lại đại trà để giải quyết mọi lỗi dữ liệu.

Một yêu cầu mở lại cần xác định:

1. Ai đang giữ trách nhiệm đối với hàng? Đơn vị gom đã được bàn giao chưa?
2. Lý do có được phép không, ai phê duyệt và ở địa điểm nào được thực hiện?
3. Niêm phong hiện tại được kiểm tra ra sao trước khi tháo? Có dấu hiệu bất thường cần lập biên bản không?
4. Ai chứng kiến nếu chính sách yêu cầu?
5. Sau mở lại, thay đổi nào được phép và phải kiểm đếm lại ở mức nào?
6. Khi đóng lại, phiên bản mới và niêm phong mới được liên kết thế nào với bản cũ?

Sau khi mở lại, bản chốt cũ vẫn tồn tại trong lịch sử nhưng không còn là bản cho phép bàn giao mới. Sự kiện tháo hoặc hủy hiệu lực niêm phong cũ phải được giữ lại. Không biến mã niêm phong dùng một lần thành mã “chưa dùng” chỉ vì nó đã bị tháo.

Nếu chỉ thay niêm phong theo một quy trình có kiểm soát mà không thay đổi thành viên, có thể giữ nguyên phiên bản danh sách và tạo lần niêm phong mới. Nếu có mở tiếp cận hàng, quy trình phải quy định bằng chứng kiểm tra lại. Nếu thay đổi thành viên, bắt buộc có phiên bản danh sách mới. BA cần hỏi rõ ranh giới này thay vì mặc định mọi trường hợp thay niêm phong đều là sửa một trường văn bản.

Sau khi bên nhận đã xác nhận bàn giao, bên gửi không được tự mở lại hồ sơ để điều chỉnh trách nhiệm đã chuyển. Việc xử lý tiếp phải do đơn vị đang giữ hàng thực hiện hoặc theo luồng điều chỉnh bàn giao được cả hai bên xác nhận.

## 10. Bàn giao không phải là đóng bao

Đơn vị đã niêm phong có thể còn ở khu chờ, chưa lên phương tiện và chưa có bên nhận. Vì vậy cần tách các bằng chứng:

| Mốc | Bằng chứng chính | Điều có thể khẳng định |
|---|---|---|
| Đã đóng | Danh sách chốt, số liệu kiểm tra, người xác nhận | Kho đã chốt nội dung theo phạm vi kiểm tra |
| Đã niêm phong | Niêm phong hợp lệ gắn đúng phiên bản | Bao đã được kiểm soát tiếp cận theo quy trình |
| Đã bàn giao | Hai phía/thiết bị được ủy quyền xác nhận, bảng kê và ngoại lệ | Trách nhiệm đã chuyển trong phạm vi được chấp nhận |
| Đã nhận tại điểm đến | Quét nhận, kiểm tra niêm phong và xử lý chênh lệch | Điểm đến đã nhận theo mức kiểm tra được ghi rõ |
| Đã giao người nhận cuối | Bằng chứng giao hàng hợp lệ và kết quả từng kiện/lần giao | Kết quả giao cuối theo quy tắc dịch vụ |

Nếu điểm đến chỉ nhận nguyên bao, hồ sơ phải thể hiện mức xác nhận là nhận đơn vị gom và tình trạng niêm phong, chưa phải đã kiểm đủ từng kiện. Khi mở bao và kiểm nhận kiện, mới có thêm bằng chứng ở cấp kiện.

Tổng COD trên bảng kê bao, nếu được hiển thị, chỉ là dữ liệu tham chiếu nghĩa vụ thu của các vận đơn liên quan. **Đóng/nhận bao không phải thu tiền COD.** Không cộng tiền COD vận đơn nhiều lần chỉ vì vận đơn có nhiều kiện nằm trong nhiều bao. Tiền thực thu và tiền bàn giao phải theo bằng chứng thu tiền, lần giao và bảng kê COD riêng. Trường hợp giao một phần cần dùng quy tắc số tiền phải thu đã được dịch vụ xác định, không suy từ tỷ lệ số kiện trong bao.

## 11. Nhật ký sự kiện: đủ để dựng lại diễn biến

Để giải thích vì sao kiện xuất hiện trong một bản chốt, BA cần thống nhất ý nghĩa của nhật ký, không chỉ yêu cầu “có log”.

Một sự kiện thêm kiện, đóng hoặc niêm phong thường cần:

| Nhóm dữ liệu | Nội dung cần làm rõ |
|---|---|
| Định danh | Mã sự kiện, mã thao tác gốc khi gửi lại, loại thao tác |
| Đối tượng | Mã đơn vị gom/vòng sử dụng, mã kiện nếu có, phiên bản danh sách hoặc niêm phong liên quan |
| Người và nơi | Người thao tác, vai trò, thiết bị, kho/khu vực |
| Thời gian | Thời điểm thao tác được ghi trên thiết bị và thời điểm hệ thống tiếp nhận |
| Điều kiện áp dụng | Trạng thái/phiên bản mà thao tác đang dựa vào |
| Kết quả | Chấp nhận, không thay đổi do lặp, bị từ chối hoặc đang chờ xác minh; mã lý do |
| Bằng chứng | Kiểm đếm, biên bản, ảnh hoặc tham chiếu hồ sơ liên quan theo chính sách |

Không nên chỉ lưu thao tác thành công. Những lần bị từ chối vì bao đã đóng hoặc kiện thuộc bao khác giúp xác định nhầm thao tác và hỗ trợ đối soát, nhưng phải phân biệt với sự kiện thực sự đổi tồn vị trí.

### 11.1. Quét trùng và gửi lại

- Thiết bị gửi lại cùng một thao tác vì chưa nhận phản hồi: trả lại kết quả của thao tác đó, không tăng số lượng.
- Người dùng quét cùng kiện lần nữa trong cùng bao: thông báo “kiện đã có”, không thêm thành viên lần hai.
- Kiện đã được lấy ra hợp lệ rồi mới quét vào lại: đây có thể là thao tác mới, không được loại bỏ chỉ vì từng thấy mã kiện trong quá khứ.

Vì vậy không thể chống trùng bằng quy tắc đơn giản “mỗi mã kiện chỉ được xuất hiện một lần trong toàn bộ nhật ký”. Lịch sử có thể có nhiều sự kiện, còn danh sách hiện hành chỉ có tối đa một quan hệ chứa hợp lệ tại cấp đó.

### 11.2. Cập nhật đến sai thứ tự

Giả sử thao tác thêm kiện phát sinh trên thiết bị trước lúc đóng nhưng gửi tới sau khi bao đã được niêm phong. Không được dùng thời gian thiết bị để âm thầm chèn kiện vào bản chốt. Cần kiểm tra phiên bản, kết quả vật lý và quy trình chốt. Nếu kiện thực sự ở trong bao nhưng thiếu trên danh sách, phải đưa sang chênh lệch cần xử lý; nếu chỉ là lần quét cũ của kiện không còn trong bao, không được phục hồi thành viên.

Tương tự, một sự kiện “lấy ra” gửi chậm không tự loại kiện khỏi bản đã bàn giao. Kết quả phải được xác minh theo trách nhiệm hiện tại, thay vì chỉ chọn bản ghi có thời gian lớn nhất.

### 11.3. Mất kết nối

Cần quy định rõ thao tác nào được làm ngoại tuyến và mức độ cam kết của nó. Một phương án vận hành là cho phép quét tạm khi mở nhưng không cho đóng chính thức, niêm phong xác nhận hoặc bàn giao trên dữ liệu chưa đối soát. Đây là lựa chọn nghiệp vụ cần xác nhận, không phải chuẩn chung cho mọi kho.

Nếu kho bắt buộc tiếp tục hoạt động khi mất kết nối, phải có quy trình dự phòng được phê duyệt: người chịu trách nhiệm, danh sách tạm, cách nhận dạng đơn vị gom, cách bàn giao vật lý, điều kiện đối soát và xử lý xung đột. Trạng thái “chờ đồng bộ” phải hiện rõ. Khi kết nối lại, không được coi tất cả thao tác tạm là đã được chấp nhận chỉ vì chúng đã được lưu trên thiết bị.

## 12. Quyền hạn và phân tách trách nhiệm

| Vai trò tham chiếu | Trách nhiệm có thể được giao |
|---|---|
| Nhân viên gom | Mở trong phạm vi được giao, thêm/lấy kiện khi đang mở, báo chênh lệch |
| Người chốt/kiểm đếm | Kiểm danh sách và thực tế, xác nhận đóng |
| Người niêm phong | Gắn và ghi nhận niêm phong đúng đơn vị, đúng phiên bản |
| Giám sát kho | Phê duyệt mở lại, xử lý sai lệch hoặc ngoại lệ trong giới hạn được giao |
| Bên bàn giao và bên nhận | Xác nhận phạm vi hàng, tình trạng niêm phong và ngoại lệ tại thời điểm chuyển trách nhiệm |

Đây là các trách nhiệm, không bắt buộc năm người khác nhau. Một kho nhỏ có thể cho một người kiêm nhiều vai trò, nhưng phải quyết định rõ trường hợp nào cần kiểm tra độc lập. Quyền quản trị hệ thống không mặc nhiên là quyền xác nhận đã kiểm đếm hàng ngoài thực tế.

Đối với lỗi nhập liệu, cần phân biệt sửa mô tả với thay đổi sự thật vận hành. Sửa chú thích không nên mở lại bao; thay đổi thành viên hoặc xác nhận một niêm phong khác phải đi đúng luồng có kiểm soát.

## 13. Sản phẩm mẫu: bổ sung kiện sau khi đã niêm phong

### 13.1. Dữ kiện giả định

Kho A gom hàng đi kho B. Bao `G-601`, vòng `R-01`, nhận các kiện `K-841`, `K-843`, `K-844`. Đơn hàng `DH-840` có hai kiện `K-841`, `K-842`; cả hai liên kết với vận đơn `VD-840`. Kiện `K-842` còn ở khu xử lý nhãn.

Quy tắc giả định của kho:

- Cho phép vận chuyển một phần nếu ghi nhận rõ kiện chưa đi.
- Đơn vị gom phải đóng và niêm phong hợp lệ trước khi bàn giao.
- Bổ sung sau niêm phong cần giám sát phê duyệt mở lại, kiểm lại danh sách và dùng niêm phong mới.
- Người gửi chỉ được mở lại khi chưa bàn giao.

### 13.2. Diễn biến và kết quả đúng

| Bước | Sự kiện | Kết quả cần ghi nhận |
|---|---|---|
| 1 | Mở `G-601/R-01` và nhận ba kiện | Thành viên hiện hành có đúng 3 mã kiện |
| 2 | Quét lại `K-841` | Không tăng thành 4; ghi kết quả đã có trong bao |
| 3 | Kiểm đếm 3 kiện, đóng bản `V1` | Bản `V1` có 3 kiện; `K-842` vẫn đang chờ, không đánh dấu đã đi |
| 4 | Gắn niêm phong `NP-901` và xác nhận hợp lệ | `NP-901` có hiệu lực cho `G-601/R-01/V1` |
| 5 | Nhân viên đưa `K-842` tới và quét thêm | Bị từ chối vì đã niêm phong; không đổi bản `V1` |
| 6 | Giám sát cho mở lại khi bao vẫn ở kho A | Ghi lý do, phê duyệt, kiểm tra và tháo/hủy hiệu lực `NP-901`; trạng thái quay về đang mở |
| 7 | Nhận thêm `K-842`, kiểm lại 4 kiện, đóng `V2` | `V2` có 4 mã kiện; `V1` còn nguyên trong lịch sử |
| 8 | Gắn và xác nhận `NP-902` | Niêm phong hiệu lực là `NP-902` gắn với `V2`; nhãn cũ hết hiệu lực |
| 9 | Bàn giao theo `V2` và `NP-902` | Hồ sơ bàn giao tham chiếu đúng phiên bản và niêm phong hiện hành |

Sau bước 8, hai kiện của `VD-840` đều đã được gom, nhưng chưa thể kết luận đã giao cho người nhận cuối hay đã thu COD. Sau bước 9 chỉ có thêm bằng chứng chuyển trách nhiệm trong chặng kho A đến kho B.

Nếu bước 6 diễn ra sau khi bao đã được bên vận chuyển nhận, kho A không tự mở lại để “sửa cho đủ”. Cần xử lý theo hồ sơ bàn giao, xác định người đang giữ hàng và thực hiện kiểm tra tại đúng nơi có hàng.

### 13.3. Hồ sơ đầu ra và bảng quyết định hoàn chỉnh

Sau khi hoàn tất chín bước, sản phẩm phân tích phải mô tả được hồ sơ sau. Các mã và quy tắc ở đây chỉ là dữ liệu giả định của tình huống, không phải mẫu mã bắt buộc của ngành.

| Hồ sơ | Nội dung và hiệu lực sau xử lý |
|---|---|
| Đơn vị gom | `G-601/R-01`, kho gửi A, kho nhận B; danh sách hiện hành `V2`, đã niêm phong |
| Bản chốt `V1` | Thành viên `K-841`, `K-843`, `K-844`; số kiện 3; lưu nguyên để tra cứu, không dùng cho bàn giao mới |
| Bản chốt `V2` | Thành viên `K-841`, `K-842`, `K-843`, `K-844`; số kiện 4; có xác nhận kiểm lại của người được giao trách nhiệm |
| Lịch sử niêm phong | `NP-901` gắn `V1`, đã hết hiệu lực theo sự kiện mở lại được phê duyệt; `NP-902` gắn `V2`, đang hiệu lực |
| Nhãn/bảng kê | Bản phát hành theo `V1` hết hiệu lực; bản hiện hành cùng tham chiếu `G-601/R-01/V2` và `NP-902` |
| Bàn giao | Tham chiếu `V2`, `NP-902`, bên giao, bên nhận, phạm vi nhận và bằng chứng xác nhận; không thay bằng sự kiện đóng |
| Hồ sơ vận đơn | `VD-840` có cả hai kiện được gom; chưa có bằng chứng giao người nhận cuối hoặc thu COD từ tình huống này |

Người thao tác, người phê duyệt, địa điểm và hai thời điểm thao tác/tiếp nhận phải lấy từ sự kiện thực tế, không điền mặc định bằng tài khoản quản trị.

| Quy tắc | Điều kiện và yêu cầu | Kết quả nghiệp vụ phải kiểm chứng |
|---|---|---|
| Q1 | Đang mở, kiện đúng chặng và chưa thuộc đơn vị khác | Thêm đúng một quan hệ chứa; số lượng bằng số mã kiện duy nhất hiện hành |
| Q2 | Quét lại `K-841` đã có hoặc gửi lại thao tác cũ | Không tăng số lượng; trả kết quả đã có/kết quả gốc, giữ dấu vết lần lặp |
| Q3 | Đã niêm phong `V1`, yêu cầu bổ sung `K-842` | Từ chối thay đổi thành viên; `V1` vẫn có 3 kiện, `NP-901` chưa tự mất hiệu lực |
| Q4 | Chưa bàn giao, người có quyền phê duyệt mở lại | Ghi phê duyệt và xử lý niêm phong cũ theo quy trình; chỉ sau đó mới cho thay đổi thành viên |
| Q5 | Đã thêm `K-842`, kiểm lại đủ 4 kiện, không còn yêu cầu chờ | Đóng thành `V2`, xác nhận `NP-902` đúng bản; không ghi đè `V1` hoặc `NP-901` |
| Q6 | Bàn giao bằng nhãn cũ hoặc niêm phong hết hiệu lực | Không xác nhận như hồ sơ hiện hành; yêu cầu kiểm tra và dùng đúng bản hoặc luồng ngoại lệ có quyền |
| Q7 | Đã bàn giao, kho A yêu cầu tự mở lại | Không cho kho A thay đổi đơn phương; chuyển xử lý cho chủ thể đang giữ hàng/theo hồ sơ điều chỉnh bàn giao |

### 13.4. Vì sao chọn thiết kế này?

1. **Định danh theo đơn vị, vòng và phiên bản:** Cùng một mã bao có thể được dùng lại; khóa `G-601/R-01/V2` giúp người nhận biết chính xác danh sách họ xác nhận, không nhầm với vòng cũ hoặc `V1`.
2. **Tách danh sách khỏi lịch sử niêm phong:** Danh sách thay đổi thì tạo phiên bản mới; niêm phong có lịch sử hiệu lực riêng. Nhờ vậy việc thay niêm phong không bị hiểu thành đã thêm kiện và lịch sử kiểm tra không mất đi.
3. **Tách trạng thái nội dung khỏi chuyển trách nhiệm:** Kho A chỉ mở lại theo quyền khi còn chịu trách nhiệm. Sau bàn giao phải xử lý với bên đang giữ hàng, tránh sửa hồ sơ tại nơi không có hàng thực tế.
4. **Không cộng gộp bằng chứng khác cấp:** Bốn kiện được gom không phải bốn lần giao, cũng không chứng minh đã thu tiền. Kết quả giao phải có bằng chứng giao hàng theo từng lần giao; COD phải đối chiếu bằng chứng thu và bảng kê tiền riêng.

## 14. Tiêu chí nghiệm thu theo tình huống

Các tiêu chí dưới đây dùng để thống nhất kết quả vận hành quan sát được, không chỉ kiểm tra thông báo trên màn hình.

### Tình huống A: Quét trùng kiện trong bao đang mở

**Cho trước:** `K-841` đã thuộc `G-601`, số thành viên là 3.  
**Khi:** cùng thao tác được gửi lại hoặc nhân viên quét kiện đó thêm lần nữa.  
**Thì:** danh sách vẫn có 3 thành viên; kết quả cho biết đã có hoặc trả kết quả thao tác gốc; nhật ký phân biệt lần nhận hợp lệ với lần lặp; không phát sinh sản lượng hay khối lượng cộng thêm.

### Tình huống B: Hai thiết bị nhận cùng kiện vào hai bao

**Cho trước:** hai bao đều đang mở và cùng cấp chứa.  
**Khi:** hai yêu cầu thêm cùng một kiện được xử lý gần nhau.  
**Thì:** chỉ tối đa một quan hệ chứa được chấp nhận; thiết bị còn lại nhận lý do xung đột và đơn vị đang giữ kiện; người dùng phải xác minh vị trí vật lý trước khi chuyển, không tự chuyển kiện chỉ để hợp thức hóa yêu cầu đến sau.

### Tình huống C: Đóng đồng thời với thêm kiện

**Cho trước:** danh sách đang được chốt.  
**Khi:** có yêu cầu thêm kiện trong khoảng chốt.  
**Thì:** kết quả xác định rõ kiện có thuộc phiên bản đã đóng hay bị từ chối; số lượng trên nhãn, bảng kê và danh sách chi tiết giống nhau; không có trạng thái màn hình báo đã nhận nhưng bản chốt lại thiếu mà không có cảnh báo xử lý.

### Tình huống D: Giao/vận chuyển một phần

**Cho trước:** vận đơn có hai kiện nhưng chỉ một kiện có mặt, chính sách cho phép đi một phần có ghi nhận.  
**Khi:** đóng bao chứa kiện có mặt.  
**Thì:** danh sách chỉ có kiện thực tế; kiện còn lại vẫn thể hiện vị trí/trạng thái chờ; vận đơn không được đánh dấu hoàn tất toàn bộ; tiền COD không bị chia theo tỷ lệ kiện hoặc ghi là đã thu chỉ từ thao tác đóng.

### Tình huống E: Sự kiện ngoại tuyến đến sau niêm phong

**Cho trước:** bao đã niêm phong theo `V1`; thiết bị còn một yêu cầu thêm chưa được chấp nhận.  
**Khi:** thiết bị kết nối lại và gửi yêu cầu đó.  
**Thì:** `V1` và niêm phong không bị sửa ngầm; yêu cầu được trả kết quả rõ hoặc đưa vào đối soát; có người nhận xử lý chênh lệch nếu bằng chứng cho thấy kiện nằm trong bao; không tự ghi nhận một lần bàn giao mới.

### Tình huống F: Thay niêm phong và dùng nhãn cũ

**Cho trước:** `NP-901` đã hết hiệu lực, `NP-902` là mã hiện hành cho `V2`.  
**Khi:** người bàn giao quét nhãn `V1` hoặc nhập `NP-901`.  
**Thì:** không được xác nhận như hồ sơ hiện hành; hiển thị sự khác biệt để kiểm tra; giữ lịch sử liên kết giữa hai lần niêm phong và các phiên bản; chỉ bàn giao khi đúng hồ sơ hoặc hoàn thành luồng ngoại lệ có quyền.

### Tình huống G: Lệch tiền COD trên báo cáo gom hàng

**Cho trước:** một vận đơn nhiều kiện được chia vào hai bao.  
**Khi:** lập báo cáo tổng hợp theo bao và đối chiếu bảng kê thu hộ.  
**Thì:** tổng nghĩa vụ COD không bị đếm hai lần do quan hệ kiện; tiền thực thu chỉ lấy từ hồ sơ thu hợp lệ; chênh lệch tiền được đưa về đối soát thu hộ, không sửa danh sách kiện hay trạng thái niêm phong để làm cân số.

## 15. Câu hỏi BA cần chốt với vận hành

Trước khi mô tả màn hình hoặc trường dữ liệu, cần có câu trả lời cho các câu hỏi sau:

1. Đơn vị gom là bao, lồng, pallet hay có nhiều cấp? Mã nào tái sử dụng và vòng sử dụng được phân biệt ra sao?
2. “Đóng” là khóa danh sách trên hệ thống, thao tác vật lý hay bao gồm cả hai? Ai xác nhận từng phần?
3. Khi nào được nhận kiện chỉ bằng mã vận đơn? Làm sao biết đúng kiện cụ thể trong vận đơn nhiều kiện?
4. Có cho xuất một phần vận đơn/đơn hàng không? Ai quyết định và báo cáo phần chưa đi ở đâu?
5. Bước đối chiếu nào là bắt buộc: đếm từng kiện, cân tổng, quét xác nhận hay kết hợp? Dung sai thuộc chính sách nào?
6. Bao nào phải niêm phong? Khi nào cần hai người kiểm tra? Mã niêm phong được cấp và hủy ra sao?
7. Ai có quyền mở lại trước bàn giao, và sau bàn giao phải xử lý qua ai?
8. Nếu mất kết nối, hàng có được rời kho không? Hồ sơ dự phòng nào được chấp nhận và ai chịu trách nhiệm đối soát?
9. Bên nhận xác nhận nguyên bao hay từng kiện? Chênh lệch được tính từ mốc nào và dựa trên bằng chứng gì?
10. Khi sửa sai, các bảng kê, nhãn và báo cáo đã phát hành được đánh dấu hết hiệu lực thế nào?

Sản phẩm phân tích nên làm rõ vòng đời, điều kiện chuyển trạng thái, phạm vi quyền, bộ bằng chứng và ngoại lệ tương ứng. Chỉ một bảng trường dữ liệu hoặc một sơ đồ “Mở → Đóng → Xuất” sẽ bỏ sót phần lớn tranh chấp thực tế.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Quét mã vận đơn một lần rồi ghi đủ mọi kiện của vận đơn vào bao | Nhầm hồ sơ vận chuyển với vật thể được quan sát; bảng kê có thể nhận cả kiện còn ở bàn xử lý | Chỉ nhận mã kiện được xác định duy nhất. Sai: quét `VD-840` rồi thêm hai kiện → Đúng: xác nhận `K-841`, còn `K-842` tiếp tục ở trạng thái chờ |
| Mỗi lần máy phát âm báo đều tăng số kiện | Không phân biệt thêm mới, gửi lại và quét trùng; số lượng/khối lượng bị tăng giả | Tách kết quả nghiệp vụ và mã thao tác gốc; quét lại `K-841` phải giữ số thành viên, không tạo sản lượng mới |
| Đóng xong vẫn cho yêu cầu ngoại tuyến chèn kiện vào bản đã niêm phong | Tin thời gian thiết bị thay cho điều kiện hiện hành; nhãn, danh sách và bằng chứng niêm phong không còn cùng nội dung | Kiểm tra trạng thái, phiên bản và yêu cầu còn chờ; chuyển sự kiện muộn sang từ chối/đối soát. Chỉ thay thành viên qua luồng mở lại có quyền và tạo bản chốt mới |
| Nhập mã được cấp rồi coi là đã niêm phong | Nhầm chuẩn bị mã với xác nhận thực hiện; bên nhận không có bằng chứng kiểm soát vật lý tương ứng | Tách cấp mã, ghi nhận đã gắn và kết quả kiểm tra. Chỉ xác nhận niêm phong khi đủ bằng chứng của đúng đơn vị/vòng/phiên bản |
| Sửa đè `NP-901` thành `NP-902`, tiếp tục dùng nhãn `V1` sau khi đóng `V2` | Chỉ quản lý trường hiện tại; mất lịch sử và dễ bàn giao theo nhãn không còn hiệu lực | Lưu sự kiện kết thúc hiệu lực mã cũ, liên kết mã mới với bản đúng; thu hồi/đánh dấu nhãn cũ và chặn xác nhận nó như bản hiện hành |
| Kho gửi tự mở lại hồ sơ sau khi bên vận chuyển đã nhận | Nhầm quyền sửa dữ liệu với quyền quyết định về hàng; trách nhiệm hai bên bị thay đổi đơn phương | Kiểm tra hồ sơ chuyển trách nhiệm, chuyển xử lý cho bên đang giữ hàng và luồng điều chỉnh được xác nhận; không cho bên gửi sửa trực tiếp danh sách cũ |
| Nhận nguyên bao được đánh dấu giao đủ và thu đủ COD | Gộp bằng chứng ở cấp bao với kết quả lần giao/tiền; có thể thu trùng nghĩa vụ của vận đơn nhiều kiện | Ghi rõ mức nhận nguyên bao; chỉ cập nhật giao theo bằng chứng giao hàng hợp lệ, cập nhật thực thu theo hồ sơ thu và bảng kê COD; không nhân tiền theo số kiện hoặc số bao |

## Bài thực hành

Các bài dưới đây độc lập, dùng dữ liệu giả định; không cộng dồn danh sách hoặc tiền giữa các bài.

### Bài 1. Chốt một danh sách cơ bản

Bao `G-810/R-02` đang mở để đi kho D, danh sách ban đầu rỗng. `K-A1` và `K-A2` thuộc `VD-A`, đều đã có tại kho, đúng chặng, chưa thuộc đơn vị gom khác. Các lần quét lần lượt là `K-A1`, `K-A2`, `K-A1`. Kiểm thực tế xác nhận đúng hai kiện này. Không còn yêu cầu chờ, không vi phạm giới hạn, chính sách cho phép đóng; chưa thực hiện niêm phong hay bàn giao.

Yêu cầu đầu ra: Lập bảng kết quả ba lần quét; ghi bản chốt `V1` gồm mã đơn vị/vòng, danh sách, số kiện và trạng thái. Nêu hai cam kết chưa được phép khẳng định từ việc đóng.

### Bài 2. Phân loại sự kiện đến muộn

Bao `G-820/R-01` đã đóng `V1` gồm `K-B1`, `K-B2`, đã xác nhận niêm phong `NP-820`, chưa bàn giao. Hệ thống lần lượt nhận:

1. `E11`: gửi lại đúng mã thao tác gốc đã nhận `K-B1` thành công trước lúc đóng.
2. `E12`: yêu cầu mới thêm `K-B3`, quét ngoại tuyến dựa trên danh sách lúc bao còn mở. Hiện đã xác minh `K-B3` vẫn ở khu chờ ngoài bao, không thuộc đơn vị khác.
3. `E13`: yêu cầu lấy `K-B2` ra, gửi chậm từ thiết bị; chưa có bằng chứng kiện đã được lấy ra và chưa có phê duyệt mở lại.

Chính sách không cho thay đổi bản đã đóng bằng sự kiện đến muộn. Yêu cầu đầu ra: Lập bảng ba kết quả xử lý, số thành viên `V1` sau mỗi kết quả và bằng chứng/việc cần làm tiếp theo. Giải thích vì sao không dùng thời gian thiết bị để xếp lại lịch sử rồi tính danh sách mới.

### Bài 3. Đối soát khi mất kết nối

Bao `G-720` đi kho C đang mở. Danh sách hợp lệ có `K-A`, `K-B`, `K-C`. Vận đơn `VD-X` gồm `K-A` và `K-D`; `K-D` đang ở bàn xử lý theo ghi nhận trước khi mất kết nối. Kho cho phép đi một phần nhưng phải theo dõi kiện chưa đi. Không được bàn giao khi còn yêu cầu cập nhật thành viên chưa có kết quả.

Thiết bị T1 quét lại `K-B`. Thiết bị T2 ghi một yêu cầu thêm `K-D` trong lúc mất kết nối, chưa nhận kết quả chấp nhận. Nhân viên kiểm thấy bốn kiện bên trong bao nhưng danh sách trung tâm mới có ba. Người giám sát đề nghị đóng ba kiện trước, nhập mã niêm phong rồi đồng bộ yêu cầu của T2 sau để kịp chuyến.

Yêu cầu đầu ra: Viết kết luận có lý do cho từng điểm sau:

1. Số thành viên hợp lệ hiện tại và chênh lệch cần xử lý.
2. Có thể đóng chính thức và niêm phong xác nhận ngay theo đề nghị không? Vì sao?
3. Cần xác minh điều gì về kiện thứ tư trước khi lập bản chốt?
4. Nếu yêu cầu thêm `K-D` được chấp nhận sau đối soát, hồ sơ đóng và niêm phong phải tham chiếu danh sách nào?
5. Có thể kết luận điều gì về giao hàng và COD của `VD-X`?

### Bài 4. Thiết kế nghiệm thu xuyên các hồ sơ

Bao `G-950/R-01/V1` có hai kiện `K-Y1`, `K-Z1`, đã kiểm đếm, niêm phong `NP-950` và bàn giao hợp lệ từ kho gửi sang bên vận chuyển theo `BG-950`. Bên nhận chỉ xác nhận nguyên bao cùng tình trạng niêm phong. Chính sách cho phép vận chuyển một phần; chỉ bên đang giữ hàng được khởi tạo xử lý mở lại tại nơi có hàng, theo phê duyệt giám sát.

`VD-Y` có `K-Y1`, `K-Y2`, nghĩa vụ COD toàn vận đơn là 600.000 đồng; `K-Y2` được xác minh vẫn ở khu chờ kho gửi, `VD-Y` chưa có kết quả giao và chưa thu tiền. Sau bàn giao, kho gửi nhận được yêu cầu ngoại tuyến cũ thêm `K-Y2` vào bao; chưa có kết quả chấp nhận, nhân viên đề nghị mở lại hồ sơ từ kho gửi để thêm nó. `VD-Z` chỉ có `K-Z1`, nghĩa vụ COD 200.000 đồng; sau đó có bằng chứng giao hàng và hồ sơ thu hợp lệ đúng 200.000 đồng. Báo cáo hiện ghi “đã thu theo `G-950`: 800.000 đồng” chỉ vì đã nhận bao. Ngoài hồ sơ thu của `VD-Z`, không có khoản thu nào khác.

Yêu cầu đầu ra: Viết sáu tiêu chí Cho trước–Khi–Thì, lần lượt kiểm tra: quyền mở lại sau bàn giao; yêu cầu ngoại tuyến; phạm vi bằng chứng nhận bao; báo cáo vận đơn đi một phần; ghi nhận thực thu; cách xử lý lệch COD. Kèm kết luận số tiền thực thu có bằng chứng, số tiền báo cáo thừa và hồ sơ cần đối soát; không sửa danh sách bao để cân tiền.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

### Đáp án Bài 1

| Lần quét | Kết quả | Số thành viên sau xử lý |
|---|---|---:|
| 1: `K-A1` | Chấp nhận thêm | 1 |
| 2: `K-A2` | Chấp nhận thêm | 2 |
| 3: `K-A1` | Đã có trong bao, không thêm lần hai | 2 |

Bản chốt: `G-810/R-02/V1`, thành viên `K-A1`, `K-A2`, số kiện 2, **đã đóng, chưa niêm phong**; tham chiếu bằng chứng kiểm đủ hai kiện và người xác nhận thực tế. Điều kiện đóng đều đạt theo đề nên có thể chốt hai mã duy nhất. Chưa được khẳng định đã niêm phong hoặc đã bàn giao vì chưa có bằng chứng của hai mốc này; cũng không suy ra đã giao cuối hay thu COD.

### Đáp án Bài 2

| Sự kiện | Kết quả và số thành viên `V1` | Bằng chứng/việc tiếp theo |
|---|---|---|
| `E11` | Trả kết quả thao tác gốc; vẫn 2 | Liên kết lần gửi lại với thao tác đã chấp nhận, không cộng số kiện/khối lượng |
| `E12` | Không chấp nhận thêm vào bản đã đóng; vẫn 2 | Ghi lý do trạng thái/phiên bản không còn cho phép; giữ thông tin `K-B3` đang ở khu chờ. Muốn bổ sung phải đề nghị luồng mở lại trước bàn giao theo quyền, không tự thực hiện |
| `E13` | Không áp dụng yêu cầu lấy ra; vẫn 2 | Ghi chưa được chấp nhận, giao người phụ trách xác minh vị trí `K-B2` và lịch sử thao tác. Nếu phát hiện sai lệch vật lý, tạm giữ theo quy trình; không tự xóa khỏi `V1` |

Thời gian thiết bị chỉ là dữ kiện đối chiếu, không phải quyền sửa một cam kết đã chốt và niêm phong. Xếp lại rồi áp dụng âm thầm sẽ khiến `NP-820` tham chiếu một nội dung khác với lúc xác nhận. Cả ba kết quả phải được phân biệt trong nhật ký: gửi lại đã có kết quả, yêu cầu thêm bị từ chối và yêu cầu lấy ra không được áp dụng/chờ xác minh.

### Đáp án Bài 3

1. Danh sách hợp lệ vẫn có 3 kiện; quét lại `K-B` không làm thành 4. Kiểm thực tế báo 4 nên có một chênh lệch, chưa được coi tự động là `K-D` chỉ vì có yêu cầu đang chờ.
2. Không. Đề đã quy định không bàn giao khi còn yêu cầu thành viên chưa có kết quả; đồng thời số kiểm thực tế chưa khớp danh sách. Nhập trước mã niêm phong không giải quyết thiếu bằng chứng. Cần giữ ở bước đối soát, chưa đóng chính thức hoặc xác nhận niêm phong cho một danh sách biết là chưa khớp.
3. Nhận dạng kiện thứ tư, kiểm tra đúng tuyến, vị trí thực tế, quan hệ chứa tại các đơn vị khác, tính hợp lệ của yêu cầu T2 và có thao tác lấy ra/chuyển đi nào liên quan không. Không chỉ so số lượng tổng hoặc coi ghi nhận vị trí trước mất kết nối là vị trí hiện tại.
4. Sau khi cả bốn kiện được xác minh và yêu cầu thêm có kết quả hợp lệ, chốt phiên bản chứa đúng bốn mã kiện; niêm phong thực tế và ghi nhận cho phiên bản đó. Nếu đã lỡ đóng trước, không chèn kiện vào bản cũ mà phải xử lý mở lại theo quyền, tạo bản chốt mới khi thay đổi thành viên.
5. Có thể xác định các kiện đã được gom theo hồ sơ sau xử lý. Chưa có bằng chứng đã giao cho người nhận cuối, chưa có kết quả lần giao và chưa có bằng chứng thu COD. Không được suy ra đã giao đủ hay đã thu đủ tiền vì đó là những cam kết khác.

### Đáp án Bài 4

1. **Cho trước** `BG-950` đã chuyển trách nhiệm, **Khi** kho gửi yêu cầu tự mở lại, **Thì** không cho thay đổi đơn phương; chuyển yêu cầu đến bên đang giữ hàng theo phê duyệt giám sát. Quyền thao tác phải phù hợp trách nhiệm và nơi có hàng.
2. **Cho trước** yêu cầu ngoại tuyến thêm `K-Y2` đến sau niêm phong/bàn giao và kiện được xác minh còn ở kho gửi, **Khi** xử lý đồng bộ, **Thì** không thêm vào `V1`; trả kết quả không chấp nhận theo trạng thái/phiên bản, lưu lý do và vị trí chờ. Yêu cầu cũ không chứng minh kiện nằm trong bao.
3. **Cho trước** bên nhận chỉ xác nhận nguyên bao và niêm phong, **Khi** ghi kết quả nhận, **Thì** giữ mức bằng chứng ở cấp đơn vị gom; không sinh xác nhận kiểm đủ từng kiện hoặc kết quả giao cuối. Phạm vi xác nhận không được mở rộng quá điều đã quan sát.
4. **Cho trước** `VD-Y` có hai kiện nhưng mới `K-Y1` đi, **Khi** lập báo cáo, **Thì** ghi vận chuyển một phần, giữ `K-Y2` tại khu chờ kho gửi và không đánh dấu hoàn tất toàn vận đơn. Nghĩa vụ COD 600.000 đồng chỉ ghi một lần theo `VD-Y`, không chia đôi theo số kiện.
5. **Cho trước** chỉ `VD-Z` có bằng chứng giao và thu hợp lệ 200.000 đồng, **Khi** tổng hợp thực thu, **Thì** ghi 200.000 đồng cho hồ sơ thu tương ứng, không ghi 800.000 đồng từ việc nhận bao. Bằng chứng giao không tự thay thế bằng chứng thu, và ở đây đề đã cung cấp cả hai cho `VD-Z`.
6. **Cho trước** báo cáo ghi 800.000 đồng nhưng chứng từ thu hợp lệ chỉ 200.000 đồng, **Khi** đối soát COD, **Thì** ghi lệch báo cáo thừa 600.000 đồng, đối chiếu nguồn tổng hợp với hồ sơ thu `VD-Z`, tình trạng chưa thu `VD-Y` và bảng kê COD; hiệu chỉnh báo cáo qua dấu vết có quyền. Chưa có căn cứ kết luận thất thoát tiền mặt, và không sửa `V1`, `BG-950` hay `NP-950` để cân tiền.

</details>

## Câu hỏi tự kiểm tra

1. “Đã đóng” và “đã bàn giao” khác nhau ở cam kết nào, dù cả hai đều có thể xuất hiện trên cùng bảng kê?
2. Vì sao một kiện được xuất hiện nhiều lần trong nhật ký nhưng chỉ thuộc tối đa một đơn vị gom hiện hành tại cùng cấp chứa?
3. Điều gì có thể sai nếu chọn bản ghi có thời gian thiết bị lớn nhất làm sự thật cuối cùng của danh sách?
4. Khi thay niêm phong mà không đổi thành viên, có bắt buộc tăng phiên bản danh sách không? Cần giữ lịch sử nào?
5. Vì sao niêm phong nguyên vẹn tại điểm nhận không đủ chứng minh danh sách đóng ban đầu là chính xác?
6. Tổng nghĩa vụ COD của một bao và tiền thực thu có thể khác nhau mà chưa phải thất thoát tiền không? Cần đối chiếu bằng chứng nào?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Đóng chốt nội dung đã được đối chiếu thành một phiên bản; bàn giao xác nhận chuyển trách nhiệm theo phạm vi hai bên chấp nhận. Một bảng kê có thể tham chiếu cả hai nhưng phải có bằng chứng và chủ thể xác nhận riêng, vì bao đóng xong vẫn có thể nằm ở kho gửi.
2. Nhật ký ghi cả thêm, lấy ra, gửi lại, bị từ chối và chuyển hợp lệ; danh sách hiện hành chỉ phản ánh quan hệ đang có hiệu lực. Cấm lặp mã kiện trong toàn bộ lịch sử sẽ xóa mất diễn biến hợp lệ; cho hai quan hệ cùng cấp có hiệu lực lại làm hai bên cùng nhận trách nhiệm một kiện.
3. Đồng hồ thiết bị có thể lệch, thao tác có thể gửi chậm hoặc dựa trên phiên bản cũ. Một bản ghi mới về thời gian không tự có quyền vượt điều kiện đóng/niêm phong/bàn giao; phải kiểm tra mã thao tác, trạng thái, phiên bản, bằng chứng vật lý và trách nhiệm hiện hành.
4. Không mặc định phải tăng: nếu quy trình kiểm soát cho phép và danh sách không thay đổi, có thể giữ phiên bản danh sách nhưng tạo lần niêm phong mới. Phải giữ mã cũ, lý do và thời điểm kết thúc hiệu lực, phê duyệt/bằng chứng kiểm tra, mã mới và liên kết đúng phiên bản; thay đổi thành viên thì cần bản chốt mới.
5. Niêm phong phản ánh kiểm soát tiếp cận sau một mốc, không tự xác nhận khâu đưa kiện vào trước đó làm đúng. Muốn kết luận đúng từng kiện phải dựa vào bằng chứng kiểm đếm, danh sách chốt và mức kiểm nhận phù hợp, không chỉ tình trạng bên ngoài của bao.
6. Có. Nghĩa vụ là khoản phải thu theo dịch vụ/vận đơn, còn thực thu là tiền đã ghi nhận từ lần giao/hồ sơ thu hợp lệ; hàng đang trung chuyển có thể chưa được thu. Cần đối chiếu kết quả từng lần giao, bằng chứng giao hàng, số phải thu được phê duyệt khi giao một phần, hồ sơ thu và bảng kê bàn giao COD; đồng thời loại cộng trùng vận đơn qua nhiều kiện/bao trước khi kết luận lệch tiền.

</details>

## Checklist nghiệm thu

- [ ] Mỗi đơn vị gom được nhận diện bằng mã và vòng sử dụng; không lẫn hồ sơ của vật chứa tái sử dụng.
- [ ] Điều kiện mở, đóng, niêm phong và mở lại có người chịu trách nhiệm, quyền thực hiện và bằng chứng chuyển trạng thái tương ứng.
- [ ] Quét mã vận đơn nhiều kiện không tự thêm các kiện chưa được xác định; kiểm thử một kiện không thuộc hai đơn vị gom hiện hành cùng cấp.
- [ ] Quét trùng/gửi lại không tăng số kiện, khối lượng hoặc sản lượng; vẫn phân biệt được với lần lấy ra rồi nhận lại hợp lệ.
- [ ] Lệnh đóng xử lý dứt điểm cập nhật đang chờ; nhãn, danh sách chi tiết và số kiểm thực tế khớp theo chính sách trước khi chốt.
- [ ] Bản chốt cũ vẫn tra cứu được; yêu cầu đến sai thứ tự/ngoại tuyến không sửa ngầm danh sách đã niêm phong hoặc đã bàn giao.
- [ ] Mã niêm phong hiệu lực gắn đúng đơn vị/vòng/phiên bản; không dùng đồng thời cho hai đơn vị, không xác nhận chỉ từ việc cấp mã.
- [ ] Luồng mở lại/thay niêm phong giữ lịch sử mã cũ, phê duyệt, kiểm tra và hiệu lực nhãn; chặn bàn giao bằng nhãn đã hết hiệu lực.
- [ ] Trước và sau bàn giao có kiểm tra chủ thể đang giữ trách nhiệm; mức xác nhận nguyên bao không biến thành xác nhận từng kiện hoặc giao cuối.
- [ ] Ca vận chuyển/giao một phần theo dõi kiện chưa đi, không tự hoàn tất vận đơn; COD không nhân theo kiện/bao, thực thu dựa trên hồ sơ thu và chênh lệch được đối soát riêng.

## Kết luận

Mở cho phép thay đổi thành viên; đóng cam kết một danh sách đã được đối chiếu; niêm phong gắn biện pháp kiểm soát vật lý với đúng danh sách đó. Bàn giao tiếp tục là một cam kết khác về trách nhiệm. Một quy trình tốt giữ được ranh giới giữa các cam kết, giải thích được từng lần quét và không sửa lịch sử âm thầm khi hàng, dữ liệu hoặc tiền thu hộ không khớp nhau.

## Tài liệu tham khảo

1. [GS1 — General Specifications](https://www.gs1.org/): Tra cứu nguyên tắc định danh đơn vị logistics, SSCC và nhãn logistics để phân biệt mã đơn vị gom với mã kiện hoặc vận đơn của doanh nghiệp.
2. [GS1 — EPCIS và Core Business Vocabulary](https://www.gs1.org/): Tra cứu mô hình sự kiện quan sát, quan hệ gom/tách đơn vị và ngữ nghĩa các bước nghiệp vụ; dùng để thống nhất ý nghĩa nhật ký chứ không mặc định mỗi lần quét là một chuyển trạng thái hợp lệ.
3. [UNECE/ILO/IMO — Code of Practice for Packing of Cargo Transport Units (CTU Code)](https://unece.org/): Tra cứu trách nhiệm giữa các bên, thông tin về đơn vị vận tải, kiểm tra và niêm phong trong chuỗi bàn giao. Phạm vi CTU khác bao/lồng nội bộ; chỉ vận dụng nguyên tắc phù hợp, không coi toàn bộ hướng dẫn CTU là yêu cầu bắt buộc cho mọi loại đơn vị gom.

Các liên kết dẫn tới trang gốc chính thức để tìm tài liệu theo tên. Điều kiện mở lại, miễn niêm phong, giới hạn tải, dung sai kiểm đếm và vận hành ngoại tuyến trong bài vẫn cần được doanh nghiệp phê duyệt theo phạm vi áp dụng của mình.
