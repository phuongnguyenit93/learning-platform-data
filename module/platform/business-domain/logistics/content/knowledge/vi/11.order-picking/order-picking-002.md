# Xử lý thiếu tồn trước khi phát hành yêu cầu lấy hàng

> **Trọng tâm bài học:** Phân tích đúng phần nhu cầu còn mở và nguồn tồn đủ điều kiện trước khi đưa yêu cầu lấy hàng vào thực hiện, đặc biệt khi chỉ đủ một phần hoặc phải chờ bổ sung. **Nguyên tắc cốt lõi:** Chỉ phát hành lượng vừa được bảo đảm về nguồn vừa được phép thực hiện; phần chưa phát hành phải tiếp tục có số lượng, người phụ trách và mốc kiểm lại, không bị che khuất bởi trạng thái của toàn đơn.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt thiếu tại kệ lấy, thiếu tồn đủ điều kiện, thiếu do cạnh tranh phân bổ và thiếu thời gian đáp ứng.
2. Tính lượng khả dụng và lượng chưa phát hành mà không trừ trùng nguồn bị chặn hoặc phát hành lại phần đang thực hiện.
3. Thiết kế cổng phát hành gắn với quyền tách thực hiện, giữ hàng, bổ sung vị trí và phiên bản nhu cầu hiện hành.
4. Lập hồ sơ theo dõi phần còn thiếu có nguồn dự kiến, người chịu trách nhiệm, hạn kiểm lại và liên kết phần đã phát hành.
5. Viết tiêu chí nghiệm thu cho tranh chấp nguồn, gửi lại yêu cầu khi mất kết nối, quét trùng và thông điệp đến sai thứ tự.
6. Kiểm chứng quan hệ dòng nhu cầu, phần lấy, kiện, vận đơn, lần giao và COD để việc tách thực hiện không nhân bản hàng hoặc tiền.

## 1. Quyết định cần đưa ra trước khi người lấy hàng bắt đầu

Trong vận hành kho, yêu cầu lấy hàng là chỉ dẫn có phạm vi cụ thể: lấy mặt hàng nào, số lượng bao nhiêu, từ nguồn nào, phục vụ phần nhu cầu nào và phải hoàn tất lúc nào. Phát hành yêu cầu khi nguồn hàng chưa đủ điều kiện dễ biến một vấn đề lập kế hoạch thành nhiều sự cố tại hiện trường: nhân viên đi đến vị trí trống, giữ xe đẩy chờ hàng, lấy nhầm lô hoặc báo hoàn tất thiếu mà bộ phận giao nhận không biết.

Bài này dùng “lấy hàng” theo nghĩa **picking trong kho để thực hiện đơn**, không phải yêu cầu tài xế đến lấy kiện tại người gửi. Điểm kiểm soát nằm trước khi chỉ dẫn picking được phép đưa vào thực hiện. Một số hệ thống tách giải phóng đơn cho kho, lập đợt xử lý và tạo công việc lấy hàng thành các bước riêng; không nên mặc định chúng luôn xảy ra đồng thời.

Xử lý thiếu tồn không chỉ là chọn “chờ hàng” hay “giao một phần”. Người phân tích nghiệp vụ phải làm rõ:

- Nhu cầu nào đang thiếu, tại kho nào, của chủ hàng nào và ở đơn vị tính nào?
- Thiếu thực sự trên nguồn tồn đủ điều kiện hay chỉ thiếu ở vị trí lấy hàng?
- Phần còn hàng có được phép tách thực hiện không? Ai chấp nhận thay đổi đó?
- Khi nào nguồn hàng trở thành chắc chắn đủ điều kiện để phát hành công việc?
- Phần chưa thực hiện còn bao nhiêu, ai chịu trách nhiệm và được xem xét lại lúc nào?
- Sự kiện quét mã hoặc xác nhận đến muộn có làm phát hành trùng, tăng tồn giả hay đổi trạng thái sai không?

Đầu ra đúng không nhất thiết là một yêu cầu lấy hàng. Đầu ra cũng có thể là quyết định giữ nhu cầu, yêu cầu bổ sung vị trí lấy, phương án chuyển kho hoặc một hồ sơ ngoại lệ có người xử lý. Mục tiêu là chỉ phát hành **phạm vi có thể và được phép thực hiện**, đồng thời không làm mất phần nhu cầu còn lại.

## 2. Xác định đúng đối tượng và phạm vi thiếu

### 2.1. Không dùng một chữ “đơn” cho mọi đối tượng

| Đối tượng | Ý nghĩa trong quyết định thiếu tồn | Không được suy ra chỉ từ đối tượng này |
|---|---|---|
| Đơn hàng | Cam kết thương mại và các dòng nhu cầu của khách | Đã có hàng sẵn ở kho hoặc đã giao thành công |
| Dòng nhu cầu | Mã hàng, số lượng, điều kiện lô, hạn dùng, đơn vị tính và hạn đáp ứng | Mọi lượng tồn cùng mã đều thay thế được cho nhau |
| Phân bổ hoặc giữ hàng | Lượng đủ điều kiện được dành cho nhu cầu xác định | Hàng đã được lấy khỏi vị trí |
| Yêu cầu/công việc lấy hàng | Chỉ dẫn thực hiện một phạm vi đã được duyệt | Đã đóng kiện, có vận đơn hoặc đã thu tiền |
| Kiện hàng | Đơn vị đóng gói thực tế, có danh sách nội dung riêng | Tương đương toàn bộ đơn hàng |
| Vận đơn | Hồ sơ vận chuyển cho một hoặc nhiều kiện theo mô hình dịch vụ | Mỗi đơn chỉ có một vận đơn hoặc mọi kiện đã được giao |
| Lần giao | Một lần nhân viên giao nhận thực hiện giao cho người nhận | Một kiện chỉ có một lần giao |

Thiếu sáu sản phẩm ở một dòng nhu cầu khác với thiếu một kiện. Trước khi đóng gói, chưa thể dùng số kiện dự kiến thay cho số lượng sản phẩm còn thiếu. Tương tự, không tăng “số lượng đã đáp ứng” chỉ vì đã tạo thêm một vận đơn cho phần giao sau.

### 2.2. Khóa nguồn hàng đủ điều kiện

Mỗi phép kiểm tra phải chỉ ra phạm vi nguồn tồn. Tùy hoạt động, các chiều quyết định có thể gồm:

- Chủ sở hữu hàng, pháp nhân hoặc hợp đồng gửi kho.
- Kho, khu vực, vị trí và khả năng di chuyển đến vị trí lấy.
- Mã hàng, biến thể, quy cách và đơn vị tính.
- Trạng thái chất lượng: được phép xuất, chờ kiểm, cách ly, hư hỏng.
- Lô, số sê-ri, hạn dùng và hạn sử dụng tối thiểu còn lại khi khách nhận.
- Cam kết khác đang chiếm giữ lượng hàng đó.
- Ràng buộc đơn: cùng lô, nguyên bộ, nguyên thùng, không tách chuyến hoặc tuyến nhận hàng xác định.

Ví dụ, hệ thống hiển thị 100 chai cùng mã nhưng 30 chai thuộc chủ hàng khác, 20 chai chờ kiểm và 40 chai đã giữ cho các đơn trước. Không thể kết luận 100 chai sẵn sàng cho đơn mới. Nếu khách yêu cầu một lô duy nhất có 15 chai, việc còn tổng cộng 20 chai ở bốn lô cũng chưa chứng minh đáp ứng được.

Không tự ý nới ràng buộc để biến thiếu thành đủ. Một yêu cầu hạn dùng tối thiểu có thể thuộc hợp đồng hoặc yêu cầu an toàn của khách; thay đổi phải được phê duyệt theo đúng thẩm quyền và lưu lại phạm vi áp dụng.

## 3. Đọc tồn kho: có hàng chưa chắc lấy được

### 3.1. Bốn lớp cần tách biệt

| Lớp thông tin | Câu hỏi nghiệp vụ | Ví dụ |
|---|---|---|
| Tồn vật lý ghi nhận | Kho đang ghi nhận bao nhiêu hàng tại thời điểm chốt? | Có 50 cuốn sổ trong W1 |
| Tồn đủ điều kiện chưa cam kết | Bao nhiêu được phép dành cho nhu cầu đang xét? | Sau loại trừ hợp lệ còn 24 cuốn |
| Tồn tiếp cận được cho picking | Bao nhiêu đã ở vị trí lấy hoặc sẽ được bổ sung kịp? | Chỉ 6 cuốn ở kệ lấy, 18 ở khu dự trữ |
| Nguồn cung tương lai | Bao nhiêu đang dự kiến đến, chưa đủ căn cứ xuất? | Lệnh chuyển 6 chai sẽ tới ngày mai |

Nếu còn đủ hàng phù hợp trong khu dự trữ của cùng kho nhưng kệ lấy thiếu, vấn đề chính là **bổ sung vị trí lấy hàng**. Nếu cả kho chỉ còn sáu chai đủ điều kiện trong khi cần mười hai, bổ sung nội bộ không thể tạo ra sáu chai còn thiếu.

Nguồn cung tương lai có thể dùng để lập kế hoạch. Không nhập nó vào tồn hiện tại chỉ vì đã có lịch xe, thông báo gửi hàng hoặc xác nhận đặt mua. Trường hợp cho phép lập công việc phụ thuộc nguồn hàng sắp đến phải được mô tả như một luồng riêng có điều kiện, không đánh đồng với lấy hàng từ tồn sẵn có.

### 3.2. Tính lượng khả dụng mà không trừ hai lần

Trong một mô hình đơn giản, các nhóm đã tách biệt hoàn toàn:

```text
Khả dụng = Tồn vật lý trong phạm vi xét
          - Hàng không đủ điều kiện xuất
          - Hàng đã cam kết cho nhu cầu khác
```

Công thức này chỉ đúng khi hai nhóm bị trừ **không chồng lấn** và không còn loại trừ liên quan nào khác. Nếu một pallet vừa cách ly vừa nằm trong báo cáo giữ hàng, trừ cả hai tổng sẽ làm giảm tồn hai lần. Nên dùng số khả dụng có nguồn và quy tắc rõ ràng của hệ thống quản lý tồn, rồi đối chiếu thành phần khi có bất thường.

Cũng không trừ lại lượng đã được giữ cho chính đơn đang kiểm tra như thể đó là cam kết của đơn khác. Với một dòng đã có giữ hàng hợp lệ, cần nhìn đồng thời lượng đã được bảo đảm cho dòng và lượng còn có thể bổ sung, thay vì chỉ nhìn cột “chưa giữ”.

Mỗi kết luận phải gắn với thời điểm hoặc phiên bản dữ liệu. Con số đúng lúc 08:00 có thể không còn đúng lúc 08:10 khi một đơn ưu tiên khác đã giữ hàng. Ảnh chụp báo cáo giúp giải thích quyết định nhưng không thay thế việc kiểm tra và giữ hàng tại cổng phát hành.

### 3.3. Chuẩn hóa số lượng trước khi so sánh

Một thùng gồm 12 chai không được so trực tiếp với nhu cầu 12 thùng. Cần lưu đơn vị giao dịch, đơn vị tồn cơ sở và quy tắc quy đổi được áp dụng. Khi có hàng cân đo hoặc quy cách thay đổi, không tự tạo hệ số quy đổi chỉ để khớp số lượng.

Phạm vi nhu cầu còn mở cần loại trừ chính xác lượng đã hoàn tất, đã hủy hợp lệ và đã phát hành trước đó nhưng vẫn đang xử lý. Tùy mô hình, các lượng này có thể được biểu diễn ở các lớp khác nhau; đặc tả phải nêu lớp nào là nguồn xác nhận cuối cùng.

Một đối chiếu hữu ích ở cấp dòng nhu cầu là:

```text
Nhu cầu hiệu lực = Đã hoàn tất + Đang thực hiện + Chưa phát hành
```

Các nhóm phải loại trừ lẫn nhau. “Đã hoàn tất” ở đây phải được định nghĩa rõ theo mục tiêu kiểm soát, chẳng hạn đã hoàn tất xuất kho, không tự đổi sang nghĩa đã giao khách. Lượng đã phát hành nhưng chưa lấy xong nằm ở “đang thực hiện”, không trở lại “chưa phát hành” sau mỗi lần chạy kế hoạch.

## 4. Phân loại thiếu trước khi chọn cách xử lý

| Loại thiếu | Dấu hiệu để xác minh | Hướng xử lý phù hợp | Điều không nên làm |
|---|---|---|---|
| Thiếu tại kệ lấy | Tổng nguồn phù hợp trong kho đủ, nhưng vị trí lấy chưa đủ | Bổ sung nội bộ, xác nhận đúng vị trí và thời hạn | Đặt mua thêm ngay hoặc cộng hàng di chuyển thành tồn mới |
| Thiếu tồn đủ điều kiện | Tổng vật lý có nhưng chất lượng, lô hoặc hạn dùng không đạt | Kiểm tra nguồn khác; xử lý chất lượng theo quy trình | Đổi trạng thái chất lượng để chạy kịp chuyến mà không có căn cứ |
| Thiếu do cạnh tranh phân bổ | Nhiều nhu cầu tranh cùng nguồn hợp lệ | Áp dụng thứ tự ưu tiên đã duyệt, giữ hàng có kiểm soát | Cho từng nhân viên tự giành hàng hoặc âm thầm lấy phân bổ của đơn khác |
| Thiếu do sai lệch dữ liệu | Sổ có hàng nhưng vị trí trống, quét chưa cập nhật hoặc sai đơn vị | Kiểm tra chứng cứ, đếm theo phạm vi; xử lý điều chỉnh có thẩm quyền | Điều chỉnh tăng để đủ số trên màn hình |
| Thiếu thực tế toàn nguồn được phép | Sau đối chiếu vẫn ít hơn nhu cầu | Chờ, tách thực hiện, chuyển kho, thay thế hoặc hủy phần theo phê duyệt | Phát hành đủ nhu cầu rồi yêu cầu người lấy tự xoay xở |
| Thiếu thời gian đáp ứng | Có nguồn phù hợp nhưng không bổ sung hoặc chuyển kịp hạn | Đổi cam kết hoặc tuyến theo quyền hạn, thông báo ảnh hưởng | Gọi “đủ tồn” và bỏ qua giờ đóng chuyến |

Các loại có thể cùng xuất hiện. Một dòng thiếu ở kệ lấy có thể đồng thời thiếu sáu sản phẩm trên toàn kho. Cần tách phần có thể giải quyết bằng bổ sung nội bộ và phần phải dùng quyết định khác.

Không coi “ưu tiên cao” là quyền bỏ qua mọi cam kết. Nếu doanh nghiệp cho phép thu hồi phân bổ, phải chỉ ra đơn bị ảnh hưởng, người duyệt, thời điểm thay đổi và cách cập nhật cam kết với bên liên quan. Không thu hồi ngầm từ công việc đang được nhân viên thực hiện.

## 5. Các phương án và điều kiện được phép chọn

### 5.1. Bổ sung từ khu dự trữ

Dùng khi trong cùng phạm vi kho có đủ nguồn phù hợp nhưng hàng chưa ở vị trí lấy. Cần xác nhận nguồn, đích, lượng, nhiệm vụ bổ sung và thời điểm sẵn sàng. Di chuyển 18 sản phẩm từ dự trữ sang kệ lấy làm đổi vị trí, không làm tổng tồn kho tăng 18.

Có hai chính sách thường gặp, cần chọn rõ trong đặc tả:

1. Chỉ phát hành công việc picking sau khi bổ sung được xác nhận hoàn tất.
2. Cho tạo công việc có quan hệ phụ thuộc nhưng giữ nó chưa được thực hiện cho đến khi điều kiện bổ sung đạt.

Không trộn hai cách bằng một trạng thái “đã phát hành” mơ hồ. Người lấy hàng phải biết công việc nào thật sự được phép bắt đầu, và điều hành phải biết công việc nào chỉ mới được lập kế hoạch.

### 5.2. Chờ nguồn cung đến hoặc chuyển từ kho khác

Hồ sơ cần nêu nguồn dự kiến, lượng, nơi nhận, mốc dự kiến, độ tin cậy và điều kiện chuyển thành nguồn được phép dùng. Đối với chuyển kho, tồn ở W2 không phải tồn tại W1. Bước xuất W2 và bước nhận W1 là hai sự kiện khác nhau; giữa chúng có hàng đang vận chuyển.

Nếu nguồn đến sai lô, thiếu lượng hoặc chưa đạt kiểm nhận thì phần chưa đủ vẫn mở. Lịch xe đã đến cổng cũng không thay cho nhận hàng. Quy tắc có thể cho nhận từng phần, nhưng chỉ phần đã được chấp nhận mới được dùng nếu đây là luồng xuất từ tồn sẵn có.

### 5.3. Phát hành một phần

Chỉ chọn khi hợp đồng dịch vụ và phương án vận hành cho phép. Phải xác định “một phần” ở cấp nào: một số dòng, một phần số lượng của dòng, một bộ sản phẩm hay một kho. Cho phép tách dòng không đồng nghĩa được chia một bộ bắt buộc giao đủ.

Một quyết định đầy đủ cần chỉ rõ:

- Phạm vi được phát hành ngay và lượng còn lại theo từng dòng.
- Người hoặc chính sách đã phê duyệt; thời điểm và phiên bản phương án.
- Hạn xử lý phần còn lại, chủ sở hữu việc theo dõi và ngưỡng phải báo ngoại lệ.
- Ảnh hưởng đến đóng gói, số chuyến, cước, chứng từ và COD dự kiến.
- Điều kiện để phần còn lại được phát hành sau, tránh coi phê duyệt cũ là miễn kiểm tra tồn mới.

Nếu khách chỉ chấp nhận đủ cả đơn, có hàng cho một dòng vẫn chưa đủ quyền phát hành riêng dòng đó. Có thể giữ hàng để bảo vệ nguồn theo chính sách, nhưng phải phân biệt giữ hàng với đưa công việc ra thực hiện.

### 5.4. Dùng kho khác, hàng thay thế hoặc giảm nhu cầu

Xuất trực tiếp từ kho khác cần kiểm tra tuyến phục vụ, quyền sở hữu, khả năng chia đơn và cách liên kết nhiều chứng từ với cùng nhu cầu. Không lấy số tồn kho khác cộng vào W1 rồi phát hành chỉ dẫn đến vị trí không tồn tại.

Thay thế mã hàng, lô đặc biệt hoặc quy cách cần sự chấp nhận phù hợp. Lưu quan hệ giữa dòng gốc và dòng thay thế, hệ số quy đổi, giá và trách nhiệm bảo hành nếu liên quan. Không sửa mã gốc rồi mất dấu lý do thay đổi.

Hủy hoặc giảm nhu cầu là thay đổi cam kết, không phải thao tác kỹ thuật để làm báo cáo hết thiếu. Phải có căn cứ và quyền duyệt. Lượng giảm phải được ghi riêng, không được tính là lượng đã lấy hoặc đã giao.

## 6. Luồng quyết định có cổng kiểm soát

Sơ đồ sau mô tả một chính sách minh họa: công việc picking chỉ được phép bắt đầu sau khi nguồn hiện tại đã được bảo đảm và vị trí lấy sẵn sàng. Doanh nghiệp có thể có quy trình phụ thuộc bổ sung khác, nhưng phải thể hiện riêng.

```mermaid
flowchart TD
    A["Nhận nhu cầu còn mở"] --> B["Khóa phạm vi hàng và hạn đáp ứng"]
    B --> C["Đối chiếu tồn đủ điều kiện hiện tại"]
    C --> D{"Đủ cho phạm vi yêu cầu?"}
    D -- Có --> E["Giữ nguồn theo quy tắc ưu tiên"]
    D -- Không --> F["Phân loại thiếu và lập phương án"]
    F --> G{"Được duyệt tách phần?"}
    G -- Có --> H["Chốt phần có thể làm và phần còn mở"]
    H --> E
    G -- Không --> I["Giữ chờ hoặc xử lý cam kết"]
    I --> C
    E --> J{"Vị trí lấy đã sẵn sàng?"}
    J -- Chưa --> K["Bổ sung và xác nhận hoàn tất"]
    K --> L["Kiểm tra lại nguồn và phiên bản"]
    J -- Rồi --> L
    L --> M{"Cổng phát hành đạt?"}
    M -- Không --> F
    M -- Có --> N["Phát hành đúng một phạm vi công việc"]
```

### 6.1. Nội dung tối thiểu tại cổng phát hành

| Nhóm kiểm tra | Điều kiện nghiệp vụ cần chứng minh |
|---|---|
| Nhu cầu | Dòng còn hiệu lực, lượng chưa phát hành được xác định, không trùng với công việc đang mở |
| Cho phép thực hiện | Chính sách giao đủ/tách phần và người duyệt còn hiệu lực cho đúng phạm vi |
| Nguồn hàng | Đủ lượng phù hợp, giữ hàng hợp lệ, không bị cách ly hoặc chiếm dụng sau lần kiểm trước |
| Thực thi tại kho | Đúng kho và vị trí; bổ sung đã đạt điều kiện; người vận hành có thể bắt đầu theo chính sách |
| Thời gian | Hạn lấy, đóng gói và giờ đóng chuyến còn khả thi hoặc đã có phương án thay đổi được duyệt |
| Tính duy nhất | Cùng quyết định phát hành không tạo thêm công việc khi gửi lại do mất kết nối |
| Truy vết | Có người/tiến trình phát hành, mốc kiểm, nguồn quyết định và liên kết phần còn thiếu |

Báo cáo tồn đủ không phải giấy phép phát hành vĩnh viễn. Nếu từ lúc giữ hàng đến lúc phát hành xuất hiện chặn chất lượng, thay đổi đơn hoặc thay đổi lô, cổng phải kiểm lại điều kiện bị ảnh hưởng.

### 6.2. Hai người cùng phát hành

Giả sử chỉ còn sáu chai hợp lệ. Điều phối viên A và B cùng nhìn báo cáo sáu chai, mỗi người phát hành cho một đơn cần sáu. Hai màn hình đều có vẻ hợp lý, nhưng tổng cam kết thành mười hai.

Yêu cầu nghiệp vụ không phải “màn hình phải tải lại nhanh hơn” mà là: chỉ một lượng tối đa sáu được bảo đảm trên cùng nguồn; người đến sau nhận kết quả không đủ và phải chọn lại phương án. Kiểm tra và giữ lượng phải có hiệu lực nhất quán tại điểm quyết định. Nếu phiên bản nhu cầu hoặc nguồn đã thay đổi, không được âm thầm tiếp tục theo ảnh chụp cũ.

Tương tự, bấm lại sau khi mất kết nối không phải một quyết định phát hành mới. Cần một định danh ổn định cho yêu cầu phát hành và khả năng tra kết quả trước đó. Nếu yêu cầu đã thành công nhưng phản hồi bị mất, lần gửi lại trả về công việc đã có, không tạo công việc thứ hai.

## 7. Quản lý trạng thái và phần chưa thực hiện

### 7.1. Không dùng trạng thái duy nhất để che khuất số lượng

Một dòng yêu cầu 12 chai có thể có sáu chai đang lấy và sáu chai chờ nguồn. Gán toàn dòng “đang lấy” mà không có số lượng thành phần sẽ làm bộ phận chăm sóc khách tưởng toàn bộ 12 chai sắp rời kho.

Có thể dùng một trạng thái tổng hợp cùng bảng phân rã số lượng, hoặc các phần thực hiện riêng. Dù chọn cách nào, phải trả lời được: cần bao nhiêu, đã hủy bao nhiêu, đang làm bao nhiêu, chưa phát hành bao nhiêu và vì sao còn mở.

| Trạng thái nghiệp vụ minh họa | Điều kiện vào | Điều kiện rời/điểm kiểm |
|---|---|---|
| Chờ đánh giá thiếu | Không đủ nguồn được xác nhận cho phạm vi nhu cầu | Có nguyên nhân và phương án được quyết định |
| Chờ bổ sung vị trí | Có nguồn phù hợp, kệ lấy chưa sẵn sàng | Bổ sung đúng lượng, đúng nguồn/đích được xác nhận |
| Chờ nguồn cung | Thiếu thực sự trong nguồn hiện tại | Nguồn nhận được chấp nhận, sau đó kiểm lại nhu cầu và giữ hàng |
| Đủ điều kiện phát hành | Nguồn, phê duyệt, thời gian và phạm vi đã đạt | Cổng phát hành xác nhận phiên bản hiện hành |
| Đã phát hành | Có định danh công việc và lượng gắn với nhu cầu | Theo dõi thực hiện; không phát hành lại lượng này |
| Đóng phần thiếu | Phần còn lại đã được thực hiện hoặc hủy hợp lệ | Có đối chiếu số lượng và lý do đóng, không chỉ ghi chú tự do |

Đây là trạng thái của phần nhu cầu trước và trong picking, không phải danh mục trạng thái vận đơn hay giao hàng. Không chuyển đơn sang “đã giao” khi đóng hồ sơ thiếu tồn.

### 7.2. Hồ sơ phần còn lại phải có người nhận việc

Một hồ sơ tốt gồm mã đơn/dòng, lượng còn lại và đơn vị tính, ràng buộc hàng, nguyên nhân thiếu, phương án, nguồn dự kiến, người phụ trách, hạn xem xét lại, mốc cam kết khách, lần kiểm gần nhất và liên kết phần đã phát hành.

“Chờ hàng về” không có chủ sở hữu và không có hạn là một hàng đợi dễ bị bỏ quên. Nếu dự kiến nhận trước 10:00 nhưng đến mốc vẫn chưa đủ điều kiện, cần chuyển ngoại lệ cho đúng người thay vì tự kéo dài ngày dự kiến vô hạn.

Khi nguồn mới về, phải kiểm lại số còn mở. Nếu khách đã giảm nhu cầu, một phần đã được kho khác đáp ứng hoặc có công việc phát hành ở lượt trước, không được lấy nguyên số thiếu cũ để tạo thêm việc.

## 8. Sản phẩm mẫu: đủ một phần nhưng chưa được phát hành toàn bộ

### 8.1. Dữ kiện và giả định

Đây là tình huống học tập giả định. Đơn **DH-102** thuộc chủ hàng A, được xử lý tại kho **W1**:

| Dòng | Mã hàng | Nhu cầu | Đơn giá thu hộ | Giá trị |
|---|---|---:|---:|---:|
| L1 | A100, sổ tay | 24 cuốn | 30.000 đồng/cuốn | 720.000 đồng |
| L2 | B200, bình nước | 12 chai | 60.000 đồng/chai | 720.000 đồng |
| Tổng | | 36 sản phẩm | | 1.440.000 đồng |

Cước đã thanh toán riêng, không nằm trong COD. Khách đã chấp nhận giao tách theo số lượng từng mã. Hai mã không phải bộ bắt buộc giao cùng nhau. Các lô nêu là nguồn đủ điều kiện về chủ sở hữu, chất lượng và hạn dùng, trừ lượng bị chặn ghi rõ bên dưới. Không có quy đổi đơn vị trong ca này.

Tại **08:00 ngày D0**, dữ liệu W1 được đối chiếu như sau. Hàng bị chặn và hàng giữ cho đơn khác là hai nhóm **không chồng lấn**:

| Mã | Tồn vật lý | Bị chặn | Giữ cho đơn khác | Khả dụng cho nhu cầu mới | Ở kệ lấy trong lượng khả dụng | Ở dự trữ trong lượng khả dụng |
|---|---:|---:|---:|---:|---:|---:|
| A100 | 50 | 8 | 18 | 24 | 6 | 18 |
| B200 | 20 | 4 | 10 | 6 | 4 | 2 |

Kho W2 có tám chai B200 hợp lệ của cùng chủ hàng. W2 chưa được chọn xuất trực tiếp cho khách; phương án là chuyển sáu chai về W1, dự kiến được nhận vào D1. Tám chai ở W2 **không cộng vào khả dụng W1 tại D0**.

### 8.2. Chẩn đoán và quyết định D0

A100 không thiếu trên toàn nguồn phù hợp của W1: `50 - 8 - 18 = 24`, đúng nhu cầu. Tuy nhiên kệ lấy chỉ có sáu, nên cần bổ sung nội bộ 18 cuốn trước khi cho phép lấy đủ 24.

B200 chỉ có `20 - 4 - 10 = 6` chai khả dụng, thiếu sáu so với nhu cầu 12. Trong sáu chai sẵn có, hai ở dự trữ phải chuyển ra kệ. Bổ sung hai chai này giải quyết khả năng lấy sáu chai, không giải quyết phần thiếu toàn kho.

Phương án được duyệt:

1. Lượt đầu thực hiện 24 A100 và 6 B200 sau khi nguồn được giữ và kệ lấy sẵn sàng.
2. Giữ mở 6 B200, do điều phối tồn chịu trách nhiệm; mốc kiểm nguồn D1 được ghi theo kế hoạch nhận hàng.
3. Chuyển 6 B200 từ W2 về W1. Chỉ phát hành phần sau khi W1 xác nhận nhận đạt điều kiện và giữ được nguồn.
4. Không dùng 8 A100 hoặc 4 B200 bị chặn; không thu hồi giữ hàng của đơn khác.

Tại 08:10, W1 giữ 24 A100 và 6 B200 cho DH-102 theo quy tắc đã duyệt. Đến 09:00, bổ sung 18 A100 và 2 B200 hoàn tất, có xác nhận đúng nguồn và đích. Tổng tồn W1 không tăng vì hai di chuyển này.

Cổng phát hành kiểm lại nhu cầu, giữ hàng, tình trạng chất lượng, vị trí và hạn xử lý. Khi đều đạt, tạo **J1: lấy 24 A100 + 6 B200**. Phạm vi 6 B200 còn thiếu không có trong J1. Bảng theo dõi lúc này:

| Dòng | Nhu cầu hiệu lực | Đang thực hiện qua J1 | Chưa phát hành | Lý do chưa phát hành |
|---|---:|---:|---:|---|
| L1 | 24 | 24 | 0 | Không còn phần chờ |
| L2 | 12 | 6 | 6 | Chờ nhận nguồn chuyển từ W2 |

Nếu khách không cho tách, kết luận sẽ khác: không phát hành J1 theo phạm vi trên, mà giữ toàn phạm vi phải giao đủ cho đến khi đạt điều kiện hoặc có phê duyệt mới. Đây là **nhánh thay thế**, không cộng thêm vào lượng thực hiện của ca chính.

### 8.3. Nguồn về D1 và phát hành phần còn lại

Ngày D1, W1 nhận đủ sáu chai B200 từ W2 và chấp nhận chất lượng. Quét đến cổng trước đó, nếu có, không thay thế sự kiện nhận đạt. Điều phối kiểm lại: DH-102 vẫn còn mở sáu B200, chưa có công việc khác đáp ứng, ràng buộc không thay đổi và nguồn chưa bị giữ cho nhu cầu khác.

Sau khi giữ và kiểm tra vị trí lấy, phát hành **J2: 6 B200**. J2 liên kết với đúng phần còn lại của L2. Không tạo một dòng nhu cầu thương mại mới 12 chai, không phát hành lại 24 A100 và cũng không dùng “tạo lại đơn” để tránh xử lý phần còn mở.

Nếu chỉ năm chai nhận đạt, hệ thống không được phát hành sáu theo thông báo chuyển. Khi đó phải xác định có được tách thêm một lần không, thực hiện năm nếu được duyệt và theo dõi một còn lại, hoặc tiếp tục giữ toàn phần sáu theo chính sách.

### 8.4. Giữ liên kết đến kiện, vận đơn và COD

Sau picking, đóng gói theo phương án minh họa sau. Dịch vụ trong ca cho phép một vận đơn nhiều kiện; đây là giả định của ca, không phải quy tắc áp dụng cho mọi hãng vận chuyển.

| Phần lấy | Kiện thực tế | Nội dung | Vận đơn | COD dự kiến theo kiện |
|---|---|---|---|---:|
| J1 | K1 | 24 A100 | VD102-1 | 720.000 đồng |
| J1 | K2 | 6 B200 | VD102-1 | 360.000 đồng |
| J2 | K3 | 6 B200 | VD102-2 | 360.000 đồng |
| Tổng | 3 kiện | 24 A100 + 12 B200 | 2 vận đơn | 1.440.000 đồng |

Tách thành hai lượt lấy và hai vận đơn không làm nhu cầu tăng từ 36 thành 72 sản phẩm. COD cũng không được sao chép toàn bộ 1.440.000 đồng vào từng vận đơn. Trong ca này, VD102-1 mang 1.080.000 đồng và VD102-2 mang 360.000 đồng; cách thu thực tế còn phải phù hợp thỏa thuận thu hộ và khả năng giao từng kiện của dịch vụ.

Giả sử sau đó xảy ra:

- Lần giao LG1 xử lý K1 và K2: K1 giao thành công, K2 chưa giao vì người nhận vắng mặt.
- LG2 giao lại K2 thành công.
- LG3 giao K3 thành công.

Bằng chứng giao hàng phải gắn đúng kiện và đúng lần giao. POD của K1 tại LG1 không đủ để đánh dấu K2 đã giao, càng không chứng minh K3 đã giao khi K3 thuộc lượt xuất sau.

Khi đối soát, dữ liệu thu thô tổng cộng 1.800.000 đồng vì biên nhận 360.000 đồng của K2 bị gửi trùng. Sau đối chiếu định danh biên nhận và bằng chứng thực tế, tổng thu hợp lệ là 1.440.000 đồng, không phải 1.800.000 đồng. Bảng kê nộp tiền xác nhận 1.430.000 đồng thì còn lệch 10.000 đồng cần xử lý. Không đóng đối soát chỉ vì các kiện đã có POD, và không suy ra chủ hàng đã nhận tiền chỉ từ việc người giao đã nộp tiền cho đơn vị vận chuyển.

Phần sau giao hàng không dùng để quyết định rằng kho đã đủ tồn. Nó cho thấy lý do phải giữ nguyên quan hệ dòng nhu cầu → phần phát hành → kiện → vận đơn → lần giao → chứng cứ thu hộ ngay từ lúc quyết định tách thực hiện.

### 8.5. Giải thích các lựa chọn thiết kế của sản phẩm mẫu

Sản phẩm BA đầu ra của ca gồm phương án D0/D1, bảng phân rã nhu cầu, phạm vi J1/J2, bảng liên kết kiện–vận đơn–COD và các tiêu chí nghiệm thu tại mục 11. Bốn lựa chọn sau giải thích vì sao bộ đầu ra này kiểm soát được việc thiếu tồn:

1. **Tách khả dụng toàn kho khỏi khả năng lấy tại kệ.** A100 đủ 24 nhưng vẫn phải bổ sung 18; B200 vừa cần bổ sung 2 ra kệ vừa thiếu 6 toàn kho. Hai hành động có nguyên nhân khác nhau, nên không thể dùng một trạng thái “chờ hàng” để giao việc cho cả hai.
2. **Lưu phần phát hành theo lượng thay vì sao chép đơn.** J1 chứa 24 A100 và 6 B200, J2 chỉ chứa 6 B200 còn lại. Nhờ vậy kiểm chứng được nhu cầu hiệu lực bằng tổng các phần loại trừ lẫn nhau; việc nhận nguồn D1 không phát hành lại lượng D0.
3. **Đặt kiểm tra lại ngay trước khi phát hành.** Phê duyệt tách và giữ hàng lúc 08:10 không bảo đảm lô vẫn được phép xuất lúc 09:00. Cổng phát hành phải kiểm phiên bản và chặn chất lượng hiện hành; gửi lại cùng quyết định chỉ tra kết quả, không giành nguồn lần hai.
4. **Tách bằng chứng vật chất khỏi bằng chứng tiền.** Nhật ký bổ sung xác nhận vị trí, POD xác nhận từng kiện tại từng lần giao, còn bảng kê xác nhận tiền đã nộp. Việc có đủ POD không xóa khoản lệch 10.000 đồng; cần người xử lý và bằng chứng giải quyết riêng.

Hai nhánh biên phải được nghiệm thu độc lập: **không có quyền tách** thì không phát hành J1 theo phương án trên; **chỉ nhận đạt 5/6 chai tại D1** thì không phát hành J2 cho 6. Mỗi nhánh cần quyết định mới trong đúng thẩm quyền và vẫn giữ nguyên lịch sử ca chính, không cộng dồn số lượng giữa các nhánh giả định.

## 9. Nhật ký quét mã, cập nhật đến muộn và mất kết nối

### 9.1. Dữ liệu cần để giải thích một sự kiện

Nhật ký hữu ích phải cho biết ít nhất loại nghiệp vụ, đối tượng được quét, nguồn/đích nếu là di chuyển, lượng và đơn vị tính, người hoặc thiết bị, thời điểm xảy ra, thời điểm hệ thống nhận, định danh sự kiện và liên kết nhiệm vụ. Không cần gom mọi trường vào một màn hình, nhưng phải truy ngược được khi tranh chấp.

Hai mốc thời gian có mục đích khác nhau: thời điểm sự kiện diễn ra giúp dựng diễn biến vận hành; thời điểm hệ thống tiếp nhận giúp giải thích vì sao kế hoạch tại một thời điểm chưa biết sự kiện đó. Một quét ngoại tuyến có thể diễn ra sớm nhưng được gửi lên muộn. Không chỉ sắp xếp mọi sự kiện theo thời điểm nhận rồi coi đó là thứ tự vật lý chắc chắn.

### 9.2. Quét trùng không phải hàng mới

Giả sử nhiệm vụ bổ sung hai B200 đã được xác nhận, sau đó thiết bị gửi lại cùng sự kiện do chưa nhận phản hồi. Kết quả đúng là nhận diện cùng sự kiện đã xử lý. Không tăng vị trí lấy thêm hai, không giảm vị trí nguồn thêm hai và không tạo lại điều kiện “đủ thêm hai” cho đơn khác.

Định danh trùng phải có phạm vi rõ ràng. Hai nhân viên cùng quét một mã sản phẩm không đương nhiên là trùng nếu họ đang xử lý hai lượng vật lý khác nhau. Ngược lại, một thiết bị đổi mã thông điệp mỗi lần gửi lại không đủ để chứng minh đó là hai sự kiện vật lý. Cần kết hợp liên kết nhiệm vụ, định danh lần thực hiện và các quy tắc kiểm soát lượng.

### 9.3. Cập nhật sai thứ tự không được đẩy lùi sự thật đã xác nhận

Nếu xác nhận bổ sung hợp lệ đã được dùng để phát hành J1, một thông điệp cũ “đang chuyển nội bộ” đến muộn không được làm hàng quay lại nguồn hoặc làm J1 mất liên kết. Hệ thống phải xét đây là trạng thái cũ của cùng nhiệm vụ, không phải một lần di chuyển ngược mới.

Nếu có một sự kiện đảo hoặc hủy thực sự, nó cần thẩm quyền và quan hệ với sự kiện gốc. Không được bỏ qua mọi thông tin đến muộn: một thông báo chất lượng mới có thể đòi hỏi chặn công việc chưa lấy hoặc xử lý thu hồi phần đã lấy. Phân biệt **thông điệp cũ đến muộn** với **sự kiện mới làm thay đổi điều kiện**.

### 9.4. Mất kết nối trước cổng phát hành

Thiết bị ngoại tuyến không được tự coi nguồn chưa xác nhận là tồn đã sẵn sàng cho mọi đơn. Quy trình phải nói rõ có cho phép thực hiện ngoại tuyến không, ai cấp phạm vi, lượng nào đã được bảo đảm trước đó và cách xử lý xung đột khi đồng bộ.

Trong chính sách minh họa của ca DH-102, khi không xác nhận được nguồn và kết quả giữ hàng tại cổng, không phát hành mới. Nếu đã phát hành thành công nhưng mất phản hồi, tra cứu theo định danh yêu cầu để lấy kết quả cũ. Cách này tránh vừa làm thất lạc công việc đã có vừa phát hành thêm một công việc bù không cần thiết.

## 10. Dữ liệu quyết định và trách nhiệm bàn giao

### 10.1. Hồ sơ thiếu tồn đủ dùng cho vận hành

| Nhóm | Nội dung cần lưu | Mục đích |
|---|---|---|
| Nhận diện | Mã đơn/dòng, chủ hàng, kho, mã hàng, quy cách | Không gán nguồn hoặc quyết định nhầm đối tượng |
| Nhu cầu | Nhu cầu hiệu lực, lượng đang thực hiện, lượng còn mở, đơn vị | Ngăn phát hành lại phần đã làm |
| Ràng buộc | Chất lượng, lô, hạn dùng, giao đủ/tách phần, hạn đáp ứng | Đánh giá nguồn có thật sự sử dụng được |
| Chẩn đoán | Nguồn tồn, mốc chốt, nguyên nhân thiếu, chứng cứ kiểm tra | Giải thích vì sao có hoặc không phát hành |
| Phương án | Lượng làm ngay, lượng chờ, nguồn bù, người duyệt | Chuyển quyết định thành phạm vi có thể thực thi |
| Theo dõi | Chủ sở hữu, hạn kiểm lại, kết quả mới nhất, lý do đổi phương án | Không để phần còn lại biến mất trong hàng đợi |
| Liên kết | Giữ hàng, nhiệm vụ bổ sung, J1/J2, kiện và chứng từ sau đó | Truy nguyên trách nhiệm qua từng bàn giao |

Không cần người vận hành gõ lại mọi dữ liệu đã có. Các giá trị dẫn xuất nên có nguồn rõ ràng; ghi chú tự do chỉ bổ sung bối cảnh, không thay cho số lượng và lý do chuẩn hóa.

### 10.2. Bàn giao giữa các vai trò

- **Điều phối đơn/kế hoạch kho** chốt phạm vi nhu cầu, ưu tiên và phương án trong quyền hạn; nhận trách nhiệm theo dõi phần thiếu.
- **Quản lý tồn/chất lượng** xác nhận nguồn đủ điều kiện, điều tra sai lệch và xử lý chặn theo thẩm quyền.
- **Nhóm bổ sung** nhận đúng nguồn, đích, lượng và hạn; bàn giao bằng xác nhận thực hiện, không chỉ lời nhắn “đã chuyển”.
- **Nhóm picking** chỉ nhận phạm vi được phép làm; báo ngoại lệ nếu thực địa không khớp, không tự thay thế hoặc tự lấy lượng của đơn khác.
- **Đóng gói/giao nhận** nhận nội dung đã lấy thực tế và phương án tách, không sao chép toàn đơn vào mỗi kiện.
- **Chăm sóc khách/chủ hàng** xử lý thay đổi cam kết khi vượt quyền kho; phê duyệt phải quay lại được hồ sơ thực hiện.

Đây là phân công minh họa, không bắt buộc tên phòng ban. Điều quan trọng là mỗi điểm chờ có bên chịu trách nhiệm, mỗi bàn giao có đối tượng, lượng, thời điểm và bằng chứng chấp nhận.

## 11. Quy tắc nghiệp vụ và tiêu chí nghiệm thu mẫu

Các tiêu chí sau dùng dữ liệu ca DH-102 trừ khi ghi khác. Chúng mô tả kết quả vận hành có thể quan sát, không buộc lựa chọn một sản phẩm phần mềm cụ thể.

| Mã | Giả sử / Khi | Kết quả cần nghiệm thu |
|---|---|---|
| AC-01 | W1 có 20 B200 vật lý, 4 bị chặn và 10 giữ cho đơn khác, các nhóm không chồng lấn; kiểm tra cho đơn mới | Chỉ 6 được xem là nguồn khả dụng của W1; không hiển thị đủ 12 cho DH-102 |
| AC-02 | A100 còn 24 phù hợp nhưng kệ lấy có 6; yêu cầu phát hành theo chính sách phải bổ sung xong | Xác định cần bổ sung 18; công việc không được đưa vào thực hiện trước khi điều kiện bổ sung đạt |
| AC-03 | B200 chỉ đủ 6/12 và có phê duyệt tách còn hiệu lực | J1 chỉ chứa 6 B200; 6 còn lại có hồ sơ chờ, người phụ trách và hạn xem xét |
| AC-04 | Dữ liệu như AC-03 nhưng chính sách bắt buộc đủ cả đơn | Không phát hành riêng phần có hàng; ghi rõ điều kiện chưa đạt và phương án chờ |
| AC-05 | W2 có 8 B200, chuyển 6 chưa được W1 nhận đạt | Không cộng 6 hoặc 8 vào tồn hiện tại W1; nguồn tương lai được theo dõi riêng |
| AC-06 | Nhận W1 chỉ có 5/6 B200 đạt điều kiện | Không tự tạo J2 cho 6; xử lý phần 5 và 1 theo quyền tách đã xác định |
| AC-07 | Hai quyết định đồng thời tranh 6 B200 khả dụng | Tổng lượng được giữ không vượt 6; quyết định không được đáp ứng nhận ngoại lệ rõ ràng |
| AC-08 | J1 đã tạo nhưng phản hồi mất; gửi lại cùng yêu cầu phát hành | Trả lại hoặc tra được J1, không sinh J1 thứ hai và không tăng lượng đang thực hiện |
| AC-09 | Xác nhận bổ sung 2 B200 được gửi trùng | Chỉ ghi nhận một lần di chuyển; tổng tồn không đổi, lượng vị trí không tăng lặp |
| AC-10 | Thông điệp trạng thái cũ của bổ sung đến sau xác nhận hoàn tất | Không đẩy nhiệm vụ lùi trạng thái hoặc đảo tồn; vẫn giữ nhật ký để giải thích độ trễ |
| AC-11 | J1 đã phát hành 24 A100 và 6 B200; nguồn mới nhận 6 B200 | Lần đánh giá sau chỉ có thể đề xuất phần còn mở phù hợp, không phát hành lại 24 A100 hoặc 12 B200 |
| AC-12 | Đơn đã tách thành K1, K2, K3 và có quét giao, POD, thu hộ | Truy được về phần phát hành; POD một kiện không đóng cả đơn; biên nhận trùng không tăng COD hợp lệ |

Có thể bổ sung một kiểm thử chặn chất lượng ngay trước phát hành: nếu giữ hàng đã có nhưng lô vừa bị chặn, công việc mới phải bị ngăn hoặc chuyển xử lý theo chính sách, không dùng trạng thái giữ hàng cũ làm bằng chứng đủ điều kiện. Nếu công việc đã phát hành, cần một luồng ngoại lệ riêng; không xóa lịch sử như thể chưa từng phát hành.

## Lỗi thường gặp và cách sửa

| # | Biểu hiện sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|---|
| 1 | Cộng tồn mọi kho và mọi chủ hàng để kết luận đủ cho W1 | Báo cáo tổng hợp chỉ dùng lập kế hoạch; người lấy tại W1 không tiếp cận được hàng thuộc nguồn khác | Khóa chủ hàng, kho, mã, lô và trạng thái đủ điều kiện; theo dõi hàng W2 riêng cho đến khi W1 nhận đạt hoặc có phương án xuất W2 được duyệt |
| 2 | Đồng nhất thiếu kệ lấy với thiếu toàn kho | Đặt nguồn bù không cần thiết, còn nhiệm vụ bổ sung nội bộ không ai nhận | Đối chiếu tổng nguồn phù hợp với lượng ở kệ; đủ 24 nhưng kệ có 6 thì tạo bổ sung 18, không kết luận thiếu toàn kho 18 |
| 3 | Ghi tăng tổng tồn khi chuyển hàng từ dự trữ ra kệ | Một lần di chuyển bị coi như một lần nhận mới, tạo nguồn ảo cho đơn sau | Ghi giảm nguồn và tăng đích cùng lượng, giữ tổng tồn không đổi; tách nghiệp vụ nhận ngoài với chứng cứ nhận đạt riêng |
| 4 | Phát hành toàn lượng rồi để nhân viên lấy được bao nhiêu thì lấy | Quyền tách cam kết bị đẩy cho người ở hiện trường, thường không đủ thông tin hạn giao và COD | Duyệt phạm vi trước; chỉ phát hành phần đủ nguồn, đủ quyền và sẵn sàng; tạo hồ sơ phần thiếu có chủ sở hữu |
| 5 | Xem thông báo hàng đến hoặc quét ở cổng là nhận đủ | Chứng từ xuất nguồn và nhận đạt tại đích không đồng nghĩa; hàng thiếu hoặc cách ly vẫn bị dùng | Chỉ chuyển lượng đã được W1 nhận và chấp nhận thành nguồn hiện tại; nếu nhận đạt 5/6 thì không phát hành 6 |
| 6 | Dùng nhãn toàn dòng “đang xử lý” để đóng phần thiếu | Sáu chai còn lại mất khỏi hàng đợi, chăm sóc khách tưởng toàn dòng đã được thực hiện | Lưu lượng đang làm và chưa phát hành riêng; chỉ đóng phần chờ khi được thực hiện hoặc hủy hợp lệ, có đối chiếu lượng và lý do |
| 7 | Lặp lại quyết định sau mất kết nối như một quyết định mới | Hai công việc tranh cùng nguồn hoặc lượng đang thực hiện tăng gấp đôi dù chỉ có một quyết định vật lý | Dùng định danh yêu cầu ổn định; tra/trả công việc đã tạo khi gửi lại; quyết định mới phải kiểm nguồn và lượng còn mở lại |
| 8 | Sao chép toàn số lượng, COD và chứng từ vào mỗi phần tách | Nhiều kiện hoặc lần giao làm nhân bản hàng, tiền dự kiến hoặc tiền thu thực tế | Phân bổ theo nội dung kiện, giữ liên kết nhu cầu gốc, loại trùng biên nhận theo nghiệp vụ; đối chiếu COD hợp lệ với tiền đã nộp riêng |

Một dấu hiệu cảnh báo là số hồ sơ “hết thiếu” tăng nhưng số lần đi lấy không thành công, đơn quá hạn hoặc chênh COD vẫn tăng. Khi đó việc đóng hồ sơ có thể chỉ thay trạng thái, chưa giải quyết được nguồn và trách nhiệm thực tế.

## Bài thực hành

Bốn bài dưới đây là các ca giả định độc lập, không cộng nguồn hoặc kết quả giữa các bài. Trình bày kết quả bằng số lượng kèm đơn vị và điều kiện phát hành, không chỉ trả lời bằng một nhãn trạng thái.

### Bài tập 1: Có 100 nhưng có đủ 50 để lấy không?

Một đơn mới cần 50 đơn vị X tại W1. Báo cáo có 100 đơn vị vật lý. Trong đó, 20 đơn vị cách ly và 40 đơn vị nằm trong danh sách giữ cho đơn khác; **10 đơn vị thuộc cả hai danh sách**. Không còn loại trừ khác. Tất cả lượng đủ điều kiện đều cùng quy cách và phù hợp ràng buộc khách. Kệ lấy hiện có 10 đơn vị đủ điều kiện, phần khả dụng còn lại ở dự trữ. Chính sách yêu cầu bổ sung xong trước khi đưa công việc picking vào thực hiện. Khách không cho giao thiếu 50.

Hãy xác định lượng khả dụng, loại thiếu, lượng cần bổ sung và điều kiện phát hành. Chỉ ra sai lầm nếu tính `100 - 20 - 40`.

### Bài tập 2: Phần còn lại thay đổi trong khi chờ chuyển kho

Đơn Y cần 20 chai. Lượt đầu đã phát hành 12 và vẫn đang được lấy; 8 còn mở. Khách cho tách. Một lệnh chuyển dự kiến mang về 8 chai. Trước khi nguồn đến, khách được xác nhận hủy 3 chai trong **phần chưa phát hành**, nên nhu cầu hiệu lực còn 17. Lô chuyển đến có 8 chai nhưng chỉ 6 đạt kiểm nhận, 2 bị cách ly. Không có cam kết khác với 6 chai đạt và mọi ràng buộc còn lại phù hợp. Kệ lấy có thể được chuẩn bị kịp.

Hỏi lần phát hành tiếp theo tối đa bao nhiêu, còn bao nhiêu nguồn đạt không cần cho đơn Y và phải đối chiếu những gì trước khi phát hành?

### Bài tập 3: Quét muộn, gửi lại và chứng cứ giao từng phần

Một quyết định phát hành Z1 cho 10 sản phẩm đã thành công nhưng thiết bị mất phản hồi. Người vận hành gửi lại cùng yêu cầu. Một thông điệp “đang bổ sung” cũ đến sau xác nhận bổ sung hoàn tất. Mười sản phẩm sau đó được đóng thành hai kiện: P1 có 6, P2 có 4. Giá thu hộ là 50.000 đồng/sản phẩm, không có cước hay khoản khác. Lần giao G1 chỉ giao được P1; P2 được giao tại G2. Biên nhận của P2 được gửi hai lần với cùng định danh nghiệp vụ. Bảng kê nộp tiền đã xác nhận 490.000 đồng.

Hãy nêu kết quả đúng về công việc, trạng thái bổ sung, giao hàng và chênh thu hộ. Có thể đóng đối soát khi cả hai kiện đã có POD không?

### Bài tập 4: Thiết kế hồ sơ phát hành qua hai ngày

Đơn TH4 cần 42 hộp bút tại W3, cùng một chủ hàng; khách đã duyệt tách theo số lượng, không quy định lượng tối thiểu mỗi lượt. Đầu D0 có 60 hộp vật lý, 12 cách ly và 18 giữ cho đơn khác; hai nhóm loại trừ không chồng lấn. Trong lượng khả dụng, kệ lấy có 8 hộp, còn lại ở dự trữ. Mọi ràng buộc khác đều đạt. Chính sách chỉ cho phát hành sau bổ sung hoàn tất và kiểm lại nguồn hiện hành.

Sau khi giữ nguồn, bổ sung đúng lượng và xác nhận vị trí, yêu cầu R4 tạo công việc JA cho toàn bộ lượng đủ điều kiện D0 nhưng mất phản hồi. Người vận hành gửi lại đúng R4. Đầu D1, khách hủy hợp lệ 2 hộp thuộc phần chưa phát hành. Sau đó nguồn ngoài về 12 hộp, chỉ 9 được nhận đạt, 3 cách ly. Chưa có công việc nào hoàn tất; không có nguồn mới hoặc cam kết khác ngoài các dữ kiện đã nêu. Chín hộp nhận đạt đã ở vị trí lấy phù hợp. Điều phối tồn Lan chịu trách nhiệm phần còn thiếu, hạn kiểm lại là 16:00 D1.

Hãy lập: (a) bảng theo dõi nhu cầu qua D0 và D1 gồm nhu cầu hiệu lực, lượng đang thực hiện, chưa phát hành và lượng hủy; (b) quyết định bổ sung D0, kết quả gửi lại R4 và phạm vi công việc tiếp theo tại D1; (c) một hồ sơ bàn giao phần còn thiếu; (d) ít nhất bốn tiêu chí Given–When–Then kiểm tra cổng phát hành, mất phản hồi, hủy nhu cầu và nguồn nhận thiếu điều kiện. Không tự đóng đơn hoặc suy ra hàng đã giao.

<details>
<summary>Đáp án gợi ý bài thực hành 1–4</summary>

### Đáp án bài thực hành 1

Hợp của hai nhóm không dùng được là `20 + 40 - 10 = 50`; còn **50 đơn vị khả dụng**. Trừ trực tiếp 20 và 40 sẽ trừ trùng 10 đơn vị, báo thiếu giả 10. Toàn kho đủ 50 cho đơn, nhưng kệ lấy mới có 10 nên cần bổ sung **40 đơn vị** từ nguồn dự trữ phù hợp. Sau giữ hàng hợp lệ, bổ sung được xác nhận và kiểm lại cổng phát hành, có thể phát hành 50. Chưa có căn cứ để nói 50 đã lấy xong hoặc đơn đã giao, vì phát hành chỉ xác nhận quyền bắt đầu công việc.

### Đáp án bài thực hành 2

Nhu cầu hiệu lực 17 trừ 12 đang thực hiện còn **5 chai chưa phát hành**. Nguồn mới đạt 6, nhưng không vì vậy phát hành 6 hay lấy số thiếu cũ 8. Có thể phát hành 5 sau kiểm tra và giữ hàng, còn **1 chai đạt** chưa cần cho Y; 2 cách ly không là nguồn xuất. Cần đối chiếu việc hủy đúng phần chưa phát hành, trạng thái 12 của lượt đầu, không có công việc thứ hai đã được tạo trước đó, nguồn và phiên bản hiện tại. Tổng sau khi phát hành là 12 đang làm + 5 mới làm = 17, còn 3 hủy được ghi riêng, không tính là đã giao. Quy tắc này tránh dùng ảnh chụp thiếu cũ để đáp ứng vượt cam kết hiện hành.

### Đáp án bài thực hành 3

Gửi lại phải dẫn đến **Z1 đã có**, không tạo thêm công việc 10 sản phẩm. Thông điệp cũ không đẩy bổ sung đã hoàn tất trở về đang làm hoặc đảo tồn. G1 chỉ chứng minh P1 giao thành công nếu có bằng chứng phù hợp; P2 vẫn chưa giao đến G2. Thu hợp lệ theo kiện là `300.000 + 200.000 = 500.000 đồng`, không phải 700.000 đồng do bản gửi trùng. So với 490.000 đồng đã nộp còn **lệch 10.000 đồng**. Có đủ POD không thay cho đối chiếu tiền; chênh lệch vẫn cần người xử lý và bằng chứng đóng riêng, vì bằng chứng giao kiện và bằng chứng nộp tiền xác nhận hai nghĩa vụ khác nhau.

### Đáp án bài thực hành 4

Nguồn D0 khả dụng là `60 - 12 - 18 = 30 hộp`; kệ có 8 nên bổ sung **22 hộp**. Sau xác nhận bổ sung và kiểm lại cổng, JA chứa **30 hộp**. R4 gửi lại chỉ trả JA, không tạo thêm 30 hộp đang thực hiện. Hủy 2 từ phần chưa phát hành làm nhu cầu hiệu lực giảm từ 42 xuống 40; nguồn nhận đạt 9 chỉ cho phép công việc JB **9 hộp**, sau khi giữ và kiểm lại đúng phạm vi.

| Mốc | Nhu cầu hiệu lực | Đang thực hiện | Chưa phát hành | Đã hủy so với 42 gốc |
|---|---:|---:|---:|---:|
| D0 trước JA | 42 | 0 | 42 | 0 |
| D0 sau JA và sau gửi lại R4 | 42 | 30 | 12 | 0 |
| D1 sau hủy, trước JB | 40 | 30 | 10 | 2 |
| D1 sau JB | 40 | 39 | 1 | 2 |

Đơn vị mọi ô số là **hộp**; lượng hoàn tất bằng 0 ở tất cả các mốc. Có thể kiểm `40 = 39 + 1` và `42 = 40 + 2`. Ba hộp cách ly của đợt nhận mới không được coi là nguồn cho JB hoặc cho phần còn thiếu.

Hồ sơ bàn giao tối thiểu: `TH4 / dòng hộp bút / W3 / còn 1 hộp chưa phát hành / chờ nguồn đủ điều kiện / Lan / kiểm lại 16:00 D1 / liên kết JA 30 và JB 9 / hủy hợp lệ 2`. Ghi nguồn bù **chưa được xác nhận**, không bịa thời điểm có hàng. Đến hạn vẫn chưa có nguồn, Lan phải cập nhật phương án hoặc chuyển người có quyền đổi cam kết; không tự đóng phần thiếu.

| Mã | Given — Giả sử | When — Khi | Then — Kết quả nghiệm thu |
|---|---|---|---|
| TH4-AC1 | Giữ được 30 nhưng kệ mới có 8 | Đề nghị phát hành toàn 30 trước xác nhận bổ sung | Chưa đưa JA vào thực hiện; cần bổ sung 22 và kiểm lại nguồn, quyền tách, nhu cầu |
| TH4-AC2 | R4 đã tạo JA 30 nhưng phản hồi mất | Gửi lại đúng R4 | Trả/tra được JA cũ; lượng đang thực hiện vẫn 30, không thêm công việc |
| TH4-AC3 | JA 30 đang mở, phần chưa phát hành 12 | Chấp nhận hủy 2 thuộc phần này | Nhu cầu hiệu lực 40, chưa phát hành 10; giữ nguyên lịch sử JA và ghi 2 hủy riêng |
| TH4-AC4 | Còn mở 10, nguồn nhận đạt 9 và cách ly 3 | Giữ 9, kiểm lại và phát hành JB | JB 9, còn chờ 1 có người/hạn; không dùng 3 cách ly hoặc phát hành theo thông báo 12 |

Thiết kế này giữ bảo toàn nhu cầu qua các mốc, đồng thời tách quyết định hủy khỏi thực hiện và không biến thông điệp lặp thành hàng mới.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao tồn vật lý lớn hơn nhu cầu vẫn chưa chứng minh đủ điều kiện phát hành?
2. Vì sao không trừ lượng đã giữ cho chính dòng đang kiểm tra như lượng giữ cho đơn khác?
3. Bằng chứng nào phân biệt bổ sung nội bộ với nhận nguồn chuyển từ kho khác?
4. Vì sao phải lưu cả thời điểm sự kiện xảy ra và thời điểm hệ thống nhận sự kiện?
5. Hai lần quét cùng mã sản phẩm có nhất thiết là sự kiện trùng không? Cần thêm căn cứ gì?
6. POD của mọi kiện đã đủ nhưng tiền đã nộp thấp hơn tiền thu hợp lệ thì có thể đóng hồ sơ thiếu tồn và đóng đối soát theo cùng một quyết định không?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. **Không đủ căn cứ:** một phần tồn có thể sai chủ hàng, bị chặn, không đúng lô/hạn dùng hoặc đã dành cho nhu cầu khác; phần hợp lệ còn có thể chưa tới kệ lấy kịp hạn. Cổng phải chứng minh nguồn, quyền và khả năng thực thi chứ không chỉ so hai tổng số.
2. **Vì phần đó đã bảo đảm cho dòng hiện tại.** Loại nó như cam kết của đơn khác sẽ làm thiếu giả; cần đối chiếu lượng đã giữ hợp lệ cho dòng với nhu cầu còn mở, đồng thời tránh phát hành lại lượng đang được công việc khác thực hiện.
3. **Bổ sung nội bộ** có nhiệm vụ xác nhận nguồn–đích–lượng trong cùng kho, tổng tồn kho không tăng. **Nguồn chuyển kho** cần bằng chứng nhận và chấp nhận tại kho đích; xác nhận xuất kho nguồn hoặc xe tới cổng chưa làm lượng đó thành nguồn hiện tại đủ điều kiện ở đích.
4. **Để tách diễn biến thực địa khỏi độ trễ truyền dữ liệu.** Quét ngoại tuyến có thể diễn ra trước nhưng được biết sau; chỉ xếp theo giờ nhận dễ làm trạng thái lùi hoặc giải thích sai vì sao quyết định cũ chưa có thông tin đó. Vẫn phải kiểm quan hệ nghiệp vụ và tính hợp lệ, không chỉ dựa vào đồng hồ.
5. **Không nhất thiết.** Cùng mã sản phẩm có thể đại diện hai lượng hàng khác nhau. Cần định danh sự kiện/lần thực hiện, nhiệm vụ, đối tượng, lượng, nguồn–đích và dấu vết xử lý để xác định gửi lại hay thao tác vật lý mới; mã thông điệp mới cũng không tự chứng minh có hàng mới.
6. **Không gộp hai quyết định.** Phần thiếu tồn chỉ đóng khi lượng còn lại đã được thực hiện hoặc hủy hợp lệ và đối chiếu đúng; đối soát COD vẫn mở khi còn chênh lệch tiền chưa có căn cứ xử lý. POD xác nhận giao kiện, không tự chứng minh tiền đã nộp đủ hoặc đã chuyển cho chủ hàng.

</details>

## Checklist nghiệm thu

- [ ] Chỉ rõ kho, chủ hàng, mã, đơn vị, lô/hạn dùng và trạng thái chất lượng của nguồn được phép xét.
- [ ] Tính khả dụng từ các nhóm loại trừ có kiểm tra chồng lấn; không trừ hai lần lượng cách ly hoặc lượng đã giữ cho chính dòng.
- [ ] Đối chiếu nhu cầu hiệu lực bằng lượng hoàn tất, đang thực hiện và chưa phát hành; lưu lượng hủy riêng có căn cứ.
- [ ] Phân biệt thiếu tại kệ với thiếu toàn nguồn; bổ sung nội bộ đổi vị trí nhưng không tăng tổng tồn.
- [ ] Không cộng nguồn đang chuyển hoặc thông báo dự kiến vào tồn hiện tại trước bằng chứng nhận đạt theo chính sách.
- [ ] Gắn phê duyệt tách với đúng dòng, số lượng, phiên bản và quyền hạn; nhánh không cho tách phải bị chặn phù hợp.
- [ ] Kiểm lại nguồn, giữ hàng, chặn chất lượng, vị trí và hạn xử lý tại cổng phát hành, không chỉ dựa ảnh chụp cũ.
- [ ] Chứng minh hai quyết định cạnh tranh không giữ/phát hành vượt cùng nguồn; lượng đã có công việc mở không được phát hành lại.
- [ ] Kiểm thử gửi lại cùng yêu cầu và quét trùng không nhân đôi công việc, di chuyển hoặc số lượng đã ghi nhận.
- [ ] Kiểm thử thông điệp cũ đến muộn không đảo trạng thái đã xác nhận; sự kiện chặn mới được xử lý qua ngoại lệ có truy vết.
- [ ] Mỗi phần thiếu còn mở có lượng, lý do, người phụ trách, hạn kiểm lại và liên kết phần đã phát hành; nguồn nhận thiếu không tự đóng phần còn lại.
- [ ] Truy được từ phần lấy đến kiện, vận đơn và lần giao; POD từng kiện, biên nhận thu hợp lệ và bảng kê tiền được đối chiếu riêng, không nhân COD khi tách.

## 12. Tóm tắt thực hành

Trước khi phát hành yêu cầu lấy hàng, hãy bảo đảm quyết định đứng trên bốn cơ sở: **nhu cầu còn hiệu lực, nguồn đủ điều kiện, quyền thực hiện đúng phạm vi và khả năng thi hành tại thời điểm phát hành**. Phần thiếu phải có số lượng, lý do, người chịu trách nhiệm và mốc kiểm lại, không chỉ một nhãn “chờ”.

Khi tách thực hiện, giữ liên kết từ dòng nhu cầu qua từng phần lấy đến kiện, vận đơn và lần giao. Khi nhận dữ liệu trùng hoặc đến muộn, bảo vệ cả tính đúng của số lượng lẫn lịch sử bằng chứng. Không dùng việc thay trạng thái để thay thế hàng thực, không dùng POD thay cho số tiền đã đối soát và không dùng nguồn dự kiến như nguồn đã sẵn sàng.

## Tài liệu tham khảo

Các tài liệu dưới đây minh họa các khái niệm trong hệ thống và tiêu chuẩn cụ thể. Quy tắc, số liệu và mã định danh trong các tình huống của bài là giả định học tập, không phải cấu hình mặc định bắt buộc của một sản phẩm.

- [Microsoft Learn: Release to warehouse rule](https://learn.microsoft.com/en-us/dynamics365/supply-chain/warehousing/release-to-warehouse-rule): tham chiếu sự khác nhau giữa yêu cầu giữ hàng đầy đủ và cho phép xử lý một phần trong phạm vi cấu hình liên quan.
- [Microsoft Learn: Reservations in Warehouse management](https://learn.microsoft.com/en-us/dynamics365/supply-chain/warehousing/reservations-in-warehouse-management): tham chiếu các chiều của tồn và giữ hàng khi xác định nguồn phù hợp.
- [Microsoft Learn: Planned cross-docking](https://learn.microsoft.com/en-us/dynamics365/supply-chain/warehousing/planned-cross-docking): tham chiếu luồng có nguồn cung tương lai và điều kiện riêng; không đồng nhất với xuất từ tồn hiện tại.
- [GS1 EPCIS: ObjectEvent](https://ref.gs1.org/epcis/ObjectEvent): tham chiếu mô hình sự kiện gắn với đối tượng và phân biệt thời điểm sự kiện với thời điểm ghi nhận tại kho sự kiện.
