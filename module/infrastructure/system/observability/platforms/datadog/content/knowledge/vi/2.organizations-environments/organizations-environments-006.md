# Kiểm tra quyền sử dụng sản phẩm và mức khả dụng theo site

Một hướng dẫn giới thiệu tính năng phân tích rất hữu ích, nhưng tài khoản của bạn không có màn hình tương ứng. Một thành viên mở được trang sản phẩm còn thành viên khác bị từ chối. Một integration đã gửi dữ liệu nhưng kết quả mong đợi vẫn chưa xuất hiện. Các hiện tượng này có thể liên quan đến những lớp điều kiện khác nhau, không thể giải thích chỉ bằng câu “chưa có quyền”.

Khi học và triển khai Datadog, cần phân biệt **sản phẩm hoặc tính năng có khả dụng trên site hay không**, **organization có quyền sử dụng theo phạm vi đã được cấp hay không**, **người dùng hoặc chương trình có quyền thao tác hay không**, và **dữ liệu đã được cấu hình đúng hay chưa**.

Bài học cung cấp một quy trình kiểm tra trước khi dựa vào sản phẩm để xây dựng dashboard, cảnh báo hoặc quy trình điều tra. Nội dung không đưa ra danh sách sản phẩm khả dụng hiện thời hay mức giá; những thông tin đó cần được xác nhận cho đúng site, organization và thời điểm triển khai.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Tách mức khả dụng của sản phẩm khỏi quyền thương mại và quyền thao tác tài khoản.
- Kiểm tra đúng site, organization, sản phẩm và tính năng đang cần dùng.
- Phân biệt trang trống do thiếu dữ liệu với tính năng chưa được cấp quyền.
- Thu thập bằng chứng đủ để người quản trị hoặc người hỗ trợ xử lý.
- Đưa ra quyết định triển khai có căn cứ và ghi rõ những điều kiện chưa xác nhận.
- Nhận diện thay đổi có thể ảnh hưởng đến chi phí, dữ liệu và luồng vận hành.

Bạn nên biết Datadog site là nơi triển khai tương ứng với organization, còn tag `env` mô tả môi trường ứng dụng. Không cần có quyền quản trị hay tạo dữ liệu thật để làm bài tập.

## 2. “Có sản phẩm” gồm nhiều điều kiện

Một sản phẩm có thể được Datadog cung cấp nhưng chưa thể dùng trong một trường hợp cụ thể. Hãy tách việc kiểm tra thành các lớp sau:

| Lớp điều kiện | Câu hỏi cần trả lời | Bằng chứng phù hợp |
| --- | --- | --- |
| Khả dụng theo site | Sản phẩm và tính năng cần dùng có được hỗ trợ trên site này không? | Tài liệu hoặc xác nhận chính thức cho đúng site và tính năng |
| Quyền sử dụng của organization | Organization đã được cấp phạm vi sử dụng tương ứng chưa? | Thông tin subscription, hợp đồng, trial hoặc xác nhận của người phụ trách |
| Quyền thao tác | Người dùng hoặc chương trình có quyền thực hiện hành động này không? | Vai trò, quyền hiệu lực, scope hoặc kết quả kiểm tra được phép |
| Điều kiện kỹ thuật | Có cần phiên bản, cấu hình, integration hoặc instrumentation cụ thể không? | Cấu hình có hiệu lực và yêu cầu của tính năng |
| Dữ liệu sẵn có | Dữ liệu phù hợp đã đến và còn trong phạm vi có thể truy vấn không? | Dữ liệu mẫu, trạng thái nguồn, khoảng thời gian và bộ lọc đúng |

Một điều kiện đúng không thay thế các điều kiện còn lại. Ví dụ, site hỗ trợ sản phẩm không có nghĩa organization đã được cấp mọi khả năng của sản phẩm. Tài khoản có quyền xem không có nghĩa dữ liệu đã được gửi tới đúng organization.

### Phân biệt hai nghĩa của “quyền”

Trong bài này:

- **Quyền sử dụng của organization** nói về phạm vi sản phẩm, gói hoặc thỏa thuận mà organization được sử dụng.
- **Quyền thao tác** nói về hành động mà một người dùng hoặc chương trình được phép thực hiện.

Người có quyền quản trị một số cấu hình không tự động làm cho một sản phẩm chưa được cấp trở nên khả dụng. Ngược lại, organization có sản phẩm cũng không có nghĩa mọi thành viên đều được sửa cấu hình của sản phẩm đó.

## 3. Xác định đúng đối tượng kiểm tra

Trước khi tìm tài liệu hoặc gửi yêu cầu hỗ trợ, viết một câu mô tả rõ nhu cầu:

```text
Trong organization nào, thuộc site nào,
ai cần thực hiện hành động gì,
trên sản phẩm và tính năng cụ thể nào,
với loại dữ liệu nào?
```

Ví dụ:

```text
Nhóm vận hành cần xem traces của order-api ở production
trong organization thương mại điện tử,
trên site đang được organization sử dụng,
để điều tra các request tạo đơn hàng chậm.
```

Câu “cần dùng APM” vẫn có thể quá rộng nếu nhu cầu thực tế liên quan một khả năng bổ sung, một loại runtime hoặc một phương thức thu thập riêng. Cần xác định tính năng cụ thể và các điều kiện kỹ thuật của nó.

### Sản phẩm, tính năng và cách triển khai là ba chiều khác nhau

Một sản phẩm có thể gồm nhiều khả năng. Một tính năng có thể yêu cầu một cách triển khai hoặc một phiên bản cụ thể. Vì vậy, việc xác nhận “sản phẩm có trên site” chưa chắc trả lời được mọi câu hỏi của dự án.

Ví dụ về cách đặt câu hỏi chính xác hơn:

- Thay vì “có logs không?”, hỏi “người dùng này có thể tìm dữ liệu log thuộc phạm vi nào và trong khoảng lưu giữ nào?”.
- Thay vì “có APM không?”, hỏi “luồng instrumentation của runtime đang dùng có đáp ứng thao tác điều tra cần thực hiện không?”.
- Thay vì “có cảnh báo không?”, hỏi “loại dữ liệu và kiểu monitor cần dùng có được hỗ trợ và cấp quyền trong organization này không?”.

Các câu hỏi này là ví dụ phương pháp kiểm tra, không phải cam kết rằng mọi khả năng nêu trên có cùng phạm vi cung cấp.

## 4. Kiểm tra site và organization trước tiên

Nếu tài khoản có nhiều organization, hãy xác nhận organization đang được chọn. Cùng site và cùng tên dịch vụ không có nghĩa cùng dữ liệu hay cùng phạm vi sản phẩm.

Ghi lại:

```text
Organization đích:
Site:
Miền giao diện đang sử dụng:
Môi trường dữ liệu cần xem:
Người dùng hoặc chủ thể chương trình:
Thời điểm kiểm tra:
```

Khi dùng API, endpoint cần khớp site của organization. Một request gửi sai site có thể thất bại trước khi bạn kiểm tra được quyền sản phẩm. Nếu dùng thông tin xác thực của organization khác, kết quả cũng không thể dùng làm bằng chứng cho organization đích.

Tag như `env:production` không đổi organization, không thay site và không cấp sản phẩm. Đây là thông tin để lọc hoặc phân nhóm dữ liệu sau khi dữ liệu đã đi vào đúng phạm vi.

### Không chọn site dựa trên menu sản phẩm của một tài khoản khác

Một tài khoản mẫu hoặc bài hướng dẫn có thể dùng site, organization hoặc điều kiện cấp quyền khác. Không suy ra rằng việc tạo organization ở một site khác sẽ tự giải quyết mọi khác biệt.

Nếu nhu cầu liên quan thay đổi site, phải đánh giá cả organization đích, luồng thu thập, dữ liệu lịch sử, cấu hình và quyền truy cập. Đây là quyết định triển khai có phạm vi rộng hơn việc bật một menu.

## 5. Kiểm tra mức khả dụng theo site

Nguồn xác nhận cần phù hợp với câu hỏi và đủ mới cho thời điểm quyết định. Ưu tiên tài liệu chính thức của sản phẩm, thông tin khả dụng theo site, ghi chú phát hành hoặc xác nhận chính thức áp dụng cho organization khi cần.

Khi đọc, tìm các yếu tố:

- Site cụ thể có nằm trong phạm vi được hỗ trợ không?
- Đang nói về sản phẩm nói chung hay đúng tính năng cần dùng?
- Tính năng đã được cung cấp rộng rãi hay có điều kiện tham gia riêng?
- Có yêu cầu phiên bản, nền tảng, runtime hoặc phương thức thu thập không?
- Có khác biệt giữa các cách triển khai được mô tả không?

Không dùng một bài giới thiệu hoặc ảnh chụp màn hình làm bằng chứng duy nhất cho mọi site. Nội dung giới thiệu có thể không mô tả đầy đủ điều kiện và phạm vi triển khai.

### Ghi lại ngày và phạm vi của bằng chứng

Một kết luận hữu ích cần có dạng:

```text
Đã xác nhận tính năng X cho site Y,
theo nguồn Z, vào thời điểm T,
với các điều kiện A và B.
```

Nếu nguồn không nêu rõ site hoặc tính năng, ghi là chưa xác nhận thay vì điền “có” theo suy đoán. Một thông tin về kế hoạch tương lai cũng chưa phải bằng chứng tính năng đã sẵn sàng cho hệ thống đang triển khai.

Bài học không cung cấp ma trận khả dụng hiện thời. Người triển khai cần lập ma trận dựa trên nhu cầu và bằng chứng đang có.

## 6. Kiểm tra quyền sử dụng của organization

Sau khi xác nhận site hỗ trợ nhu cầu, kiểm tra organization thực tế đã được cấp gì. Thông tin này có thể cần người có quyền xem subscription, thông tin sử dụng hoặc người phụ trách hợp đồng xác nhận.

Các câu hỏi nên làm rõ:

- Sản phẩm hoặc khả năng này đã được cấp cho organization chưa?
- Có đang trong thời gian trial hoặc chương trình thử nghiệm không?
- Có giới hạn hoặc điều kiện sử dụng nào liên quan đến nhu cầu không?
- Điều gì xảy ra khi thời gian hoặc điều kiện đó kết thúc?
- Việc bật hoặc mở rộng sử dụng có tạo thêm chi phí không?

Không đồng nhất “đã nhìn thấy nút bắt đầu” với “đã được phê duyệt để sử dụng trong production”. Một lựa chọn trên giao diện có thể mở đầu một thay đổi về sử dụng hoặc thương mại, chứ chưa chứng minh organization đã có đầy đủ điều kiện vận hành.

### Trial không phải cam kết vận hành dài hạn

Nếu đang đánh giá bằng trial, ghi rõ thời gian, phạm vi và điều kiện. Dashboard, cảnh báo hoặc quy trình trực vận hành dựa trên tính năng đó có thể bị ảnh hưởng khi điều kiện sử dụng thay đổi.

Trước khi đưa vào đường vận hành quan trọng, cần xác nhận phương án sử dụng sau đánh giá và kế hoạch xử lý nếu không tiếp tục. Không chờ tới lúc dữ liệu hoặc chức năng cần dùng biến mất mới xác định ai chịu trách nhiệm.

## 7. Kiểm tra quyền của người dùng hoặc chương trình

Quyền truy cập giao diện và quyền gọi API là hai luồng cần kiểm tra theo chủ thể tương ứng.

### Người dùng giao diện

Kiểm tra hành động cần thực hiện, chẳng hạn xem dữ liệu, sửa cấu hình hoặc quản lý tài nguyên. Một người được xem dashboard chưa chắc được sửa monitor; một người đọc logs chưa chắc được thay đổi cấu hình xử lý hoặc lưu giữ.

Nếu đồng nghiệp làm được còn bạn không làm được, đó là manh mối về khác biệt quyền hoặc phạm vi. Cần so sánh trong cùng organization, cùng tài nguyên và cùng hành động trước khi kết luận.

Không lấy tài khoản có quyền rộng làm cấu hình lâu dài chỉ để vượt qua lỗi. Mục tiêu là xác định quyền cần thiết và cấp cho đúng chủ thể theo phạm vi công việc.

### Chương trình gọi API

Kiểm tra cơ chế xác thực của endpoint, organization của thông tin xác thực, chủ thể liên quan và scope hoặc quyền cần thiết. Một API key được chấp nhận cho luồng gửi dữ liệu không tự cấp quyền đọc hoặc quản lý mọi tài nguyên.

Nếu API yêu cầu application key, cần kiểm tra cả quyền của chủ thể và phạm vi của key. Không dùng client token thay cho thông tin xác thực API quản lý.

### Quyền dữ liệu có thể hẹp hơn việc mở trang

Một trang có thể mở nhưng tập dữ liệu người dùng được xem không bao phủ nguồn đang tìm. Vì vậy, cần kiểm tra quyền trên hành động và phạm vi dữ liệu liên quan, thay vì chỉ kiểm tra quyền đăng nhập.

Không yêu cầu chia sẻ secret để so sánh quyền. Sử dụng tên chủ thể, tên vai trò, tham chiếu thông tin xác thực và kết quả kiểm tra đã che dữ liệu nhạy cảm.

## 8. Kiểm tra điều kiện kỹ thuật và dữ liệu

Khi site, quyền sử dụng và quyền thao tác đã được xác nhận, tiếp tục kiểm tra pipeline. Sản phẩm khả dụng nhưng chưa có dữ liệu vẫn có thể hiện màn hình trống hoặc hướng dẫn tích hợp.

### Đường dữ liệu

```mermaid
flowchart LR
    A[Nguồn phát] --> B[Thu thập / instrumentation]
    B --> C[Chuyển tiếp tới đúng site]
    C --> D[Organization đích]
    D --> E[Xử lý và lưu dữ liệu]
    E --> F[Truy vấn với quyền và bộ lọc phù hợp]
```

Các điểm cần kiểm tra:

- Nguồn có thực sự tạo ra loại dữ liệu mong muốn không?
- Agent, SDK hoặc integration có đáp ứng yêu cầu không?
- Cấu hình có hiệu lực có gửi tới đúng đích không?
- Bộ lọc, sampling hoặc pipeline có làm thay đổi dữ liệu không?
- Khoảng thời gian tìm kiếm, múi giờ và tag có đúng không?
- Dữ liệu còn trong phạm vi lưu giữ hoặc truy vấn tương ứng không?

Với APM, ứng dụng cần instrumentation phù hợp để tạo các thao tác cần quan sát. Với logs, bản ghi có thể cần được thu thập và xử lý đúng cấu trúc. Với metrics, cần hiểu tên, đơn vị và cách phân nhóm. Việc organization có sản phẩm không thay thế các công việc này.

### Một kiểm tra nhỏ cần trả lời câu hỏi cụ thể

Chọn nguồn hoặc dữ liệu mẫu được phép, có ngữ cảnh dễ nhận diện và đủ nhỏ để đánh giá. Tránh gửi dữ liệu nhạy cảm hoặc mở rộng thu thập chỉ để thử một giả định chưa rõ.

Ví dụ, để kiểm tra khả năng điều tra request chậm, cần chứng minh rằng có thể tìm dữ liệu của đúng dịch vụ và khoảng thời gian, xem được thao tác cần thiết và chuyển tới dữ liệu liên quan nếu đã cấu hình. Chỉ nhìn thấy tên sản phẩm trong menu là chưa đủ.

Không xem việc gửi thử thành công một loại dữ liệu là bằng chứng cho mọi loại dữ liệu khác. Các pipeline có thể có yêu cầu riêng.

## 9. Phân loại hiện tượng thay vì đoán nguyên nhân

| Hiện tượng | Những lớp cần kiểm tra | Bằng chứng tiếp theo hữu ích |
| --- | --- | --- |
| Không thấy mục sản phẩm | Site, quyền sử dụng, quyền người dùng, ngữ cảnh giao diện | Organization, tính năng cụ thể, nguồn khả dụng và quyền hiệu lực |
| Thấy nút bắt đầu hoặc đăng ký | Quyền sử dụng và quy trình cấp quyền | Xác nhận subscription hoặc điều kiện đánh giá |
| Mở trang nhưng bị từ chối một thao tác | Quyền hành động hoặc tài nguyên, quyền API nếu dùng chương trình | Chủ thể, hành động, scope và nội dung lỗi đã che secret |
| Mở trang nhưng không có dữ liệu | Pipeline, thời gian, bộ lọc, quyền trên dữ liệu | Trạng thái nguồn và một mẫu dữ liệu có phạm vi rõ |
| Có metrics nhưng không có traces | Điều kiện APM và pipeline traces | Instrumentation, chặng gửi và dữ liệu trace thực tế |
| Đồng nghiệp xem được nhưng bạn không xem được | Khác biệt quyền hoặc ngữ cảnh | So sánh cùng organization, cùng tài nguyên và cùng thời gian |
| Tính năng có trên tài khoản mẫu nhưng không có ở dự án | Khác site, organization, điều kiện cấp quyền hoặc phiên bản | Đối chiếu từng lớp với bằng chứng hiện thời |

Mỗi dòng là danh sách hướng kiểm tra, không phải phép ánh xạ chắc chắn từ biểu hiện sang nguyên nhân. Một hiện tượng có thể có nhiều yếu tố đồng thời.

Ví dụ, người dùng vừa thiếu quyền xem, vừa lọc sai môi trường. Sửa một yếu tố có thể chưa làm dữ liệu xuất hiện, nên cần xác nhận sau mỗi thay đổi.

## 10. Ví dụ điều tra: thấy metrics nhưng không có dữ liệu APM

Nhóm vận hành đã thấy CPU của các máy chạy `order-api`, nhưng trang APM chưa có traces của dịch vụ. Một thành viên kết luận rằng site không hỗ trợ APM.

Kết luận này đi xa hơn bằng chứng hiện có. Việc nhận metrics hạ tầng chỉ chứng minh một luồng dữ liệu đang hoạt động.

### Bước 1: định nghĩa chính xác nhu cầu

Nhóm cần xem đường xử lý của `POST /orders` ở production, trong organization đã xác định, để tìm thao tác gây độ trễ.

### Bước 2: xác nhận các điều kiện cấp nền tảng

Kiểm tra mức khả dụng của nhu cầu trên site và quyền sử dụng của organization. Sau đó kiểm tra người điều tra có quyền cần thiết để xem dữ liệu liên quan.

Nếu chưa có bằng chứng ở một lớp, ghi rõ điều còn thiếu. Không bỏ qua lớp đó chỉ vì thành viên khác có kinh nghiệm với một organization khác.

### Bước 3: kiểm tra instrumentation và đường gửi

Giả sử ứng dụng chưa được tích hợp instrumentation APM. Khi đó, metrics từ Agent không thể tự thay thế traces của request. Cần triển khai đúng luồng instrumentation và chuyển tiếp trước khi kỳ vọng thấy đường đi request.

Nếu instrumentation đã có, tiếp tục kiểm tra ứng dụng gửi tới đúng bộ thu nhận, bộ thu nhận gửi tới đúng site và dữ liệu được gắn đúng môi trường cùng dịch vụ.

### Bước 4: xác nhận khả năng sử dụng thực tế

Sau khi cấu hình phù hợp, dùng một thao tác được phép để tạo dữ liệu mẫu, rồi tìm theo thời gian và ngữ cảnh đã ghi nhận. Xem dữ liệu có đủ chi tiết cho câu hỏi điều tra không.

Nếu có trace nhưng thiếu thao tác cơ sở dữ liệu cần phân tích, kết quả là “đã có dữ liệu, còn thiếu độ bao phủ cho nhu cầu”, không phải “mọi điều kiện đã hoàn tất”.

Ví dụ này cho thấy cần tách quyền sản phẩm khỏi mức sẵn sàng của telemetry.

## 11. Lập ma trận quyết định trước triển khai

Có thể dùng bảng sau để tổng hợp. Các dòng là mẫu cần điền bằng bằng chứng của hệ thống thực tế, không phải thông tin khả dụng đã được xác nhận.

| Nhu cầu cụ thể | Site đã xác nhận | Quyền organization | Quyền chủ thể | Điều kiện dữ liệu | Kết luận |
| --- | --- | --- | --- | --- | --- |
| Xem metrics của dịch vụ A | Điền nguồn và ngày | Điền xác nhận | Điền quyền cần thiết | Có dữ liệu đúng phạm vi? | Sẵn sàng / Còn điều kiện / Chưa xác nhận |
| Điều tra traces của thao tác B | Điền nguồn và ngày | Điền xác nhận | Điền quyền cần thiết | Đủ instrumentation? | Sẵn sàng / Còn điều kiện / Chưa xác nhận |
| Tìm logs cho sự kiện C | Điền nguồn và ngày | Điền xác nhận | Điền quyền cần thiết | Dữ liệu còn truy vấn được? | Sẵn sàng / Còn điều kiện / Chưa xác nhận |

Cách hiểu kết luận:

- **Sẵn sàng:** các điều kiện của nhu cầu cụ thể đã được xác nhận bằng bằng chứng phù hợp.
- **Còn điều kiện:** đã biết cần hoàn tất điều gì, ai phụ trách và cách kiểm tra sau đó.
- **Chưa xác nhận:** thiếu bằng chứng để kết luận ở ít nhất một lớp quan trọng.

Không để ô trống được hiểu mặc định là “có”. Khi cần quyết định đầu tư hoặc triển khai, nêu rõ mức chắc chắn và điều kiện còn mở.

### Theo dõi bằng chứng cùng kết luận

Mỗi kết luận nên có người xác nhận, thời điểm, nguồn và phạm vi. Thay đổi site, organization, gói, chủ thể hoặc phương thức thu thập có thể khiến một phần bằng chứng cũ không còn áp dụng.

Không cần kiểm tra lại mọi thứ liên tục. Hãy xác định những thay đổi nào làm phát sinh nhu cầu xác minh lại, chẳng hạn trước triển khai production hoặc sau một thay đổi quan trọng về quyền và sản phẩm.

## 12. Chuẩn bị yêu cầu hỗ trợ có thể xử lý được

Một yêu cầu hiệu quả nên mô tả nhu cầu, hiện tượng và những điều đã kiểm tra:

```text
Organization và site:
Sản phẩm / tính năng cụ thể:
Hành động muốn thực hiện:
Người dùng hoặc chủ thể chương trình:
Môi trường / dịch vụ liên quan:
Thời gian kiểm tra và múi giờ:

Hiện tượng thực tế:
Kết quả mong đợi:
Loại lỗi hoặc thông báo đã che thông tin nhạy cảm:

Đã xác nhận khả dụng theo site:
Đã xác nhận quyền organization:
Đã kiểm tra quyền chủ thể:
Đã kiểm tra pipeline và bộ lọc:

Bằng chứng hoặc mã tham chiếu phù hợp:
Điểm cần được xác nhận tiếp:
```

Không gửi API key, application key, token, payload nhạy cảm hoặc dữ liệu người dùng không cần thiết. Nếu cần ảnh chụp, che thông tin không liên quan và giữ lại đủ ngữ cảnh để hiểu hiện tượng.

Câu “không hoạt động” không giúp phân biệt khả dụng, quyền và pipeline. Một mô tả có cấu trúc giảm số vòng trao đổi và giúp đúng người tiếp nhận.

## 13. Chi phí và thay đổi vận hành

Việc kiểm tra thông tin khác với việc bật sản phẩm, bắt đầu trial, thay đổi lưu giữ hoặc mở rộng dữ liệu thu thập. Những thao tác sau có thể tác động tới chi phí, quyền truy cập và lượng dữ liệu gửi đi.

Trước một thay đổi thực tế, người triển khai cần biết phạm vi được giao, người chịu trách nhiệm và tiêu chí kiểm tra. Không sử dụng việc “thử xem có được không” làm lý do bỏ qua đánh giá tác động.

Đặc biệt, mở rộng logs, tăng độ bao phủ traces hoặc thêm nhiều chiều metric có thể làm lượng dữ liệu tăng. Cần chọn dữ liệu theo câu hỏi điều tra, giữ thời gian lưu phù hợp và theo dõi mức sử dụng theo cơ chế của sản phẩm.

Một sản phẩm khả dụng về kỹ thuật nhưng chưa có phương án chi phí hoặc trách nhiệm vận hành chưa chắc đã sẵn sàng để trở thành phụ thuộc quan trọng của hệ thống.

## 14. Bài tập thực hành tư duy

Một nhóm muốn dùng một tính năng phân tích mới để điều tra lỗi production. Trong tài khoản mẫu của một thành viên, tính năng có sẵn. Ở organization dự án, một người không thấy menu; người khác mở được trang nhưng không có dữ liệu.

Hãy lập kế hoạch kiểm tra:

1. Viết lại nhu cầu bằng tên tính năng, hành động, site và organization cụ thể.
2. Nêu bằng chứng cần có để xác nhận mức khả dụng theo site.
3. Chỉ ra cách kiểm tra phạm vi sử dụng của organization và điều kiện trial nếu có.
4. Nêu cách so sánh quyền hai người trong cùng phạm vi.
5. Liệt kê các chặng dữ liệu cần kiểm tra trước khi kết luận tính năng không hoạt động.
6. Điền một dòng ma trận quyết định, ghi rõ ô nào đã xác nhận và ô nào còn thiếu.
7. Viết một yêu cầu hỗ trợ ngắn mà không chứa secret.

Bài làm đạt yêu cầu khi không coi tài khoản mẫu là bằng chứng đủ cho dự án, không gộp “không thấy menu” với “không có dữ liệu”, và chỉ rõ bước kiểm tra tiếp theo cho từng lớp.

## 15. Tự kiểm tra

1. Khả dụng theo site khác quyền sử dụng của organization như thế nào?
2. Vì sao có sản phẩm không có nghĩa mọi người đều có quyền sửa cấu hình?
3. Vì sao nhìn thấy menu hoặc nút bắt đầu chưa đủ để xác nhận sẵn sàng production?
4. Một màn hình trống có thể đến từ những lớp nguyên nhân nào?
5. Khi API từ chối thao tác, cần kiểm tra gì ngoài API key?
6. Bằng chứng về khả dụng cần ghi ngày và phạm vi để làm gì?
7. Một kết luận “sẵn sàng” cần gắn với sản phẩm nói chung hay một nhu cầu cụ thể?
8. Vì sao bật thêm dữ liệu để thử tính năng cần được xem xét cả chi phí và quyền riêng tư?

Hãy trả lời bằng chuỗi điều kiện đã được kiểm chứng. Cách tiếp cận này giúp biết chính xác phần nào sẵn sàng, phần nào cần cấu hình và phần nào cần người có trách nhiệm xác nhận thêm.
