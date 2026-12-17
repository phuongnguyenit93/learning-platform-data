# Ngừng cung cấp dịch vụ và xử lý chỉ định đang chờ

> **Trọng tâm bài học:** Thiết kế việc ngừng cung ứng theo dịch vụ, cơ sở và mốc hiệu lực, đồng thời phân loại mọi lịch hẹn, chỉ định, kết quả và khoản tiền còn liên quan. **Nguyên tắc cốt lõi:** Chặn giao dịch mới không đồng nghĩa hủy giao dịch cũ; mọi xử lý tồn phải có thẩm quyền, đối chiếu từng bên chịu phí và bảo toàn lịch sử.

## Mục tiêu học tập

Ngừng cung cấp một dịch vụ không chỉ là ẩn một dòng trong danh mục. Cơ sở y tế có thể vẫn còn lịch hẹn tương lai, chỉ định chưa thực hiện, tiền đã thu, khoản phải thu bên chi trả và kết quả chưa phát hành liên quan đến dịch vụ đó. Nếu chỉ tắt lựa chọn trên giao diện, hệ thống khác vẫn có thể tạo chỉ định mới. Nếu xóa danh mục hoặc hủy hàng loạt chỉ định cũ, cơ sở có thể mất dấu lịch sử, bỏ sót người bệnh hoặc hoàn tiền sai.

Bài học tập trung vào phân tích nghiệp vụ y tế trong chuỗi đặt lịch, tiếp nhận, quản lý lượt khám, chỉ định dịch vụ, trả kết quả, viện phí và đối chiếu quyền lợi bảo hiểm. Sau bài học, người học có thể:

- Xác định phạm vi và thời điểm ngừng cung cấp, phân biệt với tạm ngưng và ngừng nhận chỉ định mới.
- Lập danh sách ảnh hưởng mà không đánh đồng hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định và kết quả.
- Thiết kế cách phân loại chỉ định tồn, phân công xử lý và kiểm soát ngoại lệ.
- Đặc tả hủy dịch vụ đã thu tiền, điều chỉnh các khoản phải thu và theo dõi hoàn tiền theo từng bên chịu phí.
- Kiểm chứng việc bảo toàn lịch sử danh mục, chỉ định, kết quả và chứng từ khi có gộp hồ sơ hoặc điều chỉnh sau ngừng cung cấp.

Toàn bộ mã, giá tiền, quyền lợi, mốc thời gian và quyết định phê duyệt bên dưới là **giả lập để học nghiệp vụ**. Chúng không mô tả chính sách bảo hiểm, pháp luật hay quy trình chuyên môn của một cơ sở có thật. BA không quyết định dịch vụ còn phù hợp về chuyên môn hay dịch vụ nào có thể thay thế. Việc tiếp tục, thay đổi hoặc dừng một chỉ định phải do người có thẩm quyền chuyên môn quyết định; bài học chỉ thiết kế cách ghi nhận và thực thi quyết định đó.

## 1. Ngừng cái gì, ở đâu và từ thời điểm nào?

### 1.1. Một quyết định ngừng phải có phạm vi

Không nên đặc tả bằng câu duy nhất: “Đổi trạng thái dịch vụ thành ngừng hoạt động”. Cần xác định ít nhất:

| Thuộc tính | Câu hỏi cần chốt |
|---|---|
| Dịch vụ và phiên bản | Ngừng mã dịch vụ nào? Phiên bản danh mục, giá và cấu hình liên quan nào được giữ trong lịch sử? |
| Cơ sở, chi nhánh, đơn vị | Ngừng tại một nơi hay toàn hệ thống? Có ảnh hưởng đến hợp đồng liên kết nào không? |
| Thời điểm có hiệu lực | Dùng ngày hay cả giờ? Múi giờ nào? Thời điểm tạo chỉ định được tính ở lúc lưu thành công nào? |
| Kênh áp dụng | Đặt lịch, quầy tiếp nhận, màn hình chỉ định, API, gói dịch vụ và hệ thống liên thông nào cần chặn? |
| Giao dịch mới | Có ngừng cả nhận lịch mới và tạo chỉ định mới không? Có cho đổi lịch của giao dịch cũ không? |
| Giao dịch cũ | Ai được xem xét chỉ định chưa thực hiện, đang thực hiện và đã thực hiện nhưng chưa có kết quả? |
| Ngoại lệ | Có ngoại lệ theo từng chỉ định không? Ai phê duyệt, giới hạn ở đâu và hết hạn lúc nào? |
| Tài chính, kết quả | Ai xử lý phí đã thu, hồ sơ bên chi trả, kết quả còn chờ và yêu cầu điều chỉnh? |

“Ngừng cung cấp” không tự động có nghĩa là đóng mọi thao tác liên quan đến dịch vụ. Sau ngày ngừng, vẫn có thể cần xem hóa đơn cũ, trả kết quả cho việc đã thực hiện, hoàn tiền hoặc phát hành bản điều chỉnh có lưu vết.

### 1.2. Các khái niệm không được dùng thay nhau

| Khái niệm | Ý nghĩa trong phân tích |
|---|---|
| Tạm ngưng tiếp nhận | Không nhận giao dịch mới trong một khoảng hoặc đến khi có quyết định khác; không mặc định là ngừng vĩnh viễn. |
| Lên lịch ngừng | Quyết định đã được phê duyệt nhưng chưa đến thời điểm hiệu lực; giao dịch trước mốc vẫn theo chính sách đang có hiệu lực. |
| Ngừng nhận chỉ định mới | Chặn tạo mới trong phạm vi đã định; chỉ định cũ có quy trình xử lý riêng. |
| Ngừng cung cấp | Trạng thái cung ứng có hiệu lực; không được suy ra rằng mọi chỉ định cũ đều được hoàn tất hoặc đều bị hủy. |
| Kết thúc xử lý tồn | Mọi đối tượng bị ảnh hưởng đã có kết quả xử lý hoặc được bàn giao sang trách nhiệm theo dõi rõ ràng; khác với việc đã tắt danh mục. |
| Xóa dịch vụ | Loại bỏ dữ liệu; không dùng để thay cho ngừng cung cấp khi đã có giao dịch tham chiếu. |

Cần tách vòng đời **quyết định ngừng** khỏi vòng đời **chỉ định**. Ví dụ, quyết định có thể đi qua “Dự thảo → Chờ duyệt → Đã lên lịch → Có hiệu lực → Đã đối chiếu tồn”. Trong khi đó, một chỉ định cũ có thể vẫn đang chờ kết quả. Không ép trạng thái của hai đối tượng này giống nhau.

## 2. Phân biệt các đối tượng chịu ảnh hưởng

| Đối tượng | Ví dụ | Điều không được suy diễn khi ngừng dịch vụ |
|---|---|---|
| Hồ sơ người bệnh | `NB-009`, thông tin định danh và các liên kết lịch sử | Ngừng dịch vụ không cho phép xóa hồ sơ hoặc tự gộp người bệnh có tên giống nhau. |
| Lịch hẹn | `LH-501`, giữ thời gian và nguồn lực dự kiến | Có lịch hẹn chưa chắc đã có lượt khám hoặc chỉ định; không được tính lịch hẹn như một khoản cần hoàn tiền. |
| Lượt khám | `LK-102`, ngữ cảnh tiếp nhận và xử lý của một lần đến | Một dịch vụ bị ngừng không mặc định làm hủy cả lượt khám và mọi dịch vụ khác trong lượt. |
| Chỉ định | `CD-102`, yêu cầu thực hiện dịch vụ được người có thẩm quyền tạo | Cần biết trạng thái thực hiện thực tế, không chỉ dựa vào ngày hẹn. |
| Kết quả | `KQ-103`, sản phẩm của việc thực hiện chỉ định | Dịch vụ ngừng không làm kết quả cũ biến mất, cũng không cấm mọi bản điều chỉnh hợp lệ. |
| Dòng tính phí và chứng từ | `DP-102`, các phân bổ, khoản thu và điều chỉnh | Hủy chỉ định không chứng minh rằng tiền đã hoàn; quyền lợi dự kiến không phải tiền đã nhận. |

Trong phạm vi bài này, mỗi chỉ định mô phỏng có một dòng phí. Khi triển khai thực tế, nếu một chỉ định có nhiều thành phần, hoặc nằm trong gói, phải phân rã các dòng bị ảnh hưởng theo quy tắc giá và hợp đồng đã được phê duyệt. Không lấy toàn bộ giá gói làm số tiền hoàn cho một thành phần bị hủy.

## 3. Bộ dữ liệu giả lập dùng xuyên suốt

### 3.1. Quyết định ngừng

Cơ sở mô phỏng `CS-A` có dịch vụ kỹ thuật `DV-210`, phiên bản danh mục `v3`. Quyết định `NG-01` quy định:

- Thời điểm có hiệu lực `T0 = 01/10/2030 08:00:00`, múi giờ `Asia/Ho_Chi_Minh` (`+07:00`).
- Chặn lịch hẹn mới và chỉ định mới đối với `DV-210` tại `CS-A` từ `T0`, kể cả qua API hoặc từ thành phần một gói.
- Mọi chỉ định đã lưu thành công trước `T0` vẫn giữ mã, phiên bản, ngữ cảnh lượt khám và căn cứ tính phí ban đầu. Việc xử lý phụ thuộc từng trạng thái và quyết định được ghi nhận.
- Chỉ định chưa bắt đầu được đưa vào danh sách xem xét. **Đưa vào xem xét không đồng nghĩa hủy, cho phép thực hiện hoặc được miễn kiểm tra trước khi bắt đầu.** Trong lúc chưa có quyết định, không cho bắt đầu chỉ định thuộc diện này.
- Chỉ định đang thực hiện hoặc đã thực hiện được chuyển cho người chịu trách nhiệm chuyên môn và đơn vị thực hiện xác nhận hướng xử lý. Việc hoàn tất sau `T0` chỉ thực hiện khi có căn cứ cho phép cụ thể theo chính sách giả lập.
- Không tự chuyển sang `DV-211`. Mã này chỉ là một ứng viên trong danh mục, chưa có kết luận tương đương hay quyền lợi chi trả cho từng người bệnh.
- Trong các ca hủy hoàn toàn chưa thực hiện bên dưới, giả định không có phí hủy và không có thành phần đã tiêu dùng. Không áp dụng giả định này sang ca khác.

Mốc `T0` là mốc chặn theo thời gian máy chủ tại thời điểm ghi nhận giao dịch thành công. Giao dịch có thời điểm bằng `T0` thuộc khoảng bị chặn. Việc người dùng đã mở màn hình trước `T0` không tạo quyền lưu mới sau mốc này.

### 3.2. Danh sách ảnh hưởng ban đầu

Các ca trong bảng là **những ca độc lập**. Không cộng số tiền giữa các ca để suy ra một hóa đơn chung.

| Mã | Dữ kiện trước hoặc tại `T0` | Điều cần xử lý |
|---|---|---|
| `CD-101` | Tạo lúc 07:40; chưa bắt đầu; phí 400.000 đồng; chưa thu và chưa gửi bên chi trả | Chờ quyết định xử lý, chưa phải một khoản hoàn tiền. |
| `CD-102` | Tạo lúc 07:45; thuộc `LK-102`; chưa bắt đầu; phí 600.000 đồng; đã thu người bệnh 200.000 đồng | Xử lý chỉ định và phân bổ phí theo mục 6. |
| `CD-103` | Tạo lúc 07:20; đã ghi nhận bắt đầu lúc 07:30; phí 450.000 đồng | Không hủy tự động. Theo dữ kiện bổ sung, có phê duyệt ngoại lệ `EX-103` cho phép hoàn tất riêng ca này. |
| `CD-104` | Đã thực hiện xong trước `T0`; kết quả đang chờ ký; phí 500.000 đồng | Theo dõi trả kết quả; không tạo lại chỉ định vì dịch vụ đã ngừng. |
| `CD-105` | Đã hoàn tất và có kết quả trước ngày ngừng | Giữ khả năng tra cứu, đối chiếu và xử lý yêu cầu điều chỉnh hợp lệ. |
| `LH-501` | Lịch ngày 02/10/2030 lúc 09:00 tại `CS-A`, có `DV-210`, chưa có lượt khám và chưa có chỉ định | Cần điều phối liên hệ về lịch; không sinh thao tác hủy chỉ định hay hoàn tiền không tồn tại. |

Dữ kiện bổ sung để kiểm tra định danh và đặt trùng:

- Hồ sơ `NB-099` đã được nhân sự có thẩm quyền xác minh là trùng với `NB-009`, và gộp lúc 07:55 bằng sự kiện `GH-009`. `CD-102` vẫn giữ tham chiếu gốc `NB-099` trong lịch sử, đồng thời tra cứu hiện tại qua hồ sơ chuẩn `NB-009`.
- Lúc 07:50, một yêu cầu tạo `LH-502` cho `NB-009`, cùng `DV-210`, cùng nguồn lực và trùng khoảng 09:00–09:30 ngày 02/10 với `LH-501` đã bị từ chối bởi quy tắc đặt trùng của tình huống. `LH-502` là mã yêu cầu thất bại, **không phải một lịch hẹn đã lưu**.
- Không được tự xác minh lại người bệnh bằng tên để quyết định gộp. Bài chỉ sử dụng kết quả gộp đã được phê duyệt ở trên.

## 4. Quy trình ngừng cung cấp có kiểm soát

Sơ đồ dưới đây mô tả luồng nghiệp vụ của chính sách giả lập. Các nhánh xử lý tồn không tự cấp quyền thực hiện dịch vụ hoặc quyền hoàn tiền.

```mermaid
flowchart TD
    A["Phê duyệt phạm vi và mốc ngừng"] --> B["Kiểm kê và bắt phần phát sinh đến T0"]
    B --> C["Tại T0: chặn tạo mới trên mọi kênh"]
    C --> D["Phân loại đối tượng đã tồn tại"]
    D --> E["Lịch chưa có chỉ định: điều phối"]
    D --> F["Chỉ định chưa xong: kiểm tra trạng thái và thẩm quyền"]
    D --> K["Kết quả cũ: ký, phát hành hoặc điều chỉnh có lưu vết"]
    F --> G["Có quyết định hủy hợp lệ"]
    G --> H["Điều chỉnh nghĩa vụ theo từng bên"]
    H --> I["Hoàn hoặc chuyển tiền: xác nhận kết quả"]
    F --> J["Có ngoại lệ cụ thể: xử lý trong phạm vi được duyệt"]
    J --> K
    E --> L["Đối chiếu bằng chứng và nhiệm vụ còn mở"]
    I --> L
    K --> L
    L --> M["Kết thúc khi đủ điều kiện; tồn chưa xong phải được theo dõi"]
```

### 4.1. Chuẩn bị và phê duyệt

Người quản trị danh mục lập `NG-01`, nêu lý do nghiệp vụ, phạm vi, thời điểm, người phụ trách tồn và các kênh có thể tạo mới. Người phê duyệt kiểm tra chính sách xử lý chỉ định, tài chính và kết quả đã được giao trách nhiệm. Phê duyệt danh mục không thay cho quyết định chuyên môn trên từng chỉ định.

Trước thời điểm hiệu lực, cần lập một bản kiểm kê ảnh hưởng gồm:

1. Lịch tương lai liên quan đến dịch vụ, kể cả lịch chưa có chỉ định.
2. Chỉ định chưa bắt đầu, đã bắt đầu, đã thực hiện chờ kết quả, và ca có vướng mắc liên thông.
3. Dòng phí đã thu, còn phải thu, đang chờ bảo lãnh hoặc đang xử lý với bên chi trả.
4. Thành phần gói, mẫu chỉ định, bảng giá và các điểm gọi API có thể tiếp tục sinh chỉ định.
5. Nhiệm vụ chưa hoàn tất như thông báo lịch, hoàn tiền, phát hành kết quả hoặc điều chỉnh chứng từ.

Danh sách phải có thời điểm chốt dữ liệu, mã đối tượng ổn định và nguồn dữ liệu. Một bản xuất lúc 07:55 không bao phủ mọi giao dịch có thể phát sinh đến 08:00. Cần có lượt bắt phần tăng thêm đến `T0`, cùng cơ chế đối chiếu những giao dịch đến muộn từ hệ thống liên thông.

### 4.2. Kích hoạt tại thời điểm hiệu lực

Tại `T0`, hệ thống áp dụng điều kiện chặn ở nơi thực sự lưu lịch và chỉ định. Ẩn danh mục trên màn hình chỉ giúp giảm nhầm lẫn, không phải kiểm soát đầy đủ. Dịch vụ lưu giao dịch phải kiểm tra lại phạm vi, thời gian hiệu lực và phiên bản chính sách ngay trước khi chấp nhận.

Ví dụ thông báo nghiệp vụ cho giao dịch mới:

> DV-210 tại CS-A đã ngừng nhận giao dịch mới từ 08:00 ngày 01/10/2030. Yêu cầu này chưa được lưu. Các chỉ định đã có được xử lý theo hồ sơ riêng; liên hệ bộ phận điều phối để được hỗ trợ.

Thông báo không nên tự chỉ định một dịch vụ thay thế. Khi có nhiều điểm xử lý chưa đồng bộ, luồng tiếp nhận mới không được coi bản danh mục cũ trong bộ nhớ đệm là căn cứ vượt qua mốc ngừng. Nếu không xác minh được hiệu lực, chuyển yêu cầu mới sang trạng thái chưa chấp nhận và báo lý do, thay vì ghi nhận như đã thành công.

### 4.3. Phân loại và xử lý tồn

Mỗi đối tượng cần có người phụ trách, trạng thái xử lý, hành động tiếp theo và thời hạn theo chính sách nội bộ. Không dùng ghi chú tự do “đã xử lý” để thay cho trạng thái có thể đối chiếu.

| Nhóm | Hành động nghiệp vụ phù hợp để thiết kế | Điểm kiểm soát |
|---|---|---|
| Lịch chưa có chỉ định | Điều phối xem xét đổi lịch, hủy phần lịch liên quan hoặc hướng xử lý đã được duyệt; ghi nhận trao đổi | Không tự hủy cả lượt khám tương lai có dịch vụ khác; không tính một yêu cầu đặt trùng bị từ chối thành lịch cần gọi lại. |
| Chỉ định chưa bắt đầu | Tạm chặn bắt đầu trong thời gian chờ quyết định; nhận quyết định hủy, tiếp tục theo ngoại lệ hoặc tạo chỉ định khác có thẩm quyền | Kiểm tra lại trạng thái thực hiện và trạng thái tiền trước khi hành động. |
| Chỉ định đang thực hiện | Giao đầu mối chuyên môn và đơn vị thực hiện đánh giá; ghi căn cứ cho phép hoàn tất hoặc hướng xử lý khác | Không để hệ thống hủy hàng loạt chỉ vì dịch vụ ngừng. Không suy ra đã bắt đầu thì luôn được hoàn tất. |
| Đã thực hiện, chờ kết quả | Duy trì luồng nhập, ký, phát hành hoặc xử lý vướng mắc kết quả theo phân quyền | Không yêu cầu bật lại danh mục toàn cơ sở chỉ để trả kết quả cũ. |
| Đã có kết quả | Giữ tra cứu và tiếp nhận yêu cầu điều chỉnh hợp lệ | Không sửa đè bản đã phát hành, không mở lại chỉ định mới. |

Nếu người bệnh chưa liên hệ được, trạng thái phải là “chưa liên hệ được” với bước tiếp theo, không phải “đã đồng ý hủy”. Nếu phải trao đổi thông tin giữa cơ sở và bên ngoài, cần đúng thẩm quyền, phạm vi dữ liệu và quy trình đồng ý của cơ sở; danh sách tác nghiệp không phải giấy phép chia sẻ toàn bộ hồ sơ.

## 5. Chỉ định cũ, ngoại lệ và dịch vụ khác

### 5.1. Ngoại lệ phải gắn với một phạm vi cụ thể

Với `CD-103`, dữ kiện giả lập cho biết `EX-103` được phê duyệt cho phép hoàn tất riêng chỉ định này sau `T0`. Hệ thống cần lưu người duyệt, vai trò, lý do, thời gian, cơ sở áp dụng, hành động được phép và chỉ định được phép.

`EX-103` không được làm cho `DV-210` xuất hiện lại như một dịch vụ nhận mới. Nhân viên cũng không được sao chép `CD-103` thành chỉ định mới để lợi dụng ngoại lệ. Nếu điều kiện thực tế thay đổi hoặc hành động không nằm trong phạm vi đã duyệt, cần trả về xem xét; không suy diễn quyền tiếp tục từ một ghi chú.

### 5.2. Không đổi mã dịch vụ ngay trên chỉ định cũ

Giả sử người có thẩm quyền chọn một hướng xử lý có tạo `CD-202` với `DV-211`. Đây là một **chỉ định mới**, không phải chỉnh chuỗi `DV-210` thành `DV-211` trên `CD-102`.

Cần lưu quan hệ `CD-202 thay cho CD-102` và căn cứ quyết định. `CD-102` giữ lịch sử, lý do kết thúc và các bút toán điều chỉnh. `CD-202` có phiên bản danh mục, giá, kiểm tra khả năng cung ứng và xác nhận quyền lợi riêng. Không tự mang mức hưởng bảo hiểm của dịch vụ cũ sang dịch vụ mới.

Thời điểm chuyển trạng thái, tạo chỉ định mới và xử lý tiền có thể nằm ở các hệ thống khác nhau. BA cần chốt rõ trạng thái trung gian, chẳng hạn “đã duyệt hủy, đang xử lý tài chính” hoặc “đã tạo chỉ định mới, chờ xác nhận phân bổ phí”. Không thông báo “đã hoàn tất chuyển dịch vụ” khi chỉ mới tạo được một phía.

### 5.3. Hủy trên dữ liệu cũ có thể bị xung đột

Một nhân viên mở `CD-101` khi còn chưa bắt đầu. Trước khi người đó xác nhận hủy, bộ phận khác đã ghi nhận bắt đầu theo một phê duyệt hợp lệ. Lệnh hủy từ màn hình cũ phải bị từ chối hoặc chuyển về xem xét, không được ghi đè trạng thái mới.

Điều kiện hủy cần kiểm tra phiên bản cập nhật và trạng thái mới nhất ngay tại thời điểm ghi. Nếu đã phát sinh thực hiện một phần, không áp dụng quy tắc hoàn toàn bộ dành cho chỉ định chưa thực hiện. Trách nhiệm xác nhận phần đã thực hiện và căn cứ thu phí phải được chỉ định, không để BA tự tính bằng tỷ lệ thời gian hoặc tự quyết định chuyên môn.

## 6. Hủy dịch vụ đã thu tiền: tách nghĩa vụ, khoản thu và khoản hoàn

### 6.1. Phân bổ của `CD-102`

Trong tình huống giả lập, trước khi hủy, phương án phân bổ 600.000 đồng của `DP-102` đã được xác nhận như sau:

| Bên chịu phí | Nghĩa vụ theo phân bổ trước hủy | Đã nhận tiền | Trạng thái liên quan |
|---|---:|---:|---|
| Người bệnh | 200.000 | 200.000 | Có khoản thu `TH-102`. |
| Bên bảo hiểm mô phỏng | 300.000 | 0 | Có khoản phải thu nội bộ; chưa gửi yêu cầu thanh toán. |
| Đơn vị tài trợ mô phỏng | 100.000 | 0 | Có khoản phải thu nội bộ; chưa nhận thanh toán. |
| **Tổng** | **600.000** | **200.000** | Phân bổ phí khác với tiền đã nhận. |

Đây là dữ kiện riêng của bài, không khẳng định một loại dịch vụ thực tế được bảo hiểm chi trả. Trong hệ thống thật, phải phân biệt quyền lợi dự kiến, xác nhận bảo lãnh, yêu cầu đã gửi, khoản được chấp nhận và tiền đã nhận. Các trạng thái đó không thể thay bằng một cờ “có bảo hiểm”.

### 6.2. Đường xử lý A: hủy và hoàn tiền

Giả định người có thẩm quyền đã duyệt hủy hoàn toàn `CD-102` khi chưa có thực hiện. Theo chính sách giả lập không thu phí hủy, số phải thu còn lại của dòng này bằng 0.

Các biến động cần ghi nhận:

1. Kết thúc chỉ định với lý do ngừng cung cấp, tham chiếu `NG-01` và quyết định hủy; không xóa `CD-102`.
2. Tạo điều chỉnh giảm phí 600.000 đồng, phân bổ giảm đúng từng bên: người bệnh 200.000, bảo hiểm 300.000, tài trợ 100.000.
3. Giảm các khoản phải thu chưa nhận của bảo hiểm và tài trợ lần lượt 300.000 và 100.000 đồng; không phát sinh yêu cầu thanh toán mới cho dịch vụ đã hủy.
4. Lập nghĩa vụ hoàn lại 200.000 đồng đã thu từ người bệnh. Giữ nguyên khoản thu gốc `TH-102`, tạo giao dịch hoàn có tham chiếu và người phê duyệt.
5. Chỉ ghi “đã hoàn 200.000 đồng” khi giao dịch hoàn được xác nhận thành công. Nếu cổng thanh toán lỗi, ghi “còn phải hoàn 200.000 đồng” và giao người theo dõi.

Không hoàn 600.000 đồng cho người bệnh vì người bệnh chỉ đã trả 200.000 đồng trong ca này. Cũng không lập hoàn tiền cho bảo hiểm hoặc tài trợ khi hai bên chưa trả tiền. Nếu ca khác đã nhận tiền hoặc đã gửi hồ sơ thanh toán, phải có quy trình điều chỉnh, thu hồi hoặc đối chiếu với bên đó theo trạng thái thực tế; không áp dụng máy móc cách xử lý của `CD-102`.

Công thức kiểm tra cho **dòng bị hủy hoàn toàn trong tình huống này**:

```text
Tổng điều chỉnh giảm nghĩa vụ = 200.000 + 300.000 + 100.000 = 600.000
Tiền đã nhận trước hủy = 200.000
Tiền cần hoàn cho người bệnh = 200.000
Phải thu bảo hiểm sau điều chỉnh = 0
Phải thu tài trợ sau điều chỉnh = 0
Tiền cần hoàn khác với phí bị hủy, vì không phải mọi bên đã nộp tiền.
```

### 6.3. Đường xử lý B: chuyển khoản đã thu sang chỉ định mới

Đây là **phương án thay thế cho đường A**, không thực hiện đồng thời với hoàn cùng một khoản tiền. Giả sử đã có đủ quyết định tạo `CD-202`, xác nhận phân bổ mới và sự đồng ý chuyển tiền theo quy trình cơ sở:

- Giá mới: 650.000 đồng.
- Người bệnh chịu 250.000; bảo hiểm mô phỏng 300.000; tài trợ mô phỏng 100.000.
- Khoản 200.000 đã thu được giải phóng khỏi dòng cũ và phân bổ sang dòng mới bằng giao dịch liên kết, không sửa chứng từ gốc.
- Người bệnh còn phải nộp `250.000 − 200.000 = 50.000` đồng cho dòng mới.

Mức phân bổ mới là dữ kiện đã được xác nhận cho bài tập, không phải kết quả tự sao chép từ `CD-102`. Nếu chưa có xác nhận quyền lợi mới, khoản cần thu chỉ được thể hiện ở trạng thái dự kiến hoặc chờ xác nhận, không báo như nghĩa vụ cuối cùng.

Hệ thống phải khóa khả năng sử dụng trùng một khoản tiền: sau khi đã hoàn thành công 200.000 đồng ở đường A, không còn 200.000 đồng để chuyển ở đường B. Nếu hoàn đang chờ phản hồi, cũng không tự coi tiền đó là sẵn sàng để chuyển. Cần đối soát kết quả hoàn trước khi quyết định giải phóng hoặc xử lý tiếp.

## 7. Kết quả và bản điều chỉnh sau khi danh mục đã ngừng

`CD-104` đã thực hiện, chỉ còn chờ ký kết quả. Việc `DV-210` không còn nhận mới không được làm mất hàng đợi này. Người được phân quyền vẫn cần truy cập luồng xử lý kết quả cũ, với đúng điều kiện ký và phát hành của cơ sở.

Đối với `CD-103`, giả định sau khi hoàn tất theo `EX-103`:

- `KQ-103/v1` được ký và phát hành lúc 09:00 ngày 01/10/2030.
- Lúc 10:30, phát hiện trường hành chính “đơn vị thực hiện” ghi `P-07` thay vì `P-08` theo hồ sơ thực hiện đã được xác minh.
- Người có thẩm quyền duyệt yêu cầu `DC-103`; `KQ-103/v2` được phát hành lúc 11:00, nêu rõ sửa trường hành chính, lý do và bản được điều chỉnh.

Đây là sửa dữ liệu hành chính, không hướng dẫn chỉnh nội dung chuyên môn. Nếu sai sót liên quan nội dung chuyên môn, thẩm quyền đánh giá và phê duyệt thuộc người chịu trách nhiệm chuyên môn; luồng nghiệp vụ vẫn phải giữ lịch sử và kiểm soát phát hành.

Yêu cầu hệ thống cho ca trên:

1. Giữ nguyên `v1`, chữ ký hoặc căn cứ xác thực ban đầu và bằng chứng đã phát hành. Không ghi đè file hoặc nội dung cũ.
2. `v2` có số phiên bản, người lập, người duyệt/ký, thời điểm, lý do, phạm vi sửa và liên kết đến `v1`.
3. Màn hình tra cứu hiện tại chỉ rõ bản đang có hiệu lực và có lịch sử cho người có quyền; không trình bày hai bản như hai kết quả độc lập.
4. Gửi thông tin điều chỉnh tới đúng những nơi đã nhận bản cũ theo chính sách được duyệt, đồng thời lưu trạng thái tiếp nhận. Không phát tán lại toàn bộ hồ sơ cho danh sách không liên quan.
5. Không tạo lại chỉ định, bật lại dịch vụ hay tính thêm phí chỉ vì phát hành `v2`. Nếu có thay đổi tài chính thực sự, phải qua quy trình điều chỉnh tài chính riêng có căn cứ.

“Đã ký bản điều chỉnh” khác với “mọi nơi nhận đã cập nhật”. Khi hệ thống đích lỗi hoặc chưa xác nhận, nhiệm vụ chuyển bản điều chỉnh còn mở và phải có đầu mối theo dõi.

## 8. Quyền truy cập và bằng chứng truy vết

### 8.1. Tách quyền theo trách nhiệm

Bảng sau là mô hình phân quyền giả lập, cần đối chiếu tổ chức thực tế trước khi áp dụng:

| Vai trò | Quyền cần có | Quyền không tự đi kèm |
|---|---|---|
| Quản trị danh mục | Soạn phạm vi, thời điểm ngừng, xem thống kê ảnh hưởng cần thiết | Không tự hủy chỉ định chuyên môn, xem toàn bộ nội dung kết quả hoặc duyệt hoàn tiền. |
| Người duyệt ngừng | Phê duyệt quyết định danh mục đúng phạm vi cơ sở | Không mặc định duyệt mọi ngoại lệ trên từng người bệnh. |
| Điều phối/tiếp nhận | Xem lịch và thông tin liên hệ tối thiểu, cập nhật trạng thái trao đổi | Không tự đổi dịch vụ được chỉ định, gộp hồ sơ hoặc tự xác nhận quyền lợi. |
| Người có thẩm quyền chuyên môn | Quyết định hướng xử lý chỉ định và ngoại lệ theo phân công | Không sửa chứng từ thu tiền hoặc thay chính sách danh mục toàn cơ sở. |
| Thu ngân/kế toán | Xem dòng phí và chứng từ liên quan, lập hoặc thực hiện điều chỉnh theo quyền | Không thay nội dung kết quả; quyền lập đề nghị hoàn không mặc định là quyền duyệt hoàn. |
| Người duyệt/ký kết quả | Xử lý kết quả và bản điều chỉnh trong phạm vi được giao | Không được xóa bản đã phát hành hoặc bỏ qua lưu vết. |
| Người quản lý định danh | Gộp hồ sơ sau xác minh theo quy trình, lưu liên kết định danh | Không xóa nợ, hủy chỉ định hoặc chuyển tiền chỉ do gộp hồ sơ. |
| Kiểm soát/kiểm toán | Xem bằng chứng cần thiết theo phạm vi công việc | Không có quyền sửa giao dịch gốc chỉ vì có quyền kiểm tra. |

Quyền phải được kiểm tra trên máy chủ theo vai trò, cơ sở, đối tượng và hành động. Ẩn nút trên giao diện không thay thế kiểm tra này. Với bảng điều phối hoặc báo cáo tổng hợp, chỉ hiển thị thông tin tối thiểu phục vụ xử lý tồn; không mặc định kèm nội dung kết quả nhạy cảm.

### 8.2. Những sự kiện cần lưu

- Tạo, sửa, phê duyệt, thay đổi kế hoạch hoặc hủy kế hoạch ngừng trước hiệu lực.
- Kích hoạt ngừng: mã quyết định, phạm vi, mốc hiệu lực, phiên bản chính sách và thời điểm hệ thống áp dụng.
- Một yêu cầu tạo mới bị từ chối: mã yêu cầu, kênh, thời điểm và lý do, không ghi thừa nội dung nhạy cảm vào nhật ký.
- Phân loại chỉ định tồn, giao người phụ trách, phê duyệt ngoại lệ và từng lần đổi trạng thái.
- Hủy chỉ định; lập, duyệt và thực hiện điều chỉnh phí; xác nhận hoàn hoặc chuyển khoản đã thu.
- Phát hành và điều chỉnh kết quả, phân phối bản mới và phản hồi của nơi nhận.
- Liên kết gộp `NB-099 → NB-009`, người phê duyệt và khả năng truy ngược đối tượng gốc.

Mỗi sự kiện cần trả lời được: **ai, với vai trò nào, làm gì, trên đối tượng nào, khi nào, vì sao, dựa vào quyết định nào và kết quả ra sao**. Lưu vết không phải chỉ lưu dòng ghi chú “đã xử lý”. Hệ thống cũng cần bảo vệ nhật ký khỏi việc sửa tùy tiện và giới hạn người được đọc.

## 9. Dữ liệu và quy tắc nghiệp vụ cần đặc tả

### 9.1. Các liên kết tối thiểu

```text
Quyết định ngừng NG-01
  -> dịch vụ DV-210, phiên bản v3, phạm vi CS-A, mốc T0
  -> danh sách đối tượng ảnh hưởng + thời điểm chốt + người phụ trách

Chỉ định CD-102
  -> hồ sơ gốc NB-099 -> liên kết gộp đã duyệt -> hồ sơ hiện tại NB-009
  -> lượt khám LK-102
  -> dịch vụ/phiên bản tại lúc chỉ định + căn cứ giá/phân bổ
  -> trạng thái thực hiện + quyết định xử lý + phiên bản cập nhật
  -> dòng phí DP-102 -> khoản thu TH-102 -> hoàn HOẶC chuyển phân bổ
  -> chỉ định mới CD-202, nếu có quyết định tạo mới hợp lệ

Kết quả KQ-103
  -> chỉ định CD-103 -> EX-103
  -> v1 đã phát hành -> yêu cầu DC-103 -> v2 + lịch sử phân phối
```

Gộp hồ sơ không làm `CD-102` thành hai chỉ định. Danh sách ảnh hưởng dùng mã chỉ định làm khóa để khử trùng, rồi hiển thị định danh hiện tại qua ánh xạ đã được duyệt. Không dùng tên người bệnh làm khóa khử trùng, và không ghi đè tham chiếu lịch sử chỉ để báo cáo trông thống nhất.

### 9.2. Bộ quy tắc có thể kiểm chứng

| Mã | Quy tắc |
|---|---|
| `QT-01` | Tại `CS-A`, yêu cầu tạo lịch hoặc chỉ định mới cho `DV-210` có thời điểm ghi nhận từ `T0` trở đi bị từ chối; ngoại lệ hoàn tất chỉ định cũ không mở quyền tạo mới. |
| `QT-02` | Chỉ định tồn được nhận diện bằng dữ liệu đã lưu, không phải thời điểm mở màn hình hoặc ngày đặt hẹn. |
| `QT-03` | Hủy cần đúng thẩm quyền, căn cứ và trạng thái thực hiện mới nhất; không hủy tự động chỉ vì dịch vụ ngừng. |
| `QT-04` | Dịch vụ ngừng vẫn còn định danh và lịch sử đủ để tra cứu giao dịch cũ; cấu hình hiện hành không sửa hồi tố giá hoặc phiên bản trên chỉ định cũ. |
| `QT-05` | Chuyển sang dịch vụ khác cần chỉ định mới và liên kết quyết định; không sửa mã dịch vụ cũ để che việc chuyển. |
| `QT-06` | Mỗi đồng đã thu chỉ được hoàn hoặc chuyển phân bổ một lần trong phạm vi số dư thực tế; gửi lại cùng yêu cầu không tạo giao dịch tiền thứ hai. |
| `QT-07` | Phí bị hủy, tiền đã nhận, tiền phải hoàn và khoản phải thu từng bên được lưu và đối chiếu riêng. |
| `QT-08` | Phát hành bản điều chỉnh kết quả không xóa bản trước, không tự tạo chỉ định hay khoản thu mới. |
| `QT-09` | Gộp định danh không nhân đôi nhiệm vụ, không thay đổi chủ thể chịu phí ngoài căn cứ đã duyệt và không làm mất tham chiếu gốc. |
| `QT-10` | Chỉ coi một nhiệm vụ hoàn tất khi có bằng chứng của bước đó; “đã gửi lệnh” không đồng nghĩa “đã thực hiện thành công”. |

### 9.3. Tính nhất quán khi có nhiều hệ thống

Khi danh mục, tiếp nhận, kết quả và tài chính nằm ở các hệ thống khác nhau, cần phân biệt hai loại bảo đảm:

- **Chặn mới:** Điểm tiếp nhận giao dịch phải kiểm tra chính sách có hiệu lực trước khi chấp nhận, không chỉ chờ một sự kiện cập nhật màn hình.
- **Xử lý sau quyết định:** Các bước hủy, điều chỉnh phí, hoàn tiền, thông báo có thể hoàn thành lệch thời điểm; cần mã liên kết xuyên suốt, trạng thái trung gian, cơ chế thử lại không gây lặp và người xử lý lỗi.

Ví dụ, lệnh hoàn `HT-CD102-01` đã được cổng thanh toán xử lý nhưng phản hồi bị gián đoạn. Không tạo ngay lệnh hoàn mới. Cần truy vấn hoặc đối soát lệnh cũ theo mã ổn định. Trong thời gian chưa biết kết quả, hiển thị “chờ xác nhận hoàn”, giữ nhiệm vụ mở và không cho chuyển cùng khoản tiền sang `CD-202`.

Tương tự, nếu tác vụ tìm chỉ định tồn chạy lại, `CD-102` không được nhận thêm một nhiệm vụ hủy độc lập. Nên định danh nhiệm vụ bằng quyết định ngừng và mã đối tượng, đồng thời lưu lịch sử các lần rà soát.

## 10. Sản phẩm mẫu: điều phối sau mốc ngừng

### Kịch bản đầu vào

Sử dụng đúng dữ kiện ở mục 3 và các giả định bổ sung sau:

- Lúc 08:05, người có thẩm quyền duyệt hủy hoàn toàn `CD-101` và `CD-102`; chưa có phần thực hiện nào phát sinh.
- `CD-103` có `EX-103` hợp lệ, còn `CD-104` tiếp tục hàng đợi ký kết quả theo quyền đã có.
- Với `CD-102`, chọn **đường A**: hoàn 200.000 đồng cho người bệnh; không tạo `CD-202`.
- Lúc 08:10, đã ghi điều chỉnh nghĩa vụ và tạo yêu cầu hoàn, nhưng chưa nhận được xác nhận hoàn thành công.
- Lúc 11:00, `KQ-103/v2` đã ký và phát hành. Một hệ thống nhận bên ngoài chưa xác nhận đã cập nhật bản điều chỉnh.

Sản phẩm bàn giao là bảng xử lý tồn có trạng thái, căn cứ và bằng chứng, trả lời sáu điểm phân tích sau:

1. Đối tượng nào được hủy, đối tượng nào tiếp tục, đối tượng nào chỉ cần điều phối lịch?
2. `CD-102` còn nghĩa vụ phí và tiền phải hoàn bao nhiêu ở 08:10? Bên nào được hoàn tiền?
3. Gộp hồ sơ ảnh hưởng cách lập danh sách tồn và hoàn tiền thế nào?
4. Có cần thêm một lịch để xử lý cho `LH-502` không?
5. Lúc 11:00 có thể đóng toàn bộ công việc của `KQ-103` và chiến dịch ngừng không? Còn bằng chứng nào cần thu thập?
6. Một yêu cầu tạo mới được mở lúc 07:59 nhưng đến 08:00:00 mới ghi nhận thì kết quả gì? Vì sao không dùng thời điểm mở màn hình?

### Bảng xử lý đã hoàn chỉnh tại các mốc quan sát

| Đối tượng | Kết quả xử lý đúng với dữ kiện |
|---|---|
| `CD-101` | Hủy theo quyết định 08:05, lưu lịch sử; điều chỉnh nghĩa vụ phí theo quy trình. Chưa thu nên không có tiền hoàn. |
| `CD-102` | Hủy chỉ định, giảm nghĩa vụ 600.000 đồng. Tại 08:10 còn nghĩa vụ phí bằng 0, khoản phải thu bảo hiểm và tài trợ bằng 0; còn phải hoàn người bệnh 200.000 đồng vì yêu cầu hoàn chưa xác nhận thành công. |
| `CD-103` | Tiếp tục riêng theo `EX-103`, giữ phiên bản dịch vụ cũ. Không mở lại danh mục nhận mới. |
| `CD-104` | Theo dõi ký và phát hành kết quả; không tạo chỉ định lại, không hủy do hết cung ứng mới. |
| `CD-105` | Giữ tra cứu và luồng điều chỉnh có quyền; không phát sinh hủy chỉ định hoặc hoàn tiền do quyết định ngừng mới. |
| `LH-501` | Một nhiệm vụ điều phối lịch chưa có chỉ định. Ghi nhận hướng xử lý và việc liên hệ, không tạo khoản hoàn tiền giả. |
| Yêu cầu `LH-502` | Đã bị từ chối nên không đếm là lịch cần xử lý, không đếm vào số người cần gọi lại. |

Định danh hiện tại của `CD-102` là `NB-009` qua liên kết gộp; chỉ có **một** chỉ định và một nghĩa vụ hoàn 200.000 đồng. Cần xác minh đúng người nhận và khoản thu gốc theo quy trình hoàn tiền, không chuyển khoản hoàn sang một người khác chỉ do trùng tên hoặc thay đổi mã hiển thị.

Ở 11:00, phần tạo và ký `v2` có thể đã hoàn thành, nhưng phần phân phối bản điều chỉnh vẫn còn mở vì một nơi nhận chưa xác nhận. Không ghi rằng toàn bộ chiến dịch đã khép lại nếu việc hoàn tiền, điều phối lịch hoặc đối chiếu khác vẫn thiếu bằng chứng. Yêu cầu tạo mới ghi nhận đúng 08:00:00 bị từ chối theo khoảng hiệu lực đã quy định.

Nếu thay kịch bản bằng đường B, người bệnh còn phải nộp 50.000 đồng cho chỉ định mới theo dữ kiện mục 6.3, và không đồng thời hoàn 200.000 đồng của đường A. Không cộng hai phương án thành một ca thực tế.

### Tiếp nối đến khi đối chiếu xong và tiêu chí chấp nhận

Để minh họa đầy đủ đầu-cuối, bổ sung **riêng cho sản phẩm mẫu** các sự kiện giả lập sau. Chúng xảy ra sau những ảnh chụp trạng thái ở trên, không biến trạng thái chờ lúc 08:10 hay 11:00 thành đã hoàn tất hồi tố.

| Mốc ngày 01/10/2030 | Kết quả nghiệp vụ và bằng chứng | Đầu mối chịu trách nhiệm |
|---|---|---|
| 11:20 | `CD-104` đã phát hành kết quả theo quyền hợp lệ; lưu mã bản phát hành và thời điểm, không tạo chỉ định mới. | Đơn vị thực hiện và người ký kết quả. |
| 11:30 | Đối soát `HT-CD102-01` xác nhận hoàn thành công 200.000 đồng về đúng bên đã nộp theo `TH-102`; còn phải hoàn bằng 0. Điều chỉnh giảm phí `CD-101` 400.000 đồng đã được xác nhận; không có khoản thu để hoàn ở ca này. | Thu ngân/kế toán có quyền, kiểm tra chứng từ và phản hồi giao dịch. |
| 11:40 | Hệ thống nhận còn thiếu đã xác nhận cập nhật `KQ-103/v2`; giữ bằng chứng tiếp nhận của mọi nơi nhận cần thiết và giữ `v1` trong lịch sử. | Đầu mối kết quả và liên thông. |
| 11:50 | Điều phối ghi nhận trao đổi hợp lệ, người bệnh đồng ý hủy phần lịch `DV-210` của `LH-501`; lưu sự kiện hủy phần lịch và nội dung xác nhận cần thiết. Không hủy dịch vụ khác. | Điều phối/tiếp nhận. |
| 12:00 | Lượt đối chiếu cuối xác nhận các kênh đã chặn mới, không có đối tượng đến muộn chưa xử lý; các việc của `CD-101` đến `CD-105` và `LH-501` đã khớp bằng chứng. `NG-01` chuyển sang “Đã đối chiếu tồn”. | Người phụ trách đợt ngừng được giao quyền nghiệm thu. |

Bảng này là **mẫu đầu ra tác nghiệp**, không phải chỉ một danh sách việc dự kiến. Khóa nhiệm vụ gồm `(quyết định ngừng, loại đối tượng, mã đối tượng)`; mỗi dòng phải liên kết chứng từ/sự kiện thực tế tương ứng trước khi chuyển sang hoàn tất.

| Tiêu chí | Given – When – Then |
|---|---|
| `AC-01` — chặn mới | **Given** `NG-01` có hiệu lực tại `CS-A`, **When** yêu cầu mới cho `DV-210` ghi nhận từ `T0`, **Then** từ chối, lưu lý do và không sinh lịch, chỉ định hay dòng phí. |
| `AC-02` — hủy không đồng nghĩa hoàn | **Given** `CD-102` chưa thực hiện và đã có quyết định hủy, **When** ghi nhận giảm nghĩa vụ lúc 08:10, **Then** nghĩa vụ bằng 0 nhưng còn phải hoàn 200.000 đồng cho đến khi có xác nhận thành công lúc 11:30. |
| `AC-03` — ngoại lệ và kết quả | **Given** `EX-103` chỉ cho `CD-103`, **When** hoàn tất và phát hành bản điều chỉnh hợp lệ, **Then** giữ liên kết ngoại lệ, hai phiên bản kết quả và bằng chứng phân phối, không mở quyền tạo chỉ định mới. |
| `AC-04` — đóng theo bằng chứng | **Given** nơi nhận còn chưa xác nhận ở 11:00, **When** lập báo cáo kết thúc, **Then** báo nhiệm vụ phân phối còn mở; chỉ ghi “Đã đối chiếu tồn” ở 12:00 khi toàn bộ điều kiện thực sự đạt. |

**Vì sao chọn thiết kế này?**

1. **Tách mốc cung ứng khỏi trạng thái giao dịch:** Danh mục đã ngừng nhưng luồng ký kết quả cũ vẫn chạy theo quyền riêng. Nhờ vậy không phải mở lại toàn dịch vụ chỉ để hoàn tất một chỉ định cũ.
2. **Tách nghĩa vụ khỏi tiền thực nhận:** Giảm 600.000 đồng nghĩa vụ không tạo quyền hoàn 600.000 đồng. Liên kết `DP-102 → TH-102 → HT-CD102-01` chứng minh chỉ 200.000 đồng được hoàn và không còn sẵn để chuyển sang đường B.
3. **Khử trùng bằng mã nghiệp vụ, tra cứu qua định danh đã gộp:** `NB-099 → NB-009` giúp tìm đúng người mà vẫn chỉ có một nhiệm vụ cho `CD-102`; không nhân đôi khoản hoàn hoặc mất tham chiếu gốc.
4. **Đóng việc theo từng bằng chứng:** Bản kết quả đã ký và lệnh hoàn đã gửi là hai mốc riêng với xác nhận nơi nhận và xác nhận tiền. Khi phản hồi gián đoạn, giữ trạng thái chờ, kiểm tra lại bằng cùng mã giao dịch, không tạo lệnh tiền mới.

## 11. Các ca kiểm thử nghiệp vụ trọng yếu

| Ca | Dữ kiện/hành động | Kết quả cần quan sát |
|---|---|---|
| Mốc trước hiệu lực | Yêu cầu hợp lệ được lưu lúc 07:59:59, không vi phạm quy tắc khác | Có thể nhận theo chính sách trước `T0`; nếu chưa bắt đầu lúc ngừng thì vào diện xem xét tồn, không được miễn kiểm tra. |
| Đúng mốc hiệu lực | Màn hình mở trước nhưng yêu cầu mới ghi nhận lúc 08:00:00 | Không lưu lịch hoặc chỉ định mới; trả lỗi có lý do và không sinh dòng phí. |
| Kênh API cũ | API dùng danh mục lưu đệm gửi yêu cầu mới sau `T0` | Bị chặn như màn hình; không có đường vòng qua API hoặc gói dịch vụ. |
| Sai phạm vi | Một chi nhánh khác không thuộc `NG-01` gửi yêu cầu | Đánh giá theo chính sách của chi nhánh đó; không chặn toàn hệ thống chỉ vì CS-A ngừng. |
| Đặt trùng | Gửi lại yêu cầu `LH-502` trước `T0` với cùng người, nguồn lực và khoảng giờ đã nêu | Trả lỗi đặt trùng theo quy tắc giả lập; không lưu lịch thứ hai, không sinh chỉ định và nhiệm vụ tiền. |
| Gộp hồ sơ | Tìm tồn bằng cả `NB-099` và `NB-009` | Trả cùng `CD-102` một lần; có ánh xạ được duyệt, giữ lịch sử và kiểm tra đúng người được hoàn. |
| Hủy ca đã thu | Hủy `CD-102`, hoàn tiền đang chờ phản hồi | Chỉ định hủy nhưng tài chính còn nhiệm vụ hoàn; không báo đã hoàn, không hoàn cho bên chưa trả tiền. |
| Lặp lệnh hoàn | Gửi lại đúng yêu cầu hoàn đã xử lý | Trả trạng thái/kết quả của giao dịch cũ, không sinh lần hoàn thứ hai. |
| Đua trạng thái | Người dùng hủy từ dữ liệu cũ sau khi chỉ định đã bắt đầu hợp lệ | Chặn hủy theo điều kiện cũ, yêu cầu xem lại trạng thái và hướng xử lý; không hoàn toàn bộ máy móc. |
| Ngoại lệ hẹp | Dùng `EX-103` để hoàn tất `CD-103`, rồi thử tạo chỉ định mới | Chỉ hành động được duyệt trên `CD-103` được phép; tạo mới vẫn bị chặn. |
| Thay dịch vụ không có quyền | Điều phối tự đổi `DV-210` thành `DV-211` trên `CD-102` | Bị từ chối; không thay mã hoặc giá trên bản ghi gốc. |
| Kết quả sau ngừng | Ký kết quả của `CD-104` bằng người có quyền | Thực hiện được theo luồng cũ; danh mục vẫn ngừng nhận mới. |
| Điều chỉnh có lưu vết | Phát hành `KQ-103/v2` sau ngày ngừng | Giữ `v1`, thể hiện bản hiện hành, lưu lý do/người duyệt và theo dõi nơi nhận; không tạo phí hay chỉ định mới. |
| Truy cập trái quyền | Quản trị danh mục thử xem toàn bộ nội dung kết quả hoặc duyệt hoàn tiền | Bị từ chối nếu không có quyền tương ứng, dù được phép sửa danh mục. |

## 12. Khi nào có thể kết thúc đợt xử lý ngừng?

Một quyết định đã có hiệu lực chưa đủ để kết luận triển khai xong. Cần đối chiếu ít nhất:

- Các kênh đã chặn mới đúng phạm vi và mốc thời gian; không còn mẫu hoặc gói tự tạo giao dịch trái quy tắc.
- Đã rà đủ phần phát sinh giữa thời điểm kiểm kê và `T0`, kể cả dữ liệu liên thông đến muộn; không còn chỉ định không có người phụ trách.
- Mỗi lịch và chỉ định bị ảnh hưởng có kết quả xử lý hoặc được bàn giao sang nhiệm vụ tồn có chủ sở hữu, hạn và cơ chế báo cáo rõ ràng. Báo cáo không gọi nhiệm vụ bàn giao là “đã hoàn tất giao dịch”.
- Các khoản giảm phí, phải thu từng bên, khoản hoàn/chuyển tiền đã được đối chiếu; chênh lệch và trạng thái chưa rõ được tách riêng.
- Kết quả còn chờ, bản điều chỉnh và phản hồi nơi nhận đã được theo dõi đúng luồng. Không đóng nhiệm vụ phân phối chỉ dựa vào việc đã bấm gửi.
- Lịch sử dịch vụ, định danh, chỉ định, quyết định chuyên môn, chứng từ và phiên bản kết quả vẫn truy vết được theo quyền.

Nếu sau này cơ sở muốn cung cấp lại dịch vụ, cần một quyết định có hiệu lực mới theo cơ chế danh mục, không sửa mốc cũ để biến giao dịch từng bị từ chối thành giao dịch hợp lệ trong quá khứ.

**Điểm cốt lõi:** Ngừng dịch vụ là quản lý một thay đổi có ảnh hưởng xuyên suốt, không phải xóa dữ liệu. Kiểm soát tốt phải đồng thời ngăn nhận mới, xử lý từng giao dịch cũ theo đúng thẩm quyền, bảo toàn phần tiền của từng bên và giữ đủ bằng chứng về mọi điều chỉnh.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chỉ ẩn `DV-210` ở màn hình tiếp nhận. | Nhầm hiển thị với kiểm soát ghi; API, mẫu chỉ định hoặc gói vẫn sinh giao dịch sau `T0`. | Kiểm tra phạm vi, mốc và phiên bản chính sách tại nơi lưu; kiểm thử cả giao diện, API và thành phần gói, xác nhận không có bản ghi hoặc dòng phí mới. |
| Hủy mọi chỉ định khi đổi trạng thái danh mục. | Gắn chung hai vòng đời; làm mất ca đang thực hiện và hàng đợi kết quả hợp lệ. | Phân loại theo trạng thái thực hiện mới nhất; chỉ hủy khi có quyết định đúng quyền, giữ riêng `EX-103` và hàng đợi `CD-104`. |
| Hoàn toàn bộ 600.000 đồng của `CD-102` cho người bệnh. | Dùng phí niêm yết thay tiền đã nộp; hoàn cả phần phải thu của hai bên chưa trả. | Giảm nghĩa vụ 600.000 đồng theo phân bổ nhưng chỉ hoàn 200.000 đồng theo `TH-102`; hai khoản phải thu còn lại giảm về 0, không lập hoàn giả. |
| Cổng hoàn chưa trả lời nên tạo mã lệnh mới hoặc chuyển tiền sang chỉ định khác. | Không phân biệt thất bại với chưa rõ kết quả; cùng 200.000 đồng có thể bị sử dụng hai lần. | Giữ “chờ xác nhận”, khóa số dư liên quan và đối soát `HT-CD102-01`; thử lại cùng mã theo cơ chế chống lặp đã đặc tả. |
| Gộp `NB-099` vào `NB-009` rồi sinh hai nhiệm vụ hoàn hoặc ghi đè người bệnh gốc. | Khử trùng theo dòng báo cáo thay vì mã chỉ định; gây hoàn lặp hoặc mất lịch sử. | Dùng khóa nhiệm vụ theo quyết định và đối tượng; hiện hồ sơ chuẩn qua ánh xạ `GH-009`, vẫn giữ tham chiếu gốc và xác minh người nhận tiền theo chứng từ. |
| Sửa đè `KQ-103/v1`, hoặc báo đã cập nhật mọi nơi ngay khi ký `v2`. | Nhầm bản hiện hành với toàn bộ lịch sử và nhầm phát hành với tiếp nhận; mất bằng chứng hoặc để nơi nhận dùng bản cũ. | Tạo `v2` liên kết `v1`, ghi yêu cầu `DC-103`, người duyệt và lý do; theo dõi xác nhận từng nơi nhận, không đóng nhiệm vụ còn lỗi. |
| Điều phối tự đổi `DV-210` sang `DV-211` và giữ nguyên quyền lợi. | Coi thay dịch vụ là đổi nhãn hành chính; bỏ qua quyết định chuyên môn và xác nhận chi trả mới. | Chặn thao tác trái quyền; khi đủ quyết định hợp lệ, tạo chỉ định mới có liên kết thay thế, kiểm tra cung ứng, giá và phân bổ riêng, không sửa mã cũ. |

## Bài thực hành

Bốn bài dưới đây là **bốn tình huống độc lập**, không cộng tiền hoặc nối trạng thái giữa các bài. Mọi chính sách, phân bổ và quyết định đều là dữ liệu giả lập, không dùng để quyết định chuyên môn.

### Bài 1 — Ranh giới hiệu lực và phạm vi

**Đầu vào:** Quyết định `NG-02` chặn tạo chỉ định mới của `DV-310` tại `CS-B` từ `15/11/2030 09:00:00 +07:00`. Trước mốc này, cơ sở còn cho nhận yêu cầu hợp lệ; `CS-C` không thuộc quyết định và vẫn đang nhận dịch vụ. Không có xung đột khác. Ba yêu cầu được ghi nhận trên máy chủ: `YC-01` ở `CS-B` lúc 08:59:59; `YC-02` ở `CS-B` đúng 09:00:00 qua API với màn hình đã mở từ 08:58; `YC-03` ở `CS-C` lúc 09:00:01. `YC-01` chưa bắt đầu thực hiện tại mốc ngừng.

**Đầu ra:** Lập bảng ba dòng nêu được nhận hay bị từ chối, có được tạo dòng phí hay không và lý do. Thêm cách quản lý `YC-01` sau mốc ngừng, không tự quyết định tiếp tục hoặc hủy.

### Bài 2 — Gộp hồ sơ và yêu cầu đặt trùng

**Đầu vào:** Dịch vụ `DV-320` ngừng nhận mới tại `CS-D` lúc `20/11/2030 10:00 +07:00`. Sự kiện đã phê duyệt `GH-020` gộp `NB-021` vào `NB-020` lúc 09:00. Lịch `LH-601` đã lưu trước đó cho `NB-021`, nguồn lực `NL-01`, ngày 21/11 từ 10:00 đến 10:30, chưa có lượt khám hoặc chỉ định và chưa thu tiền. Chính sách giả lập cấm đặt hai lịch cho cùng người bệnh đã quy về định danh chuẩn, cùng dịch vụ, nguồn lực và khoảng giờ trùng nhau. Lúc 09:20, yêu cầu `YC-LH602` cho `NB-020`, cùng dịch vụ, nguồn lực và khoảng giờ bị từ chối vì trùng. Báo cáo sau mốc ngừng trả hai dòng của **cùng mã `LH-601`** qua hai mã hồ sơ.

**Đầu ra:** Nêu số lịch đã lưu và số nhiệm vụ điều phối cần lập; đề xuất khóa khử trùng, dữ liệu định danh phải giữ và hai ca kiểm thử phân biệt lịch thật với yêu cầu thất bại. Xác định có nghiệp vụ hoàn tiền hay hủy chỉ định nào không và giải thích.

### Bài 3 — Hủy đã thu từ nhiều bên và phản hồi chưa rõ

**Đầu vào:** `CD-303` chưa bắt đầu và có quyết định hủy hoàn toàn lúc 10:00 theo chính sách giả lập không thu phí hủy. Dòng phí 900.000 đồng phân bổ: người bệnh 250.000, bảo hiểm mô phỏng 550.000, tài trợ mô phỏng 100.000. Đã nhận 250.000 từ người bệnh, 200.000 từ bảo hiểm; tài trợ chưa trả. Các khoản phải thu còn mở trước hủy là bảo hiểm 350.000, tài trợ 100.000. Đã có xác nhận điều chỉnh của bên bảo hiểm và quyết định hoàn về đúng từng bên đã nộp. Lúc 10:05, điều chỉnh giảm toàn bộ nghĩa vụ đã ghi nhận; hoàn người bệnh 250.000 đã được xác nhận thành công, lệnh hoàn bảo hiểm `HT-BH303-01` 200.000 đang chờ phản hồi. Không có phương án chuyển sang chỉ định khác.

**Đầu ra:** Lập bảng từng bên với nghĩa vụ sau hủy, khoản phải thu còn lại, đã hoàn được xác nhận và còn phải hoàn tại 10:05. Kiểm tra tổng giảm phí, tổng tiền đã nhận và tổng hoàn cần thiết. Nêu xử lý khi một nhân viên đề nghị tạo lệnh hoàn bảo hiểm mã mới vì chưa thấy phản hồi.

### Bài 4 — Đặc tả quyền và điều chỉnh kết quả sau ngừng

**Đầu vào:** `DV-410` ngừng nhận mới tại `CS-E` từ `22/11/2030 14:00 +07:00`. `CD-404` đã thực hiện xong trước mốc ngừng, không còn vướng mắc tài chính. Người ký có thẩm quyền phát hành `KQ-404/v1` lúc 14:15. Sau đó có quyết định sửa trường hành chính “đơn vị thực hiện” từ `P-11` thành `P-12` dựa trên hồ sơ đã xác minh; `v2` do người có quyền ký/phát hành lúc 15:10. Nơi nhận `HT-X` đã xác nhận cập nhật, `HT-Y` chưa phản hồi. Quản trị danh mục không có quyền ký kết quả nhưng đề nghị xóa `v1` và bật lại dịch vụ để gửi lại.

**Đầu ra:** Viết ít nhất bốn tiêu chí Given–When–Then bao phủ quyền, lịch sử, phân phối và chặn giao dịch mới. Lập danh sách bằng chứng còn thiếu, đầu mối theo dõi và điều kiện đóng nhiệm vụ; không đề xuất sửa nội dung chuyên môn.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

**Bài 1.** `YC-01` được nhận và có thể sinh dòng phí theo quy trình bình thường vì ghi nhận trước mốc, nhưng phải vào diện xem xét tồn do chưa bắt đầu. `YC-02` bị từ chối, không sinh chỉ định hoặc dòng phí: đúng mốc đã thuộc khoảng chặn, thời điểm mở màn hình không tạo ngoại lệ. `YC-03` được nhận và có thể sinh dòng phí tại `CS-C` vì cơ sở này ngoài phạm vi và được xác nhận vẫn nhận dịch vụ. “Có thể sinh dòng phí” không có nghĩa tiền đã được thu. Việc xử lý tiếp `YC-01` cần người phụ trách và quyết định hợp lệ trên trạng thái mới nhất, không tự động hủy hoặc cho thực hiện.

**Bài 2.** Có **một lịch đã lưu và một nhiệm vụ điều phối** cho `LH-601`. Dùng khóa `(quyết định ngừng, loại lịch hẹn, LH-601)` để khử trùng, hiển thị `NB-020` qua `GH-020` nhưng giữ liên kết gốc `NB-021`. Ca kiểm thử thứ nhất: tìm bằng cả hai mã hồ sơ phải ra cùng một lịch/nhiệm vụ; nếu ra hai thì danh sách tồn đã nhân đôi. Ca thứ hai: yêu cầu `YC-LH602` phải có kết quả từ chối đặt trùng, không có lịch được lưu, không có nhiệm vụ điều phối riêng cho nó. Chưa có chỉ định hoặc khoản thu nên không có chỉ định để hủy hay tiền để hoàn; điều phối xử lý lịch theo quyết định được duyệt. Gộp hồ sơ chỉ thay cách tra cứu định danh, không tạo giao dịch mới.

**Bài 3.** Đơn vị trong bảng là đồng, tại 10:05:

| Bên | Nghĩa vụ sau hủy | Phải thu còn lại | Đã hoàn được xác nhận | Còn phải hoàn |
|---|---:|---:|---:|---:|
| Người bệnh | 0 | 0 | 250.000 | 0 |
| Bảo hiểm mô phỏng | 0 | 0 | 0 | 200.000 |
| Tài trợ mô phỏng | 0 | 0 | 0 | 0 |

Tổng giảm nghĩa vụ `250.000 + 550.000 + 100.000 = 900.000`; tiền đã nhận `250.000 + 200.000 = 450.000`; tổng cần hoàn `450.000 = 250.000 đã xác nhận + 200.000 còn phải hoàn`. Phải thu chưa nhận được giảm `350.000 + 100.000 = 450.000`, không biến thành tiền hoàn. Chưa có phản hồi không chứng minh hoàn thất bại: đối soát `HT-BH303-01`, giữ trạng thái chờ và không tạo lệnh mã mới. Chỉ đóng phần hoàn bảo hiểm khi có bằng chứng kết quả; điều này ngăn trả hai lần cùng khoản đã nhận.

**Bài 4.** Bộ tiêu chí tối thiểu:

- **Given** quản trị danh mục không có quyền ký, **When** thử ký hoặc xóa bản đã phát hành, **Then** từ chối và lưu sự kiện theo chính sách nhật ký; quyền ngừng danh mục không bao gồm quyền sửa kết quả.
- **Given** quyết định sửa hành chính đã duyệt và người ký đúng quyền, **When** phát hành `v2`, **Then** giữ nguyên `v1`, liên kết hai bản, lý do, người duyệt/ký và thời điểm; bản hiện hành được chỉ rõ để tránh nhầm hai kết quả độc lập.
- **Given** `HT-X` đã xác nhận nhưng `HT-Y` chưa phản hồi, **When** lập báo cáo, **Then** phân phối cho `HT-Y` còn mở; đầu mối liên thông kiểm tra và gửi lại đúng bản `v2` bằng mã phân phối ổn định, không tạo bản sửa khác chỉ do lỗi truyền.
- **Given** mốc ngừng đã có hiệu lực, **When** gửi lại `v2` cho chỉ định cũ hoặc thử tạo chỉ định mới, **Then** cho phép gửi bản cũ theo quyền nhưng vẫn chặn tạo mới; không bật lại dịch vụ để giải quyết lỗi phân phối.

Bằng chứng thiếu là kết quả cập nhật từ `HT-Y` và nhật ký đối chiếu trạng thái nơi nhận. Đầu mối kết quả xác nhận bản đang hiệu lực, đầu mối liên thông theo dõi tiếp nhận; chỉ đóng nhiệm vụ phân phối khi đủ xác nhận theo chính sách đã duyệt. Không lấy “đã bấm gửi” làm bằng chứng đã nhận.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một cờ “dịch vụ không hoạt động” không đủ biểu diễn quyết định ngừng và toàn bộ công việc còn tồn?
2. “Chưa bắt đầu”, “đang thực hiện” và “đã thực hiện chờ kết quả” dẫn tới các trách nhiệm xử lý khác nhau thế nào?
3. Vì sao hủy một chỉ định không mặc định làm hủy toàn bộ lượt khám chứa nó?
4. Quyền lợi dự kiến của bên bảo hiểm khác khoản phải thu được xác nhận và tiền đã nhận ở điểm nào?
5. Nếu người bệnh chưa liên hệ được, vì sao không được ghi “đã đồng ý hủy” để đóng nhiệm vụ lịch?
6. Khi cơ sở cung cấp lại dịch vụ sau một đợt ngừng, vì sao không sửa mốc hiệu lực cũ để hợp thức hóa giao dịch trước đó?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. Cờ hiện hành không lưu đủ phạm vi, mốc, người duyệt, ngoại lệ, nhiệm vụ tài chính và kết quả. Cần hồ sơ quyết định riêng cùng nhiệm vụ trên từng đối tượng để chứng minh đã chặn mới và xử lý tồn đến đâu.
2. Chưa bắt đầu cần chặn bắt đầu trong khi chờ quyết định hợp lệ; đang thực hiện cần đầu mối có thẩm quyền đánh giá và ghi hướng xử lý; đã thực hiện chờ kết quả cần tiếp tục luồng ký/phát hành theo quyền. Không dùng một lệnh hủy hàng loạt vì tiến độ và bằng chứng mỗi nhóm khác nhau.
3. Lượt khám là ngữ cảnh có thể chứa nhiều chỉ định và dịch vụ khác nhau. Quyết định hủy có phạm vi từng chỉ định, nên chỉ điều chỉnh phần liên quan; hủy cả lượt có thể làm mất công việc hợp lệ không thuộc quyết định ngừng.
4. Quyền lợi dự kiến là ước tính chưa chắc thành nghĩa vụ cuối cùng; khoản phải thu được xác nhận phản ánh phần đã có căn cứ thu; tiền đã nhận là dòng tiền thực tế. Khi hủy, chỉ tiền thực nhận mới có thể tạo nghĩa vụ hoàn, còn các phần khác được điều chỉnh theo trạng thái và căn cứ riêng.
5. Chưa liên hệ được là thiếu thông tin, không phải sự đồng ý. Phải ghi trạng thái thật, người phụ trách và bước liên hệ tiếp để không báo cáo sai hoặc hủy lịch trái căn cứ.
6. Mốc cũ là bằng chứng đánh giá giao dịch tại thời điểm đã xảy ra. Cung cấp lại cần quyết định và mốc mới; sửa hồi tố làm sai lịch sử chặn, mất khả năng giải thích vì sao một yêu cầu từng bị từ chối.

</details>

## Checklist nghiệm thu

- [ ] Quyết định ghi rõ mã/phiên bản dịch vụ, cơ sở, kênh, múi giờ, mốc hiệu lực và người phê duyệt; thử đúng mốc phải cho kết quả đã quy định.
- [ ] Giao diện, API, mẫu chỉ định và thành phần gói đều bị chặn khi tạo mới trong phạm vi; không sinh dòng phí cho yêu cầu bị từ chối.
- [ ] Kiểm kê ban đầu và lượt bắt tăng thêm đến mốc hiệu lực khớp nhau; dữ liệu đến muộn có quy tắc đối chiếu và người xử lý.
- [ ] Danh sách tách lịch hẹn, lượt khám, chỉ định, kết quả và dòng phí; yêu cầu đặt trùng bị từ chối không được đếm là lịch đã lưu.
- [ ] Sau gộp hồ sơ được duyệt, mỗi đối tượng có đúng một nhiệm vụ, tra được hồ sơ hiện tại lẫn tham chiếu gốc, không nhân đôi nghĩa vụ hoàn.
- [ ] Hủy kiểm tra quyền, quyết định và trạng thái/phiên bản mới nhất; ca đang thực hiện hoặc có xung đột không bị hủy máy móc.
- [ ] Ngoại lệ gắn đúng chỉ định, hành động và phạm vi; thử dùng ngoại lệ để sao chép tạo mới phải bị từ chối.
- [ ] Bảng nghĩa vụ, phải thu, tiền nhận và tiền hoàn của từng bên cân đối; không hoàn cho bên chưa nộp và không coi giảm phí là đã hoàn tiền.
- [ ] Thử lại lệnh hoàn bằng cùng mã không tạo lần trả tiền thứ hai; hoàn chưa rõ kết quả không được dùng cùng số dư để chuyển sang chỉ định khác.
- [ ] Kết quả cũ vẫn xử lý được theo quyền, bản điều chỉnh giữ bản trước và liên kết căn cứ; nơi nhận chưa xác nhận vẫn là nhiệm vụ mở.
- [ ] Thử quyền âm xác nhận quản trị danh mục không tự ký kết quả, đổi chỉ định hoặc duyệt hoàn nếu không có quyền riêng; nhật ký giới hạn dữ liệu theo nhiệm vụ.
- [ ] Báo cáo kết thúc liên kết bằng chứng hoàn, điều phối, kết quả và đối chiếu; tồn được bàn giao ghi rõ chủ sở hữu, hạn và không bị gọi sai là giao dịch đã hoàn tất.

## Tài liệu tham khảo

Các nguồn dưới đây là tài liệu chính thức của **HL7 FHIR R4 (4.0.1)**, dùng tra cứu mô hình dữ liệu liên thông. Bài học không yêu cầu ánh xạ một-một danh mục kỹ thuật nội bộ sang `HealthcareService`; chính sách ngừng, quyền phê duyệt và phân bổ tiền trong tình huống là giả lập, không phải quy định do FHIR ban hành. Khi triển khai, cần chốt phiên bản chuẩn và hồ sơ triển khai của cơ sở.

1. [HL7 FHIR R4 — HealthcareService: Detailed Descriptions](https://hl7.org/fhir/R4/healthcareservice-definitions.html). Tra `active`, `location` và `notAvailable` để phân biệt hồ sơ dịch vụ không còn dùng với khoảng không sẵn sàng cung ứng; tham khảo khi đặc tả phạm vi ngừng.
2. [HL7 FHIR R4 — ServiceRequest: Detailed Descriptions](https://hl7.org/fhir/R4/servicerequest-definitions.html). Tra `status`, `replaces` và quan hệ với hoạt động thực hiện để tách vòng đời chỉ định khỏi danh mục, đồng thời ghi liên kết chỉ định thay thế.
3. [HL7 FHIR R4 — DiagnosticReport: Detailed Descriptions](https://hl7.org/fhir/R4/diagnosticreport-definitions.html). Tra `basedOn`, `status` và `encounter` khi liên kết kết quả với chỉ định/lượt khám và mô hình hóa trạng thái báo cáo sau khi ngừng nhận mới.
4. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html). Tra nguồn gốc hoạt động tạo, sửa, ký một phiên bản và quan hệ với `AuditEvent` để thiết kế bằng chứng lưu vết cho bản điều chỉnh kết quả.
