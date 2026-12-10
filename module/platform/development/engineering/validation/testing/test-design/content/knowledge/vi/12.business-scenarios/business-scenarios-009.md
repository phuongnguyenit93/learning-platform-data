# Tránh chỉ bao phủ đường đi thành công từ đầu đến cuối

## Mục tiêu

Một hành trình end-to-end thành công cho thấy các thành phần có thể phối hợp để người dùng đạt mục tiêu trong điều kiện thuận lợi. Tuy nhiên, sản phẩm còn phải xử lý khi người dùng đổi lựa chọn, dữ liệu không hợp lệ, quyền không đủ, trạng thái thay đổi giữa chừng, dependency gián đoạn, phản hồi đến trễ hoặc một phần giao dịch đã hoàn tất trước khi lỗi xảy ra. Nếu bộ kiểm thử chỉ có một đường đi thành công từ đầu đến cuối, nhóm có thể bỏ sót những tình huống gây thiệt hại lớn trong sử dụng thực tế.

Trong phạm vi `VALIDATION_TESTING_TEST_DESIGN`, thiết kế test từ kịch bản nghiệp vụ cần bao phủ các hành vi có ý nghĩa trong suốt vòng đời của một mục tiêu người dùng. Điều đó bao gồm luồng chính, lựa chọn thay thế, nhánh từ chối, gián đoạn, xử lý một phần, thử lại, phục hồi và các trạng thái sau thao tác. Mỗi scenario cần có điều kiện, hành động, kết quả mong đợi và liên kết với yêu cầu hoặc rủi ro nguồn.

Bài học này tập trung vào cách phát hiện khoảng trống khi chỉ kiểm thử happy path, xây dựng danh mục scenario từ các điểm quyết định và điểm lỗi, chọn các đường đi ngoài luồng chính theo rủi ro, kiểm tra tính toàn vẹn khi hành trình bị gián đoạn và duy trì độ bao phủ có thể giải thích được mà không tạo ra hàng loạt tổ hợp không có giá trị.

## 1. Happy path chỉ là một phần của hành vi sản phẩm

Happy path là đường đi mà các điều kiện thuận lợi đều được đáp ứng: người dùng có quyền, dữ liệu hợp lệ, tài nguyên sẵn có, dependency phản hồi đúng hạn và mọi bước hoàn tất như dự kiến. Đây là kịch bản nền tảng cần có vì nó xác nhận mục tiêu nghiệp vụ có thể đạt được.

Nhưng một use case hoặc hành trình sử dụng thường có nhiều nhánh hơn. Người dùng có thể hủy, quay lại, đổi lựa chọn, gửi lại yêu cầu hoặc rời khỏi quy trình. Hệ thống có thể từ chối, chờ xử lý, mất kết nối, nhận sự kiện trùng hoặc chỉ hoàn tất một phần. Những nhánh này là một phần của hành vi được yêu cầu, không phải các trường hợp phụ tùy ý.

Ví dụ, hành trình mua hàng thành công có thể là:

1. Khách hàng chọn sản phẩm.
2. Thêm sản phẩm vào giỏ.
3. Nhập địa chỉ giao hàng.
4. Chọn phương thức vận chuyển.
5. Thanh toán thành công.
6. Đơn hàng được tạo và xác nhận.
7. Khách hàng xem trạng thái giao hàng.

Đường đi này chưa trả lời được các câu hỏi quan trọng:

- Điều gì xảy ra nếu sản phẩm hết hàng sau khi được thêm vào giỏ?
- Khách hàng thay đổi địa chỉ thì phí và khả năng giao hàng có được tính lại không?
- Người dùng không có quyền truy cập một đơn hàng sẽ nhận phản hồi nào?
- Nếu nhà cung cấp thanh toán đã xử lý giao dịch nhưng phản hồi bị mất, hệ thống có tạo giao dịch thứ hai khi thử lại không?
- Nếu đơn được tạo nhưng dịch vụ thông báo tạm thời không hoạt động, trạng thái đơn có bị đảo ngược không?
- Nếu khách hàng rời trang giữa lúc xử lý, có thể xem lại kết quả mà không tạo đơn trùng không?
- Nếu trạng thái vận chuyển đến sai thứ tự, hệ thống có quay về trạng thái cũ không?

Một bộ test chỉ xác minh đường đi thành công không thể trả lời các câu hỏi này.

### 1.1. Phân biệt hành trình hoàn tất và hành vi có thể xảy ra

Một hành trình hoàn tất là một chuỗi sự kiện dẫn đến mục tiêu. Kịch bản nghiệp vụ cần xem xét cả những điểm mà chuỗi có thể rẽ nhánh hoặc dừng lại.

| Nhóm tình huống | Ví dụ | Điều cần xác minh |
|---|---|---|
| Thành công | Tất cả điều kiện đạt | Mục tiêu và hậu điều kiện thành công |
| Lựa chọn thay thế | Đổi địa chỉ hoặc phương thức thanh toán | Quy tắc mới được áp dụng đúng |
| Từ chối nghiệp vụ | Không đủ tồn kho hoặc không đủ quyền | Phản hồi đúng và dữ liệu được bảo vệ |
| Gián đoạn | Mất kết nối, timeout hoặc đóng ứng dụng | Trạng thái được giữ và kết quả có thể xác định lại |
| Thất bại một phần | Thanh toán thành công nhưng bước thông báo lỗi | Trạng thái nghiệp vụ và tác động phụ được xử lý đúng |
| Thử lại hoặc gửi trùng | Người dùng bấm xác nhận nhiều lần | Không tạo tác động nghiệp vụ ngoài quy tắc |
| Phục hồi | Dependency hoạt động trở lại | Hệ thống tiếp tục hoặc đối soát đúng |
| Đồng thời | Hai người tranh chấp tài nguyên cuối cùng | Bất biến và tính nhất quán được duy trì |

### 1.2. Không phải mọi nhánh đều là lỗi

Một luồng thay thế có thể là cách hoàn tất hợp lệ, chẳng hạn khách hàng chọn thanh toán khi nhận hàng thay vì thẻ. Một luồng từ chối có thể là hành vi đúng, chẳng hạn hệ thống không cho hủy đơn đã bàn giao cho đơn vị vận chuyển. Một tình huống timeout có thể dẫn đến trạng thái chưa xác định thay vì thất bại hoàn toàn.

Khi thiết kế test, hãy phân loại theo kết quả nghiệp vụ và quy tắc, không chỉ theo việc nó khác happy path. Expected result cần nêu hệ thống phải làm gì trong nhánh đó.

## 2. Lập bản đồ các điểm có thể rẽ nhánh hoặc gián đoạn

Để tránh chỉ kiểm thử đường đi thành công, hãy đọc use case hoặc journey và đánh dấu những điểm có thể làm thay đổi hành vi.

### 2.1. Điểm quyết định

Điểm quyết định xuất hiện khi hệ thống đánh giá điều kiện và chọn một hành động. Ví dụ:

- Người dùng có quyền thực hiện thao tác không?
- Dữ liệu có hợp lệ không?
- Tài nguyên có còn khả dụng không?
- Giao dịch có được xác nhận không?
- Đối tượng có đang ở trạng thái cho phép thao tác không?
- Thời hạn hoặc giới hạn sử dụng đã đạt chưa?

Với mỗi điểm quyết định, xác định các kết quả có thể xảy ra, chẳng hạn chấp nhận, từ chối, yêu cầu bổ sung, chờ hoặc chuyển cấp xử lý. Nếu một điều kiện có nhiều giá trị, phân lớp hoặc dùng bảng quyết định để chọn dữ liệu đại diện.

### 2.2. Điểm bàn giao giữa các thành phần

Mỗi lần SUT gửi yêu cầu đến dependency hoặc chuyển dữ liệu sang hệ thống khác đều có thể phát sinh lỗi. Ghi lại:

- Dữ liệu được gửi và điều kiện gửi.
- Phản hồi thành công và phản hồi nghiệp vụ từ chối.
- Lỗi kỹ thuật, timeout hoặc phản hồi sai hợp đồng.
- Trạng thái SUT trước và sau lời gọi.
- Tác động đã xảy ra ở dependency dù SUT chưa nhận được phản hồi.
- Cách xác định kết quả và phục hồi.

Điểm bàn giao đặc biệt quan trọng với thanh toán, tồn kho, định danh, thông báo và vận chuyển vì các thành phần có thể có trạng thái và thời gian xử lý riêng.

### 2.3. Điểm người dùng có thể thay đổi ý định

Người dùng có thể quay lại, sửa dữ liệu, đổi lựa chọn, hủy hoặc rời khỏi quy trình. Cần xem xét:

- Thay đổi có được phép ở trạng thái hiện tại không?
- Dữ liệu cũ có được thay thế hoặc giữ lại không?
- Tính toán liên quan có được cập nhật không?
- Tác động trước đó có cần hoàn tác không?
- Khi quay lại, hệ thống hiển thị trạng thái nào?

Ví dụ, đổi địa chỉ giao hàng trước khi xác nhận đơn có thể yêu cầu tính lại phí. Đổi địa chỉ sau khi đơn đã bàn giao có thể bị từ chối hoặc phải tạo yêu cầu thay đổi riêng. Hai thời điểm tạo ra hai hành vi khác nhau.

### 2.4. Điểm phụ thuộc thời gian hoặc trạng thái

Một hành động có thể hợp lệ lúc này nhưng không hợp lệ sau đó. Ví dụ, mã ưu đãi hết hạn, phiên đăng nhập hết hiệu lực, chỗ ngồi vừa được đặt hoặc đơn hàng chuyển sang trạng thái không cho phép hủy.

Ghi rõ thời điểm quyết định, múi giờ, trạng thái ban đầu và sự kiện có thể xảy ra xen giữa. Nếu có tranh chấp đồng thời, xác định bất biến cần giữ và kết quả tổng hợp cần quan sát.

### 2.5. Sơ đồ luồng có nhánh

Sơ đồ sau minh họa một hành trình đặt hàng và một số điểm rẽ nhánh quan trọng:

```mermaid
flowchart TD
    A[Khách hàng xác nhận giỏ hàng] --> B{Giỏ hàng hợp lệ và còn tồn?}
    B -->|Không| C[Thông báo mặt hàng hoặc số lượng không hợp lệ]
    C --> D[Khách hàng cập nhật giỏ]
    D --> A
    B -->|Có| E[Chọn địa chỉ và phương thức giao]
    E --> F{Địa chỉ được phục vụ?}
    F -->|Không| G[Thông báo và cho phép chọn địa chỉ khác]
    G --> E
    F -->|Có| H[Gửi yêu cầu thanh toán]
    H --> I{Có kết quả xác định?}
    I -->|Thành công| J[Tạo hoặc xác nhận đơn]
    I -->|Từ chối| K[Hiển thị từ chối và cho phép xử lý tiếp]
    I -->|Timeout| L[Đánh dấu đang xác minh]
    L --> M[Tra cứu hoặc đối soát]
    M --> N{Kết quả cuối}
    N -->|Đã thanh toán| J
    N -->|Chưa thanh toán| K
    J --> O[Phát yêu cầu thông báo]
    O --> P{Thông báo được tiếp nhận?}
    P -->|Có| Q[Hoàn tất hành trình]
    P -->|Không| R[Ghi nhận và xử lý gửi lại theo chính sách]
    R --> Q
```

Sơ đồ là khung phân tích, không phải hợp đồng cho mọi sản phẩm. Trạng thái, hành động bù trừ và chính sách thử lại phải được xác nhận từ yêu cầu thực tế.

## 3. Xây dựng danh mục scenario vượt happy path

Một danh mục scenario nên được tạo từ các điểm quyết định, luồng thay thế, ngoại lệ và điểm gián đoạn. Mục tiêu là bảo đảm mỗi hành vi quan trọng đều có tình huống kiểm chứng phù hợp.

### 3.1. Nhóm scenario theo loại biến thể

| Nhóm | Câu hỏi gợi ý | Ví dụ scenario |
|---|---|---|
| Dữ liệu không hợp lệ | Thiếu, sai kiểu, vượt giới hạn hoặc không nhất quán thì sao? | Giỏ có số lượng bằng 0 |
| Điều kiện nghiệp vụ không đạt | Quy tắc nào làm thao tác bị từ chối? | Đơn chưa đạt ngưỡng ưu đãi |
| Quyền truy cập | Vai trò hoặc chủ sở hữu nào được phép? | Người dùng xem đơn của tài khoản khác |
| Trạng thái không phù hợp | Hành động có hợp lệ ở trạng thái hiện tại không? | Hủy đơn đã bàn giao vận chuyển |
| Lựa chọn thay thế | Người dùng có thể chọn đường hợp lệ khác không? | Đổi phương thức giao hàng |
| Dependency lỗi | Thành phần phụ trợ trả lỗi hoặc không phản hồi thì sao? | Dịch vụ thanh toán timeout |
| Thất bại một phần | Một bước đã hoàn tất, bước sau thất bại thì sao? | Đơn đã tạo nhưng gửi thông báo lỗi |
| Thử lại và trùng lặp | Cùng thao tác được gửi lại thì sao? | Gửi lại yêu cầu tạo đơn sau khi mất phản hồi |
| Đồng thời | Nhiều tác nhân cùng thay đổi tài nguyên thì sao? | Hai khách hàng mua đơn vị tồn cuối cùng |
| Khôi phục | Hệ thống tiếp tục hoặc đối soát sau gián đoạn thế nào? | Dependency hoạt động lại và trạng thái được đồng bộ |
| Biên thời gian và số lượng | Hành vi đổi tại ngưỡng nào? | Xác nhận ngay tại thời điểm hết hạn mã |
| Kênh và phiên | Chuyển thiết bị, hết phiên hoặc mở nhiều tab thì sao? | Giỏ hàng được cập nhật trên hai thiết bị |

### 3.2. Tạo scenario cho từng bước của luồng chính

Với mỗi bước trong luồng chính, đặt câu hỏi “nếu bước này không thể hoàn tất thì sao?” và “nếu kết quả đã xảy ra nhưng người gọi không biết thì sao?”.

Ví dụ với bước “gửi yêu cầu thanh toán”:

- Nhà cung cấp từ chối thanh toán.
- Nhà cung cấp không phản hồi trước timeout.
- Nhà cung cấp đã ghi nhận thanh toán nhưng phản hồi bị mất.
- Phản hồi đến hai lần.
- Callback đến trước khi phản hồi đồng bộ.
- Callback sai chữ ký hoặc không khớp mã giao dịch.
- Người dùng gửi lại cùng yêu cầu.
- Người dùng mở một phiên khác và gửi yêu cầu tương tự.

Không phải sản phẩm nào cũng hỗ trợ tất cả trường hợp này. Dùng hợp đồng tích hợp và kiến trúc để xác định tình huống có thể xảy ra và expected behavior.

### 3.3. Kiểm tra trước, trong và sau hành động

Một scenario có thể được phân tích theo ba thời điểm:

- **Trước hành động:** tiền điều kiện, quyền, dữ liệu, trạng thái và giới hạn.
- **Trong hành động:** thứ tự gọi, phản hồi, timeout, cạnh tranh và gián đoạn.
- **Sau hành động:** trạng thái cuối, tác động phụ, dữ liệu giữ nguyên, khả năng thử lại và khả năng truy vết.

Chỉ kiểm tra màn hình cuối có thể bỏ sót lỗi xảy ra giữa các bước. Khi nghiệp vụ có tác động quan trọng, xác minh cả trạng thái trung gian hoặc bằng chứng phù hợp nếu yêu cầu cần.

## 4. Bao phủ luồng thay thế và nhánh từ chối

### 4.1. Luồng thay thế vẫn có thể đạt mục tiêu

Ví dụ, khách hàng có thể chọn thanh toán bằng ví điện tử hoặc thẻ. Cả hai đều có thể dẫn đến đơn đã xác nhận nhưng sử dụng hợp đồng và điểm tích hợp khác nhau.

Test scenario cần xác minh:

- Phương thức được chọn được lưu đúng.
- Hệ thống gọi đúng dependency hoặc đường xử lý.
- Phí và điều kiện thanh toán được áp dụng đúng.
- Trạng thái cuối tuân theo hợp đồng của phương thức.
- Các tác động không thuộc phương thức đã chọn không xuất hiện.

Nếu hai lựa chọn có cùng logic nghiệp vụ nhưng khác giao thức, có thể dùng chung scenario dữ liệu và triển khai test ở tầng hợp đồng hoặc tích hợp riêng.

### 4.2. Nhánh từ chối cần kiểm tra cả điều không xảy ra

Khi một yêu cầu bị từ chối, expected result không chỉ là mã lỗi hoặc thông báo. Hãy xác minh trạng thái và tác động không được tạo.

Ví dụ, khách hàng không có quyền hủy đơn:

- Hệ thống từ chối thao tác theo hợp đồng.
- Trạng thái đơn giữ nguyên.
- Không phát sự kiện hủy.
- Không phát sinh hoàn tiền.
- Không gửi thông báo hủy cho khách hàng hoặc đối tác.
- Không tiết lộ dữ liệu không thuộc quyền truy cập.

Các assertion này cùng kiểm tra quyết định từ chối và tính toàn vẹn dữ liệu. Nếu một tác động phụ có chính sách riêng, liên kết với quy tắc nguồn tương ứng.

### 4.3. Nhiều điều kiện cùng không đạt

Kiểm tra từng nguyên nhân riêng lẻ chưa đủ nếu hệ thống có thứ tự ưu tiên. Ví dụ, đơn vừa thiếu tồn kho vừa không có quyền đặt. Nếu sản phẩm phải từ chối vì quyền trước khi tiết lộ thông tin tồn kho, cần scenario có cả hai điều kiện sai để xác minh thứ tự.

Dùng bảng quyết định để liệt kê các tổ hợp và kết quả. Chỉ gộp các tổ hợp bằng giá trị “không quan tâm” khi kết quả quan sát thực sự giống nhau và không có yêu cầu kiểm tra riêng từng điều kiện.

## 5. Kiểm thử gián đoạn và thất bại một phần

Hành trình nhiều bước có thể thất bại sau khi một số tác động đã xảy ra. Đây là nhóm scenario thường bị bỏ sót nếu chỉ kiểm tra đầu vào sai và đầu ra thành công.

### 5.1. Xác định ranh giới tác động

Với mỗi bước có ghi dữ liệu hoặc gọi dependency, xác định:

- Tác động nào đã hoàn tất trước khi bước tiếp theo bắt đầu?
- Có thể hoàn tác tác động đó không?
- Nếu không thể hoàn tác, có quy trình bù trừ không?
- Trạng thái trung gian nào được phép tồn tại?
- Người dùng có thể biết kết quả cuối bằng cách nào?

Ví dụ, dịch vụ thanh toán xác nhận giao dịch nhưng việc tạo đơn trong hệ thống nội bộ thất bại. Hệ thống cần một cách xử lý đã được thiết kế, chẳng hạn thử lại tạo đơn an toàn hoặc thực hiện hoàn tiền/đối soát. Không tự giả định cơ chế bù trừ; expected result phải theo quy tắc và kiến trúc đã được phê duyệt.

### 5.2. Phân biệt thất bại trước và sau khi dependency thực hiện tác động

Hai tình huống timeout có ý nghĩa khác nhau:

1. Yêu cầu không đến được dependency; không có tác động nghiệp vụ ở phía dependency.
2. Dependency đã thực hiện tác động nhưng phản hồi bị mất; SUT chưa biết kết quả.

Nếu chỉ dùng một mock luôn trả timeout, nhóm có thể chỉ kiểm tra tình huống thứ nhất và bỏ sót rủi ro giao dịch đã hoàn tất nhưng không được ghi nhận. Hãy mô phỏng cả hai trường hợp khi hợp đồng và hệ thống hỗ trợ.

### 5.3. Kiểm tra điểm phục hồi

Sau gián đoạn, hệ thống có thể:

- Tiếp tục từ bước chưa hoàn tất.
- Tra cứu kết quả trước khi thử lại.
- Phát lại sự kiện theo cơ chế an toàn.
- Thực hiện thao tác bù trừ.
- Chuyển sang trạng thái cần xử lý thủ công.

Test case phải xác định trạng thái cuối và điều kiện hoàn tất. Không kết luận phục hồi thành công chỉ vì dependency đã hoạt động trở lại; cần xác minh dữ liệu và tác động nghiệp vụ đã hội tụ theo yêu cầu.

### 5.4. Ví dụ test thất bại một phần

**TC-ORDER-INT-04 — Thanh toán đã xác nhận nhưng bước tạo đơn bị gián đoạn**

- **Mục tiêu:** Xác minh hệ thống xử lý nhất quán khi nhà cung cấp đã xác nhận thanh toán nhưng dịch vụ tạo đơn chưa hoàn tất.
- **Tiền điều kiện:** Giỏ hợp lệ; yêu cầu thanh toán có mã tương quan; môi trường có thể mô phỏng thanh toán đã thành công và lỗi ở bước lưu đơn.
- **Hành động:** Gửi yêu cầu xác nhận đơn; cho nhà cung cấp trả kết quả thành công; làm gián đoạn bước ghi nhận đơn nội bộ.
- **Kết quả kỳ vọng:** Hệ thống ghi nhận trạng thái chưa hoàn tất hoặc quy trình phục hồi theo thiết kế; không thu tiền lần hai; không hiển thị đơn hoàn tất khi chưa có bản ghi hợp lệ.
- **Assertion:** Giao dịch thanh toán chỉ có một mã; trạng thái thanh toán và trạng thái đơn được liên kết; cơ chế thử lại hoặc bù trừ được kích hoạt theo hợp đồng; sau phục hồi không tạo đơn trùng.
- **Bằng chứng:** Mã giao dịch, mã tương quan, trạng thái thanh toán, trạng thái đơn và lịch sử xử lý phục hồi.

Nếu sản phẩm có quy trình khác, chẳng hạn giữ đơn trước rồi mới thu tiền, hãy thay thứ tự và kỳ vọng theo luồng thực tế.

## 6. Thử lại, gửi trùng và thao tác lặp

Người dùng có thể bấm nút nhiều lần, trình duyệt có thể gửi lại request, proxy có thể retry hoặc hệ thống có thể phát lại thông điệp. Một hành trình chỉ kiểm tra một lần gửi không xác minh được tính an toàn của các tình huống lặp.

### 6.1. Phân biệt retry và thao tác mới

- **Retry:** gửi lại cùng một yêu cầu vì chưa nhận được kết quả hoặc gặp lỗi tạm thời.
- **Thao tác mới:** người dùng chủ động tạo một yêu cầu nghiệp vụ khác.
- **Duplicate delivery:** cùng một thông điệp được giao nhiều lần.
- **Concurrent request:** nhiều yêu cầu tương tự được xử lý đồng thời.

Các trường hợp có thể có kết quả khác nhau. Khóa idempotency có thể áp dụng cho retry cùng yêu cầu nhưng không nhất thiết gộp hai thao tác mới có chủ đích.

### 6.2. Xác định khóa và phạm vi idempotency

Trước khi viết test, xác nhận:

- Khóa do ai tạo và được truyền qua thành phần nào?
- Khóa có phạm vi theo người dùng, đơn hàng, loại thao tác hay toàn hệ thống?
- Thời gian hiệu lực của khóa là bao lâu?
- Cùng khóa nhưng payload khác nhau được xử lý thế nào?
- Khi yêu cầu đầu đã thành công nhưng phản hồi bị mất, lần gửi lại trả kết quả nào?

Nếu các điểm này chưa có trong hợp đồng, ghi thành câu hỏi. Không tự đặt thời hạn hoặc quy tắc duy nhất cho khóa.

### 6.3. Scenario gửi lặp

| Scenario | Tình huống | Kết quả cần xác minh |
|---|---|---|
| Retry trước khi dependency nhận yêu cầu | Lần đầu thất bại trước khi có tác động | Lần sau được xử lý theo chính sách thử lại |
| Retry sau khi dependency đã hoàn tất | Phản hồi đầu bị mất | Không tạo tác động nghiệp vụ trùng theo hợp đồng |
| Cùng khóa, payload giống nhau | Gửi lại đúng nội dung | Trả kết quả nhất quán hoặc phản hồi đã xử lý |
| Cùng khóa, payload khác nhau | Thay đổi dữ liệu nhưng giữ khóa | Từ chối hoặc xử lý theo hợp đồng khóa |
| Khác khóa, cùng mục tiêu nghiệp vụ | Hai yêu cầu mới cùng đặt một tài nguyên | Áp dụng quy tắc duy nhất, tồn kho hoặc tranh chấp |
| Thông điệp được giao nhiều lần | Consumer nhận cùng event lặp | Không lặp tác động không được phép |

### 6.4. Assertion cho thao tác lặp

Không chỉ kiểm tra phản hồi lần gửi lại. Xác minh số lượng tác động cuối cùng, ví dụ số đơn, số giao dịch, số lượng giữ, số thông báo hoặc số sự kiện đã xử lý theo hợp đồng. Với hệ thống bất đồng bộ, xác định điều kiện quan sát sau khi xử lý hoàn tất.

## 7. Quyền truy cập, dữ liệu và trạng thái trong hành trình

Hành trình thành công của một người dùng không chứng minh hành trình đó an toàn với mọi người dùng. Cần kiểm tra quyền và dữ liệu ở các điểm mà đối tượng được đọc, sửa, chia sẻ hoặc xuất.

### 7.1. Thay đổi vai trò hoặc phạm vi truy cập

Scenario nên xem xét:

- Người dùng chưa đăng nhập.
- Người dùng đã đăng nhập nhưng không có quyền.
- Người dùng có quyền với đối tượng của mình.
- Người dùng thuộc tổ chức khác.
- Quyền bị thu hồi giữa hai bước của hành trình.
- Phiên đăng nhập hết hạn khi thao tác đang diễn ra.

Khi quyền thay đổi giữa hành trình, xác định hệ thống kiểm tra lại quyền ở thời điểm nào. Không mặc định quyền được kiểm tra một lần lúc đăng nhập nếu yêu cầu quy định kiểm tra tại từng thao tác.

### 7.2. Dữ liệu cần được giữ nguyên hoặc cập nhật

Khi một bước bị từ chối, xác định dữ liệu nào không được thay đổi. Khi một bước thành công, xác định trường nào được cập nhật và trường nào phải giữ nguyên.

Ví dụ, khi hủy đơn không hợp lệ:

- Trạng thái đơn giữ nguyên.
- Giao dịch thanh toán không bị thay đổi ngoài quy tắc.
- Không phát sự kiện hủy.
- Không tạo yêu cầu hoàn tiền.

Khi cập nhật địa chỉ thành công trước khi xác nhận:

- Địa chỉ mới được lưu.
- Phí giao hàng được tính lại.
- Tổng tiền được cập nhật.
- Các dòng sản phẩm không bị thay đổi nếu quy tắc không yêu cầu.

### 7.3. Kiểm tra ranh giới giữa người dùng và dữ liệu

Thêm scenario truy cập đối tượng bằng mã định danh hợp lệ nhưng thuộc người dùng khác. Điều này kiểm tra quyền ở phía máy chủ thay vì chỉ kiểm tra giao diện có ẩn nút hay không. Nếu sản phẩm có chia sẻ hoặc vai trò quản trị, dùng các quan hệ quyền đã được phê duyệt.

## 8. Trạng thái, thời gian và tính đồng thời

Hành trình nghiệp vụ thường kéo dài qua nhiều thời điểm. Trạng thái có thể thay đổi do người dùng, hệ thống hoặc dependency khác. Vì vậy, cần kiểm tra những hành động xảy ra trước, trong và sau khi trạng thái thay đổi.

### 8.1. Kiểm tra hành động tại trạng thái khác nhau

Ví dụ, yêu cầu hủy đơn có thể hợp lệ khi đơn đang `PENDING`, nhưng bị từ chối khi đơn đã `SHIPPED`. Cùng một hành động cần test ở các trạng thái liên quan.

| Trạng thái trước | Hành động | Kết quả minh họa |
|---|---|---|
| `PENDING` | Hủy đơn | Chấp nhận nếu quy tắc cho phép |
| `CONFIRMED` | Hủy đơn | Có thể chấp nhận hoặc yêu cầu quy trình riêng, tùy chính sách |
| `SHIPPED` | Hủy đơn | Từ chối hoặc chuyển sang quy trình trả hàng |
| `CANCELLED` | Hủy lần nữa | Trả kết quả idempotent hoặc từ chối theo hợp đồng |

Không tự suy ra hành vi từ tên trạng thái. Mỗi chuyển trạng thái phải dựa trên mô hình đã được xác nhận.

### 8.2. Kiểm tra thời điểm biên

Với mã ưu đãi, phiên hoặc hạn xử lý, cần xác định:

- Ngay trước thời điểm hết hạn.
- Đúng thời điểm hết hạn.
- Ngay sau thời điểm hết hạn.
- Thời điểm hệ thống nhận yêu cầu hay thời điểm xử lý hoàn tất được dùng để quyết định.
- Múi giờ và độ chính xác của đồng hồ.

Đây là nơi kết hợp kiểm thử kịch bản với Boundary Value Analysis. Cần dùng đồng hồ có thể kiểm soát khi hệ thống hỗ trợ để kết quả tái lập.

### 8.3. Kiểm tra thao tác đồng thời

Ví dụ, hai khách hàng cùng mua đơn vị tồn kho cuối cùng. Kết quả tổng hợp phải tuân thủ bất biến: nếu hệ thống không cho phép vượt tồn, tối đa một yêu cầu được xác nhận. Không nhất thiết phải quy định khách hàng nào thắng nếu hợp đồng không nêu thứ tự ưu tiên.

Test case cần xác định dữ liệu ban đầu, cách đồng bộ yêu cầu, số lượng tác nhân và bằng chứng về trạng thái cuối. Cũng cần kiểm tra việc một yêu cầu thất bại không làm thay đổi số lượng của yêu cầu thành công ngoài quy tắc.

## 9. Phục hồi và tiếp tục hành trình

Một hệ thống đáng tin cậy cần có cách xử lý khi hành trình bị gián đoạn. Tùy nghiệp vụ, người dùng có thể tiếp tục, bắt đầu lại, tra cứu trạng thái hoặc cần hỗ trợ.

### 9.1. Tiếp tục từ trạng thái đã lưu

Ví dụ, khách hàng đóng ứng dụng sau khi tạo đơn nhưng trước khi xem xác nhận. Khi đăng nhập lại, hệ thống cần cho phép tìm đơn đã tạo theo quyền và hiển thị trạng thái đúng. Không được tạo đơn mới chỉ vì người dùng quay lại trang xác nhận.

### 9.2. Hủy hoặc hoàn tác

Nếu người dùng hủy một quy trình đang diễn ra, xác định bước nào có thể hủy và tác động nào cần hoàn tác. Với thao tác không thể đảo ngược, có thể cần quy trình bù trừ thay vì xóa dấu vết.

### 9.3. Đối soát trạng thái

Khi hai hệ thống có trạng thái khác nhau, xác định nguồn nào có thẩm quyền và cách giải quyết sai lệch. Test cần kiểm tra trạng thái cuối sau đối soát và bảo đảm không tạo tác động lặp.

### 9.4. Phục hồi sau khi dependency hoạt động trở lại

Kiểm tra việc xử lý hàng đợi tồn, phát lại sự kiện, thử lại thông điệp lỗi hoặc chuyển sang xử lý thủ công theo chính sách. Cần xác minh cả số lượng thông điệp và tác động nghiệp vụ để phát hiện mất hoặc nhân đôi dữ liệu.

## 10. Ví dụ danh mục scenario cho hành trình đặt hàng

Giả sử sản phẩm hỗ trợ khách hàng đặt hàng, thanh toán và theo dõi giao hàng. Các quy tắc cụ thể về thanh toán, tồn kho, hủy và thông báo cần lấy từ tài liệu đã phê duyệt. Bảng sau minh họa cách xây dựng danh mục vượt happy path.

| ID | Nhóm | Tình huống | Kết quả chính cần xác minh | Ưu tiên tham khảo |
|---|---|---|---|---|
| ORD-01 | Happy path | Giỏ hợp lệ, thanh toán thành công | Đơn được tạo một lần, trạng thái và tổng tiền đúng | Cao |
| ORD-02 | Thay thế | Đổi địa chỉ trước xác nhận | Phí và phạm vi giao hàng được tính lại | Cao |
| ORD-03 | Từ chối | Số lượng vượt tồn | Không xác nhận vượt tồn; dữ liệu giữ đúng | Rất cao |
| ORD-04 | Từ chối | Người dùng không có quyền xem đơn | Từ chối và không lộ dữ liệu | Rất cao |
| ORD-05 | Dependency | Thanh toán bị từ chối | Đơn không bị đánh dấu đã thanh toán | Rất cao |
| ORD-06 | Gián đoạn | Timeout trước khi nhà cung cấp xử lý | Trạng thái và retry theo hợp đồng | Cao |
| ORD-07 | Gián đoạn | Nhà cung cấp đã thu tiền nhưng phản hồi bị mất | Không phát sinh lần thu tiền thứ hai hoặc giao dịch trùng | Rất cao |
| ORD-08 | Thất bại một phần | Thanh toán thành công, lưu đơn thất bại | Phục hồi hoặc bù trừ đúng; không mất dấu giao dịch | Rất cao |
| ORD-09 | Thử lại | Cùng yêu cầu được gửi lại | Không tạo đơn hoặc giao dịch trùng theo hợp đồng | Rất cao |
| ORD-10 | Đồng thời | Hai người mua đơn vị tồn cuối cùng | Bất biến tồn kho được giữ | Rất cao |
| ORD-11 | Trạng thái | Hủy đơn sau khi đã giao cho vận chuyển | Xử lý theo trạng thái và chính sách | Cao |
| ORD-12 | Phục hồi | Ứng dụng đóng sau khi đơn đã tạo | Người dùng tra cứu lại được đơn, không tạo mới | Cao |
| ORD-13 | Thông báo | Dịch vụ thông báo tạm thời lỗi | Đơn vẫn giữ trạng thái nghiệp vụ đúng; thông báo xử lý theo chính sách | Trung bình đến cao |
| ORD-14 | Đồng bộ | Sự kiện vận chuyển đến trễ hoặc sai thứ tự | Trạng thái không lùi về trạng thái cũ ngoài quy tắc | Cao |
| ORD-15 | Biên | Xác nhận đơn tại thời điểm mã ưu đãi hết hạn | Quyết định dựa trên mốc thời gian đã quy định | Cao |

Danh mục này cho thấy một hành trình có nhiều loại scenario. Không phải mọi dòng đều phải chạy ở tầng end-to-end; một số có thể được xác minh ở API, component hoặc contract test. Mức ưu tiên là ví dụ và cần được đánh giá theo rủi ro của sản phẩm.

### 10.1. Chọn bộ smoke end-to-end

Một bộ smoke end-to-end có thể giữ một số hành trình đại diện:

- Một đơn hàng tiêu chuẩn được xác nhận thành công.
- Một trường hợp từ chối có tác động lớn, chẳng hạn không đủ quyền hoặc không đủ tồn.
- Một tình huống thanh toán chưa xác định có cơ chế tra cứu hoặc xử lý lại.
- Một hành trình tra cứu trạng thái sau khi quay lại ứng dụng.

Các nhánh chi tiết còn lại được kiểm tra ở tầng phù hợp. Smoke suite nhỏ không có nghĩa toàn bộ độ bao phủ chỉ gồm những kịch bản đó; cần báo cáo riêng phạm vi kiểm thử ở các tầng khác.

### 10.2. Một test case chi tiết cho retry sau timeout

**TC-ORD-07 — Không tạo giao dịch trùng khi phản hồi thanh toán bị mất**

- **Mục tiêu:** Xác minh hệ thống xử lý an toàn khi nhà cung cấp đã hoàn tất thanh toán nhưng SUT không nhận được phản hồi.
- **Nguồn:** Use case đặt hàng, quy tắc idempotency và hợp đồng thanh toán đang áp dụng.
- **Tiền điều kiện:** Giỏ hợp lệ; mã yêu cầu và khóa idempotency đã được tạo; môi trường mô phỏng có thể xác nhận giao dịch ở phía nhà cung cấp nhưng làm mất phản hồi về SUT.
- **Dữ liệu:** Một đơn có tổng tiền cố định; cùng mã yêu cầu và cùng khóa được dùng cho lần gửi lại.
- **Hành động:** Gửi yêu cầu thanh toán; cho nhà cung cấp ghi nhận thành công; chặn phản hồi; gửi lại cùng yêu cầu theo cơ chế của sản phẩm.
- **Kết quả kỳ vọng:** SUT tra cứu hoặc nhận lại kết quả đã xử lý theo hợp đồng; không phát sinh giao dịch thu tiền thứ hai; trạng thái đơn được cập nhật nhất quán sau khi xác định kết quả.
- **Assertion:** Số giao dịch thanh toán thành công tương ứng với yêu cầu chỉ là một; mã giao dịch được liên kết với đúng đơn; trạng thái cuối không mâu thuẫn; lần gửi lại không tạo đơn thứ hai.
- **Bằng chứng:** Mã tương quan, khóa idempotency đã được khử nhạy cảm, mã giao dịch, số bản ghi đơn và trạng thái cuối.
- **Điều kiện kết thúc:** Hệ thống đã xác định được kết quả thanh toán và hoàn tất hoặc ghi nhận quy trình phục hồi theo hợp đồng.

Test này mô phỏng tình huống khó mà happy path không thể bao phủ: tác động ở dependency đã xảy ra nhưng người gọi chưa biết kết quả.

## 11. Quản lý số lượng scenario và tránh tổ hợp vô hạn

Khi thêm mọi biến thể vào mọi bước, số scenario có thể tăng rất nhanh. Mục tiêu không phải kiểm thử mọi chuỗi có thể tưởng tượng mà là bao phủ các quy tắc, rủi ro và hành vi có ý nghĩa.

### 11.1. Chọn theo mục tiêu và nhánh quyết định

Mỗi scenario cần trả lời một câu hỏi kiểm thử cụ thể. Nếu hai scenario có cùng điều kiện, hành động, kết quả và không kiểm tra rủi ro khác nhau, có thể đang trùng lặp. Nếu một scenario kiểm tra nhiều nhánh không liên quan, hãy tách.

### 11.2. Dùng phân lớp và giá trị biên

Với đầu vào số hoặc chuỗi, chọn đại diện cho lớp hợp lệ và không hợp lệ, rồi bổ sung điểm biên nơi hành vi đổi. Không cần tạo scenario cho mọi giá trị.

### 11.3. Dùng bảng quyết định cho nhiều điều kiện

Khi kết quả phụ thuộc nhiều điều kiện, lập bảng quyết định để nhìn thấy tổ hợp và thứ tự ưu tiên. Gộp rule bằng `-` chỉ khi kết quả quan sát thực sự giống nhau. Ghi rõ tổ hợp khả thi, không khả thi và lý do loại.

### 11.4. Dùng pairwise có giới hạn

Pairwise có thể giảm số tổ hợp tham số khi tương tác chủ yếu ở cấp cặp. Tuy nhiên, nó không thay thế các tổ hợp ba hoặc nhiều điều kiện có rủi ro cao, các rule bắt buộc hay những trường hợp đã có lịch sử lỗi.

### 11.5. Chọn theo rủi ro

Ưu tiên các scenario có hậu quả nghiêm trọng, dễ xảy ra, khó phát hiện hoặc khó phục hồi. Những khu vực thường đáng chú ý gồm quyền truy cập, tiền, dữ liệu nhạy cảm, trạng thái giao dịch, tích hợp bên ngoài và thao tác đồng thời.

### 11.6. Phân bổ theo tầng kiểm thử

Không phải mọi biến thể cần chạy end-to-end. Kiểm tra quy tắc và dữ liệu ở unit/component/API; kiểm tra hợp đồng và xử lý lỗi ở integration; giữ end-to-end cho một số hành trình xuyên hệ thống có giá trị cao. Cách phân bổ này giúp tăng số nhánh có thể kiểm tra mà vẫn giữ bộ end-to-end đủ ổn định.

## 12. Đo và giải thích độ bao phủ scenario

Một báo cáo bao phủ cần nói rõ mẫu số là gì. “Đã chạy 90% test” không cho biết 10% còn lại là nhánh ít quan trọng hay một tình huống thanh toán rủi ro cao.

Có thể theo dõi riêng:

| Loại bao phủ | Câu hỏi |
|---|---|
| Luồng chính | Các mục tiêu thành công cốt lõi đã được kiểm tra chưa? |
| Luồng thay thế | Các lựa chọn hợp lệ có ảnh hưởng đến kết quả đã được kiểm tra chưa? |
| Ngoại lệ và từ chối | Các điều kiện không đạt quan trọng đã có scenario chưa? |
| Điểm quyết định | Các nhánh của bảng quyết định đã được đại diện chưa? |
| Trạng thái | Các chuyển trạng thái quan trọng và hành động không hợp lệ đã được kiểm tra chưa? |
| Gián đoạn và phục hồi | Các điểm lỗi, retry và xử lý một phần đã được kiểm tra chưa? |
| Rủi ro | Rủi ro cao đã có test và bằng chứng phù hợp chưa? |
| Journey xuyên kênh | Dữ liệu và trạng thái có được duy trì qua các điểm chạm không? |

### 12.1. Bao phủ đường đi không đồng nghĩa bao phủ quy tắc

Một use case có vòng lặp hoặc nhiều nhánh có thể tạo ra rất nhiều đường đi. Kiểm thử mọi path thường không khả thi. Có thể chọn các nhánh và tổ hợp đại diện theo quy tắc, trạng thái và rủi ro. Ghi rõ tiêu chí chọn thay vì tuyên bố “100% path coverage” nếu không thể chứng minh.

### 12.2. Theo dõi nhánh chưa kiểm thử

Với mỗi nhánh chưa có test, ghi:

- ID nguồn và mô tả tình huống.
- Lý do chưa kiểm thử, chẳng hạn môi trường, dữ liệu hoặc dependency.
- Mức rủi ro và hậu quả có thể xảy ra.
- Bằng chứng thay thế nếu có.
- Người chấp nhận rủi ro còn lại và thời điểm xem xét lại.

Không tính một nhánh là được bao phủ chỉ vì có test case được viết. Cần phân biệt scenario đã thiết kế, đã thực thi, đã pass và có bằng chứng đủ tin cậy.

## 13. Truy vết từ hành trình đến scenario và bằng chứng

Mỗi scenario nên liên kết với một phần cụ thể của nguồn nghiệp vụ hoặc rủi ro. Một chuỗi truy vết hữu ích là:

`Use Case / User Story / Journey → Rule / Acceptance Criteria → Decision Point / Flow → Scenario → Test Case → Assertion → Evidence`

### 13.1. Ma trận truy vết mẫu

| Nguồn | Nhánh hoặc rủi ro | Scenario | Bằng chứng |
|---|---|---|---|
| UC-ORDER-01 | Luồng thành công | ORD-01 | Mã đơn, trạng thái và tổng tiền |
| UC-ORDER-01 | EX-03: thanh toán timeout | ORD-07 | Mã giao dịch, mã tương quan và trạng thái |
| BR-ORDER-SEC-01 | Quyền truy cập đơn | ORD-04 | Phản hồi từ chối và xác minh không lộ dữ liệu |
| INV-STOCK-01 | Không vượt tồn khi đồng thời | ORD-10 | Số lượng tồn, số lượng giữ và kết quả từng yêu cầu |
| BR-ORDER-STATE-02 | Không hủy sau bàn giao | ORD-11 | Trạng thái trước/sau và sự kiện liên quan |
| JRN-ORDER-01 | Tiếp tục sau khi rời ứng dụng | ORD-12 | Mã đơn và trạng thái khi đăng nhập lại |

Các mã là ví dụ minh họa. Dự án thực tế cần dùng ID và phiên bản nguồn chính thức.

### 13.2. Truy vết hai chiều

- **Từ nguồn đến test:** mỗi luồng, điều kiện, điểm chạm và rủi ro có scenario tương ứng hoặc quyết định loại trừ có căn cứ chưa?
- **Từ test đến nguồn:** mỗi scenario có thể giải thích bằng yêu cầu, quy tắc hoặc rủi ro nào không?

Nếu nhiều scenario cùng truy vết đến một quy tắc, xác định chúng kiểm tra các nhánh hoặc rủi ro khác nhau. Nếu một nhánh không có test, ghi rõ khoảng trống. Nếu test không có nguồn, xem xét nó là kiểm tra kỹ thuật cần liên kết với rủi ro hoặc loại bỏ nếu không có mục tiêu.

### 13.3. Cập nhật khi hành trình thay đổi

Khi sản phẩm thêm phương thức thanh toán, thay đổi trạng thái giao hàng hoặc thay đổi chính sách hủy, rà soát các scenario phụ thuộc vào điểm quyết định đó. Cập nhật dữ liệu, expected result, assertion và tự động hóa tương ứng. Không chỉ cập nhật happy path vì nhánh từ chối hoặc phục hồi có thể bị ảnh hưởng nhiều hơn.

## 14. Lỗi thường gặp khi chỉ kiểm thử đường đi thành công

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ có một test end-to-end thành công | Không có bằng chứng về nhánh từ chối và ngoại lệ | Lập danh mục scenario theo điểm quyết định và điểm lỗi |
| Chỉ kiểm tra dữ liệu sai ngay từ đầu | Bỏ sót lỗi sau khi một phần tác động đã xảy ra | Mô phỏng gián đoạn ở các điểm bàn giao |
| Coi timeout là thao tác chưa xảy ra | Có thể bỏ sót giao dịch đã hoàn tất nhưng phản hồi bị mất | Kiểm tra cả timeout trước và sau tác động của dependency |
| Không kiểm tra retry hoặc gửi trùng | Tạo giao dịch, đơn hoặc sự kiện trùng | Kiểm tra idempotency, duplicate delivery và concurrent request |
| Chỉ kiểm tra phản hồi từ chối | Bỏ sót dữ liệu thay đổi hoặc tác động phụ ngoài ý muốn | Bổ sung assertion về trạng thái và tác động không được xảy ra |
| Bỏ qua thay đổi trạng thái giữa hành trình | Cho phép thao tác không còn hợp lệ | Kiểm tra hành động ở các trạng thái trước/sau quan trọng |
| Dùng một kết quả cho mọi lỗi | Thông báo và phục hồi sai theo nguyên nhân | Phân biệt lỗi nghiệp vụ, kỹ thuật và kết quả chưa xác định |
| Tất cả biến thể chạy end-to-end | Suite chậm, khó ổn định và khó chẩn đoán | Phân bổ scenario theo tầng kiểm thử phù hợp |
| Đếm test được viết thay cho test đã chạy | Báo cáo độ bao phủ cao hơn bằng chứng thực tế | Theo dõi thiết kế, thực thi, pass/fail và bằng chứng riêng |
| Không ghi nhánh bị loại | Người đọc không biết rủi ro nào chưa được kiểm tra | Ghi lý do loại và rủi ro còn lại |

## 15. Checklist trước khi chốt bộ scenario

- [ ] Luồng chính có ít nhất một scenario xác minh mục tiêu và hậu điều kiện thành công.
- [ ] Luồng thay thế làm thay đổi quyết định hoặc kết quả đã được xem xét.
- [ ] Các điều kiện từ chối, quyền và trạng thái không hợp lệ đã được bao phủ theo rủi ro.
- [ ] Mỗi điểm bàn giao dependency có nhánh lỗi hoặc lý do loại trừ rõ ràng.
- [ ] Timeout được phân biệt giữa chưa có tác động và đã có tác động nhưng mất phản hồi.
- [ ] Thất bại một phần có expected result về trạng thái, bù trừ hoặc phục hồi.
- [ ] Retry, yêu cầu trùng và thông điệp lặp được kiểm tra theo hợp đồng.
- [ ] Các thao tác đồng thời giữ được bất biến nghiệp vụ.
- [ ] Trạng thái và thời điểm biên được kiểm tra khi chúng làm thay đổi hành vi.
- [ ] Dữ liệu phải giữ nguyên và tác động không được xảy ra đã được xác định.
- [ ] Kịch bản phục hồi kiểm tra trạng thái cuối và khả năng tiếp tục hành trình.
- [ ] Scenario được phân bổ vào tầng kiểm thử phù hợp, không phụ thuộc hoàn toàn vào end-to-end.
- [ ] Mỗi scenario truy vết đến yêu cầu, quy tắc hoặc rủi ro nguồn.
- [ ] Nhánh chưa kiểm thử và rủi ro còn lại được báo cáo trung thực.

Một bộ test nghiệp vụ tốt chứng minh được cả cách hệ thống đạt mục tiêu và cách hệ thống xử lý khi điều kiện thay đổi, một bước thất bại hoặc hành trình bị gián đoạn. Bắt đầu từ happy path, sau đó mở rộng có chủ đích qua các điểm quyết định, điểm bàn giao, trạng thái và rủi ro giúp nhóm phát hiện khoảng trống quan trọng mà không phải kiểm thử mọi chuỗi tổ hợp có thể tưởng tượng.
