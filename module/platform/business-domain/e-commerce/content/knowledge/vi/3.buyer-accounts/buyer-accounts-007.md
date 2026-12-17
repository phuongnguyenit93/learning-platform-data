# Phân tích khách cá nhân, khách doanh nghiệp và người mua hộ

> Trọng tâm là xác định giao dịch được thực hiện cho chủ thể nào, ai có quyền thao tác và quyền lợi nào gắn với từng dòng đơn. Nguyên tắc cốt lõi: người đang bấm đặt hàng không mặc nhiên là người hưởng giá, người chịu nghĩa vụ thanh toán hoặc người được quyền nhận tiền hoàn; “mua hộ” là quan hệ đại diện trong giao dịch, không phải một loại khách loại trừ cá nhân và doanh nghiệp.

## Mục tiêu học tập

- Phân biệt chủ thể mua, người thao tác, người phê duyệt, người trả tiền và người nhận hàng trong ba bối cảnh mua.
- Xác định phạm vi áp dụng giá, ưu đãi, hạn mức, giữ hàng và hậu mãi theo khách cá nhân hoặc khách doanh nghiệp đã được xác nhận.
- Lập bảng quyền cho người mua hộ, bao gồm thời hạn, phạm vi dòng hàng và quyền không được suy rộng.
- Tính số tiền phải trả và được hoàn từ dữ liệu dòng đơn đã chốt, không từ danh tính đang đăng nhập hoặc bảng giá hiện tại.
- Viết tiêu chí nghiệm thu cho thay đổi chủ thể, tranh sản phẩm cuối, yêu cầu đặt gửi lại và trả một phần đơn mua hộ.

## 1. Đừng dùng một trường “loại khách” để mô tả mọi quan hệ

### 1.1. Hai câu hỏi khác nhau cần được trả lời

“Khách cá nhân hay doanh nghiệp?” và “Người này tự mua hay mua hộ?” nằm trên hai trục khác nhau:

| Trục phân tích | Câu hỏi phải trả lời | Ví dụ |
|---|---|---|
| Chủ thể của giao dịch | Ai được ghi nhận là khách mua theo mô hình cửa hàng đã chọn? | Cá nhân Mai hoặc doanh nghiệp Mộc |
| Cách thực hiện giao dịch | Người đang thao tác có tự quyết cho mình hay đang hành động thay một chủ thể khác? | Mai tự mua, An mua giúp Mai, An mua theo phân quyền của Mộc |

Có thể tồn tại cả bốn tổ hợp: cá nhân tự mua, cá nhân nhờ người mua hộ, doanh nghiệp có người được phân quyền mua và doanh nghiệp sử dụng bên mua hộ theo một thỏa thuận phù hợp. Không nên thiết kế một danh sách bắt buộc chọn duy nhất `PERSONAL`, `BUSINESS`, `PROXY`: chọn `PROXY` sẽ làm mất thông tin người được mua hộ là cá nhân hay doanh nghiệp.

Đây là cách mô hình hóa nghiệp vụ của hệ thống, không phải kết luận về tư cách pháp lý của các bên. Trong triển khai thực tế, việc ai đứng tên giao dịch, điều kiện hóa đơn, đại diện và trách nhiệm phải được chủ sở hữu chính sách cùng bộ phận có thẩm quyền xác nhận. Không suy ra các điều đó chỉ từ tên tài khoản, địa chỉ email hoặc lời khai “mua cho công ty”.

### 1.2. Những nhãn dễ làm BA kết luận sai

- Mua 100 món để tổ chức tiệc gia đình vẫn có thể là mua cá nhân; số lượng lớn chưa chứng minh khách được dùng giá doanh nghiệp.
- Nhân viên mua một chiếc máy cho công ty có thể đi theo giao dịch doanh nghiệp nếu quan hệ khách hàng và quyền mua đã được xác nhận.
- Thanh toán bằng thẻ cá nhân chưa đủ để đổi chủ thể đơn doanh nghiệp thành cá nhân; có thể là một cách trả thay được chính sách cho phép, hoặc là trường hợp không được phép cần từ chối.
- Điền tên công ty vào địa chỉ nhận không tự tạo quyền dùng hợp đồng giá của công ty đó.
- Giao đến nhà đồng nghiệp không tự chứng minh đây là đơn mua cá nhân.
- Người mua hộ biết mã đơn hoặc số điện thoại người nhận chưa đủ để được quản lý, đổi địa chỉ hoặc yêu cầu hoàn tiền của đơn.

Phân loại phải dựa trên quan hệ đã được cửa hàng chấp nhận và lưu cho giao dịch, không dựa vào một dấu hiệu thuận tiện nhưng không đủ bằng chứng.

## 2. Tách các chủ thể trước khi viết quy tắc mua

### 2.1. Ma trận vai trò có thể dùng trực tiếp

| Vai trò | Ý nghĩa trong thương mại điện tử | Điều không được tự suy ra |
|---|---|---|
| Chủ thể mua | Khách cá nhân hoặc hồ sơ doanh nghiệp mà giao dịch được ghi nhận cho | Chủ thể này cũng là người thao tác và người nhận hàng |
| Người thao tác | Người tạo/sửa giỏ, gửi chốt đơn hoặc yêu cầu hậu mãi | Được dùng mọi giá và mọi quyền của chủ thể mua |
| Người phê duyệt | Người cho phép một nội dung mua trong phạm vi đã định | Có quyền đổi tài khoản nhận hoàn hoặc xác nhận hàng đã giao |
| Người thanh toán | Người hoặc nguồn tiền thực hiện khoản trả theo điều kiện đã chấp nhận | Trở thành chủ sở hữu mọi thông tin đơn và mọi quyền sửa đơn |
| Người nhận | Người hoặc bộ phận được nhận phần hàng đã chỉ định | Có quyền thay đổi chủ thể mua, áp mã hoặc yêu cầu hoàn đến mình |
| Người xử lý hậu mãi | Người được quyền tạo hoặc duyệt yêu cầu hủy, trả, đổi, hoàn trong phạm vi cụ thể | Quyền tạo yêu cầu đồng nghĩa tiền đã hoàn hoặc được tự đổi nơi nhận tiền |

Một người có thể đảm nhiệm nhiều vai trò, nhưng vẫn phải mô tả từng quyền. Một người khác cũng có thể đảm nhiệm một vai trò chỉ với một phần đơn: hai người nhận hai kiện; một quản lý chỉ phê duyệt nhóm hàng văn phòng; một nhân viên chỉ được yêu cầu trả dòng do bộ phận mình sử dụng.

### 2.2. Đơn tổng và dòng đơn giữ những thông tin nào?

Ở cấp đơn hoặc nhóm giao dịch cần xác định chủ thể mua, nguồn quyền đại diện đã kiểm chứng, phiên bản điều kiện được chấp nhận và cơ chế thanh toán. Ở cấp dòng cần giữ đủ thông tin để giải thích:

- Chào bán, biến thể, đơn vị bán, số lượng và bên bán cụ thể.
- Căn cứ giá: bảng giá công khai hay hợp đồng/catalog doanh nghiệp nào; hiệu lực được chốt tại thời điểm nào.
- Khoản giảm được hưởng và khoản giảm đã phân bổ; chủ thể được kiểm tra điều kiện và phạm vi giới hạn lượt dùng.
- Số lượng giữ tại nguồn hàng, phần lượng dành cho người nhận/bộ phận nếu có, cùng trạng thái thực hiện.
- Phần tiền hàng khách thực trả, phí riêng và quy tắc hoàn tương ứng.
- Dấu vết phê duyệt nếu áp dụng: dòng/nhóm hàng nào được duyệt, số tiền và nội dung nào được phép mua.

Không cần biến mọi bài toán thành một cơ sở dữ liệu quá lớn. Sản phẩm BA trước tiên là bộ quan hệ, quy tắc và bằng chứng cần truy vết. Đội thiết kế có thể chọn cách lưu khác nhau, miễn vẫn chứng minh được các kết quả nghiệp vụ này.

### 2.3. Thông tin chỉ thu khi có mục đích cụ thể

Với khách cá nhân, không tự yêu cầu tên doanh nghiệp hoặc mã bộ phận nếu chúng không phục vụ giao dịch. Với doanh nghiệp, xác định chính xác thông tin cần cho nhận diện hồ sơ, phân quyền mua, giao nhận và chứng từ của mô hình đã chọn; không coi danh sách trường của một hệ thống khác là nghĩa vụ mặc định.

Với mua hộ, phải có cách xác minh quan hệ và phạm vi phù hợp mức rủi ro, nhưng không mặc định thu bản chụp giấy tờ của mọi bên. Cửa hàng cần chốt cơ chế được phép sử dụng, thông tin tối thiểu cần lưu và ai được thấy. Không đưa mật khẩu tài khoản của người được mua hộ cho người mua hộ chỉ để thực hiện một lần đặt hàng.

## 3. Những quy tắc giao dịch thay đổi theo bối cảnh khách

### 3.1. Giá không thay đổi chỉ vì người dùng chuyển nhãn

| Tình huống | Câu hỏi BA phải làm rõ | Kết quả cần quan sát được |
|---|---|---|
| Cá nhân chọn “mua cho công ty” trong giỏ | Đã chọn và được phép dùng hồ sơ doanh nghiệp nào chưa? | Chưa được xác nhận thì chưa được dùng giá riêng của doanh nghiệp |
| Doanh nghiệp có catalog riêng | Dòng nào nằm trong catalog, đơn vị bán và lượng tối thiểu là gì? | Áp đúng giá/quy cách của từng dòng, không áp cho hàng ngoài phạm vi |
| Người mua hộ có tài khoản thành viên riêng | Ưu đãi thuộc người thao tác hay chủ thể được mua hộ? Có được kết hợp không? | Hiển thị rõ căn cứ; không tự cộng ưu đãi cá nhân vào giá doanh nghiệp |
| Giỏ đang chốt đổi từ doanh nghiệp sang cá nhân | Giá, mã, điều kiện giao và nguồn hàng nào cần tính lại? | Bản tính cũ hết giá trị theo quy tắc; khách thấy và chấp nhận kết quả mới trước chốt |
| Đơn đã được chấp nhận | Có quy trình đổi chủ thể hay không? | Không sửa chủ thể và viết lại giá lịch sử như một thay đổi hồ sơ thông thường |

Không phải doanh nghiệp nào cũng có giá sỉ hoặc mua chịu. Có thể cửa hàng chỉ bán trả trước, cùng giá công khai nhưng hỗ trợ phân quyền mua cho công ty. Ngược lại, một khách cá nhân có hợp đồng riêng không có nghĩa hệ thống phải nhận họ là doanh nghiệp.

### 3.2. Ưu đãi cần định nghĩa chủ thể và phạm vi lượt dùng

Một chính sách giảm phải trả lời ít nhất bốn câu hỏi: ai đủ điều kiện, hàng nào được áp, giới hạn tính trên đối tượng nào và khi nào quyền được giữ/tiêu thụ/giải phóng.

Ví dụ giả định, ba chính sách độc lập:

1. `PERSONAL-NEW`: giảm cho chủ thể cá nhân đã đạt điều kiện khách mới; người thao tác mua hộ không đem quyền khách mới của mình sang một chủ thể khác.
2. `MOC-CATALOG`: giá giảm theo catalog của doanh nghiệp Mộc; chỉ dùng khi hồ sơ Mộc còn hiệu lực và người thao tác được phép mua đúng nhóm hàng.
3. `ORG-ONCE`: một lượt cho mỗi doanh nghiệp trong một chiến dịch; hai nhân viên của cùng Mộc không có hai lượt chỉ vì họ có tài khoản đăng nhập khác nhau.

Đây là lựa chọn của ví dụ, không phải quy tắc chung cho tất cả khuyến mãi. Một cửa hàng có thể chọn giới hạn theo thành viên hoặc điểm nhận thay vì doanh nghiệp; BA phải viết đúng chính sách đó và không dùng các khóa khác nhau lẫn lộn giữa màn hình, kiểm tra chốt và hoàn tiền.

Khi hai người cùng chốt lượt ưu đãi cuối, kết quả kiểm tra ở giỏ không đủ để cấp cả hai. Cần một quyết định có kiểm soát ở điểm chốt; không để tổng số quyền đã giữ hoặc tiêu thụ vượt hạn mức theo chính sách. Nếu quy trình thất bại thì việc trả lượt cũng phải theo quy tắc và không xảy ra hai lần vì nhận lại cùng sự kiện.

### 3.3. Quyền mua và hạn mức phê duyệt không phải tồn kho

Một đơn có thể đã được phê duyệt 1.050.000 đồng nhưng sản phẩm cuối vẫn đã được người khác giữ. Phê duyệt là cho phép mua, không tự tạo hoặc dành riêng hàng. Tương tự, giữ đủ hàng chưa chứng minh người thao tác được quyền chi số tiền đã tính.

Phân biệt ba loại giới hạn:

| Giới hạn | Đơn vị theo dõi | Khi cần kiểm tra |
|---|---|---|
| Phạm vi quyền của người mua hộ | Chủ thể, nhóm hàng, hành động, thời hạn và điều kiện | Khi nhận yêu cầu nhạy cảm, không chỉ lúc đăng nhập |
| Mức cho phép của bản phê duyệt | Nội dung giỏ/đơn và tổng tiền theo định nghĩa đã chốt | Trước khi chấp nhận nội dung mua, sau thay đổi làm vượt phạm vi |
| Năng lực đáp ứng | Biến thể, nguồn hàng, phần lượng giữ | Khi giữ/cam kết, khi thay đổi phân bổ và xử lý hết giữ |

Nếu có ngân sách dùng chung theo tháng thì phải đặc tả thêm cách giữ ngân sách, ghi nhận chi và hoàn trả ngân sách. Không suy từ “hoàn cho khách 270.000 đồng” rằng hạn mức mua tháng tự tăng 270.000 đồng: chính sách có thể tính theo chi gộp, chi ròng hoặc quy trình kế toán khác. Bài này chỉ dùng mức phê duyệt cho một bản mua, không dùng ngân sách kỳ.

### 3.4. Thu tiền và hoàn tiền phải theo giao dịch gốc

Hồ sơ cần phân biệt khoản được phép trả, khoản đang thực hiện, khoản thu thành công và khoản hoàn thành công. Một công ty có người mua hộ không có nghĩa hệ thống phải chấp nhận công nợ; nếu mua chịu chưa nằm trong phạm vi thì không tự tạo luồng đó.

Với hoàn một phần:

- Xác định đúng dòng, đơn vị đã giao và lượng còn được trả; tính cả lượng đang dành cho yêu cầu chưa kết thúc.
- Dùng giá và phân bổ giảm đã chốt của dòng, không dùng quyền thành viên hoặc bảng giá của người đang đăng nhập hôm nay.
- Kiểm tra số tiền còn có thể hoàn, gồm khoản đã hoàn và khoản đang xử lý để tránh hai yêu cầu khác mã cùng dùng một phần tiền.
- Gắn nghĩa vụ hoàn với giao dịch thu gốc. Chọn phương thức/đích hoàn theo chính sách được phép của giao dịch; không tự lấy số tài khoản mà người nhận hàng hoặc người mua hộ vừa nhập.
- Tách quyền tạo yêu cầu, quyền duyệt và việc dịch vụ thanh toán xác nhận hoàn thành. “Đã duyệt” chưa phải “Đã hoàn”.

## 4. Đặc tả quyền mua hộ như một phạm vi có hiệu lực

### 4.1. Không có quyền “mua hộ tất cả” ngầm định

Một bản quy tắc phân quyền mua hộ có thể mô tả bằng bảng sau:

| Thuộc tính | Câu hỏi cần chốt | Ví dụ quyết định của cửa hàng |
|---|---|---|
| Chủ thể được đại diện | Mua cho ai, quan hệ đã được xác nhận bằng cơ chế nào? | An có phân quyền mua cho Mộc, không cho doanh nghiệp khác |
| Hành động | Được xem giá, tạo giỏ, gửi chốt, sửa địa chỉ hay yêu cầu trả? | Được tạo đơn; không tự duyệt đơn vượt mức |
| Phạm vi hàng | Được mua sản phẩm/nhóm hàng nào? | Văn phòng phẩm và quà hội nghị, không gồm mọi hàng trên sàn |
| Giới hạn tiền | Tính trên tiền hàng hay tổng gồm phí? Có loại tiền cụ thể không? | Tối đa theo bản duyệt; tính cả phí giao, đơn vị đồng |
| Người nhận | Chỉ được chọn địa điểm của doanh nghiệp hay có ngoại lệ? | Địa điểm đã được duyệt; đổi ngoài danh sách phải xin phép |
| Thời hạn | Khi nào quyền bắt đầu, hết hạn hoặc bị thu hồi? | Quyền phải còn hiệu lực khi chấp nhận yêu cầu mới |
| Hậu mãi | Người mua hộ tiếp tục được làm gì sau khi đơn đã tạo? | Được yêu cầu trả phần đã mua khi quyền còn hiệu lực; không duyệt tiền hoàn |
| Truy vết | Cần giữ bằng chứng nào của quyết định? | Ai làm, cho ai, phạm vi gì, bản quyền/điều kiện nào và kết quả |

Bảng trên là sản phẩm nghiệp vụ, không yêu cầu lưu nguyên một bản chứa quá nhiều dữ liệu cá nhân trong mọi dòng đơn. Dấu vết phải đủ kiểm chứng nhưng quyền xem thông tin cũng phải được giới hạn.

### 4.2. Thu hồi quyền không làm biến mất đơn cũ

Giả sử An đã đặt hợp lệ cho Mộc rồi được điều chuyển công việc:

- Các dòng, khoản thu, cam kết giao và nghĩa vụ hoàn của Mộc vẫn tồn tại.
- An không được tiếp tục thao tác chỉ vì từng tạo đơn. Kiểm tra quyền hiện tại khi nhận yêu cầu mới; nếu quyền bị thu hồi, giao cho người được phân quyền khác hoặc đầu mối hợp lệ.
- Không chuyển chủ thể đơn sang An để “giữ quyền truy cập”, không hủy đơn hoặc hoàn toàn bộ chỉ vì quyền mua hộ hết hiệu lực.
- Yêu cầu trả đã được tiếp nhận hợp lệ cần có quy tắc tiếp tục xử lý và đầu mối theo dõi; không để nó rơi mất khi tài khoản An bị khóa. Thông tin đơn chỉ được hiển thị cho bên có quyền hiện tại.
- Lần gửi lại một yêu cầu cũ cần được nhận diện chống trùng nhưng vẫn phải áp dụng kiểm soát truy cập hiện tại trước khi tiết lộ kết quả. Chống trùng không phải cách vượt kiểm tra quyền.

### 4.3. Sơ đồ chấp nhận yêu cầu mua có đại diện

```mermaid
flowchart TD
    A["Nhận yêu cầu và mã ý định mua"] --> B["Xác minh người thao tác và chủ thể mua"]
    B --> C{"Đủ quyền cho hành động và phạm vi?"}
    C -->|Không| D["Từ chối an toàn hoặc chuyển phê duyệt phù hợp"]
    C -->|Có| E["Kiểm tra gửi lại theo cùng chủ thể và nội dung"]
    E --> F{"Đã có giao dịch gốc?"}
    F -->|Có| G["Trả kết quả được phép xem mà không tạo tác động mới"]
    F -->|Chưa| H["Tính giá, ưu đãi, phí và điều kiện phê duyệt"]
    H --> I{"Nội dung được cho phép và còn hợp lệ?"}
    I -->|Không| J["Đưa bản thay đổi để xác nhận hoặc duyệt lại"]
    I -->|Có| K["Giữ hàng và quyền ưu đãi theo phạm vi"]
    K --> L{"Đủ điều kiện chấp nhận?"}
    L -->|Không| M["Xử lý phần thất bại và nhả đúng phần cần hoàn tác"]
    L -->|Có| N["Chốt dòng đơn và theo dõi tiền cùng đáp ứng"]
```

Sơ đồ không khẳng định một thứ tự kỹ thuật bắt buộc cho mọi nền tảng. Nó chỉ ra các điều kiện phải được bảo toàn. Nếu kiểm tra điều kiện và giữ tài nguyên nằm ở các bước khác nhau, thiết kế vẫn phải giải quyết thay đổi xảy ra giữa hai bước; không dùng kết quả cũ để cam kết sản phẩm cuối.

## 5. Ví dụ hoàn chỉnh: An mua quà hội nghị cho doanh nghiệp Mộc

### 5.1. Dữ kiện và chính sách giả định

Cửa hàng Hạt có hồ sơ doanh nghiệp Mộc đã được xác nhận. An là người mua được phân quyền cho nhóm quà hội nghị. Hà là người phê duyệt, Minh được phép thanh toán bằng nguồn tiền doanh nghiệp và bộ phận Lễ tân là người nhận. Cửa hàng không cung cấp mua chịu trong ca này.

Các điều kiện riêng của ví dụ:

- An được tạo giỏ và gửi chốt, nhưng không tự duyệt vượt bản phê duyệt.
- Hà đã duyệt đúng giỏ phiên bản 4 với tổng tối đa **1.050.000 đồng**, gồm phí giao; đồng tiền là đồng Việt Nam.
- Hai dòng đều thuộc catalog Mộc, được giảm 10% tiền hàng; không cộng mã khách mới cá nhân của An.
- Kho còn 2 bình P và đúng 1 loa Q khả dụng trước khi giữ cho ca này. Chỉ chấp nhận toàn bộ giỏ khi giữ đủ; không bán vượt tồn.
- Phí giao đến địa điểm đã duyệt của Mộc là 30.000 đồng, không được giảm. Không phát sinh thuế hoặc phí khác trong phép tính học tập.
- Thanh toán trả trước qua đúng giao dịch gốc; các thông báo lặp không thu hoặc hoàn thêm.
- Khi một đơn vị đủ điều kiện trả được chấp nhận, giữ nguyên phần giảm đã phân bổ của hàng còn lại, không thu hồi ưu đãi. Phí giao đã thực hiện không hoàn trong nhánh trả một bình.
- An được gửi yêu cầu trả phần hàng của đơn khi quyền còn hiệu lực; đầu mối hậu mãi của cửa hàng thẩm định; người mua hộ không có quyền tự duyệt hoặc chuyển nơi nhận tiền hoàn.

### 5.2. Bản chốt giá và phần lượng

| Dòng | Mặt hàng | Số lượng | Đơn giá trước giảm | Tiền trước giảm | Giảm catalog | Tiền hàng thực trả |
|---|---|---:|---:|---:|---:|---:|
| L1 | Bình P, đúng biến thể đã chọn | 2 | 300.000 | 600.000 | 60.000 | 540.000 |
| L2 | Loa Q | 1 | 500.000 | 500.000 | 50.000 | 450.000 |
| **Tổng hàng** | | **3** | | **1.100.000** | **110.000** | **990.000** |

Cộng phí giao 30.000 đồng, tổng phải trả **1.020.000 đồng**. Tổng này nằm trong mức 1.050.000 đồng của đúng bản đã duyệt. Mỗi bình có 30.000 đồng giảm và tiền hàng thực trả **270.000 đồng**. Không cần suy ra công thức chia phí giao cho từng bình vì chính sách nhánh này không hoàn phí đó.

Bộ dữ liệu chốt cần thể hiện: chủ thể mua Mộc, người thao tác An, bản duyệt của Hà, hai dòng L1/L2 với căn cứ catalog, địa điểm nhận của Lễ tân, lượng giữ 2 bình và 1 loa, phần tiền 990.000 + 30.000. Không ghi “khách An được giảm 10%” rồi mất dấu điều kiện doanh nghiệp Mộc.

### 5.3. Nhật ký đầu-cuối có kết quả quan sát được

| Mốc | Sự kiện | Kết quả nghiệp vụ cần lưu và thể hiện |
|---|---|---|
| E1 | An chọn mua cho Mộc | Quyền và phạm vi mua cho Mộc được xác nhận; chưa tạo cam kết hàng chỉ từ lựa chọn hồ sơ |
| E2 | An xác nhận giỏ phiên bản 4 | Bản mua đúng hai dòng, giá, phí và địa điểm đã duyệt; tổng 1.020.000 đồng |
| E3 | Yêu cầu R-M01 được chấp nhận | Giữ 2 bình và 1 loa, ghi nhận căn cứ giá/ưu đãi đã chốt; tạo một đơn O-M01 cho Mộc |
| E4 | Trình duyệt mất phản hồi và An gửi lại R-M01 | Nối về O-M01 nếu vẫn được phép xem; không tạo đơn, giữ thêm hàng hoặc khởi tạo thu thêm |
| E5 | Minh thực hiện khoản trả được phép | Chỉ khi có xác nhận hợp lệ mới ghi đã thu 1.020.000 đồng; không coi người thanh toán thành chủ thể mua mới |
| E6 | Lễ tân nhận đủ hàng | Ghi đúng 2 bình và 1 loa đã giao/nhận theo bằng chứng; khoản thu không thay thế bằng chứng nhận |
| E7 | An gửi T-M01 xin trả 1 bình, điều kiện được chấp nhận | Dành đúng 1 đơn vị L1 cho yêu cầu, quyền hoàn tiền hàng 270.000 đồng; L2 không bị tác động |
| E8 | Cửa hàng duyệt và gửi hoàn theo giao dịch thu | Ghi đang hoàn 270.000 đồng; chưa ghi khách đã nhận tiền khi chỉ có yêu cầu hoặc phê duyệt |
| E9 | Dịch vụ thanh toán xác nhận hoàn thành | Tổng đã hoàn 270.000 đồng, tiền thu ròng 750.000 đồng; giữ liên kết tới nguồn thu gốc và T-M01 |

Đối chiếu cuối luồng: khách giữ một bình 270.000 đồng, một loa 450.000 đồng và phí giao 30.000 đồng, tổng **750.000 đồng**. Phép tính khớp `1.020.000 − 270.000 = 750.000`. Dòng L1 vẫn có lịch sử đặt/giao 2 bình, trả 1 bình; không sửa lượng đặt thành 1 để che lịch sử đã thực hiện.

Yêu cầu trả lại bình thứ hai, nếu có, là một quyết định mới phải kiểm tra lượng/tiền còn có thể trả. Nó không được nhầm với T-M01 gửi lại và cũng không được tự từ chối chỉ vì dòng L1 từng có một lần hoàn.

### 5.4. Những quyết định thiết kế được giải thích từ ví dụ

1. **Chốt chủ thể Mộc và căn cứ catalog ở giao dịch.** Khi An đổi vai trò hoặc cửa hàng đổi bảng giá, vẫn giải thích được vì sao L1 thực trả 270.000 đồng mỗi bình và ai là chủ thể của đơn.
2. **Phê duyệt bao gồm nội dung, không chỉ một con số.** Một bản tổng vẫn dưới 1.050.000 đồng nhưng thay loa Q bằng mặt hàng không thuộc nhóm được phép chưa chắc hợp lệ. Kiểm tra cả phạm vi hàng, giá và điều kiện nhận.
3. **Tách giữ hàng khỏi được phép mua.** Hà duyệt không tạo thêm loa. Mốc chấp nhận vẫn phải giữ được đúng chiếc cuối, và gửi lại cùng yêu cầu không giữ lần hai.
4. **Phân bổ giảm tại dòng trước khi hậu mãi.** Hoàn 270.000 đồng dựa trên đơn vị đã chốt, không phải 300.000 đồng giá niêm yết và không phụ thuộc mã cá nhân của An.
5. **Tách quyền đại diện khỏi quyền tài chính và bằng chứng thực hiện.** An có thể xin trả nhưng không tự chọn người nhận tiền; Minh đã thanh toán không tự chứng minh hàng đã giao; thông báo gửi lại không tạo thêm tác động.

### 5.5. Các nhánh ngoại lệ độc lập

Các nhánh dưới thay thế một phần diễn tiến thành công, không cộng dồn với nhau hoặc với kết quả hoàn ở trên.

| Nhánh | Sự kiện thay đổi | Kết quả cần yêu cầu |
|---|---|---|
| A — Đổi nơi nhận trước chốt | Phí giao từ 30.000 thành 80.000 đồng; các giá hàng không đổi | Tổng mới 1.070.000 đồng vượt mức 1.050.000; không âm thầm thu, không tự cắt hàng. Cần duyệt lại hoặc khách điều chỉnh theo phạm vi cho phép |
| B — Hai nhân viên tranh chiếc loa cuối | An và Bình đều có quyền mua cho Mộc, gửi hai ý định độc lập khi còn 1 loa | Chỉ một yêu cầu giữ được loa; yêu cầu kia không được chấp nhận toàn giỏ theo chính sách. Một doanh nghiệp không làm hai ý định thành bản gửi lại, cũng không tạo thêm tồn |
| C — Quyền bị thu hồi trước yêu cầu mới | Sau giao, An không còn quyền tạo hậu mãi cho Mộc | Không tiếp nhận yêu cầu mới như thể quyền cũ còn hiệu lực; hướng tới đầu mối có quyền. Đơn và nghĩa vụ hậu mãi của Mộc không bị hủy |
| D — Cùng mã nhưng đổi chủ thể | R-M01 đã thuộc Mộc; một phiên dùng R-M01 để chốt như cá nhân An | Phát hiện xung đột phạm vi/nội dung và kiểm tra quyền; không trả dữ liệu không được phép xem, không đổi chủ thể đơn gốc hoặc tạo đơn trùng |
| E — Đã duyệt trả nhưng kết quả hoàn chưa rõ | Cửa hàng đã gửi khoản hoàn 270.000 đồng, chưa nhận kết quả cuối | Giữ một nghĩa vụ và theo dõi cùng giao dịch. Không gửi một khoản hoàn độc lập nữa chỉ vì An hoặc Minh hỏi lại |

Trong nhánh B, nếu quy trình đã giữ một phần bình rồi thất bại ở loa, phải xử lý phần giữ theo chính sách toàn giỏ, không để bình treo vô hạn. Nếu tiền đã phát sinh ở một thiết kế khác, cần nhánh xử lý khoản tiền đó theo bằng chứng; không tuyên bố “không có đơn thành công” là đủ để bỏ qua tiền đã thu.

## 6. Tiêu chí nghiệm thu cho ba bối cảnh khách

Các tiêu chí dưới là mẫu theo giả định của bài, không phải bộ chính sách bắt buộc cho mọi cửa hàng.

### AC1 — Không lấy lượng mua để cấp quyền doanh nghiệp

**Given** cá nhân Mai chưa có quan hệ được phép dùng catalog Mộc, **When** Mai mua 20 bình hoặc nhập tên Mộc vào trường người nhận, **Then** hệ thống không tự dùng giá Mộc. Nếu cho phép yêu cầu mua doanh nghiệp, phải đi qua cơ chế xác nhận tương ứng trước khi chốt giá đó.

### AC2 — Người mua hộ không mang ưu đãi cá nhân sang sai chủ thể

**Given** An có mã khách mới dành riêng cho giao dịch cá nhân nhưng giỏ đang mua cho Mộc theo catalog không kết hợp mã đó, **When** An nhập mã, **Then** hệ thống nêu không đủ điều kiện và tính đúng 1.020.000 đồng của ví dụ; không giảm thêm hoặc đổi chủ thể ngầm để hợp thức hóa mã.

### AC3 — Thay đổi phải đối chiếu lại bản phê duyệt

**Given** Hà chỉ duyệt bản giỏ có tổng tối đa 1.050.000 đồng gồm phí, **When** địa điểm mới làm tổng thành 1.070.000 đồng, **Then** không chấp nhận theo bản duyệt cũ. Bản đề nghị mới phải có trạng thái rõ và không được làm khách hiểu khoản vượt đã được phép thu.

### AC4 — Chiếc cuối không có hai cam kết hợp lệ

**Given** An và Bình đều được phép mua nhưng loa Q chỉ còn 1 chiếc, **When** hai yêu cầu độc lập cùng tranh lượng khả dụng, **Then** tổng lượng giữ hợp lệ không vượt 1; chỉ yêu cầu giữ đủ toàn giỏ mới được chấp nhận theo chính sách ví dụ. Yêu cầu thua không giữ treo phần bình vô hạn.

### AC5 — Gửi lại không tạo đơn hoặc khoản thu mới

**Given** R-M01 cùng chủ thể, người gửi đủ quyền và nội dung đã được xử lý thành O-M01, **When** người gửi gửi lại R-M01 do mất phản hồi, **Then** nối về giao dịch gốc và trả kết quả phù hợp quyền hiện tại; không tạo O-M02, không giữ hoặc thu lần hai. Cùng mã nhưng khác nội dung phải có kết quả xung đột, không cập nhật ngầm bản gốc.

### AC6 — Hoàn một phần đúng tiền và đúng phạm vi

**Given** O-M01 đã thu 1.020.000 đồng và nhận đủ hàng, **When** một bình của L1 đủ điều kiện trả và được duyệt theo chính sách, **Then** quyền hoàn là 270.000 đồng; L2 và phí giao giữ nguyên. Yêu cầu hoàn lặp hoặc hai yêu cầu dùng cùng một đơn vị không làm tổng hoàn vượt tiền hợp lệ của đơn vị đó; xét cả khoản đang xử lý.

### AC7 — Thu hồi đại diện không xóa nghĩa vụ với chủ thể mua

**Given** An bị thu hồi quyền sau khi đơn được chấp nhận hợp lệ, **When** An gửi yêu cầu hậu mãi mới, **Then** kiểm tra quyền hiện tại và không cho thao tác trái quyền. Đồng thời đơn, phần hàng và nghĩa vụ tiền của Mộc vẫn được đầu mối có quyền tiếp tục xử lý, không tự hủy vì tài khoản An đổi trạng thái.

### AC8 — Người nhận không tự trở thành người nhận tiền hoàn

**Given** Lễ tân nhận kiện cho Mộc nhưng không có quyền duyệt hoặc đổi đích hoàn, **When** người nhận yêu cầu hoàn tiền vào một tài khoản khác, **Then** không thay đích hoàn chỉ từ yêu cầu đó. Cửa hàng xử lý theo nguồn thu gốc và quy trình cho phép; việc đã nhận hàng không cấp thêm quyền tài chính.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả trong giao dịch | Cách sửa cụ thể |
|---|---|---|
| Cho chọn một trong ba loại cá nhân/doanh nghiệp/mua hộ | Không biết người mua hộ đang đại diện cho loại chủ thể nào | Tách loại chủ thể khỏi quan hệ đại diện; kiểm tra kết hợp hợp lệ |
| Nhìn số lượng hoặc email công ty để cấp giá doanh nghiệp | Người chưa được phép dùng giá riêng hoặc mã dùng sai phạm vi | Xác nhận hồ sơ, hiệu lực catalog và quyền của người thao tác trước chốt |
| Gán người thanh toán làm khách mua chính thức cho mọi mục đích | Mất quan hệ với chủ thể được mua hộ và lộ quyền sửa đơn | Lưu các vai trò riêng; cấp quyền theo hành động, không theo một trường khách hàng chung |
| Cho người mua hộ dùng toàn bộ quyền của chủ thể | Tạo đơn vượt phạm vi, đổi địa chỉ hoặc đổi đích hoàn trái quyền | Đặc tả hành động, nhóm hàng, thời hạn, mức cho phép và kiểm tra lại khi yêu cầu mới đến |
| Phê duyệt một con số rồi cho thay mọi dòng miễn tổng thấp hơn | Mua mặt hàng ngoài phạm vi dù không vượt số tiền | Ràng buộc bản duyệt với nội dung và điều kiện; đánh giá thay đổi theo cả hàng và tiền |
| Dùng tài khoản nhân viên làm khóa giới hạn mã của doanh nghiệp | Cùng doanh nghiệp nhận nhiều lượt trái chính sách | Chọn đúng chủ thể/phạm vi lượt dùng và kiểm soát lúc chốt đồng thời |
| Hoàn theo giá hiện tại hoặc quyền thành viên mới | Hoàn khác tiền thực trả của dòng đã chốt | Truy về giá, phân bổ giảm, lượng và khoản thu gốc; kiểm phần đã/đang hoàn |
| Khóa tài khoản người mua hộ rồi đóng mọi vụ việc liên quan | Đơn và khoản hoàn của chủ thể bị bỏ quên | Chuyển đầu mối có quyền, giữ dấu vết giao dịch và điều kiện kết thúc từng vụ việc |

## Bài thực hành

Các bài độc lập, không cộng lượng hoặc tiền giữa các bài và không dùng thêm giả định chưa nêu.

### Bài 1 — Lập bảng vai trò trước khi chọn giá

Mai nhờ em là An đặt 4 hộp quà cho gia đình. An thao tác bằng tài khoản của mình, Mai trả tiền qua phương thức được cửa hàng chấp nhận, còn Nam nhận kiện. Cửa hàng ghi giao dịch mua hộ cho Mai sau khi xác minh phạm vi; An chỉ được chốt đúng giỏ, không có quyền tự đổi nơi nhận hoặc duyệt hoàn. Mã `FIRST-AN` chỉ áp dụng cho giao dịch cá nhân mà An là chủ thể mua; cửa hàng không cho chuyển mã đó sang Mai.

Hãy lập bảng chủ thể mua, người thao tác, người thanh toán và người nhận. Nêu có đủ căn cứ gọi đây là khách doanh nghiệp không, mã `FIRST-AN` có được dùng không, và hai hành động cần từ chối hoặc kiểm tra thêm nếu An yêu cầu sau chốt.

### Bài 2 — Tính trả một phần của đơn doanh nghiệp

Công ty Sen là chủ thể mua, nhân viên Hòa được phép đặt. Đơn gồm 3 cốc cùng loại, 200.000 đồng/cốc; catalog Sen giảm 10% tiền hàng, không có mã khác. Phí giao 25.000 đồng không được giảm. Công ty đã trả trước đủ, hàng đã nhận đủ. Một cốc được chấp nhận trả; chính sách giữ nguyên ưu đãi của hai cốc còn lại và không hoàn phí giao trong nhánh này. Yêu cầu hoàn cho cốc đó đã được gửi và đang chờ xác nhận cuối, chưa có khoản hoàn thành công nào.

Hãy tính tổng đã thu, quyền hoàn cho một cốc, tiền thu ròng hiện tại theo bằng chứng và tiền thu ròng sau khi hoàn thành công. Giải thích vì sao một yêu cầu mới khác mã cho chính chiếc cốc đang trả không được tạo thêm khoản hoàn, và vì sao Hòa không được tự chọn đích hoàn chỉ từ vai trò người đặt.

### Bài 3 — Viết kết quả cho giới hạn quyền và tồn cuối

Doanh nghiệp Gỗ cho phép hai nhân viên A và B đặt mua cùng nhóm hàng. Mỗi người có bản phê duyệt riêng cho một bộ thiết bị, tổng tối đa 700.000 đồng gồm phí giao. Mỗi bộ cần đúng một máy M giá sau giảm 650.000 đồng; kho còn 1 máy, không có hàng thay thế. Phí giao 30.000 đồng, thanh toán chỉ khởi tạo sau khi giữ đủ và chấp nhận đơn. Hai yêu cầu R-A và R-B là hai ý định mua độc lập; không có giữ hàng trước ca. A gửi lại R-A cùng nội dung sau khi mất phản hồi. Ở một nhánh độc lập, A đổi địa chỉ trước chốt làm phí giao thành 80.000 đồng.

Hãy mô tả hai kết quả hợp lệ của cuộc tranh máy cuối, các bất biến về lượng giữ và số tiền thu, cách xử lý R-A gửi lại, và kết quả đối chiếu bản phê duyệt trong nhánh đổi địa chỉ. Không giả định A luôn thắng chỉ vì được nêu trước.

### Bài 4 — Bàn giao quyền đại diện khi một khoản hoàn còn đang xử lý

Doanh nghiệp Trúc là chủ thể mua đã được cửa hàng xác nhận. Uyên được phép tạo đơn và yêu cầu trả hàng, Đạt duyệt đúng nội dung mua với tổng tối đa 800.000 đồng gồm phí, nguồn tiền của Trúc thanh toán, còn kho Trúc nhận hàng. Đơn O-T01 gồm 2 hộp quà, giá 250.000 đồng/hộp, và 1 máy in nhãn giá 300.000 đồng. Catalog Trúc giảm 10% **chỉ cho hộp quà**, không giảm máy in; phí giao 20.000 đồng không giảm. Không có mã khác, thuế hoặc khoản phụ thu trong phép tính. Bản đơn này đã được duyệt, chấp nhận, thu đủ và giao đủ. Chính sách cho phép trả riêng từng hộp đủ điều kiện, giữ ưu đãi của phần hàng còn lại và không hoàn phí giao đã thực hiện.

Uyên đã gửi yêu cầu T1 trả hộp thứ nhất khi còn quyền; cửa hàng chấp nhận trả, dành hộp đó và số tiền tương ứng cho một khoản hoàn F1 đang xử lý, **chưa có khoản hoàn thành công**. Sau đó quyền của Uyên bị thu hồi. Thảo đã được xác minh là đầu mối mới, có quyền xem O-T01 và tạo yêu cầu hậu mãi cho Trúc nhưng không có quyền duyệt hay đổi nơi nhận tiền. Quy trình cửa hàng quy định yêu cầu T1 đã được nhận hợp lệ vẫn tiếp tục, có Thảo theo dõi; F1 chỉ hoàn theo giao dịch thu gốc.

Hãy bàn giao: (a) bảng vai trò/quyền hiện tại và kết quả khi Uyên gửi lại T1; (b) tổng đã thu, quyền hoàn T1, tổng hoàn thành công, tiền thu ròng hiện tại và tiền thu ròng nếu F1 hoàn thành; (c) kết quả khi Thảo dùng mã T2 xin trả **đúng hộp đã dành cho T1**, so với một đề nghị độc lập trả hộp thứ hai chưa bị dành cho yêu cầu nào; (d) ba tiêu chí Given–When–Then cho thu hồi quyền, yêu cầu khác mã dùng cùng phần lượng và thông báo hoàn lặp. Không tự giả định hộp thứ hai đã được duyệt trả chỉ vì Thảo có quyền tạo yêu cầu.

<details>
<summary>Gợi ý đối chiếu bốn bài thực hành</summary>

**Bài 1:** Mai là chủ thể mua cá nhân theo dữ kiện; An là người thao tác mua hộ; Mai là người thanh toán và Nam là người nhận. Không có quan hệ khách doanh nghiệp nào được xác nhận chỉ từ việc mua bốn hộp quà. Mã `FIRST-AN` không dùng vì An không phải chủ thể mua của giao dịch này. An không được tự đổi địa chỉ đã chốt hoặc tự duyệt hoàn; nếu có đề nghị thay đổi phải kiểm tra đúng chủ thể/quyền và quy trình tương ứng. Không cần ép Mai tạo tài khoản chỉ để biến quan hệ mua hộ thành quan hệ đúng theo mô hình đã nêu.

**Bài 2:** Tiền hàng trước giảm 600.000 đồng, giảm 60.000 đồng, tiền hàng thực trả 540.000 đồng. Tổng đã thu là **565.000 đồng** gồm phí giao 25.000 đồng. Mỗi cốc thực trả **180.000 đồng**, nên quyền hoàn một cốc là 180.000 đồng. Hiện chưa có khoản hoàn thành công, tiền thu ròng theo bằng chứng vẫn **565.000 đồng**, đồng thời phải trình bày riêng khoản hoàn 180.000 đồng đang xử lý. Khi hoàn thành công, tiền thu ròng là **385.000 đồng** = 360.000 tiền hai cốc giữ lại + 25.000 phí giao.

Yêu cầu khác mã nhưng cùng dùng chiếc cốc đã dành cho yêu cầu đang xử lý không có thêm một quyền trả độc lập; phải đối chiếu phần lượng và tiền đang xử lý, không chỉ chống lặp theo mã. Hòa được đặt không đồng nghĩa có quyền thay nguồn nhận tiền; đích hoàn phải theo giao dịch thu và quy trình được phép của công ty/cửa hàng.

**Bài 3:** Nếu R-A giữ máy trước thì R-B không thể giữ máy đó; nếu R-B giữ trước thì R-A bị từ chối theo chính sách không thay thế. Tổng lượng giữ hợp lệ không vượt **1 máy**; số đơn được chấp nhận trong ca không vượt **1**, chỉ yêu cầu thắng mới được phép khởi tạo khoản trả **680.000 đồng**. Có khởi tạo chưa chứng minh đã thu; chỉ ghi thu theo kết quả thành công. Gửi lại R-A nối về kết quả/tiến độ gốc của R-A sau kiểm tra quyền, không tạo thêm cơ hội giữ hoặc thu, kể cả nếu R-A đã thua.

Ở nhánh địa chỉ độc lập, tổng mới **730.000 đồng** = 650.000 + 80.000, vượt mức 700.000 đồng. Quyền mua nhóm hàng và việc kho còn máy không thay cho phê duyệt số tiền. Phải duyệt lại hoặc điều chỉnh theo quy trình trước khi chấp nhận, không tự thu 730.000 hoặc coi phần chênh là tiền cá nhân A phải trả khi chưa có chính sách/đồng ý tương ứng.

**Bài 4:** Bảng vai trò và quyết định hiện tại:

| Chủ thể/người tham gia | Quyền hoặc kết quả đúng theo đề |
|---|---|
| Trúc | Vẫn là chủ thể mua của O-T01 và chủ thể có nghĩa vụ/quyền lợi trong giao dịch; không đổi sang Uyên khi quyền bị thu hồi |
| Uyên | Từng tạo đơn và T1 hợp lệ, nhưng không còn quyền thao tác hoặc xem kết quả hiện tại. Gửi lại T1 phải được nhận diện để không có tác động mới, đồng thời không tiết lộ thông tin đơn trái quyền |
| Đạt | Bản duyệt có hiệu lực cho đúng nội dung mua 770.000 đồng; không suy ra quyền duyệt mọi khoản hoàn hoặc mọi thay đổi đơn |
| Thảo | Được xem và theo dõi T1, được đề nghị hậu mãi trong phạm vi; chưa có quyền tự duyệt T2 hoặc chuyển tiền về tài khoản mình |
| Kho Trúc và nguồn tiền Trúc | Bằng chứng nhận hàng và bằng chứng trả tiền là hai vai trò riêng, không tự cấp quyền sửa đơn hoặc duyệt hoàn |
| Đầu mối hậu mãi và dịch vụ thanh toán | Thẩm định/duyệt theo quy trình và thực hiện F1 theo giao dịch thu gốc; thu hồi quyền của Uyên không làm T1 bị bỏ quên |

Tiền hai hộp trước giảm là 500.000 đồng, giảm 50.000 đồng, thực trả 450.000 đồng; mỗi hộp thực trả **225.000 đồng**. Tổng đã thu là **770.000 đồng** = 450.000 + 300.000 + 20.000, nằm trong bản duyệt 800.000 đồng. T1 có quyền hoàn 225.000 đồng đang được F1 xử lý. Tổng hoàn thành công hiện là **0**, nên tiền thu ròng theo bằng chứng vẫn **770.000 đồng**; phải thể hiện riêng khoản hoàn chờ, không gọi toàn bộ 770.000 đồng là số tiền cửa hàng được giữ sau hậu mãi. Khi F1 hoàn thành một lần, tiền thu ròng là **545.000 đồng** = 225.000 cho hộp giữ lại + 300.000 máy in + 20.000 phí giao.

T2 dùng lại hộp thứ nhất không có thêm một quyền trả hoặc khoản hoàn độc lập, dù mã yêu cầu và người gửi khác T1. Phải trả kết quả trùng phạm vi hoặc nối theo quy trình có kiểm soát, không dành thêm lượng/tiền. Hộp thứ hai vẫn là phần lượng khác: có thể tiếp nhận để kiểm tra điều kiện trả, thẩm quyền và phần tiền còn được hoàn; đề chưa cho phép coi nó đã được duyệt hoặc đã hoàn. Nếu về sau được chấp nhận theo đúng chính sách, tiền hàng tối đa cho hộp đó là 225.000 đồng, không phải 250.000 đồng. Không cộng khoản dự kiến này vào tổng hoàn hiện có.

Ba tiêu chí mẫu:

1. **Given** quyền Uyên đã bị thu hồi và T1 được tiếp nhận hợp lệ trước đó, **When** Uyên gửi lại T1, **Then** không tạo yêu cầu hay hoàn mới và không trả chi tiết trái quyền; T1 vẫn được Thảo có quyền tiếp tục theo dõi, không tự hủy O-T01.
2. **Given** hộp thứ nhất cùng 225.000 đồng đã được dành cho T1/F1 đang xử lý, **When** Thảo gửi T2 cho chính hộp ấy, **Then** không cấp thêm lượng hoặc tiền hoàn; kết quả nêu đúng phạm vi đang được xử lý cho người có quyền. Yêu cầu cho hộp thứ hai được kiểm tra riêng, không bị gộp hoặc chặn toàn bộ dòng một cách máy móc.
3. **Given** F1 được xác nhận hoàn thành 225.000 đồng, **When** cùng kết quả hoàn được nhận lại, **Then** tổng hoàn thành công vẫn 225.000 đồng và tiền thu ròng vẫn 545.000 đồng; không tăng lại hạn mức phê duyệt hay cấp lại ưu đãi khi đề không có chính sách như vậy.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “mua hộ” không nên nằm trong cùng một danh sách chọn loại trừ với “cá nhân” và “doanh nghiệp”?
2. Một bản phê duyệt tiền còn hiệu lực có bảo đảm người được giao mua sẽ giữ được sản phẩm cuối không? Vì sao?
3. Vì sao phải xác định chủ thể của giới hạn lượt ưu đãi trước khi kiểm tra hai nhân viên cùng chốt đơn?
4. Sau khi người mua hộ bị thu hồi quyền, vì sao phải phân biệt yêu cầu mới, việc trả kết quả gửi lại và nghĩa vụ đã được tiếp nhận hợp lệ?
5. Tại sao số tiền được hoàn của một dòng không tự chứng minh rằng ngân sách kỳ được phục hồi hoặc người đang thao tác được quyền đổi nơi nhận tiền?

<details>
<summary>Đáp án gợi ý cho năm câu hỏi tự kiểm tra</summary>

1. **Loại chủ thể và quan hệ đại diện trả lời hai câu hỏi khác nhau.** Người thao tác có thể mua hộ cá nhân hoặc mua cho doanh nghiệp. Chọn một nhãn “mua hộ” rồi bỏ mất chủ thể làm sai căn cứ giá, quyền dùng mã và trách nhiệm của giao dịch.
2. **Không.** Bản duyệt cho phép mua đúng nội dung trong giới hạn đã xác nhận, còn giữ hàng phân bổ một tài nguyên hữu hạn. Người khác có thể giữ chiếc cuối; hệ thống cần kiểm chứng cả quyền mua lẫn lượng giữ trước khi chấp nhận theo chính sách.
3. **Hai tài khoản không luôn có hai quyền hưởng độc lập.** Nếu chính sách một lượt cho doanh nghiệp, hai nhân viên cùng đại diện một doanh nghiệp phải chia sẻ giới hạn đó. Nếu chính sách chọn phạm vi khác thì phải áp đúng phạm vi đã chốt, không tự đổi khóa theo người thao tác để vượt hạn mức.
4. **Quyền hiện tại bảo vệ hành động và dữ liệu; chống trùng bảo vệ tác động; nghĩa vụ gốc bảo vệ giao dịch.** Yêu cầu mới phải đủ quyền, gửi lại không được tạo tác động mới nhưng cũng không được tiết lộ trái quyền, còn việc đã nhận hợp lệ phải có đầu mối có quyền tiếp tục thay vì bị xóa theo tài khoản cũ.
5. **Đó là ba quyết định ở ba phạm vi khác nhau.** Tiền hoàn dựa trên giá/phần lượng và khoản thu đã chốt; cách khôi phục ngân sách tùy chính sách theo kỳ; quyền đổi đích hoàn cần thẩm quyền và cơ chế của phương thức thanh toán. Không suy các quyền bổ sung chỉ từ một con số hoàn.

</details>

## Checklist nghiệm thu

- [ ] Tách loại chủ thể mua khỏi quan hệ mua hộ, không dùng một nhãn loại trừ làm mất thông tin.
- [ ] Nhận diện riêng người thao tác, người phê duyệt, người trả tiền và người nhận cho đúng phạm vi đơn hoặc phần lượng.
- [ ] Kiểm chứng quyền đại diện theo chủ thể, hành động, nhóm hàng, thời hạn và điều kiện hiện tại trước yêu cầu nhạy cảm.
- [ ] Gắn giá/catalog và chủ thể được hưởng ưu đãi với từng dòng; không chuyển mã cá nhân sang giao dịch doanh nghiệp trái chính sách.
- [ ] Định nghĩa đúng đối tượng giữ/tiêu thụ/giải phóng lượt ưu đãi; kiểm tra chốt đồng thời không cấp vượt hạn mức.
- [ ] Bản duyệt ràng buộc nội dung và tổng tiền theo cùng định nghĩa gồm phí; thay đổi vượt phạm vi không dùng lại phê duyệt cũ.
- [ ] Giữ đúng biến thể và nguồn hàng; bản phê duyệt không thay kiểm tra tồn cuối hoặc cho phép bán vượt lượng.
- [ ] Gửi lại cùng ý định không tạo đơn, giữ hoặc thu trùng; quyền xem kết quả vẫn được kiểm tra ở thời điểm truy cập.
- [ ] Hoàn từng phần dựa trên giá đã chốt, lượng và tiền đã/đang xử lý; hai mã yêu cầu không được dùng hai lần cùng một quyền lợi.
- [ ] Thu hồi đại diện không đổi chủ thể, xóa lịch sử hay bỏ nghĩa vụ đang mở; đầu mối mới và điều kiện kết thúc được xác định.
- [ ] Tách quyền tạo/duyệt hoàn khỏi kết quả hoàn; đích hoàn, ngân sách và lượt ưu đãi không tự thay đổi ngoài chính sách.

## 7. Ghi nhớ khi bàn giao phân tích

Bộ bàn giao tốt không dừng ở ba nhãn “cá nhân”, “doanh nghiệp” và “mua hộ”. Với một yêu cầu cụ thể, phải tìm được chủ thể mua, người đang hành động, căn cứ quyền, điều kiện giá và phần lượng bị ảnh hưởng. Một quan hệ đại diện chỉ có ý nghĩa khi quyền và hiệu lực của nó kiểm chứng được tại thời điểm cần ra quyết định.

Ở điểm chốt, cần nối quyền mua với giá/ưu đãi, bản phê duyệt, lượng giữ và khoản tiền đúng phạm vi. Sau chốt, giữ lịch sử đó để giải thích giao thiếu, thay đổi người đại diện và trả một phần. Không đổi chủ thể hoặc viết lại giá đã chốt chỉ vì người dùng chuyển tài khoản; không để thu hồi quyền truy cập làm mất nghĩa vụ đang mở với chủ thể mua.

Phân tích hoàn tiền phải đủ chính xác để trả lời: hoàn cho phần lượng nào, tối đa bao nhiêu, khoản nào đang chờ và khoản nào đã xong. Vai trò người đặt, người trả và người nhận hỗ trợ xác định quyền, nhưng không vai trò nào tự thay thế bằng chứng hàng đã giao, tiền đã thu hoặc tiền đã hoàn.

## Tài liệu tham khảo

1. [Shopify Help Center — Creating and managing B2B company contacts using customers](https://help.shopify.com/en/manual/b2b/companies-and-customers/adding-customers). Tra cứu liên kết người mua với địa điểm doanh nghiệp, quyền đặt/xem lịch sử và thu hồi quyền. Dùng như ví dụ nền tảng để đặt câu hỏi phân quyền, không lấy các vai trò của Shopify làm chính sách mặc định của mọi cửa hàng.
2. [commercetools — Business Units and Associates overview](https://docs.commercetools.com/api/business-units-and-associates-overview). Đối chiếu cách tách tổ chức mua với người đại diện, vai trò/quyền và quy tắc phê duyệt đơn. Hỗ trợ rà phạm vi quyền theo chủ thể và nội dung mua thay vì chỉ một nhãn khách hàng.
3. [Stripe — Refund and cancel payments](https://docs.stripe.com/refunds). Tra cứu hoàn từng phần, giới hạn tổng hoàn, kết quả đang chờ/thất bại và đích hoàn về phương thức thu gốc. Đây là quy tắc của Stripe để tham khảo thiết kế thanh toán; không thay cho việc xác minh phương thức thực tế của cửa hàng.
