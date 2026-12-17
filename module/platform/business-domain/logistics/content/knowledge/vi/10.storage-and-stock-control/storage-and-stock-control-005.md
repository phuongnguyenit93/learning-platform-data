# Quy tắc chọn lô theo yêu cầu xuất hàng của từng loại sản phẩm

> Chọn lô là chọn đúng phần hàng đủ điều kiện cho một yêu cầu cụ thể trước khi quyết định thứ tự lấy. Lô đến trước hoặc hết hạn sớm chỉ được ưu tiên trong tập đã thỏa mãn chủ hàng, đặc tính sản phẩm, trạng thái chất lượng, lượng chưa dành cho việc khác và điều kiện của nơi nhận; một quy tắc ưu tiên không có quyền bỏ qua các điều kiện đó.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt điều kiện được phép chọn lô với thứ tự FIFO/FEFO và ghi rõ phạm vi cùng lô của yêu cầu xuất.
- Tính lượng có thể cấp từ tồn thực giữ khi phần bị giữ chất lượng và phần đã dành có giao nhau.
- Lập bảng chọn/loại theo chủ hàng, phiên bản sản phẩm, ngày nhận, đơn vị lấy và căn cứ của từng quyết định.
- Thiết kế bước kiểm lại, thay phiên bản phân bổ và xử lý công việc ngoại tuyến mà không cấp trùng hoặc sửa sai lô trên giấy.
- Kiểm chứng lô/lượng qua kiện, vận đơn, lần giao, hàng hoàn và COD bằng tiêu chí nghiệm thu có thể quan sát.

Một kho có thể còn hàng của đúng mã sản phẩm nhưng vẫn không thực hiện được đơn xuất. Khách yêu cầu cùng một lô, lô gần hết hạn không đủ thời gian còn lại lúc nhận, hàng đang bị giữ hoặc một phần lượng đã dành cho đơn khác đều có thể khiến kết quả khác với con số tồn tổng. Người phân tích nghiệp vụ phải giải thích được vì sao một lô được chọn, một lô bị loại và phần yêu cầu nào vẫn còn mở.

Bài học xem xét việc chọn lô trong vận hành kho và nối kết quả đó với đóng kiện, bàn giao vận chuyển, giao nhận và thu hộ. Các mã, ngày, số lượng, ngưỡng và chính sách trong ví dụ là dữ liệu học tập của một doanh nghiệp giả định. Đây không phải hướng dẫn bảo quản chuyên ngành, điều kiện nhận gửi của một hãng hay quy định về hạn sử dụng áp dụng cho mọi sản phẩm.

## 1. Chốt đối tượng đang được chọn trước khi sắp thứ tự

Một **lô hàng sản phẩm** là phạm vi truy xuất được tổ chức quản lý bằng mã lô cùng các thuộc tính liên quan. Một lô có thể nằm ở nhiều vị trí hoặc trong nhiều kiện. Một pallet có thể chứa nhiều lô nếu quy cách cho phép. Vì vậy, mã vị trí, mã kiện, mã đơn và mã vận đơn không thể tự thay thế mã lô.

| Đối tượng | Câu hỏi nghiệp vụ | Vai trò trong chọn lô |
|---|---|---|
| Dòng đơn xuất | Cần giao sản phẩm, phiên bản, lượng và đơn vị nào? | Xác định nhu cầu chưa được đáp ứng và điều kiện riêng của người nhận |
| Phần tồn theo lô | Phần hàng thuộc chủ nào, lô nào, trạng thái nào, đang ở đâu? | Đơn vị xét đủ điều kiện và lượng có thể dành |
| Quyết định phân bổ | Phần lượng nào được dành cho dòng đơn nào theo quy tắc nào? | Ngăn cùng một phần hàng bị dành cho hai việc |
| Công việc lấy | Ai được lấy phần lượng nào ở vị trí nào? | Thực hiện quyết định đã có hiệu lực, chưa chứng minh đã lấy xong |
| Kiện đóng gói | Những dòng hàng và lô nào thực sự nằm trong vật thể này? | Liên kết kết quả lấy với kiểm đóng và bàn giao vật lý |
| Vận đơn | Hãng cung cấp dịch vụ cho phạm vi kiện nào? | Theo dõi vận chuyển, không thay bảng nội dung lô của từng kiện |
| Lần giao | Một lượt giao có kết quả gì cho từng kiện hoặc phần hàng? | Nối POD với phạm vi thực giao và COD tương ứng |

Một dòng đơn có thể được phân từ hai lô, rồi đóng thành hai kiện cùng vận đơn. Nếu một kiện bị trả về, không được đảo toàn bộ phân bổ của dòng đơn hoặc coi cả hai lô chưa từng xuất. Phải theo đúng phần hàng và bằng chứng thực hiện.

Cũng cần tách **lô sản phẩm** với **lô gửi/chuyến hàng**. “Lô gửi ngày D có ba vận đơn” là nhóm công việc vận chuyển. Nhóm này có thể chứa nhiều mã lô sản phẩm và không chứng minh các sản phẩm có cùng đặc tính hay cùng ngày hết hạn.

## 2. Tách điều kiện bắt buộc khỏi tiêu chí ưu tiên

Một bản quy tắc chọn lô nên có hai lớp rõ ràng. Lớp đầu loại những phần tồn không được phép sử dụng cho yêu cầu. Lớp sau xếp thứ tự những phần còn lại. Khi không đủ hàng sau khi lọc, kết quả đúng là thiếu nguồn phù hợp hoặc chờ quyết định có thẩm quyền, không phải tự nới điều kiện để đủ lượng.

### 2.1. Tập điều kiện phải đạt

| Nhóm kiểm | Dữ kiện cần có | Ví dụ điều kiện không đạt |
|---|---|---|
| Chủ hàng và quyền chỉ dẫn | Chủ theo hồ sơ, khách hợp đồng, người có quyền xuất | Cùng mã sản phẩm nhưng thuộc chủ khác; chưa có căn cứ chuyển chủ |
| Danh tính sản phẩm | Mã sản phẩm, phiên bản/quy cách, đơn vị và quan hệ đổi đơn vị | Khách cần phiên bản giấy mờ nhưng phần tồn là giấy bóng |
| Chất lượng và tình trạng | Kết quả kiểm có hiệu lực, phần lượng bị giữ, lý do chặn | Một phần lô chưa được chấp nhận hoặc đã có lệnh giữ mới |
| Thời gian và điều kiện còn lại | Loại ngày đang quản lý, ngày mốc dùng để xét, yêu cầu của khách | Đủ điều kiện lúc lập kế hoạch nhưng không đủ thời gian còn lại lúc dự kiến nhận |
| Thuộc tính lô | Màu, phiên bản thiết kế, mức phân loại hoặc thuộc tính đã xác nhận | Khách yêu cầu lô đã duyệt mẫu nhưng kho tự chọn lô khác cùng SKU |
| Lượng chưa dành trùng | Lượng đủ điều kiện và các phân bổ đang hiệu lực | Tồn thực tế tám nhưng hai đã dành cho đơn khác, không thể cấp thêm tám |
| Khả năng thực hiện | Vị trí được phép lấy, đơn vị đóng, thời gian bổ sung xuống vùng lấy | Hàng có trong kho nhưng chưa lấy được trong khung xuất đã chấp thuận |
| Phạm vi gom/tách | Cho phép nhiều lô, số lô tối đa, nguyên thùng hoặc nguyên kiện | Cần một lô cho toàn dòng nhưng chỉ có hai lô nhỏ cộng đủ |

Thiếu một thuộc tính bắt buộc phải được biểu diễn là **chưa đủ căn cứ**, không tự gán giá trị thuận lợi. Ví dụ, trường ngày trống không được đổi thành ngày xa trong tương lai để lô đứng cuối danh sách FEFO rồi vẫn được sử dụng.

Có thể có lượng cùng lô đạt ở vị trí này và đang giữ tại vị trí khác. Quy tắc phải áp dụng cho đúng phần tồn, không mặc định toàn bộ mã lô cùng một trạng thái. Ngược lại, nếu lệnh giữ mới áp dụng cho toàn lô thì mọi phần còn trong phạm vi đó phải bị chặn, kể cả phần đang được một đơn giữ chỗ.

### 2.2. Thứ tự ưu tiên trong tập đã đạt

- **FIFO:** ưu tiên theo mốc vào được quy định, thường là mốc nhận phù hợp của phần tồn. Phải nêu đó là ngày nhận ban đầu, ngày có thể dùng hay một mốc khác. Chuyển vị trí nội bộ hoặc in lại nhãn không tự làm hàng cũ thành hàng mới.
- **FEFO:** ưu tiên theo loại ngày giới hạn đã chọn cho sản phẩm. Trước khi xếp, vẫn cần kiểm điều kiện chất lượng và số ngày còn lại theo yêu cầu nhận. Lô có ngày gần nhất nhưng không đáp ứng yêu cầu không được chọn.
- **Lô được chỉ định:** chỉ lấy từ tập lô khách hoặc bộ phận có quyền đã duyệt. Nếu khách chỉ định L02 thì không được tự chọn L01 vì L01 có ngày gần hơn.
- **Một lô cho toàn phạm vi:** xét khả năng một lô đáp ứng đủ lượng và các điều kiện. Khi không lô nào đủ, không chia thành nhiều công việc nhỏ để lách yêu cầu một lô.
- **Giảm số lần mở thùng hoặc số vị trí:** có thể là tiêu chí phụ sau điều kiện bắt buộc và thứ tự ưu tiên đã chốt. Không tự ưu tiên ít thao tác hơn để bỏ qua FEFO hoặc lấy hàng sai chủ.

Nếu nhiều phần tồn bằng nhau theo tiêu chí chính, cần quy tắc phá hòa ổn định: chẳng hạn ngày nhận ban đầu, mã lô chuẩn hóa rồi mã vị trí. Việc chọn ngẫu nhiên mỗi lần tính lại làm khó giải thích tại sao hai đơn giống nhau nhận hai nguồn khác nhau. Quy tắc phá hòa là cấu hình của dịch vụ, không có một thứ tự phổ quát cho mọi kho.

## 3. Lựa chọn theo bản chất sản phẩm và yêu cầu người nhận

Không nên chỉ tạo một danh sách “nhóm A dùng FIFO, nhóm B dùng FEFO” rồi xem đó là toàn bộ yêu cầu. Cùng sản phẩm có thể có hai điều kiện xuất khác nhau theo khách, hợp đồng hoặc mục đích dùng.

| Tình huống hàng thông thường | Quy tắc nền có thể được chọn | Điều kiện riêng cần phân tích |
|---|---|---|
| Sổ tay cùng phiên bản, không quản lý ngày giới hạn | FIFO theo ngày nhận ban đầu | Đúng chủ, thiết kế, quy cách; không lấy bản năm trước cho yêu cầu phiên bản mới |
| Giấy ảnh đóng gói, doanh nghiệp quản lý ngày giới hạn chất lượng | FEFO trong phần đạt | Dùng loại ngày nào, số ngày còn lại tại mốc nhận, hồ sơ chưa rõ ngày được xử lý ra sao |
| Cuộn giấy trang trí cần đồng nhất màu | Chọn một lô hoặc tập lô được duyệt | Phạm vi đồng nhất là từng dòng, từng phòng hay toàn đơn; ai được duyệt trộn lô |
| Thiết bị đèn bàn quản lý theo số sê ri | Chọn lô phù hợp rồi xác định cá thể | Sê ri đang giữ/chờ kiểm/đã xuất không được dùng lại; bằng chứng phải tới cấp cá thể |
| Hàng đóng theo thùng, khách chỉ nhận nguyên thùng | Chọn lô cùng ràng buộc đơn vị lấy | Một thùng có mấy đơn vị; được mở thùng ở công đoạn nào; không làm tròn tăng lượng giao |
| Hàng khách gửi gia công đóng gói hoặc chuẩn bị riêng | Nguồn được chỉ định theo yêu cầu | Đúng chủ và phiên bản yêu cầu; tồn cùng mã của khách khác không là nguồn thay thế |

Các ví dụ trên là lựa chọn mô hình cần được chốt với vận hành và chủ hàng. Chúng không khẳng định một nhãn sản phẩm tự bắt buộc một thuật toán xuất cụ thể.

### 3.1. Làm rõ mốc tính thời gian còn lại

Khi điều kiện là “còn ít nhất 30 ngày lúc nhận”, hồ sơ quy tắc phải xác định:

1. Ngày giới hạn nào được dùng: ngày hết hạn theo hồ sơ, ngày chất lượng tốt nhất hoặc ngày nội bộ khác; không tráo ý nghĩa các trường này.
2. “Lúc nhận” là ngày nhận được chấp thuận ở đâu: kho của khách, điểm nhận hay người dùng cuối.
3. Cách tính ngày: ngày lịch hay ngày làm việc, múi giờ, lấy chênh lệch ngày hay thời lượng chính xác, biên bằng có đạt không.
4. Khi ngày dự kiến thay đổi, có cần tính lại trước khi lấy, khi bàn giao hãng hoặc trước khi giao hay không.
5. Khi thiếu ngày hoặc thiếu bằng chứng, ai giữ việc xác minh và phần hàng nào bị chặn.

Trong ví dụ ở mục 7, quy tắc giả định dùng **chênh lệch ngày lịch tại múi giờ dịch vụ**, không tính giờ lẻ; bằng 30 ngày được chấp nhận. Vì vậy, từ ngày nhận 10/04/2030 đến ngày giới hạn 10/05/2030 là 30 ngày và đạt. Nếu ngày nhận đổi thành 20/04/2030, cùng lô chỉ còn 20 ngày và không đạt. Đây là hai quyết định trên hai bộ dữ kiện, không phải thay đổi ngày giới hạn của lô.

### 3.2. Phạm vi “cùng một lô” phải đủ rõ

“Không trộn lô” có thể được hiểu theo nhiều cách:

- Mỗi kiện chỉ chứa một lô nhưng một dòng đơn được lấy từ nhiều lô.
- Mỗi dòng đơn chỉ lấy một lô, các dòng khác cùng đơn có thể khác.
- Toàn đơn hoặc một nhóm dòng phải cùng một lô tương thích.
- Khách chỉ định chính xác mã lô và không chấp nhận lô khác.

Bốn cách này dẫn đến phân bổ và kết quả thiếu hàng khác nhau. Nếu chỉ ghi một cờ “không trộn” mà không gắn phạm vi, bộ phận lấy, kiểm đóng và chăm sóc khách có thể đang thực hiện ba cách hiểu khác nhau. Bản phân bổ phải chỉ ra ràng buộc đang xét và nơi kiểm lại sau khi đóng.

## 4. Tính lượng có thể chọn mà không trừ hoặc cộng trùng

Tồn thực giữ không đồng nghĩa lượng còn có thể cấp cho một yêu cầu. Tuy nhiên, cũng không được trừ các tập bị giữ và đã dành hai lần nếu chúng giao nhau. Cách diễn đạt an toàn là xác định đúng tập phần hàng đạt, rồi loại phần đang thuộc phân bổ khác có hiệu lực.

Ví dụ một lô có 12 gói: ba gói bị giữ, bốn gói dành cho đơn khác, trong đó một gói vừa bị giữ sau phân bổ. Các tập cản trở có tổng hợp là 3 + 4 − 1 = 6 gói, nên còn sáu gói không thuộc hai tập đó. Không tính 12 − 3 − 4 = 5 rồi cho rằng kho thiếu thêm một gói. Phân bổ của đơn đang giữ gói vừa bị chặn phải được xét lại; không tự chuyển phần đó sang trạng thái hợp lệ chỉ vì đã được đặt trước.

Ở cấp dữ liệu nghiệp vụ, mỗi phần phân bổ cần biết ít nhất:

| Thông tin | Mục đích |
|---|---|
| Dòng nhu cầu và lượng còn mở | Không cấp lại phần đã hoàn tất hoặc phần đã hủy có căn cứ |
| Chủ, sản phẩm, lô, đơn vị và phần vị trí | Xác định chính xác nguồn đang được dành |
| Lượng và ràng buộc chia lô/đơn vị lấy | Kiểm đủ nhưng không lấy vượt hoặc phá cấu hình khách |
| Phiên bản quy tắc và mốc dữ liệu xét | Tái dựng lý do đã chọn nguồn tại thời điểm đó |
| Lý do chọn hoặc loại | Giải thích FEFO/FIFO và các trường hợp không đủ căn cứ |
| Trạng thái và hiệu lực phân bổ | Phân biệt đề xuất, đã dành, chuyển sang việc lấy, giải phóng hoặc không còn phù hợp |
| Công việc thực hiện liên quan | Ngăn lệnh cũ và lệnh thay thế cùng lấy một phần hàng |
| Người/quyền chấp thuận ngoại lệ | Không biến thao tác thủ công thành quyền bỏ qua điều kiện |

Hàng đang về có thể được lập kế hoạch cấp trước nếu quy trình cho phép, nhưng phải khác với hàng đã nhận đủ điều kiện để lấy. Một ngày dự kiến nhận hàng không thay thế bằng chứng tiếp nhận và chất lượng.

```mermaid
flowchart TD
    A["Dòng yêu cầu xuất và phiên bản điều kiện"] --> B["Xác định chủ, sản phẩm, lượng và mốc nhận"]
    B --> C["Khoanh nguồn tồn và phần lượng có căn cứ"]
    C --> D["Lọc chất lượng, thời gian, thuộc tính và quyền"]
    D --> E["Loại phần đã dành cho công việc khác"]
    E --> F["Xét phạm vi cùng lô và đơn vị lấy"]
    F --> G{"Nguồn phù hợp có đủ?"}
    G -->|Có| H["Xếp thứ tự FEFO, FIFO hoặc nguồn chỉ định"]
    H --> I["Chốt phân bổ và công việc có hiệu lực"]
    I --> J["Đối chiếu khi lấy và kiểm đóng theo lô"]
    J --> K["Bàn giao kiện với nội dung truy được"]
    G -->|Không| L["Giữ phần thiếu và giao người quyết định"]
    J --> M["Sai lệch hoặc điều kiện đổi: kiểm lại phạm vi"]
    M --> D
    L --> B
    K --> N["Đối chiếu giao, hoàn và COD riêng"]
```

## 5. Giữ hiệu lực từ lúc chọn đến lúc giao

Một phân bổ hợp lệ lúc 08:00 có thể không còn phù hợp lúc 10:00. Nguyên nhân có thể là ngày nhận dời, khách thay điều kiện cùng lô, một phần bị chặn chất lượng, lượng thực lấy thiếu hoặc vị trí không thể tiếp cận. Không nên vừa giữ lựa chọn cũ cho chắc, vừa cấp thêm lựa chọn mới mà không xử lý phạm vi trùng.

### 5.1. Các cổng cần kiểm lại

- **Trước phát hành việc lấy:** quy tắc, ngày nhận và phần tồn vẫn phù hợp; phân bổ có hiệu lực và không dành vượt.
- **Tại lấy thực tế:** mã lô/cá thể/đơn vị khớp; phần hàng thật sự có mặt và đủ điều kiện. Quan sát sai lệch không tự sửa kết quả tồn cho “đúng kế hoạch”.
- **Tại kiểm đóng:** mỗi kiện có bảng nội dung theo lô và lượng, tuân thủ yêu cầu trộn/nguyên thùng. Một mã quét vận đơn không chứng minh mọi kiện đều đúng lô.
- **Trước bàn giao vận chuyển khi có thay đổi đáng kể:** xét lại điều kiện theo mốc nhận mới hoặc hạn chế mới; người có quyền quyết định phần chưa xuất.
- **Khi hàng hoàn về:** giữ nguyên lô đã xuất, ghi nhận thực nhận hoàn và trạng thái kiểm riêng; không tự mở lại lượng khả dụng như thể hàng chưa ra khỏi kho.

Lịch mới trên màn hình chỉ là thông tin đầu vào. Nếu người lấy đang ngoại tuyến với lệnh cũ, cần xác định họ đã nhận giữ phần nào và đã dừng công việc chưa trước khi giao phần trùng cho người khác. Chuyển quyền công việc không đồng nghĩa hàng trên tay người cũ đã được trả lại hoặc đổi sang lô mới.

### 5.2. Giải quyết thiếu nguồn và ngoại lệ

| Tình huống | Hành động được mô hình hóa | Điều không được làm ngầm |
|---|---|---|
| Đủ tổng lượng nhưng không đủ một lô | Giữ yêu cầu thiếu điều kiện một lô; xin điều chỉnh đúng thẩm quyền hoặc chờ nguồn | Chẻ dòng/đơn thành nhiều dòng để che việc trộn |
| Lô ngày gần nhất không đủ thời gian còn lại | Loại với lý do; xét lô tiếp theo trong tập phù hợp | Sửa ngày nhận trên hệ thống để lô vượt kiểm |
| Chỉ còn phần đang giữ chất lượng | Giao hồ sơ kiểm/giải phóng cho người có quyền | Cho nhân viên lấy bỏ trạng thái giữ |
| Khách chấp thuận giao ít hơn | Tạo phạm vi giao từng phần và người xử lý lượng còn mở | Đổi lượng đơn gốc cho bằng lượng có sẵn mà không có căn cứ |
| Cần dùng lô khác đã chỉ định | Ghi đề nghị thay nguồn, phạm vi và bằng chứng chấp thuận | Dùng ghi chú tự do thay cho phê duyệt |
| Đã lấy sai lô nhưng chưa xuất | Chặn phần bị ảnh hưởng, đối chiếu vị trí/kiện và thực hiện trả–lấy lại có bằng chứng | Sửa số lô trên dòng dữ liệu mà giữ nguyên vật thể sai |
| Phát hiện sai sau bàn giao | Giữ lịch sử, xác định kiện/lần giao và cơ chế chặn hoặc xử lý theo quy trình | Đánh dấu hàng đã quay về khi mới gửi yêu cầu thu hồi |

Ngoại lệ phải nêu rõ điều kiện nào được điều chỉnh và điều kiện nào vẫn cứng. Chấp thuận trộn hai lô không tự cho phép dùng hàng bị giữ chất lượng hoặc hàng của chủ khác.

## 6. Nhật ký và báo cáo phải giải thích được quyết định

Quy tắc lựa chọn cần được nhìn qua ba loại kết quả khác nhau: **đã chọn**, **đã thực hiện** và **đã được người nhận chấp nhận**. Mỗi loại có thời điểm, phạm vi và bằng chứng riêng.

Một hồ sơ quyết định có thể dùng bảng:

| Nguồn xét | Lượng không dành trùng | Kết quả điều kiện | Thứ tự nếu đạt | Lượng chọn | Căn cứ |
|---|---:|---|---:|---:|---|
| Chủ A / SKU P / lô L1 | 4 | Không đạt thời gian còn lại | Không xếp | 0 | Ngày nhận và ngưỡng của bản yêu cầu |
| Chủ A / SKU P / lô L2 | 6 | Đạt | 1 | 6 | Quy tắc FEFO đang hiệu lực |
| Chủ A / SKU P / lô L3 | 5 | Đạt | 2 | 4 | Phần bù còn thiếu, cho phép nhiều lô |

Bảng trên là minh họa cách ghi lý do, không phải kết quả của mọi đơn. Báo cáo không nên chỉ lưu tên “FEFO” mà bỏ tập lô đã bị loại. Nếu không giữ căn cứ, người kiểm tra có thể tưởng nhân viên đã bỏ qua lô gần nhất trong khi lô đó thực sự không đạt điều kiện khách.

Đối với sự kiện quét và tải lên:

- Lưu mốc sự việc, mốc tiếp nhận dữ liệu và mốc chấp nhận kết quả theo mô hình vận hành; bản ghi tải lên muộn không tự là thao tác mới.
- Cùng định danh sự kiện được gửi lại chỉ có một hiệu lực đã xác minh. Hai định danh khác nhau vẫn có thể báo cùng kết quả thực tế; cần cơ chế phát hiện xung đột, không chỉ đếm mã bản tin.
- Bản sửa phải chỉ ra khẳng định cũ, phạm vi sửa, căn cứ, người duyệt và ảnh hưởng dẫn xuất. Không dùng việc sửa tên lô để xóa sai lệch vật lý.
- Báo cáo tại một mốc dữ liệu phân biệt “chưa có căn cứ đã lấy” với “đã xác minh không lấy”. Sau khi nhận được bằng chứng hợp lệ, báo cáo mới có thể có kết luận hồi cứu, trong khi ảnh chụp báo cáo cũ vẫn được giải thích.

GS1 EPCIS cung cấp mô hình tham khảo để mô tả đối tượng, địa điểm, thời gian và bối cảnh sự kiện. Tên chuẩn hoặc việc có dữ liệu sự kiện không tự quyết định lô nào được phép xuất trong hợp đồng của doanh nghiệp; điều kiện đó vẫn phải được chủ hàng và vận hành chốt.

## 7. Ví dụ hoàn chỉnh: chọn lại lô khi ngày nhận đổi và lấy thực tế bị thiếu

### 7.1. Dữ kiện và chính sách của dịch vụ giả định

Ngày lập kế hoạch là **01/04/2030**, múi giờ dịch vụ UTC+07:00. Chủ `CH-A` yêu cầu thực hiện dòng `DH-950/D1`: mười gói giấy ảnh `GP-A`, mỗi gói có COD 50.000 đồng. Tổng COD kế hoạch là **500.000 đồng**; phí vận chuyển trả riêng, không nằm trong COD.

Bản yêu cầu `R1` quy định:

- Ngày nhận dự kiến đã chấp thuận: 10/04/2030; khi thay đổi phải xét lại trước khi phát hành công việc lấy.
- Còn tối thiểu 30 ngày lịch tại ngày nhận, xét theo ngày giới hạn chất lượng đã xác minh của lô; bằng 30 được chấp nhận.
- Dòng được lấy từ nhiều lô phù hợp, nhưng mỗi kiện đóng chỉ chứa một lô; được giao từng kiện và giữ phần thiếu để xử lý tiếp.
- Ưu tiên FEFO trong tập đạt; phá hòa bằng ngày nhận ban đầu rồi mã lô. Không có trùng ngày trong dữ liệu này.
- Hàng bị giữ chất lượng, hàng chưa rõ ngày và hàng chủ khác không được dùng. Không có dữ liệu đặt trước trên phần đang bị giữ trong bảng, nên có thể đọc các lượng ở đây như các tập không giao nhau.

Tại 08:00 D0, kho có:

| Chủ / lô | Thực giữ | Bị giữ chất lượng | Đã dành cho đơn khác | Ngày giới hạn | Còn tại 10/04 | Lượng có thể xét cho DH-950 |
|---|---:|---:|---:|---|---:|---:|
| CH-A / L-A | 4 | 0 | 0 | 20/04/2030 | 10 ngày | 0, không đạt 30 ngày |
| CH-A / L-B | 8 | 0 | 2 | 10/05/2030 | 30 ngày | 6 |
| CH-A / L-C | 6 | 1 | 0 | 25/05/2030 | 45 ngày | 5 |
| CH-A / L-D | 5 | 0 | 0 | 01/05/2030 | 21 ngày | 0, không đạt 30 ngày |
| CH-A / L-E | 3 | 0 | 0 | Chưa xác minh | Chưa tính được | 0, chờ căn cứ |
| CH-A / L-F | 7 | 0 | 2 | 30/06/2030 | 81 ngày | 5 |
| CH-B / L-X | 10 | 0 | 0 | 30/06/2030 | 81 ngày | 0, khác chủ |

Mười gói của CH-B không làm tăng khả năng cấp của CH-A. Bốn gói L-A và năm gói L-D tuy có ngày gần hơn vẫn bị loại trước khi xếp FEFO.

### 7.2. Quyết định ban đầu và thay đổi có căn cứ

Tại 08:05, quyết định `PB-V1` dành **L-B sáu gói + L-C bốn gói** cho dòng D1. Đây mới là phân bổ, chưa lấy thực tế, chưa đóng kiện, chưa có bàn giao hãng. Hai gói L-B đã dành cho đơn khác vẫn giữ nguyên phạm vi của đơn đó.

Tại 08:20, khách đề nghị nhận ngày **20/04/2030**; đến 08:30 người có quyền chấp thuận bản `R2`. Bộ phận kho xác nhận công việc lấy từ V1 chưa được phát hành cho người thực hiện. Tại ngày nhận mới:

| Lô | Số ngày còn lại | Quyết định cho R2 |
|---|---:|---|
| L-A | 0 | Không đạt |
| L-B | 20 | Không đạt, kể cả sáu gói đang dành cho D1 |
| L-C | 35 | Đạt, tối đa năm gói không bị giữ |
| L-D | 11 | Không đạt |
| L-E | Chưa rõ | Chờ căn cứ, không chọn |
| L-F | 71 | Đạt, tối đa năm gói sau phần dành cho đơn khác |

Hồ sơ `PB-V2` thay thế V1 trong phạm vi D1: giải phóng sáu L-B, bổ sung một L-C để tổng C là năm, rồi dành năm L-F. Không cộng V1 và V2 thành hai mươi gói nhu cầu. Phân bổ mới đúng là **C5 + F5 = 10**. Bốn L-C đã dành cho cùng dòng ở V1 không bị tính thành phần đặt trước của đơn khác rồi trừ lần nữa.

Nếu bằng chứng cho thấy người cũ đã lấy một phần V1 khi ngoại tuyến, không được dùng ngay đường xử lý trên. Khi đó phải kiểm phần thực giữ và dừng/chuyển công việc trước, không giả định “chưa tải kết quả” là “chưa làm”. Tình huống chính đã nêu rõ chưa phát hành việc lấy, nên không có hai người cùng thực hiện V1/V2.

### 7.3. Nhật ký thực hiện, lấy thiếu và giao từng phần

| Mốc / sự kiện | Phạm vi và bằng chứng | Kết quả được ghi |
|---|---|---|
| 08:40 D0, phát hành `CV-C` và `CV-F` | Mỗi việc tham chiếu PB-V2, R2, chủ/lô/lượng/vị trí | Chỉ có mười gói được dành cho D1; chưa coi đã lấy |
| 09:00, `EV-C` | Người lấy đối chiếu đúng lô C, lấy năm gói, kiểm đóng xác nhận | Năm gói C trong kiện `K-01`; COD của kiện 250.000 |
| 09:10, `EV-F` trên thiết bị ngoại tuyến | Trong năm gói F định lấy, một gói có bất thường bao bì được xác nhận và bị giữ; chỉ bốn gói được lấy/kiểm đóng | Bốn gói F trong `K-02`, COD 200.000; một gói D1 chưa được thực hiện, có người xử lý nguồn thay |
| 09:35, thiết bị gửi `EV-F` hai lần | Cùng định danh và cùng nội dung thực hiện | Một kết quả lấy bốn gói; không thành tám gói và không tạo kiện thứ ba |
| 09:40, bản quét vị trí C phát sinh 08:55 đến muộn | Chỉ mô tả bước trước khi kiểm đóng | Giữ lịch sử hợp lệ, không đưa K-01 từ đã đóng về chưa lấy |
| 10:00, bàn giao hãng theo `VD-950` | Hãng xác nhận nhận K-01 và K-02 theo bảng kê: C5, F4 | Chín gói đã vào vận chuyển; dòng đơn vẫn còn một gói chưa gửi |
| 20/04, `LG-01` | Người nhận nhận K-01 có POD hợp lệ; K-02 chưa giao vì người nhận hẹn lại | C5 đã giao, thu 250.000; F4 vẫn do bên giao giữ, chưa có COD thực thu |
| 21/04, `LG-02` | Người nhận từ chối K-02 theo chính sách; chủ hàng duyệt hoàn | Giữ kết quả lần giao, mở hoàn đúng K-02; chưa được ghi kho đã nhận hoàn |
| 22/04, `NH-HOAN-01` | Kho nhận đúng K-02/F4 với chứng từ hoàn, kiểm chất lượng theo quy trình | Nhận giữ bốn F; ban đầu chờ kiểm, sau đó ba được chấp nhận, một còn chờ xác minh |
| Kỳ nộp tiền, `BK-COD-01` | Hai dòng thô cùng phiếu thu 250.000; người thu xác nhận chỉ thu một lần, quỹ thực nhận 240.000 | Thực thu 250.000, không phải 500.000; chênh nộp 10.000, chưa đối soát xong |

Sau quan sát lúc 09:10, bản ghi mới về gói F bị giữ không làm hai gói F đã dành cho đơn khác biến mất. Bộ phận phân bổ cần xác định một gói thiếu của D1 và nguồn thay hợp lệ. Không được lấy hai gói của đơn khác hoặc ghi năm F đã xuất để làm kế hoạch trông đủ.

Việc khách từ chối K-02 trong ví dụ không được dùng để kết luận lô F sai điều kiện chất lượng ban đầu; lý do từ chối và kết quả kiểm hoàn là hai dữ kiện cần có căn cứ riêng. Tương tự, một gói bao bì bất thường lúc lấy không chứng minh cả lô F hỏng.

### 7.4. Sản phẩm đầu ra và các phép đối chiếu

**Bảng thực hiện dòng D1:**

| Phạm vi | Lượng | Căn cứ / việc còn mở |
|---|---:|---|
| Nhu cầu đã chấp thuận | 10 | R2; chưa có căn cứ hủy hoặc giảm nghĩa vụ |
| Đã bàn giao vận chuyển | 9 | K-01 C5 + K-02 F4 |
| Chưa từng gửi | 1 | Thiếu nguồn phù hợp sau giữ một gói F; người điều phối nguồn tiếp tục xử lý |
| Đã giao người nhận | 5 | K-01/POD/LG-01 |
| Đã nhận hoàn | 4 | K-02/NH-HOAN-01, không tính thêm là hàng được giao |
| Phần nhu cầu chưa được thực hiện thành công | 5 | Bốn đã hoàn và một chưa gửi; cách giao thay/hủy phải có quyết định riêng |

Ba phép đối chiếu khác nhau đều cần giữ:

- Nhu cầu 10 = chín đã gửi + một chưa gửi.
- Chín đã gửi = năm giao thành công + bốn đã nhận hoàn trong dữ liệu cuối tình huống.
- Nhu cầu 10 = năm đã giao + năm chưa thực hiện thành công, khi chưa có căn cứ giảm nhu cầu.

**Bảng lô F liên quan:** tại trước xuất, bảy F được quản lý gồm hai dành cho đơn khác, bốn chuyển vào K-02 và một bị giữ tại nguồn. Khi K-02 xuất rồi hoàn đủ bốn, kho nhận giữ lại bốn này theo hồ sơ hoàn, không phải một sự kiện nhập mua mới. Sau kiểm hoàn, ba trong bốn được chấp nhận; một còn chờ. Nếu chưa có thay đổi nào khác, kho đang giữ bảy F gồm hai vẫn dành cho đơn khác, một bị giữ từ lúc lấy, ba phần hoàn đã được chấp nhận và một phần hoàn còn chờ. Lượng có thể xét tự do cho nhu cầu mới tối đa là ba, chưa xét các điều kiện ngày nhận mới hoặc việc phân bổ lại đã được duyệt.

**Bảng COD:** K-01 thực thu 250.000; K-02 không thu; một gói chưa gửi không có thực thu. Dòng thô 500.000 gồm hai bản của cùng phiếu thu, nên kết quả sau đối chiếu là 250.000. Quỹ nhận 240.000 làm phát sinh thiếu nộp 10.000; không sửa lượng giấy đã giao hay giảm COD kế hoạch để ép khớp tiền. Chưa có dữ kiện xác nhận chuyển tiền cho chủ hàng.

Các lựa chọn thiết kế có lý do:

1. **Lọc trước xếp:** loại L-A/L-D và phần khác chủ dù chúng có sẵn, giữ đúng điều kiện R1/R2.
2. **Lưu phiên bản thay nguồn:** giải thích được tại sao từng chọn B rồi chuyển C/F, không làm PB-V1 trông như chưa từng tồn tại.
3. **Giữ nội dung kiện theo lô:** khi K-02 hoàn, truy được đúng F4, không ảnh hưởng C5 đã giao.
4. **Tách thiếu lấy, hoàn và chênh tiền:** ba việc khác nhau có người xử lý và căn cứ kết thúc khác nhau.
5. **Không tự cấp dùng hàng hoàn:** ngăn ba gói đạt và một gói chờ bị nhập thành bốn gói khả dụng ngay lúc xe về.

Nhánh độc lập: nếu R1 yêu cầu **một lô duy nhất cho cả mười gói**, không lô đủ điều kiện nào có mười gói tự do trong bảng ban đầu. Kết quả là chưa phân bổ đủ theo điều kiện, không được lấy B6+C4. Nhánh này thay một điều kiện của đề để kiểm cách xử lý; không cộng thêm vào hàng hoặc tiền của tình huống chính.

## 8. Quy tắc nghiệm thu có thể quan sát trên hồ sơ

| Mã | Dữ kiện kiểm thử | Kết quả phải thấy |
|---|---|---|
| AC-01 | Hai chủ có cùng SKU và ngày giới hạn | Nhu cầu CH-A không lấy lượng CH-B khi chưa có căn cứ chuyển chủ/quyền |
| AC-02 | Lô gần ngày nhất không đủ thời gian còn lại | Bị loại trước xếp FEFO, ghi lý do và phiên bản điều kiện |
| AC-03 | Số ngày còn lại bằng đúng ngưỡng cho phép | Kết quả theo quy tắc biên đã chốt, không phụ thuộc người thao tác |
| AC-04 | Hai lô cùng đạt, có phần dành cho đơn khác | Chỉ phần chưa dành trùng được chọn; không cấp vượt lượng có thể dùng |
| AC-05 | Một lô không đủ, tổng hai lô đủ nhưng khách cấm trộn | Không tự chia dòng hoặc nhiều kiện để vượt yêu cầu một lô |
| AC-06 | Ngày nhận đổi sau khi đã phân bổ nhưng chưa phát hành lấy | Đánh giá lại nguồn, thu hồi hiệu lực đúng phạm vi và chốt bản thay thế |
| AC-07 | Người lấy chưa tải kết quả khi điều phối định thay nguồn | Xác minh thực hiện/nhận giữ trước khi cấp phần trùng cho người khác |
| AC-08 | Lấy thực tế ít hơn phân bổ | Giữ số thực lấy, phần thiếu, lý do và người xử lý; không sửa thành đủ kế hoạch |
| AC-09 | Cùng kết quả lấy được gửi lại | Không tăng lượng lấy, số kiện, nghĩa vụ xuất hoặc khoản COD |
| AC-10 | Một kiện của vận đơn nhiều kiện được giao | Chỉ phần hàng trong POD được chấp nhận hoàn tất; trạng thái tổng vẫn thể hiện phần còn lại |
| AC-11 | Kiện có nhiều gói hoàn về | Nhận hoàn theo đúng lô/lượng, trạng thái kiểm riêng, chưa tự cấp dùng toàn bộ |
| AC-12 | Phiếu thu có hai bản và bảng kê nộp thiếu | Loại hiệu lực trùng có căn cứ, giữ khoản thiếu nộp, không điều chỉnh dữ liệu lô để cân tiền |

Bộ tiêu chí này là hợp đồng hành vi cho tình huống học tập. Khi triển khai thực tế, phải thay cấu hình số ngày, phạm vi trộn, quyền chấp thuận và các mốc bằng chính sách đã được xác nhận, không sao chép nguyên các ngưỡng mẫu.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả trong vận hành | Cách sửa cụ thể |
|---|---|---|
| Chạy FEFO trên mọi tồn rồi mới kiểm chủ/chất lượng | Có thể dành nguồn sai chủ hoặc đang bị giữ, sau đó phải thu hồi nhiều việc đã phát hành | Lọc đủ điều kiện trước; báo lý do loại theo từng phần nguồn |
| Tính ngày còn lại tại ngày lập kế hoạch thay vì mốc nhận đã chốt | Hàng đủ lúc chọn nhưng không đáp ứng điều kiện lúc khách nhận | Gắn phép xét với ngày nhận/phiên bản; xét lại khi mốc thay đổi |
| Đồng nhất ngày hết hạn và ngày chất lượng tốt nhất | Chọn sai trường và giải thích sai khả năng dùng hàng | Định nghĩa loại ngày theo sản phẩm/chính sách; thiếu dữ liệu thì chờ căn cứ |
| Trộn lô bằng cách tách một dòng thành nhiều lệnh lấy | Phá yêu cầu đồng nhất dù tổng lượng vẫn đủ | Kiểm ràng buộc trên phạm vi dòng/nhóm gốc, không chỉ trên từng lệnh con |
| Trừ cả lượng giữ và lượng dành mà không xét giao nhau | Báo thiếu giả hoặc điều chỉnh tay khó kiểm soát | Mô hình phần lượng và quan hệ tập; xử lý phân bổ bị chặn riêng |
| Chỉ sửa tên lô trên nội dung kiện sau khi lấy sai | Dữ liệu nhìn đúng nhưng vật thể vẫn sai, POD không truy được nguồn thật | Chặn kiện, kiểm vật lý, ghi trả/lấy lại hoặc xử lý hậu xuất theo quyền |
| Ghi hàng hoàn thành tồn khả dụng ngay khi xe đến | Hàng chờ kiểm hoặc đang tranh chấp có thể bị cấp cho đơn khác | Tách nhận giữ hoàn, kết quả kiểm và quyền cấp dùng với căn cứ riêng |
| Dùng số dòng quét hoặc dòng bảng kê để tính lượng/COD | Gửi lại khi mất mạng tạo xuất và thu tiền giả | Đối chiếu danh tính sự kiện, kết quả thực tế và phạm vi; giữ log thô nhưng không nhân hiệu lực |

## Bài thực hành

### Bài 1: FIFO không thay điều kiện phiên bản

Chủ A cần 12 cuốn sổ `ST-7` phiên bản bìa V2, cho phép nhiều lô. Lô N1 có tám cuốn V1 nhận ngày 01/03; N2 có bảy cuốn V2 nhận ngày 05/03, hai cuốn đã dành cho đơn khác; N3 có mười cuốn V2 nhận ngày 08/03, một cuốn đang giữ chất lượng. Không có tập giao nhau trong dữ liệu. Chính sách dùng FIFO theo ngày nhận ban đầu trong tập đạt. Hãy lập bảng loại/chọn, lượng từng lô và phần còn mở. Nêu điều thay đổi nếu toàn dòng phải cùng một lô.

### Bài 2: Biên ngày nhận và nguyên thùng

Một dòng cần 16 gói giấy ảnh, chỉ nhận nguyên thùng tám gói và một lô trong mỗi thùng; cho phép hai lô trên dòng. Ngày nhận 10/04/2030, yêu cầu tối thiểu 30 ngày lịch, bằng ngưỡng được phép. Lô P có một thùng tám gói, ngày giới hạn 10/05; lô Q có mười gói nhưng gồm một thùng kín tám và hai gói rời, ngày giới hạn 25/05. Hai lô đều đạt các điều kiện khác, FEFO. Hãy lập phân bổ và giải thích vì sao lượng rời không được tự tính là một thùng. Sau khi ngày nhận chuyển thành 20/04 trước phát hành lấy, còn cấp được bao nhiêu theo đúng điều kiện?

### Bài 3: Đã dành không có nghĩa đã giao

Dòng D3 cần sáu gói, COD 40.000 đồng/gói, cho phép giao tách. Phân bổ hợp lệ là lô R bốn gói và lô S hai gói; đóng thành KR và KS. Cả hai đã được hãng nhận. KR giao thành công có POD và thu 160.000; KS thất bại rồi hoàn đủ hai gói, đang chờ kiểm kho. Một bản gửi lại của cùng phiếu thu KR làm bảng kê thô có hai dòng 160.000; quỹ xác nhận nhận 150.000. Hãy lập bảng thực hiện nhu cầu, lượng được coi là khả dụng từ hàng hoàn, COD thực thu/nộp/chênh và ít nhất ba điều kiện nghiệm thu chống đếm trùng hoặc đóng sớm.

### Bài 4: Thay phân bổ khi lệnh lấy cũ chưa rõ kết quả

Dòng D4 cần chín tấm lót bàn cùng quy cách của chủ A, cho phép nhiều lô và giao thiếu có theo dõi; không quản lý ngày giới hạn. FIFO theo ngày nhận ban đầu. Lô M nhận trước có 14 tấm thực giữ, ba bị giữ chất lượng, năm đã dành cho đơn khác; trong năm đó có hai cũng nằm trong ba bị giữ. Lô N nhận sau có ba tấm, đều đạt và chưa dành. Không có phần giao nhau nào khác.

Bản V1 đã dành đúng lượng theo FIFO và phát hành hai công việc tương ứng. Sau đó bộ phận chất lượng ban hành giữ **toàn bộ lô M**; người lấy M đang ngoại tuyến, chưa rõ kết quả. Đến khi kiểm trực tiếp, kho xác minh người đó đã lấy bốn tấm M vào xe đẩy nội bộ, chưa lấy bốn tấm M còn lại; công việc N chưa lấy tấm nào. Kho lập bằng chứng dừng cả hai việc, đưa bốn M vào vùng giữ và xác nhận chưa có kiện nào bàn giao hãng. Không có biến động nào khác; N vẫn đạt.

Hãy lập sản phẩm đầu ra theo bốn yêu cầu:

1. Tính lượng có thể chọn ban đầu và phân bổ V1, giải thích phần giao nhau.
2. Viết quyết định tại lúc chưa biết kết quả ngoại tuyến: phần nào phải chặn, việc gì phải xác minh trước khi thay nguồn?
3. Sau bằng chứng dừng/nhận giữ, lập V2, bảng lượng còn thiếu và tình trạng lượng M; nêu cách xử lý năm tấm đang dành cho đơn khác.
4. Viết ít nhất bốn tiêu chí nghiệm thu gồm bản quét cũ đến muộn, không cấp trùng, giữ chất lượng và liên kết V1/V2. Không coi việc sửa mã lô trên bản ghi là thay hàng vật lý.

<details>
<summary>Đáp án gợi ý cho Bài 1–4</summary>

**Bài 1:** N1 bị loại vì V1, không được chọn chỉ vì nhận sớm. N2 có năm cuốn tự do, N3 có chín cuốn đạt chưa dành. FIFO chọn N2 năm và N3 bảy, đủ 12. Nếu bắt buộc một lô cho cả dòng thì N2 chỉ có năm, N3 chỉ có chín; không lô nào cấp đủ 12. Cần chờ nguồn hoặc có quyết định sửa điều kiện, không tự trộn như phương án ban đầu.

**Bài 2:** Với ngày nhận 10/04, P còn đúng 30 ngày nên đạt; lấy một thùng P tám và một thùng Q tám. Hai gói Q rời vẫn là lượng sản phẩm nhưng không đáp ứng đơn vị lấy nguyên thùng đã chốt. Khi ngày nhận thành 20/04, P còn 20 ngày, bị loại; Q còn 35 ngày và cấp được một thùng tám. Thiếu tám theo cấu hình, không tự mở/chia/đóng gộp phần lẻ để báo đủ 16.

**Bài 3:** Sáu gói yêu cầu = sáu đã gửi; sáu đã gửi = bốn giao + hai đã nhận hoàn. Chỉ bốn được tính thực hiện thành công, hai còn cần quyết định giao thay hoặc giảm nhu cầu. Hai gói hoàn đang chờ kiểm không được coi là khả dụng tự do. COD thực thu 160.000, không phải 320.000; quỹ 150.000 nên thiếu nộp 10.000. Các kiểm tra có thể gồm: gửi lại phiếu KR không sinh thu thứ hai; POD KR không đóng KS; xác nhận nhận hoàn KS không tự chuyển trạng thái kiểm đạt; chênh tiền giữ người xử lý và không sửa bốn gói thực giao để khớp quỹ.

**Bài 4:**

1. M có lượng bị cản trở là 3 + 5 − 2 = 6, nên lượng tự do đủ điều kiện là 14 − 6 = 8. N có ba. FIFO chọn M8 + N1 = 9 ở V1; hai tấm vừa giữ vừa dành chỉ bị loại một lần. Hai tấm đó vẫn là phần phân bổ khác cần xử lý vì không còn phù hợp, không vì bị trùng tập mà trở thành hàng đạt.
2. Khi lệnh giữ toàn M có hiệu lực, chặn lấy/đóng/xuất M trong phạm vi đó và đánh dấu V1 cần xử lý. Chưa có kết quả tải lên không chứng minh chưa lấy: phải xác minh người giữ, bốn tấm đã lấy, bốn chưa lấy và hiệu lực công việc cũ; chưa giao nguồn thay thế trên giả định lệnh cũ đã dừng. Ghi nhận mốc lệnh giữ, phạm vi ảnh hưởng và người chịu trách nhiệm làm rõ.
3. Sau xác minh dừng và nhận giữ bốn M, kết thúc hiệu lực công việc cũ theo căn cứ, giải phóng phần dành D4 của V1 rồi chốt V2 **N3**, còn thiếu **sáu**. N1 của cùng D4 ở V1 không bị cộng thành nhu cầu thứ hai hoặc bị trừ thêm như đơn khác. Tồn M trong toàn kho vẫn 14 vì xe đẩy là vị trí nội bộ: cả 14 bị giữ, gồm bốn đã lấy rồi chuyển vùng giữ và mười chưa lấy; không có M khả dụng. Năm M dành cho đơn khác là phân bổ bị chặn cần thông báo người phụ trách để xử lý riêng, không tự giải phóng để cấp D4. Bảng nhu cầu: chín = ba được dành ở V2 + sáu chưa có nguồn; **chưa có lượng đã gửi/đã giao**.
4. Bộ tiêu chí mẫu:
   - Khi chưa có bằng chứng dừng việc M, yêu cầu cấp thay phải để trạng thái chờ xác minh, không tạo hai công việc còn hiệu lực cho cùng phần hàng.
   - Khi bản quét lấy M của V1 tới muộn, lưu sự việc theo mốc thực hiện và đối chiếu hồ sơ giữ/nhận lại; không cộng thêm bốn, tự khôi phục V1 hoặc mở xuất M.
   - Khi toàn M đang bị giữ, mọi phần M phải bị chặn xuất, kể cả phần đã dành hoặc đã ở xe đẩy; chỉ người có quyền với căn cứ mới giải phóng chất lượng.
   - Khi V2 có hiệu lực, truy được V1, lý do thay, bằng chứng dừng và nguồn N3; tổng nhu cầu vẫn chín và phần thiếu sáu vẫn có người xử lý.
   - Khi chỉ sửa tên lô M thành N trên bản ghi mà chưa có thao tác thay hàng được kiểm chứng, kiểm đóng phải từ chối: vật thể M không trở thành N.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao FEFO không phải là quyền dùng lô có ngày gần nhất trong toàn bộ kho?
2. Khách nói “không trộn lô”, người phân tích cần chốt phạm vi nào trước khi viết quy tắc?
3. Một phần hàng vừa bị giữ vừa đã dành cho đơn khác có làm giảm lượng tự do hai lần không? Phân bổ bị chặn có được xem là hợp lệ không?
4. Ngày nhận đổi sau phân bổ nhưng trước khi gửi hàng ảnh hưởng gì đến căn cứ chọn lô? Có được sửa ngày giới hạn của lô cho phù hợp không?
5. Vì sao bản quét đến muộn không được tự kéo kiện từ đã kiểm đóng về chưa lấy, và vì sao chỉ chống trùng mã sự kiện chưa đủ?
6. Khi một kiện đã giao còn kiện kia hoàn, các bằng chứng nào quyết định lô/lượng đã thực hiện, lượng hoàn có thể cấp lại và khoản COD cần đối soát?

<details>
<summary>Đáp án gợi ý cho Câu hỏi 1–6</summary>

1. FEFO chỉ xếp thứ tự trong tập đã đạt điều kiện về chủ, sản phẩm, chất lượng, thời gian còn lại, phần chưa dành và quy cách lấy. Lô gần ngày nhất nhưng không đạt phải bị loại có lý do; chọn nó để đủ lượng sẽ phá điều kiện của yêu cầu.
2. Cần chốt một lô trên từng kiện, từng dòng, nhóm dòng hay toàn đơn, cùng danh sách lô được phép và quyền đổi điều kiện. Tách thành nhiều kiện không khắc phục yêu cầu cùng lô trên toàn dòng, nên phạm vi phải theo nhu cầu gốc.
3. Không. Phải loại hợp của hai tập cản trở, không trừ phần giao hai lần. Phân bổ đang giữ phần không đạt cần được xét lại hoặc chặn; việc đã dành không miễn kiểm chất lượng và không tự biến thành lượng dùng được.
4. Phải đánh giá lại điều kiện thời gian tại ngày nhận mới, hiệu lực phân bổ và thực trạng công việc đã phát hành. Quyết định mới cần phiên bản và căn cứ, không sửa ngày giới hạn là thuộc tính của nguồn để làm kết quả đạt giả.
5. Mốc tiếp nhận bản tin không thay mốc xảy ra nghiệp vụ và quan hệ trước/sau đã xác minh. Cần lưu lịch sử, kiểm xung đột trước khi đổi trạng thái; hai mã sự kiện khác nhau vẫn có thể báo cùng một kết quả vật lý nên còn phải đối chiếu phạm vi kiện, công việc và lượng thực hiện.
6. Bảng nội dung kiện theo lô, xác nhận hãng nhận và POD từng lần giao xác định phần đã gửi/đã giao. Chứng từ nhận hoàn xác định hàng về, còn kết quả kiểm và quyền cấp dùng quyết định khả dụng; phiếu thu được chấp nhận, bảng kê và chứng từ nộp quyết định COD, không lấy tổng COD kế hoạch hay số dòng quét thay cho thực thu.

</details>

## Checklist nghiệm thu

- [ ] Đã ghi rõ chủ, mã/phiên bản sản phẩm, đơn vị, lượng nhu cầu còn mở và người có quyền chỉ dẫn.
- [ ] Đã tách bộ điều kiện bắt buộc khỏi FIFO/FEFO, nguồn chỉ định và quy tắc phá hòa.
- [ ] Đã chốt loại ngày, ngày nhận dùng để xét, múi giờ, cách đếm ngày và kết quả tại biên bằng ngưỡng.
- [ ] Đã mô tả phạm vi cùng lô và nguyên thùng; kiểm thử đủ tổng lượng nhưng không đủ một lô/đơn vị lấy.
- [ ] Đã tính lượng có thể cấp theo đúng phần tồn và xử lý giao nhau giữa giữ chất lượng với phân bổ khác.
- [ ] Đã lưu nguồn bị loại, lý do, phiên bản quy tắc và mốc dữ liệu để tái dựng kết quả chọn.
- [ ] Đã kiểm ngày nhận hoặc chất lượng thay đổi sau phân bổ, với cổng chặn và người xử lý phần thiếu.
- [ ] Đã xác minh dừng công việc/nhận giữ trước thay nguồn khi thiết bị ngoại tuyến; bản quét trùng hoặc đến muộn không nhân lượng hay tự khôi phục bản cũ.
- [ ] Đã đối chiếu lô/lượng thật trong từng kiện qua bàn giao, POD từng lần giao và nhận/kiểm hoàn, không đóng cả dòng từ một kiện đã giao.
- [ ] Đã tách COD kế hoạch, thực thu, thực nộp, chuyển chủ và chênh lệch; bảng kê gửi lại không tạo khoản thu thứ hai.

## 9. Ghi nhớ khi chốt quy tắc chọn lô

Một quy tắc dùng được phải giải thích được cả lựa chọn lẫn việc không lựa chọn. Hãy bắt đầu từ nhu cầu và phạm vi điều kiện, khoanh phần tồn đủ căn cứ, loại phần không được dùng hoặc đã dành trùng, rồi mới áp dụng FEFO/FIFO hay nguồn chỉ định. Giữ quyết định có phiên bản và kiểm lại tại những điểm dữ kiện có thể đổi.

Kết quả cuối không dừng ở một mã lô trên lệnh lấy. Phải truy được lô và lượng thật trong từng kiện, phạm vi hãng nhận, kết quả từng lần giao, hàng hoàn và các khoản thu/nộp. Cùng một dòng đơn có thể vừa có phần đã giao, vừa có hàng hoàn và lượng chưa xuất; một trạng thái tổng hoặc một số COD kế hoạch không được che khuất những phần đó.

## Tài liệu tham khảo

1. [Microsoft Learn: Reserve the same batch for a sales order](https://learn.microsoft.com/en-us/dynamics365/supply-chain/sales-marketing/reserve-same-batch-sales-order): tra cứu ví dụ ràng buộc một lô cho dòng bán và các điều kiện có thể cản trở việc dành lô. Hành vi sản phẩm này không được xem là quy tắc bắt buộc của mọi kho.
2. [Microsoft Learn: Reserve inventory quantities](https://learn.microsoft.com/en-us/dynamics365/supply-chain/inventory/reserve-inventory-quantities): đối chiếu ý nghĩa dành tồn và nhu cầu kiểm lại phân bổ khi ngày đơn thay đổi; không sao chép thao tác cấu hình hệ thống vào tiêu chí nghiệp vụ của tình huống.
3. [Oracle NetSuite: FEFO Lot Assignments](https://docs.oracle.com/en/cloud/saas/netsuite/ns-online-help/article_161009052865.html): tra cứu phân biệt FEFO/FIFO và khái niệm thời gian còn lại theo nhu cầu khách trong mô hình phân lô của sản phẩm.
4. [GS1: EPCIS and CBV Linked Data Model — ObjectEvent](https://ref.gs1.org/epcis/ObjectEvent): tham khảo cách mô tả đối tượng, địa điểm, thời điểm và bối cảnh của sự kiện để giữ được dấu vết lấy, bàn giao, giao và hoàn; không dùng một trường sự kiện để suy ra toàn bộ quyền xuất hoặc đối soát COD.
