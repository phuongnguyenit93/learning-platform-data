# Quản lý nhiều địa chỉ và lựa chọn địa chỉ cho từng lần mua

> Trọng tâm là phân biệt địa chỉ khách đã lưu, địa chỉ đang chọn ở lần mua hiện tại và địa chỉ đã trở thành cam kết của đơn. Nguyên tắc cốt lõi: sửa sổ địa chỉ không được âm thầm đổi nơi giao, giá phải trả, lượng giữ hoặc quyền được hoàn của giao dịch đã chốt.

## Mục tiêu học tập

- Phân biệt địa chỉ mặc định, lựa chọn trong phiên chốt, bản địa chỉ của đơn và thông tin dùng cho thanh toán hoặc nhận trả hàng.
- Thiết kế quy tắc thêm, sửa, xóa, chọn địa chỉ mà không tạo cam kết giao hàng ngoài ý muốn của khách.
- Xác định ảnh hưởng của nơi nhận tới khả năng giao, phí, ưu đãi, phương thức trả tiền và nguồn hàng của từng dòng.
- Tính lại số tiền phải trả khi đổi nơi nhận trước chốt, đồng thời giữ đúng căn cứ hoàn khi chỉ trả một phần đơn cũ.
- Viết tiêu chí nghiệm thu cho địa chỉ bị sửa giữa hai phiên, yêu cầu đặt gửi lại và tranh sản phẩm cuối tại kho phục vụ nơi nhận.

## 1. Một khách có nhiều địa chỉ nhưng mỗi lần mua phải có lựa chọn rõ

Sổ địa chỉ giúp khách bớt nhập lại thông tin. Nó không tự trả lời đơn hôm nay sẽ đến đâu. Một người có thể lưu nhà riêng, nơi làm việc và nhà người thân; lần mua này nhận tại nhà, lần sau gửi quà đến một người khác. Người mua, người nhận và chủ tài khoản có thể khác nhau mà không nhất thiết sinh một khách mua mới.

Bài học dùng mô hình cửa hàng cho phép **mỗi đơn chọn một địa chỉ nhận hàng**. Một đơn có thể chia nhiều kiện từ nhiều kho nhưng tất cả kiện vẫn hướng đến địa chỉ đã chốt. Nếu sản phẩm cần giao nhiều nơi trong cùng lần mua, đó là một khả năng nghiệp vụ riêng: phải quy định địa chỉ cho từng nhóm dòng hoặc phần lượng, tính phí và cam kết tương ứng. Không suy ra khả năng này chỉ vì khách được lưu nhiều địa chỉ.

Các địa chỉ, tên người, mã và chính sách trong bài là dữ kiện giả định phục vụ học tập, không phải quy tắc mặc định của mọi nền tảng. Phạm vi là phân tích nghiệp vụ thương mại điện tử; không trình bày lại các phương pháp BA chung.

### 1.1. Bốn lớp thông tin không thể thay thế nhau

| Lớp | Vai trò trong giao dịch | Có thể thay đổi thế nào? | Điều không được suy ra |
|---|---|---|---|
| Địa chỉ đã lưu | Mẫu thông tin có thể chọn lại cho lần mua sau | Khách thêm, sửa, xóa theo quyền của mình | Đã có hàng giữ hoặc đơn sẽ tự giao đến đây |
| Địa chỉ mặc định | Gợi ý ban đầu khi cửa hàng chưa có lựa chọn rõ của phiên hiện tại | Khách đổi mặc định; hệ thống áp dụng theo quy tắc công bố | Mọi đơn cũ hoặc mọi tab đang mở phải đổi theo |
| Địa chỉ được chọn khi chốt | Đầu vào cho kiểm tra giao được, tính phí và xác nhận điều kiện | Khách đổi trước điểm chốt, có thể phải tính lại | Chọn xong nghĩa là đã được nhận đơn hoặc đảm bảo tồn |
| Bản địa chỉ của đơn | Điều kiện giao khách đã chấp nhận và cửa hàng đã ghi nhận cho đơn | Chỉ đổi theo yêu cầu sửa đơn hợp lệ và kết quả được xác nhận | Tham chiếu tới mục đang lưu là đủ để giữ đúng lịch sử |

Ví dụ, địa chỉ lưu `A-HOME` đang là nhà cũ. Đơn `O-21` đã chốt theo thông tin nhà cũ. Khách sửa `A-HOME` thành nhà mới để dùng cho lần sau. Nếu đơn chỉ tra trực tiếp thông tin hiện tại của `A-HOME`, kiện chưa giao có thể bị chuyển đến nhà mới mà chưa ai kiểm tra tuyến giao, phí hay mong muốn của khách. Vì vậy phải giữ được **nội dung địa chỉ đã chốt**, không chỉ mã một mục có thể sửa.

### 1.2. Địa chỉ nhận hàng không đồng nhất với địa chỉ khác

- **Địa chỉ thanh toán hoặc thông tin người trả tiền:** có thể phục vụ phương thức thanh toán; không tự thay thế nơi nhận hàng.
- **Địa chỉ liên hệ trong hồ sơ:** giúp liên hệ khách nhưng không đủ căn cứ đổi giao một đơn đang thực hiện.
- **Địa chỉ lấy hàng trả:** có thể khác nơi đã giao ban đầu. Việc chấp nhận điểm lấy trả không đồng nghĩa sửa lịch sử giao hàng.
- **Điểm nhận tại cửa hàng hoặc điểm gom:** là một lựa chọn đáp ứng có điều kiện riêng. Không nhập đại một địa chỉ nhà vào trường này rồi coi như đã chọn được điểm nhận.

Với hàng số, có thể không cần địa chỉ giao vật phẩm. Nhưng giỏ hỗn hợp vẫn cần nơi nhận cho phần vật lý, còn thông tin liên quan thanh toán phải được xác định theo phương thức và bối cảnh. Không bắt một trường giao hàng vô nghĩa chỉ để dùng chung biểu mẫu, cũng không bỏ mọi thông tin liên quan chỉ vì giỏ có một dòng số.

## 2. Đặc tả sổ địa chỉ bằng hành vi và hiệu lực

### 2.1. Dữ liệu cần đủ để thực hiện đúng cam kết

Không bắt đầu bằng một danh sách trường cố định cho mọi thị trường. Hãy xác định dữ liệu cần để phân biệt nơi giao, người nhận và cách liên hệ, rồi kiểm tra theo phạm vi cửa hàng phục vụ.

| Nhóm thông tin | Ví dụ trong cửa hàng mẫu | Câu hỏi nghiệp vụ phải trả lời |
|---|---|---|
| Nhãn dễ nhận biết | Nhà riêng, Văn phòng, Nhà mẹ | Chỉ để khách chọn nhanh hay có ý nghĩa vận hành? |
| Người nhận và liên hệ | Tên người nhận, số điện thoại nhận hàng | Có thể khác người mua không? Dùng để giao hay để trao quyền quản lý đơn? |
| Vị trí giao | Khu vực hành chính, đường, số nhà, tòa nhà, căn hộ | Tối thiểu cần gì để xác định tuyến và nơi giao? |
| Chỉ dẫn giao | Sảnh nhận hàng hoặc lưu ý người nhận | Chỉ là chỉ dẫn hay làm phát sinh yêu cầu dịch vụ khác? |
| Hiệu lực và kiểm tra | Đã kiểm đủ trường, chưa xác nhận vùng giao | Kiểm tra này còn giá trị với giỏ và dịch vụ đang chọn không? |
| Quyền sử dụng | Thuộc tài khoản đang đăng nhập | Ai được xem, chọn hoặc sửa trong lần mua này? |

Tên nhãn “Văn phòng” không được dùng để tính phí thay cho vị trí thực tế. Một địa chỉ đủ định dạng cũng chưa chứng minh cửa hàng giao được món hàng đang chọn đến đó. Kiểm tra đủ thông tin và kiểm tra khả năng đáp ứng là hai kết quả riêng.

Chỉ dẫn tự do như “giao sau giờ làm” không tự tạo một cam kết giao ngoài khung dịch vụ. Khi yêu cầu này không được hỗ trợ, phải thông báo và có cách xác nhận phù hợp thay vì lưu nguyên văn rồi mặc định đã hứa thực hiện.

### 2.2. Bảng quyết định cho thêm, sửa và xóa

| Thao tác | Kết quả đối với sổ địa chỉ | Kết quả đối với phiên đang chốt | Kết quả đối với đơn đã chốt |
|---|---|---|---|
| Thêm địa chỉ mới | Có một lựa chọn mới sau khi lưu thành công | Không tự chọn nếu khách chưa yêu cầu; nếu cửa hàng tự gợi ý thì phải thể hiện rõ | Không thay đổi |
| Chọn địa chỉ khác | Không bắt buộc đổi mặc định | Kiểm tra lại giao, phí, ưu đãi và phương thức trả theo địa chỉ mới | Không áp dụng vào đơn khác |
| Sửa mục đang chọn | Cập nhật mẫu sau khi lưu thành công | Phiên phải biết thông tin đã đổi; đánh giá lại những kết quả bị ảnh hưởng | Không tự sửa bản địa chỉ của đơn |
| Đổi mặc định | Thay gợi ý cho lần mua sau theo chính sách | Không ghi đè một lựa chọn khách đã chủ động xác nhận | Không thay đổi |
| Xóa mục đã lưu | Mục không còn là lựa chọn mới | Nếu chưa chốt và đang dùng mục đó, yêu cầu khách xác nhận địa chỉ còn dùng hoặc chọn lại theo chính sách | Giữ nội dung và dấu vết giao đã chốt, không làm đơn mất địa chỉ |
| Dùng địa chỉ chỉ cho lần này | Không thêm vào sổ nếu khách không yêu cầu lưu | Có đủ thông tin cho lần mua hiện tại | Đơn vẫn giữ được bản đã chốt |

Không gộp “lưu vào sổ” với “dùng để đặt đơn” thành một tác động không tách được. Khách có thể muốn gửi một lần đến nhà người nhận quà mà không lưu lâu dài. Ngược lại, việc lưu một địa chỉ để dùng sau chưa phải một yêu cầu mua hàng.

Nếu địa chỉ mặc định bị xóa, cửa hàng cần quy tắc rõ: không còn mặc định hoặc khách chọn một mục khác. Không tự chọn ngẫu nhiên một địa chỉ cũ rồi bỏ qua bước xác nhận của lần mua tiếp theo.

### 2.3. Thông báo phải nói đúng cái đã thành công

- “Đã lưu địa chỉ” xác nhận sổ địa chỉ đã thay đổi, không xác nhận đơn được nhận.
- “Đã chọn nơi nhận, đang tính lại phí” thể hiện điều kiện giao còn chờ.
- “Địa chỉ này không thuộc vùng giao của sản phẩm B” nói rõ dòng bị ảnh hưởng; không xóa dòng B âm thầm để giữ nút đặt hàng hoạt động.
- “Đã gửi yêu cầu đổi nơi giao cho đơn O-21” chưa có nghĩa vận chuyển đã chấp nhận đổi tuyến.
- “Địa chỉ của O-21 đã được cập nhật theo yêu cầu C-7” chỉ dùng sau khi kết quả sửa đơn đã đạt điều kiện thành công của cửa hàng.

## 3. Chọn địa chỉ là chọn lại điều kiện thương mại nào?

### 3.1. Phải đánh giá theo giỏ và từng dòng

Một nơi nhận có thể phục vụ được bình giữ nhiệt nhưng không phục vụ được hàng cồng kềnh hoặc dịch vụ theo khu vực. Từ địa chỉ đã chọn, BA cần xác định tối thiểu các tác động sau:

| Tác động | Điều cần kiểm tra | Kết quả cần thể hiện cho khách |
|---|---|---|
| Khả năng giao từng dòng | Sản phẩm, biến thể, giới hạn dịch vụ tại nơi nhận | Dòng giao được, dòng không giao được và lựa chọn xử lý |
| Nguồn đáp ứng | Kho nào được phép cấp cho tuyến đó, lượng còn có thể cam kết | Chưa hứa đủ hàng chỉ từ tồn tổng toàn cửa hàng |
| Dịch vụ và thời gian dự kiến | Các phương án thực sự còn áp dụng | Không giữ tên dịch vụ cũ khi địa chỉ mới không hỗ trợ |
| Phí giao | Số kiện, nhóm đáp ứng và quy tắc phí đã chọn | Khoản phí mới, phạm vi tính và chênh lệch |
| Quyền ưu đãi | Mã giảm hoặc miễn phí giao có giới hạn vùng | Ưu đãi nào còn dùng, ưu đãi nào mất hiệu lực và lý do |
| Phương thức trả | Khả năng COD hoặc phương thức theo điều kiện tuyến | Không âm thầm đổi COD sang trả trước hoặc ngược lại |
| Điều kiện nhận | Người nhận, điểm lấy, hướng dẫn có thể thực hiện | Những điều khách cần chấp nhận trước khi gửi đặt |

Đổi địa chỉ không có nghĩa mọi giá sản phẩm đều phải đổi. Chỉ tính lại các thành phần và quyền có căn cứ chính sách. Nếu chính sách giá hàng giữ nguyên toàn quốc nhưng phí giao khác, đừng tự làm thay đổi đơn giá. Ngược lại, nếu địa chỉ làm mất điều kiện miễn phí giao, không được giữ tổng cũ để tránh hỏi khách lần nữa.

### 3.2. Bản tính phải gắn với lựa chọn địa chỉ cụ thể

Bản tính `Q-1` của giỏ phiên bản 4 tại nhà riêng không đủ căn cứ cho khách xác nhận mua theo địa chỉ văn phòng vừa thay. Cần liên kết được:

1. Nội dung giỏ: dòng, biến thể, số lượng và phiên bản.
2. Nội dung địa chỉ khách dùng: không chỉ nhãn “Nhà riêng”.
3. Phương án giao, phí và ưu đãi áp dụng.
4. Thời điểm và hiệu lực của bản tính hoặc điều kiện được bảo đảm.
5. Kết quả khách đã xác nhận và yêu cầu đặt sinh ra từ kết quả đó.

Khi một đầu vào thay đổi, phải đánh dấu các kết quả phụ thuộc cần kiểm tra lại. Không bắt khách xác nhận lại vô ích một thông tin không bị ảnh hưởng, nhưng cũng không dùng lần đồng ý trước cho một tổng tiền hoặc nơi nhận mới.

### 3.3. Hai kho và chiếc cuối

Giả sử kho Bắc còn một Túi Q, kho Trung không còn túi. Nơi nhận cũ được cấp từ kho Bắc; nơi nhận mới theo dịch vụ đang chọn chỉ được cấp từ kho Trung. Tồn tổng cửa hàng là một không có nghĩa giỏ giao đến nơi mới vẫn được nhận.

Nếu cửa hàng có phương án chuyển tuyến từ kho Bắc thì phải kiểm tra tính hợp lệ và thể hiện điều kiện mới. Nếu không có, phải báo không đáp ứng. Không tự lấy chiếc đã giữ hợp lệ cho người khác, không biến một kết quả thiếu hàng thành cam kết “sẽ cố giao”.

Lựa chọn địa chỉ hoặc bấm “Tính phí” không tự giữ hàng, trừ khi mô hình thực sự quy định mốc giữ ở đó. Nếu có giữ, phải đặc tả thời hạn, phạm vi và cách xử lý khi đổi địa chỉ. Việc chuyển nguồn cho một ý định mua không được trừ hàng hai lần; việc giải phóng rồi kiểm tra lại cũng không được hứa rằng chiếc cuối chắc chắn vẫn thuộc khách cũ.

## 4. Giữ đúng lựa chọn qua nhiều phiên và qua điểm chốt

### 4.1. Địa chỉ bị sửa khi màn hình cũ còn mở

Tài khoản đang mở hai tab. Tab A chọn `A-HOME`, thấy phí 30.000 đồng. Tab B sửa cùng mục thành nơi nhận khác và lưu thành công. Tab A vẫn hiển thị dữ liệu cũ.

Có hai chính sách khả dĩ nhưng không được trộn lẫn:

- **Phiên giữ nội dung đang chọn:** Tab A vẫn dùng nội dung cũ đã hiển thị; khách phải thấy đúng nơi giao đó trước chốt. Việc sửa sổ không tự đổi lựa chọn của tab A.
- **Phiên theo bản địa chỉ mới nhất:** Tab A phải nhận biết thay đổi, tải thông tin mới và tính lại các điều kiện phụ thuộc trước chốt. Không thu theo nơi mới khi khách vẫn thấy nơi cũ.

Trong bài này, cửa hàng chọn chính sách thứ nhất: nội dung đã chọn được giữ trong phiên; thông báo rằng mục lưu có phiên bản mới để khách chủ động áp dụng nếu cần. Quyết định này không bảo đảm mọi bản tính cũ còn hiệu lực. Phí, tồn và điều kiện mua vẫn phải kiểm tra ở mốc quy định.

### 4.2. Địa chỉ không trao quyền quản lý đơn

Người nhận quà có thể có tên và số điện thoại trong địa chỉ giao nhưng chưa chắc được quyền xem mọi dòng tiền hoặc đổi nơi giao. Một người biết địa chỉ của khách cũng không vì thế được chọn địa chỉ ấy từ tài khoản khác.

Đặc tả cần làm rõ quyền nào thuộc người mua, người nhận, nhân viên vận hành và tác vụ vận chuyển. Nội dung thông báo cho người nhận phải phù hợp với vai trò đó. Không lấy việc khớp số điện thoại của địa chỉ làm bằng chứng duy nhất để sửa chủ thể của đơn hoặc chuyển quyền hoàn tiền.

### 4.3. Gửi lại và thay đổi không phải một việc

Yêu cầu đặt `R-5` có nội dung: giỏ V4, nơi nhận H, phương án giao G1, tổng 900.000 đồng. Nếu mạng lỗi, gửi lại cùng `R-5` và cùng nội dung phải nối về kết quả của ý định đặt cũ, không tạo đơn, giữ hàng hoặc thu mới.

Nếu khách dùng lại `R-5` nhưng đổi nơi nhận D, đó không còn là bản gửi lại giống hệt. Phải phát hiện khác nội dung và đưa khách sang luồng thay đổi hoặc xác nhận một yêu cầu mới đúng quy tắc. Không âm thầm trả mã đơn cũ với địa chỉ mới, cũng không tạo thêm đơn mà không giải thích.

Đơn cũ đã được chấp nhận thì yêu cầu mới về địa chỉ thuộc quy trình sửa đơn; không giả làm một lần đặt hàng gửi lại. Khi kết quả thanh toán chưa rõ, giữ liên kết với giao dịch gốc để xác minh, không lấy việc đổi nơi nhận làm lý do thu thêm toàn bộ số tiền.

```mermaid
flowchart TD
    A["Khách chọn hoặc nhập nơi nhận"] --> B["Ghi rõ nội dung địa chỉ cho phiên mua"]
    B --> C["Kiểm tra giao được và nguồn hàng từng dòng"]
    C --> D{"Có phương án đáp ứng hợp lệ?"}
    D -->|Không| E["Báo dòng bị ảnh hưởng và lựa chọn xử lý"]
    D -->|Có| F["Tính phí, ưu đãi và phương thức trả"]
    F --> G["Khách xác nhận nơi nhận và tổng tiền"]
    G --> H["Tiếp nhận một ý định đặt có nhận diện"]
    H --> I["Kiểm chứng điều kiện và giữ đúng lượng"]
    I --> J{"Được chấp nhận?"}
    J -->|Không| K["Trả kết quả rõ và xử lý giữ hoặc tiền liên quan"]
    J -->|Có| L["Chốt bản địa chỉ vào đơn và theo dõi thực hiện"]
```

## 5. Ví dụ hoàn chỉnh: đổi nơi nhận trước khi đặt rồi trả một phần

### 5.1. Bối cảnh và chính sách giả định

Cửa hàng Mây có hai vùng giao H và D. Đây là mã vùng học tập; không phải quy tắc phí thực tế của một địa phương. Khách An có tài khoản `C-17` với hai mục:

| Mục lưu | Nhãn | Vùng | Mặc định | Vai trò của dữ liệu |
|---|---|---|---|---|
| A-H | Nhà riêng | H | Có | Gợi ý ban đầu khi chưa có lựa chọn khác |
| A-D | Nhà người thân | D | Không | Có người nhận khác An, dùng để gửi hàng khi An chọn |

Giỏ V4 gồm hai dòng:

| Dòng | Mặt hàng | Số lượng | Đơn giá | Thành tiền trước giảm |
|---|---|---:|---:|---:|
| L1 | Bình P | 2 | 300.000 | 600.000 |
| L2 | Túi Q | 1 | 400.000 | 400.000 |
| **Tổng** | | **3** | | **1.000.000** |

Các quy tắc được chốt cho ví dụ:

- Giảm tiền hàng 100.000 đồng nếu tiền hàng trước giảm đạt 900.000 đồng; toàn bộ hai dòng đủ điều kiện. Phân bổ theo giá trước giảm, không tính phí giao vào nền giảm.
- Phí giao đến H là 30.000 đồng; đến D là 50.000 đồng, tính cho toàn đơn theo phương án chuẩn của ca này.
- Mã miễn phí giao chỉ áp dụng vùng H khi tiền hàng sau giảm đạt 800.000 đồng; giảm tối đa 30.000 đồng phí giao. Vùng D không đủ điều kiện.
- Cả hai vùng đều cho phép trả trước theo phương thức của ví dụ. Không có phí khác, thuế hoặc phụ thu ngoài các giá đã nêu.
- Cả hai dòng có thể giao đến D; trước khi chấp nhận phải kiểm tra và giữ đủ lượng tại nguồn được phép phục vụ D. Không có giữ chỗ chỉ từ việc chọn địa chỉ hoặc xem bản tính.
- Đơn chỉ được chấp nhận khi giữ đủ cả giỏ; gửi lại cùng mã và cùng nội dung không tạo tác động mới.
- Khi chấp nhận trả một phần, không thu hồi ưu đãi tiền hàng của phần khách giữ lại; phí giao không được hoàn trong nhánh trả một bình sau khi đã giao đủ. Không phát hành lại mã trong ca này.

### 5.2. Bản tính theo hai nơi nhận

Phân bổ giảm tiền hàng: L1 nhận 60.000 đồng, L2 nhận 40.000 đồng. Tiền hàng thực trả L1 là 540.000 đồng, L2 là 360.000 đồng; mỗi Bình P tương ứng 270.000 đồng.

| Thành phần | Chọn H, bản tính Q-H | Chọn D, bản tính Q-D |
|---|---:|---:|
| Tiền hàng trước giảm | 1.000.000 | 1.000.000 |
| Giảm tiền hàng | 100.000 | 100.000 |
| Tiền hàng sau giảm | 900.000 | 900.000 |
| Phí giao gốc | 30.000 | 50.000 |
| Miễn phí giao đủ điều kiện | 30.000 | 0 |
| **Tổng phải trả** | **900.000** | **950.000** |

An chuyển từ H sang D trước khi gửi đặt. Hệ thống phải cho thấy nơi nhận đã đổi, phí giao là 50.000 đồng và mã miễn phí giao không còn áp dụng. Tổng mới tăng **50.000 đồng**, không phải chỉ tăng 20.000 đồng chênh lệch phí gốc: vùng H trước đó được miễn 30.000 đồng nên khách chưa phải trả khoản này.

Chỉ khi An xác nhận Q-D mới được dùng tổng 950.000 đồng làm điều kiện mua. Không lấy sự đồng ý với Q-H để khởi tạo thu 950.000 đồng.

### 5.3. Nhật ký đầu-cuối và kết quả phải có

| Mốc | Sự kiện | Kết quả nghiệp vụ đúng |
|---|---|---|
| E1 | Mở chốt, gợi ý A-H | Nơi nhận H là gợi ý; chưa có đơn hoặc giữ hàng |
| E2 | Xem Q-H | Khách thấy tổng 900.000 đồng theo H và điều kiện còn hiệu lực |
| E3 | Chủ động chọn A-D | Không đổi mặc định A-H; tạo nội dung lựa chọn D cho phiên mua |
| E4 | Hoàn tất kiểm tra D, trả Q-D | Cả hai dòng giao được; tổng 950.000 đồng; lý do mất miễn phí giao rõ ràng |
| E5 | An xác nhận và gửi R-17 | Yêu cầu gắn giỏ V4, địa chỉ D đã hiển thị, phương án giao và Q-D |
| E6 | Giữ đủ hàng, chấp nhận O-17 | Giữ 2 Bình P và 1 Túi Q đúng nguồn; lưu nội dung địa chỉ D vào O-17 |
| E7 | Mất phản hồi, An gửi lại R-17 | Trả cùng O-17 hoặc tiến độ của nó; không giữ thêm hoặc tạo đơn thứ hai |
| E8 | Xác nhận thu 950.000 đồng | Ghi đúng kết quả tiền; không tự đánh dấu các dòng đã giao |
| E9 | An sửa mục A-D trong sổ | O-17 vẫn dùng nội dung D đã chốt; muốn sửa đơn phải có yêu cầu riêng |
| E10 | Giao đủ hai dòng đến nơi đã chốt | Bằng chứng giao thuộc O-17, người nhận và phần lượng tương ứng |
| E11 | Chấp nhận trả 1 Bình P, sau đó hoàn thành hoàn | Hoàn 270.000 đồng theo dòng cũ; không dùng địa chỉ hay giá của giỏ hiện tại |

Sau hoàn thành hoàn tiền, thực chi còn lại của An là **680.000 đồng**. Kiểm tra độc lập: 270.000 đồng cho bình giữ lại + 360.000 đồng cho túi + 50.000 đồng phí giao = 680.000 đồng. Số tiền 270.000 đồng được duyệt nhưng còn chờ thực hiện phải hiện là đang hoàn; chưa được trừ vào tổng hoàn thành công hoặc báo khách đã nhận tiền.

Nếu cần lấy bình trả tại một địa chỉ khác, cửa hàng đánh giá yêu cầu lấy hàng trả theo quy trình hậu mãi. Không sửa nơi giao lịch sử của O-17 thành nơi lấy trả, và không đổi căn cứ ưu đãi tiền hàng chỉ vì điểm lấy mới thuộc H.

### 5.4. Sản phẩm phân tích phải bàn giao

| Nội dung | Kết quả cụ thể của ca thành công |
|---|---|
| Lựa chọn cho lần mua | D do An chủ động chọn; A-H vẫn là mặc định của sổ |
| Bản tính được chấp nhận | Q-D, giỏ V4; tiền hàng 900.000, phí giao thực trả 50.000 |
| Căn cứ giữ | 2 Bình P và 1 Túi Q tại nguồn có thể phục vụ D |
| Căn cứ giao | Nội dung địa chỉ D gắn với O-17, không tra lại nội dung A-D đang sửa |
| Căn cứ hoàn từng phần | Giá và ưu đãi đã phân bổ: 270.000 đồng cho một Bình P |
| Nhận diện gửi lại | R-17 chỉ cho một nội dung ý định đặt và một kết quả nhận đơn |
| Việc sửa sau chốt | Yêu cầu riêng, quyền người yêu cầu, phần đơn bị ảnh hưởng và kết quả chấp thuận |

Bốn lựa chọn thiết kế quan trọng:

1. **Mặc định chỉ là gợi ý:** An chọn D không phải đổi mọi lần mua sau, vì gửi quà và chuyển nhà là hai ý định khác nhau.
2. **Giữ bản địa chỉ tại điểm chốt:** thay đổi sổ không thể tự điều hướng một kiện đã được giao cho vận chuyển.
3. **Tính lại quyền ưu đãi theo nơi nhận:** phí thực trả mới phụ thuộc cả phí gốc và điều kiện miễn, không chỉ hiệu số hai biểu phí.
4. **Hoàn theo dòng cũ, không theo hồ sơ hiện tại:** quyền được hoàn thuộc giao dịch đã mua, không bị xóa bởi thay địa chỉ mặc định hoặc xóa mục trong sổ.

### 5.5. Các nhánh ngoại lệ độc lập

**D không giao được Túi Q:** Q-D của ca thành công không còn áp dụng. Theo chính sách chốt toàn giỏ, chưa nhận đơn cho hai dòng. Nếu An muốn bỏ túi, cần một giỏ mới được tính lại. Chỉ còn 2 Bình P trị giá 600.000 đồng, dưới ngưỡng giảm 900.000 đồng; tiền hàng là 600.000 đồng và phí đến D là 50.000 đồng, tổng 650.000 đồng theo các quy tắc đã cho. Không giữ nguyên 60.000 đồng giảm cũ của L1 khi chưa có chính sách bảo lưu.

**Chiếc Túi Q cuối đã được giữ cho người khác:** kiểm tra xem trước đó không bảo đảm An còn mua được. Không chấp nhận O-17 hoặc thu tiền như thể đã giữ đủ. Nếu một phần bình đã được giữ trước khi túi thất bại, xử lý nhả phần giữ theo chính sách toàn giỏ; tổng lượng khả dụng không được tăng hai lần do sự kiện nhả gửi lại.

**Cùng R-17 nhưng đổi D thành H:** trả kết quả xung đột nội dung, không sửa O-17 đang chốt sang H và không thu lại 900.000 đồng như một giao dịch mới. Khách phải theo luồng thay đổi hoặc xác nhận ý định mới phù hợp với trạng thái của R-17 cũ.

**Xin đổi D về H khi đã thu nhưng chưa giao:** đây là yêu cầu sửa O-17. Phải kiểm tra phần nào còn đổi được, dịch vụ, phí, quyền ưu đãi và tiền chênh theo chính sách sửa đơn. Không được mặc nhiên hoàn 50.000 đồng chỉ vì bảng phí trước chốt cho H là 0 đồng thực trả; chính sách có áp lại ưu đãi và có chi phí đã phát sinh hay không phải được xác định. Đề bài chưa cung cấp quy tắc sửa sau chốt nên kết quả ở nhánh này là chờ quyết định đủ căn cứ, không tự tính một khoản hoàn chắc chắn.

## 6. Tiêu chí nghiệm thu có thể kiểm chứng

### AC1 — Địa chỉ mặc định không ghi đè lựa chọn chủ động

**Given** An đã chọn D trong phiên chốt, **When** An đổi mặc định của sổ sang H trên một thiết bị khác, **Then** phiên chốt vẫn thể hiện D theo chính sách giữ nội dung lựa chọn của bài; không thu hoặc nhận đơn theo H khi khách vẫn thấy D.

### AC2 — Mất quyền miễn phí giao phải được xác nhận lại

**Given** giỏ V4 đang có Q-H tổng 900.000 đồng, **When** khách đổi sang D và nhận Q-D, **Then** tổng 950.000 đồng và lý do không áp mã miễn phí giao được hiển thị trước xác nhận; chưa được thu theo tổng mới nếu khách chưa đồng ý.

### AC3 — Xóa địa chỉ lưu không làm mất địa chỉ của đơn

**Given** O-17 đã được chấp nhận với nội dung D, **When** khách xóa A-D trong sổ, **Then** O-17 vẫn có nơi nhận và lịch sử đúng theo điểm chốt; không bị đổi sang mặc định khác và không trở thành đơn không thể giao chỉ vì tham chiếu đã bị xóa.

### AC4 — Tranh túi cuối chỉ cho một giữ hợp lệ

**Given** nguồn phục vụ D còn 1 Túi Q và hai khách độc lập cùng mua 1 túi, **When** cửa hàng xử lý giữ, **Then** tổng lượng giữ hợp lệ của chiếc đó không vượt 1; người không giữ được nhận kết quả thiếu hàng, không lấy tồn từ kho không được phép phục vụ D để báo thành công giả.

### AC5 — Gửi lại không lặp cam kết

**Given** R-17 đã tiếp nhận giỏ V4 và địa chỉ D, **When** An gửi lại cùng mã và cùng nội dung, **Then** nối về giao dịch ban đầu, không sinh thêm đơn, giữ hàng hoặc khoản thu. Cùng mã nhưng nội dung nơi nhận khác phải được nhận diện là xung đột.

### AC6 — Sửa sổ sau thu không tự đổi kiện

**Given** O-17 đã thu 950.000 đồng và kiện chưa được giao, **When** An sửa A-D thành một nơi khác, **Then** bản địa chỉ O-17 không đổi. Nếu An yêu cầu đổi O-17, hệ thống theo dõi yêu cầu sửa riêng và chỉ thông báo đã đổi sau khi đạt điều kiện chấp thuận.

### AC7 — Hoàn một phần giữ đúng căn cứ dòng

**Given** O-17 đã giao đủ, chấp nhận trả 1 Bình P theo chính sách ví dụ, **When** hoàn tiền hoàn tất, **Then** tổng hoàn thành công của ca là 270.000 đồng và thực chi còn 680.000 đồng. Đổi mặc định hoặc chọn điểm lấy trả khác không làm hoàn theo giá niêm yết 300.000 đồng.

### AC8 — Chọn nơi nhận không tự lưu dài hạn

**Given** khách nhập một địa chỉ dùng một lần và không yêu cầu lưu, **When** đặt thành công, **Then** đơn có đủ bản địa chỉ để thực hiện nhưng sổ địa chỉ không tự có mục mới. Ngược lại, lưu địa chỉ thành công mà chưa gửi đặt không sinh đơn.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả | Cách sửa cụ thể |
|---|---|---|
| Dùng cùng một bản ghi có thể sửa cho sổ và mọi đơn | Sửa nhà riêng hôm nay làm chuyển nơi giao đơn cũ | Tách mẫu có thể tái dùng khỏi nội dung được chốt theo đơn và quy trình sửa đơn |
| Chọn địa chỉ cho một lần mua là đổi mặc định luôn | Lần mua tiếp theo bị gợi ý nhầm nơi gửi quà | Đặc tả hai hành vi riêng; không thay mặc định khi chỉ chọn nơi nhận |
| Địa chỉ đủ trường nên coi mọi hàng đều giao được | Nhận hàng không phục vụ được hoặc hứa sai thời gian | Kiểm tra theo từng dòng và dịch vụ đến vùng nhận |
| Chỉ cộng chênh lệch phí gốc khi đổi vùng | Bỏ mất việc ưu đãi giao hàng hết điều kiện | Tính lại cả phí và quyền miễn; đối chiếu tổng mới với tổng cũ |
| Tồn toàn cửa hàng đủ là được chọn mọi địa chỉ | Bán chiếc cuối ở nguồn không phục vụ tuyến đã chọn | Xác định nguồn đáp ứng được phép, mốc giữ và cách xử lý thất bại từng phần |
| Xóa địa chỉ lưu là phải xóa khỏi đơn đang giao | Mất căn cứ thực hiện và giải quyết giao sai | Xóa khỏi lựa chọn tương lai; giữ dấu thông tin giao dịch theo chính sách áp dụng |
| Nhận một mã đặt gửi lại thì luôn nhận nguyên mọi dữ liệu mới | Đổi địa chỉ âm thầm hoặc tạo thêm đơn và thu trùng | So cùng ý định và nội dung; khác nơi nhận là xung đột hoặc yêu cầu thay đổi |
| Dùng địa chỉ lấy trả để sửa nơi giao lịch sử | Truy vết sai kiện và tính sai quyền hậu mãi | Theo dõi nơi lấy trả trong yêu cầu trả, giữ nguyên lịch sử giao và giá của dòng |

## Bài thực hành

### Bài 1 — Gợi ý, lựa chọn và bản chốt

Mai lưu hai địa chỉ A là nhà và B là cơ quan; A mặc định. Mai chọn B, thấy tổng 720.000 đồng và cửa hàng chấp nhận đơn O-8 theo nội dung B. Sau đó Mai sửa mục B thành cơ quan mới rồi đổi A thành mặc định một lần nữa. Chính sách của cửa hàng giữ nội dung địa chỉ theo điểm chốt; sửa sổ không phải yêu cầu sửa đơn.

Hãy xác định nơi nhận O-8 dùng, liệu có được tự đổi nơi nhận vì mặc định A không, và Mai phải thực hiện hành vi nào nếu muốn đổi O-8 sang cơ quan mới. Nêu riêng kết quả trong sổ và kết quả đối với đơn.

### Bài 2 — Tính lại khi mất miễn phí giao

Giỏ có 2 sản phẩm X giá 250.000 đồng mỗi chiếc và 1 sản phẩm Y giá 300.000 đồng. Giảm tiền hàng cố định 80.000 đồng, phân bổ theo giá trước giảm; tất cả hàng đủ điều kiện, không tính lại ưu đãi hàng giữ lại khi trả một phần. Nơi nhận H có phí 20.000 đồng và được miễn đủ 20.000; nơi nhận D có phí 45.000 đồng và không có miễn. Các giá đã gồm mọi khoản phải trả ngoài phí giao nêu trên.

Khách chuyển H sang D trước chốt, chấp nhận tổng mới, thanh toán và nhận đủ. Sau đó được chấp nhận trả 1 X; phí giao không hoàn. Tính tổng trước và sau đổi, chênh lệch cần xác nhận, số hoàn và thực chi còn lại sau hoàn thành. Không cộng hai lựa chọn địa chỉ thành hai giao dịch.

### Bài 3 — Sửa địa chỉ ở hai tab khi tranh chiếc cuối

Tab A đang giữ nội dung địa chỉ H trong phiên, chưa có giữ hàng và chưa có đơn. Tab B sửa mục địa chỉ trong sổ thành D. Theo chính sách, Tab A không tự đổi nội dung đang chọn. Kho phục vụ H còn 1 chiếc Z; kho phục vụ D còn 0. Không có chuyển tuyến. Một khách khác đang gửi yêu cầu độc lập mua chiếc Z ở H. Chính sách chốt toàn giỏ, không bán vượt tồn, chỉ thu khi giữ thành công.

Hãy viết ba tiêu chí Given–When–Then: Tab A vẫn chốt H khi có sửa sổ; khách ở Tab A chủ động áp nội dung D; hai yêu cầu cùng tranh chiếc ở H. Nêu vì sao dữ kiện không đủ để kết luận Tab A chắc chắn mua được chiếc Z.

### Bài 4 — Bàn giao địa chỉ khi đơn đã giao một phần và còn khoản hoàn chờ

Hà có mục `HOME` tại H làm mặc định và mục `GIFT` tại D. Hà đã chủ động chọn D để mua đơn O-44: 2 Bình B giá 240.000 đồng/chiếc và 1 Túi C giá 320.000 đồng. Giảm tiền hàng 80.000 đồng được phân bổ theo giá trước giảm cho cả hai dòng; phí giao thực trả 60.000 đồng. Không có khoản phải trả khác, không tính lại ưu đãi khi trả một phần và không hoàn phí giao trong ca này. Đơn đã thu đủ **780.000 đồng**. Cửa hàng chỉ hỗ trợ một địa chỉ giao cho toàn bộ đơn; chưa có chính sách cho đổi riêng phần chưa giao sang một nơi thứ hai.

Sau khi một Bình B đã giao đến D, Bình B còn lại và Túi C chưa gửi đi. Hà sửa mục GIFT thành E rồi mở lần mua mới chưa chủ động chọn nơi nhận. Đồng thời Hà gửi yêu cầu đổi phần chưa giao của O-44 đến E; yêu cầu chưa được chấp thuận. Trong một nhánh hậu mãi đã được duyệt, Hà trả đúng Bình B đã giao, chọn H làm điểm lấy trả và được duyệt hoàn tiền hàng của bình này. Khoản hoàn đang xử lý, chưa có xác nhận hoàn thành. Sau đó Hà gửi một mã yêu cầu trả khác cho chính đơn vị Bình B đó.

Hãy bàn giao: (a) bảng tách nơi lưu trong sổ, gợi ý lần mua mới, địa chỉ O-44 và điểm lấy trả; (b) số hoàn được duyệt, tổng hoàn thành công và tiền thu ròng ở thời điểm đang xử lý, rồi đối chiếu sau khi hoàn thành một lần; (c) bốn tiêu chí Given–When–Then cho sửa sổ, xin đổi phần chưa giao, chọn nơi lấy trả và yêu cầu trả khác mã. Không tự coi yêu cầu đổi địa chỉ đã thành công hoặc có quyền tạo thêm một khoản hoàn.

<details>
<summary>Gợi ý đối chiếu bốn bài thực hành</summary>

**Bài 1.** O-8 dùng nội dung B tại điểm được chấp nhận, không dùng mục B đã sửa và không tự chuyển sang A. Sổ có B mới để dùng cho tương lai, A là gợi ý mặc định; hai thay đổi ấy không sửa O-8. Mai cần một yêu cầu đổi địa chỉ cho O-8; cửa hàng kiểm tra quyền, trạng thái phần giao và điều kiện mới rồi thông báo kết quả. Gửi yêu cầu chưa có nghĩa đã đổi thành công.

**Bài 2.** Tiền hàng trước giảm 800.000 đồng, sau giảm còn 720.000. Chọn H trả **720.000 đồng** vì phí 20.000 được miễn; chọn D trả **765.000 đồng**. Chênh lệch là **45.000 đồng**, không chỉ 25.000 chênh phí gốc. Dòng X nhận giảm 50.000 cho cả hai chiếc, tương ứng 25.000 mỗi chiếc; mỗi X thực trả **225.000 đồng**. Sau khi hoàn 225.000, thực chi còn **540.000 đồng** = 225.000 của X còn giữ + 270.000 của Y + 45.000 phí giao. Căn cứ hoàn là bản chốt D và phân bổ ưu đãi, không phải địa chỉ mặc định hiện tại.

**Bài 3.** Có thể viết:

1. **Given** Tab A hiển thị và dùng H, **When** B lưu D, **Then** Tab A vẫn thể hiện H theo chính sách, nhận biết có bản lưu mới nếu cửa hàng hỗ trợ nhắc; không dùng D âm thầm. Phí và lượng vẫn phải được kiểm chứng ở mốc chốt.
2. **Given** khách ở A chủ động áp D, **When** kiểm tra nguồn phục vụ D, **Then** báo Z không thể giao theo dữ kiện; không lấy chiếc tại H để nhận đơn khi không có chuyển tuyến.
3. **Given** H còn một Z và hai yêu cầu độc lập, **When** xử lý giữ, **Then** tổng giữ hợp lệ không quá một, chỉ yêu cầu giữ thành công mới được đi vào thu theo chính sách. Yêu cầu còn lại nhận thiếu hàng; gửi lại yêu cầu không tạo thêm giữ.

Mở tab trước, lưu địa chỉ trước hoặc thấy một kết quả còn hàng trước không chứng minh đã có quyền giữ chiếc đó. Đề chỉ cho biết hai yêu cầu tranh tài nguyên; không có bằng chứng thứ tự giữ thực tế nên không chỉ định người thắng.

**Bài 4.** Bảng bàn giao phải giữ các phạm vi riêng:

| Phạm vi | Kết quả có căn cứ |
|---|---|
| Sổ địa chỉ | HOME vẫn là H và mặc định; GIFT hiện là E cho lựa chọn tương lai |
| Lần mua mới chưa có lựa chọn chủ động | H được gợi ý từ HOME; khách vẫn cần thấy đúng nơi nhận và điều kiện trước chốt |
| O-44 | Giữ nội dung D đã chốt; đã giao một B tại D, một B và một C chưa gửi; yêu cầu đổi phần còn lại đang chờ, chưa có địa chỉ mới được chấp thuận |
| Yêu cầu trả | H là điểm lấy trả của đúng một B đã giao; không thay nơi giao lịch sử D hoặc mặc định của sổ |

Tiền trước giảm là `2 × 240.000 + 320.000 = 800.000 đồng`. Dòng B nhận giảm 48.000 đồng, tức 24.000 đồng mỗi bình; dòng C nhận giảm 32.000 đồng. Mỗi B thực trả **216.000 đồng**, C thực trả **288.000 đồng**. Tổng đã thu là `432.000 + 288.000 + 60.000 = 780.000 đồng`.

Đã duyệt hoàn **216.000 đồng** nhưng đang xử lý thì tổng hoàn thành công vẫn **0 đồng**, tiền thu ròng theo giao dịch thành công vẫn **780.000 đồng** và còn một nghĩa vụ hoàn 216.000 đồng. Khi có xác nhận hoàn thành đúng một lần, tổng hoàn thành công là **216.000 đồng**, tiền thu ròng còn **564.000 đồng** = 216.000 của B còn lại + 288.000 của C + 60.000 phí giao. Đây là đối soát tiền, không phải bằng chứng phần chưa gửi đã được giao. Mã trả mới cho cùng đơn vị không tạo thêm quyền hoàn; phải tính cả lượng và tiền đã dành cho yêu cầu đang xử lý để tránh hoàn vượt.

1. **Given** O-44 chốt D, **When** Hà sửa GIFT thành E, **Then** O-44 vẫn giữ D và lịch sử một B đã giao; sổ đổi không sinh yêu cầu sửa đơn ngầm.
2. **Given** một B và một C chưa gửi, **When** Hà xin đổi riêng phần đó sang E nhưng khả năng này chưa được hỗ trợ/chấp thuận, **Then** ghi rõ yêu cầu chưa thành công, không tự chia đơn thành hai nơi giao hoặc báo đã đổi. Phương án tiếp theo phải được quyết định và xác nhận theo quy trình phù hợp, không âm thầm hủy phần còn lại.
3. **Given** yêu cầu trả một B cho phép lấy tại H, **When** lưu điểm lấy trả, **Then** chỉ phạm vi lấy trả dùng H; nơi giao lịch sử của O-44 vẫn D và HOME/GIFT không bị sửa theo tác vụ này.
4. **Given** quyền hoàn 216.000 đồng của đúng một B đã được dành cho yêu cầu đang xử lý, **When** nhận mã trả khác cho chính đơn vị ấy hoặc nhận lại kết quả hoàn cũ, **Then** không duyệt/hoàn lần hai; chỉ ghi tổng hoàn thành công 216.000 đồng khi có một kết quả hoàn thành hợp lệ, đồng thời trả tiến độ hoặc kết quả có thể truy vết.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một địa chỉ đủ trường và đúng định dạng chưa chứng minh mọi dòng trong giỏ có thể giao đến đó?
2. Khi đơn chia thành hai kiện từ hai kho, có đủ căn cứ kết luận mỗi kiện được giao một địa chỉ khác nhau không?
3. Vì sao chỉ lưu mã địa chỉ của sổ vào đơn chưa đủ bảo vệ cam kết giao hàng khi khách sửa mục đó?
4. Người nhận có cùng số điện thoại với địa chỉ giao có mặc nhiên được đổi nơi giao và quyết định hoàn tiền không? Cần phân biệt những quyền nào?
5. Vì sao số chênh giữa hai mức phí giao gốc có thể khác số tiền khách phải xác nhận thêm khi đổi nơi nhận?

<details>
<summary>Đáp án gợi ý cho năm câu hỏi tự kiểm tra</summary>

1. **Đủ định dạng là một kết quả về thông tin, còn giao được là kết quả theo sản phẩm và dịch vụ.** Phải kiểm tra vùng phục vụ, nguồn đáp ứng được phép, phương án giao và các giới hạn của đúng dòng; một món có thể giao được còn món khác không.
2. **Không.** Chia kiện là cách thực hiện theo nguồn hàng; khả năng giao nhiều nơi cần một hợp đồng nghiệp vụ riêng về địa chỉ theo dòng/phần lượng, phí và cam kết. Theo giả định của bài, các kiện cùng đi đến nơi nhận đã chốt cho đơn.
3. **Mã trỏ tới một mục còn thay đổi chỉ nhận diện mẫu, không cố định nội dung khách đã chấp nhận.** Cần giữ được thông tin giao tại điểm chốt và truy vết việc sửa đơn riêng; nếu không, sửa sổ có thể làm kiện đi đến nơi mới mà chưa kiểm tra hoặc xác nhận.
4. **Không.** Vai trò nhận kiện và quyền quản lý giao dịch khác nhau. Cần xác định quyền xem thông tin, yêu cầu sửa nơi giao, chấp thuận thay đổi, yêu cầu trả và quyết định/thực hiện hoàn; số liên hệ dùng để giao không thay thế bằng chứng phân quyền cho các việc đó.
5. **Vì khoản thực trả còn phụ thuộc ưu đãi và điều kiện dịch vụ.** Mất miễn phí giao có thể làm tổng tăng nhiều hơn chênh phí gốc; các thành phần bị ảnh hưởng phải được tính lại rồi đối chiếu với bản đã xác nhận. Không được chỉ cộng hai biểu phí hoặc tự áp quy tắc trước chốt cho việc sửa đơn đã chốt.

</details>

## Checklist nghiệm thu

- [ ] Tách mẫu địa chỉ lưu, mặc định, lựa chọn của phiên và nội dung địa chỉ đã chốt theo đơn.
- [ ] Chọn nơi nhận cho một lần mua không tự đổi mặc định hoặc tự thêm mục lưu khi khách không yêu cầu.
- [ ] Kiểm tra quyền xem/chọn/sửa địa chỉ theo đúng chủ thể; không trao quyền quản lý đơn chỉ từ thông tin người nhận.
- [ ] Kiểm tra giao được và nguồn hàng được phép của từng dòng, không dùng tồn tổng thay cho khả năng phục vụ nơi nhận.
- [ ] Bản tính gắn đúng giỏ, nội dung địa chỉ và phương án giao; thay đầu vào làm đánh giá lại phần phụ thuộc trước xác nhận.
- [ ] Đối chiếu đủ phí gốc, ưu đãi giao và tổng thực trả khi đổi vùng; giải thích khoản thay đổi cho khách trước chốt.
- [ ] Quy định rõ tác động của sửa/xóa địa chỉ ở một tab tới lựa chọn của tab khác, và không âm thầm ghi đè nội dung khách đang thấy.
- [ ] Sửa/xóa mục trong sổ không đổi nơi giao đơn cũ; yêu cầu sửa đơn có quyền, phạm vi, trạng thái và kết quả chấp thuận riêng.
- [ ] Gửi lại cùng mã/cùng nội dung không tạo đơn, giữ hàng hoặc thu mới; cùng mã/khác nơi nhận được phát hiện xung đột.
- [ ] Ca tranh tài nguyên cuối giữ đúng nguồn và không vượt khả dụng; nhả giữ gửi lại không tăng tồn lần thứ hai.
- [ ] Điểm lấy trả không sửa lịch sử giao; số hoàn bám giá, lượng và ưu đãi của dòng cũ, tính cả quyền hoàn đang xử lý để không hoàn trùng.

## 7. Ghi nhớ khi bàn giao yêu cầu

Một sổ địa chỉ tốt không chỉ cho phép thêm nhiều dòng thông tin. Nó phải giúp khách chọn đúng nơi nhận cho đúng lần mua, thấy điều kiện thay đổi trước khi đồng ý và tiếp tục theo dõi đơn dù mẫu địa chỉ trong tài khoản đã đổi.

BA cần nối được bốn lớp: **mẫu đã lưu → lựa chọn của phiên → bản tính được chấp nhận → cam kết của đơn**. Sau điểm chốt, mọi yêu cầu đổi nơi giao phải có phạm vi, quyền thực hiện và kết quả rõ. Hoàn một phần vẫn dựa trên dòng đơn, lượng và tiền đã chốt; không dựa trên địa chỉ đang là mặc định hôm nay.

## Tài liệu tham khảo

1. [Shopify Help Center — Customer accounts](https://help.shopify.com/en/manual/customers/customer-accounts/). Tra cứu phần chỉnh sửa hồ sơ và địa chỉ giao trong tài khoản; dùng để đối chiếu vai trò của thông tin lưu và việc điền sẵn khi chốt, không thay thế chính sách lựa chọn của cửa hàng mẫu.
2. [Shopify Help Center — Shipping profiles](https://help.shopify.com/en/manual/fulfillment/setup/shipping-profiles). Tra cứu quy tắc giao theo sản phẩm, nơi gửi, nơi nhận và mức phí; dùng để xây dựng câu hỏi về phạm vi đáp ứng của từng dòng thay vì suy từ tồn toàn cửa hàng.
3. [Shopify Help Center — Editing customer details on an order](https://help.shopify.com/en/manual/fulfillment/managing-orders/editing-orders/customer-details). Tra cứu sửa địa chỉ của đơn, quyền nhân viên và các kiểm tra khi đổi nơi giao; dùng để phân biệt sửa hồ sơ với tác vụ thay đổi giao dịch sau chốt. Đây là ví dụ triển khai cụ thể, không phải quy tắc tự động áp vào mọi hệ thống.
