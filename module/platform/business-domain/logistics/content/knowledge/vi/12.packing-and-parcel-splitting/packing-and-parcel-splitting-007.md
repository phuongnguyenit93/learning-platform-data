# Tạo nhãn, in lại nhãn và vô hiệu nhãn đã thay thế

> **Trọng tâm:** Phân tích việc phát hành, in lại và thay nhãn theo đúng kiện vật lý, phiên bản dữ liệu và bên đang nhận giữ kiện. **Nguyên tắc cốt lõi:** In thêm giấy không tạo thêm kiện hay khoản COD; nhãn bị thay phải bị chặn tại điểm sử dụng nhưng lịch sử quét, bàn giao và tiền hàng vẫn được giữ nguyên.

## Mục tiêu học tập

- Phân biệt danh tính kiện, vận đơn, phiên bản nhãn và từng lệnh in.
- Mô tả vòng đời nhãn mà không đồng nhất “đã in” với “đã xuất kho”.
- Xác định cách xử lý nhãn hỏng, in trùng, thay thông tin và nhãn cũ được quét muộn.
- Đặt tiêu chí nghiệm thu dựa trên nhật ký quét, xác nhận gắn nhãn và bằng chứng bàn giao.
- Đối chiếu số kiện giao và số tiền COD để phát hiện việc đếm trùng do in lại hoặc thay nhãn.

## Nhãn đúng phải dẫn đến đúng kiện và đúng quyết định vận hành

Tại bàn đóng gói, máy in có thể báo thành công nhưng giấy bị kẹt; một nhãn đẹp có thể được dán lên nhầm kiện; một nhãn cũ vẫn quét được sau khi địa chỉ giao đã thay đổi. Vì vậy, yêu cầu “có chức năng in nhãn” chưa đủ để bảo đảm kiện đi đúng tuyến và được bàn giao đúng trách nhiệm.

Bài học tập trung vào nghiệp vụ nhãn trong đóng gói và chia kiện: xác định nhãn thuộc kiện nào, khi nào được phát hành, khi nào chỉ cần in lại và khi nào phải thay phiên bản rồi vô hiệu nhãn cũ. Đầu ra cần phân tích là quy tắc ra quyết định tại bàn đóng gói, cửa xuất kho và điểm nhận bàn giao, không chỉ là bố cục tờ nhãn.

Các mã, trạng thái và chính sách trong bài là **mô hình minh họa cho doanh nghiệp giả định Kho Sao Mai**, không phải quy định chung của mọi hãng vận chuyển. Khi triển khai cần đối chiếu hợp đồng, quy trình kho và khả năng nhận diện nhãn của từng đối tác. Chỉ dùng nhãn để nhận diện, định tuyến và truy vết hợp pháp; không dùng thay nhãn để che giấu hàng hóa, sai lệch khai báo hoặc bỏ qua kiểm tra bắt buộc.

## 1. Tách các đối tượng thường bị gộp vào “mã vận đơn”

| Đối tượng | Câu hỏi nghiệp vụ mà nó trả lời | Ví dụ minh họa | Điều không được suy ra |
|---|---|---|---|
| Đơn hàng | Khách đã đặt những dòng hàng nào? | `DH-0842` | Một đơn luôn chỉ có một kiện |
| Kiện hàng | Đơn vị vật lý đang được đóng gói, giữ và bàn giao là gì? | `K-0842-A`, `K-0842-B` | In thêm nhãn là tạo thêm kiện |
| Vận đơn | Hồ sơ vận chuyển nào quản lý kiện theo thỏa thuận với đối tác? | `VD-8107` | Mã vận đơn luôn định danh riêng từng kiện |
| Phiên bản nhãn | Bộ thông tin nào đã được duyệt để in cho kiện ở thời điểm đó? | `N-A/v1`, `N-A/v2` | Số phiên bản là số lần giao |
| Lệnh in | Ai yêu cầu máy nào in bản nào và kết quả ra sao? | `IN-501` | Máy nhận lệnh đồng nghĩa giấy đã được dán đúng |
| Bản nhãn vật lý | Tờ nhãn thực tế đang ở đâu, đã gắn hay đã thu hồi? | Bản thứ hai của `N-A/v1` | Mọi bản giấy đều là một phiên bản nghiệp vụ khác |
| Lần giao | Một lần thực hiện giao nhận của kiện là gì? | `LG-A-01` | In lại nhãn khởi tạo lại số lần giao |

Quan hệ giữa vận đơn và kiện phụ thuộc mô hình dịch vụ. Có đối tác cấp mã theo từng kiện, có mô hình một hồ sơ vận chuyển gồm nhiều kiện. BA phải xác nhận cấu trúc này trước khi quy định mã quét tại cửa xuất. Nếu hai kiện cùng hiển thị một mã vận đơn mà thiếu mã kiện hoặc thành phần phân biệt tương đương, một lần quét chưa chứng minh đã nhận đủ hai kiện.

Trong ví dụ của bài, mỗi kiện có mã nội bộ ổn định; mã quét nhãn nội bộ phân giải được **mã kiện và phiên bản nhãn**. Đây là giả định thiết kế của Kho Sao Mai, không phải khả năng mặc định của mọi nhãn hãng vận chuyển.

### Liên hệ với định danh logistics theo GS1

GS1 sử dụng SSCC để định danh đơn vị logistics, chẳng hạn thùng, pallet hoặc kiện. Ý nghĩa cần giữ là định danh đơn vị vật lý, không tự đồng nhất SSCC với số đơn hàng hay mã vận đơn của mọi hãng. Tham khảo [giải thích SSCC của GS1](https://support.gs1.org/support/solutions/articles/43000734330-what-is-an-sscc-and-how-is-it-allocated-and-structured-) và [hướng dẫn nhãn logistics GS1](https://ref.gs1.org/guidelines/logistic-label/1.3.0/).

Bài học không yêu cầu mọi doanh nghiệp phải dùng SSCC. Dù dùng định danh nào, việc in lại giấy không được tự ý biến một kiện hiện hữu thành một đơn vị logistics mới. Nếu thực sự mở kiện rồi chia thành hai kiện mới, đó là nghiệp vụ tái đóng gói có quan hệ truy vết riêng, không phải “in lại nhãn”.

## 2. Hồ sơ nhãn cần giữ điều gì?

Nhãn in là một biểu diễn của dữ liệu đã được chốt, còn hồ sơ nghiệp vụ phải giải thích được biểu diễn đó đến từ đâu và còn hiệu lực hay không.

| Nhóm dữ liệu | Nội dung cần xác định | Tại sao quan trọng tại kho và giao nhận |
|---|---|---|
| Liên kết định danh | Mã đơn, mã kiện, mã vận đơn hoặc mã đối tác, phiên bản nhãn | Không chuyển nhầm lịch sử sang kiện khác |
| Dữ liệu đã chốt | Người nhận theo phạm vi cần thiết, địa chỉ, dịch vụ, tuyến hoặc điểm đến được duyệt | Giải thích vì sao nhãn cũ không còn dùng được |
| Thông tin kiện | Số thứ tự kiện, số kiện của nhóm nếu áp dụng, khối lượng/kích thước đã xác nhận theo yêu cầu dịch vụ | Nhận biết thiếu kiện, phát hiện dữ liệu không khớp |
| Hiệu lực | Trạng thái, thời điểm có hiệu lực, bản bị thay thế, lý do thay | Phân biệt nhãn đang dùng với hồ sơ lịch sử |
| Kiểm soát in | Mã yêu cầu, người yêu cầu, trạm, máy in, số bản, kết quả, lý do in lại | Khoanh vùng giấy thừa và lệnh gửi lại |
| Xác nhận thực địa | Người gắn nhãn, thời điểm, mã kiện đã đối chiếu, kết quả quét kiểm tra | Chứng minh nhãn gắn với đúng kiện vật lý |
| Bằng chứng thay nhãn | Người phê duyệt, trạng thái nhãn cũ, xác nhận thu hồi bản giấy khi cần, phản hồi đối tác | Tránh hai hướng định tuyến cùng tồn tại |

**Dữ liệu đã chốt của phiên bản phải có thể tái hiện.** Nếu người nhận được sửa lúc 10:15, thao tác “in lại v1” lúc 10:20 không được âm thầm lấy địa chỉ mới từ hồ sơ đang thay đổi rồi vẫn gọi đó là v1. Hoặc hệ thống in đúng nội dung đã chốt của v1 nếu còn được phép, hoặc phải tạo phiên bản mới theo quy trình thay nhãn.

Không phải mọi dữ liệu trên hệ thống đều cần lên giấy. BA cần thống nhất thông tin tối thiểu đủ cho nhận diện và giao nhận, quyền xem bản nhãn, thời gian lưu và cách hủy giấy thừa có dữ liệu cá nhân. Thông tin hàng hóa, chứng từ và dấu kiểm tra bắt buộc vẫn phải đầy đủ theo quy trình áp dụng; tối thiểu hóa dữ liệu cá nhân không có nghĩa che giấu nội dung hàng.

### Không thể kiểm soát thứ không được nhận diện

Nếu v1 và v2 dùng đúng cùng một chuỗi mã vạch mà máy quét không nhận được phiên bản, hệ thống không thể chỉ nhìn chuỗi đó để biết nhân viên đang quét tờ giấy nào. Hai cách khắc phục có thể xem xét:

1. Có định danh phiên bản riêng trên nhãn nội bộ, được kiểm tra ở điểm kiểm soát phù hợp với thỏa thuận đối tác.
2. Khi đối tác chỉ cho một mã ổn định, tra thông tin hiện hành từ nguồn có thẩm quyền, kiểm tra nội dung dễ đọc và kiểm soát thay giấy tại một điểm giữ kiện.

Phương án thứ hai không tự phát hiện mọi bản giấy cũ. Nếu thiết bị ngoại tuyến không có dữ liệu hiệu lực đủ tin cậy, phải giữ kiện theo quy trình ngoại lệ thay vì tuyên bố “đã xác thực nhãn mới nhất”. Không tự sửa định dạng mã hay thêm thành phần làm nhãn đối tác không còn hợp lệ.

## 3. Tạo nhãn: tách phát hành dữ liệu, in giấy và xác nhận gắn nhãn

### Điều kiện vào

Trước khi tạo nhãn, nghiệp vụ cần trả lời:

- Kiện đã được xác nhận đóng gói đến mức nào? Có còn giữ vì thiếu hàng hoặc chờ kiểm tra không?
- Mã kiện đã tồn tại và không đang thuộc một bàn đóng gói khác hay chưa?
- Địa chỉ, dịch vụ, đối tác và dữ liệu kiện cần thiết đã được duyệt chưa?
- Nếu nhãn chứa chỉ dẫn COD, số tiền đó lấy từ phân bổ nào? Có phù hợp chính sách giao một phần không?
- Đối tác đã cấp hoặc xác nhận mã vận chuyển cần thiết chưa?

Không nhất thiết mọi doanh nghiệp chỉ in sau khi đóng kín kiện. Có nơi in trước để chuẩn bị. Khi đó phải ghi rõ nhãn là **chuẩn bị**, chưa đủ điều kiện xuất kho; việc thay nội dung kiện sau khi in có thể buộc kiểm tra hoặc thay nhãn. Chính sách cần nói rõ điểm nào chốt dữ liệu, không chỉ nói “in ở bước đóng gói”.

### Luồng bình thường tại Kho Sao Mai

1. Nhân viên quét mã kiện tại bàn đóng gói và xác nhận các dòng hàng thuộc kiện.
2. Hệ thống kiểm tra dữ liệu giao nhận đã duyệt, phát hành phiên bản nhãn và lưu nội dung đã chốt.
3. Hệ thống tạo một lệnh in gắn với phiên bản đó. Nếu phản hồi máy in chưa rõ, kết quả là “chưa xác định”, không tự kết luận thất bại hoàn toàn.
4. Nhân viên lấy đúng giấy, đối chiếu mã kiện trên vật chứa và nhãn, gắn nhãn theo hướng dẫn của dịch vụ.
5. Nhân viên quét lại nhãn đã gắn. Hệ thống kiểm tra liên kết, phiên bản và điều kiện giữ kiện.
6. Kiện đủ điều kiện đưa đến khu chờ xuất. Cửa xuất vẫn cần xác nhận bàn giao vật lý theo bảng kê, không dùng kết quả in để thay thế.

```mermaid
flowchart TD
    A["Quét kiện tại bàn đóng gói"] --> B{"Dữ liệu và điều kiện hợp lệ?"}
    B -- Không --> C["Giữ kiện và xử lý thiếu hoặc sai dữ liệu"]
    B -- Có --> D["Phát hành phiên bản nhãn"]
    D --> E["Gửi lệnh in có mã yêu cầu"]
    E --> F{"Có giấy và đọc được?"}
    F -- Chưa rõ hoặc lỗi --> G["Kiểm tra lệnh và giấy trước khi in lại"]
    G --> E
    F -- Có --> H["Gắn nhãn và quét đối chiếu đúng kiện"]
    H --> I{"Phiên bản hiện hành và không bị giữ?"}
    I -- Không --> C
    I -- Có --> J["Đủ điều kiện chờ xuất"]
    J --> K["Quét nhận bàn giao theo bảng kê"]
```

Sơ đồ có vòng kiểm tra trước khi in lại; không có vòng “lỗi máy in → tạo kiện mới”. Các lần gửi lại cùng một yêu cầu nghiệp vụ phải được nhận diện để tránh cấp mã vận chuyển hoặc tính phí thêm chỉ vì mất phản hồi.

## 4. In lại hay thay nhãn? Quyết định theo sự thay đổi nghiệp vụ

| Tình huống | Hướng xử lý minh họa | Điều phải kiểm tra |
|---|---|---|
| Giấy mờ, rách hoặc kẹt; nội dung không thay đổi | In lại cùng phiên bản còn hiệu lực | Nhãn cũ và giấy thừa đã được kiểm soát; không nhân đôi kiện |
| Máy mất phản hồi sau khi nhận lệnh | Tra lệnh cũ, kiểm tra giấy thực tế rồi quyết định gửi lại hoặc tạo lệnh in lại liên kết | Không coi hết thời gian chờ là bằng chứng chưa in |
| Địa chỉ hoặc dịch vụ đã được duyệt thay đổi | Tạo phiên bản nhãn thay thế | Thời điểm được phép thay, ảnh hưởng đối tác và bảng kê |
| Chuyển sang đối tác khác | Quy trình thay nhãn và điều chỉnh hồ sơ vận chuyển nếu cần | Mã cũ có phải hủy riêng tại đối tác không? Đã có nhận giữ thực tế chưa? |
| Hai nhãn cùng phiên bản được dán lên hai kiện khác nhau | Giữ cả hai kiện liên quan để xác minh | Danh tính và hàng thực tế; không chỉ gỡ một tờ rồi cho đi |
| Một kiện được chia lại thành hai kiện | Nghiệp vụ tái đóng gói, tạo quan hệ kiện cũ–kiện mới rồi cấp nhãn tương ứng | Không ghi dưới lý do “in lại do giấy hỏng” |
| Nhãn cũ đã đi cùng kiện ra khỏi kho | Xử lý thay đổi khi đang vận chuyển với bên đang nhận giữ | Không giả định kho có thể thay giấy từ xa |

### In lại cùng phiên bản

In lại giữ nguyên nội dung đã chốt và liên kết nghiệp vụ. Một lệnh in lại mới có thể có mã khác để kiểm toán, nhưng phải trỏ về đúng phiên bản và yêu cầu ban đầu. Gửi lại do mất kết nối và chủ động xin thêm bản giấy là hai hành động khác nhau: cùng một mã yêu cầu gửi lại không được tự tăng số bản được phép.

Trong chính sách minh họa, nhân viên đóng gói được in lại do giấy hỏng trước xuất kho, với lý do và xác nhận xử lý giấy cũ. Xin thêm bản sau khi đã có xác nhận bàn giao phải chuyển người có thẩm quyền. Giới hạn số lần hoặc cấp duyệt cần chốt theo rủi ro thực tế, không mặc định một con số cho mọi kho.

Nếu quy trình yêu cầu nhiều bản đặt trên cùng một đơn vị logistics, số bản đó phải được khai báo rõ. “Một nhãn hiệu lực” trong bài nghĩa là **một phiên bản chỉ dẫn vận hành hiện hành cho kiện trong phạm vi dịch vụ**, không có nghĩa cấm mọi trường hợp dán nhiều bản nhận diện hợp lệ trên cùng kiện.

### Thay nhãn có thay đổi nội dung

Thay nhãn không phải sửa đè tệp cũ. Cần biết ai duyệt, thay trường gì, vì sao được thay ở giai đoạn hiện tại, và tác động tới tuyến, bảng kê, cước hoặc chỉ dẫn COD. Không bắt buộc mọi sửa lỗi trình bày đều thay vận đơn; cũng không được khẳng định đổi đối tác luôn giữ được vận đơn cũ. Quy tắc này phụ thuộc dịch vụ và phản hồi chính thức của đối tác.

## 5. Vô hiệu nhãn cũ nhưng giữ nguyên lịch sử

### Mô hình hiệu lực và điều kiện xuất kho

Một mô hình minh họa gồm:

- `PREPARED`: đã chuẩn bị phiên bản, chưa được phép dùng để xuất.
- `ACTIVE`: phiên bản hiện hành trong phạm vi đã định.
- `SUPERSEDED`: bị thay bởi phiên bản khác, chỉ còn giá trị tra cứu lịch sử.
- `VOIDED`: bị hủy mà không nhất thiết có phiên bản thay thế.

Trạng thái phiên bản nhãn khác với trạng thái kiện. `ACTIVE` không chứng minh đã dán nhãn, `SUPERSEDED` không có nghĩa kiện đã hoàn hàng, và hủy nhãn không tự hủy đơn hàng.

Tại Kho Sao Mai, một kiện chỉ được cửa xuất chấp nhận khi đồng thời có: phiên bản hiện hành được xác nhận; kết quả đối chiếu gắn nhãn hợp lệ; không có lệnh giữ kiện; và điều kiện bàn giao theo bảng kê được đáp ứng. Bằng chứng in không thay thế bốn điều kiện này.

### Trình tự thay trước xuất kho

1. **Giữ kiện tại vị trí xác định.** Khóa quyền xuất theo nghiệp vụ trước khi nhân viên thay giấy. Hai trạm không được đồng thời tạo hai bản thay thế cạnh tranh.
2. **Duyệt thay đổi và kiểm tra bên liên quan.** Xác định mã vận chuyển có đổi không, có cần đối tác hủy/xác nhận mã cũ hay không, và ai chịu trách nhiệm chờ phản hồi.
3. **Chuẩn bị phiên bản mới.** Lưu nội dung mới và liên kết `replaces` về bản cũ. Chưa cho hai phiên bản cùng tạo quyền xuất kho.
4. **Hoàn tất chuyển hiệu lực có kiểm soát.** Trong phạm vi hệ thống có thẩm quyền, đổi bản cũ sang bị thay thế và bản mới sang hiện hành như một quyết định nhất quán. Nếu cần phản hồi đối tác mà chưa có, giữ kiện; không coi thành công nội bộ là đã hủy bên ngoài.
5. **Thay giấy và đối chiếu.** Thu hồi hoặc xử lý nhãn định tuyến đã hết hiệu lực theo quy trình; dán và quét bản mới trên đúng kiện. Chỉ xử lý nhãn lỗi thời, không xóa dấu kiểm tra, cảnh báo, khai báo hàng hoặc chứng từ phải lưu.
6. **Cập nhật bảng kê và giải phóng giữ kiện.** Chỉ giải phóng khi các xác nhận bắt buộc hoàn tất. Bảng kê cũ phải có lịch sử điều chỉnh, không biến mất khỏi kiểm toán.

Vô hiệu trên hệ thống không khiến giấy cũ tự biến mất. Ngược lại, thu hồi giấy không đủ nếu thiết bị xuất kho vẫn chấp nhận mã đã hết hiệu lực. Cần cả kiểm soát vật lý lẫn kiểm soát hiệu lực tại điểm quét.

### Sau khi đã bàn giao

Nếu kiện đang do hãng vận chuyển giữ, người có thể thay giấy không còn là nhân viên kho ban đầu. Cần xác định nơi đang giữ, yêu cầu điều chỉnh được đối tác chấp thuận, bằng chứng thực hiện và khả năng ảnh hưởng thời gian giao. Trong lúc chưa rõ, ghi “chờ xác nhận điều chỉnh”, không hiển thị như đã đổi nhãn xong.

Nhật ký bàn giao cũ, mã vận chuyển cũ và các lần giao đã xảy ra vẫn được giữ. Quan hệ mã cũ–mã mới phục vụ truy tìm cùng kiện và trách nhiệm qua từng lần bàn giao; không phải cơ chế cho phép mã cũ tiếp tục xuất kho hoặc tạo thêm một lần giao.

## 6. Quét trùng, mất kết nối và sự kiện đến sai thứ tự

Nhật ký nên tách **thời điểm xảy ra**, **thời điểm hệ thống nhận**, nguồn gửi, mã sự kiện, mã kiện, dữ liệu mã quét, phiên bản nếu đọc được, địa điểm, tác nhân và kết quả xử lý. Hai mốc thời gian giúp phân biệt quét cũ gửi muộn với hành động mới xảy ra sau khi thay nhãn.

| Ngoại lệ | Quyết định vận hành cần thể hiện | Bằng chứng phải giữ |
|---|---|---|
| Một sự kiện gửi lại nhiều lần | Chỉ áp dụng tác động nghiệp vụ một lần khi xác định đúng là cùng sự kiện | Mã sự kiện gốc, các lần nhận lại, kết quả khử trùng |
| Hai lần quét khác nhau cùng mã tại cửa xuất | Không tự coi tất cả là trùng kỹ thuật; có thể là cùng kiện quét lại hoặc hai kiện dán trùng | Thiết bị, thời điểm, bàn giao liên quan và kiểm tra vật lý |
| Nhãn cũ được quét sau khi đã bị thay | Chặn xuất tự động, hiển thị lý do và hướng dẫn đưa về điểm kiểm tra | Bản cũ, bản hiện hành, người xử lý ngoại lệ |
| Sự kiện cũ được gửi muộn | Lưu theo thời điểm xảy ra; đánh giá lịch sử nhưng không tự lùi trạng thái hiện hành | Thời điểm xảy ra/nhận và mốc chuyển hiệu lực |
| Thiết bị ngoại tuyến chưa biết bản mới | Áp dụng chính sách ngoại tuyến đã duyệt; giữ kiện nếu không đủ căn cứ xác thực | Phiên dữ liệu gần nhất, hàng đợi sự kiện và quyết định khi nối lại |
| Đối tác xác nhận hủy chậm hoặc trả kết quả mâu thuẫn | Giữ kiện trong ngoại lệ, giao người phụ trách đối soát | Mã yêu cầu, phản hồi hai phía, tình trạng nhận giữ |

**Khử trùng thông điệp không thay thế xác minh vật lý.** Nếu hai kiện khác nhau mang cùng nhãn, một cơ chế chỉ bỏ qua mã quét lặp có thể che mất sự cố. Phải phát hiện sai số lượng theo bảng kê, vị trí kiện hoặc kết quả kiểm tra tại bàn đóng gói.

Giả sử v1 có hiệu lực đến 09:12 và v2 có hiệu lực từ 09:12. Một sự kiện quét v1 xảy ra lúc 09:08, đến hệ thống lúc 09:20, có thể là bằng chứng lịch sử hợp lệ. Nó không được khôi phục v1 thành hiện hành. Nếu đó là bằng chứng đã bàn giao trước khi kho cho rằng kiện còn nằm trong kho, phải mở ngoại lệ về quyền giữ kiện và quyết định thay nhãn, không chỉ bỏ qua vì “sự kiện đến muộn”.

Một lần quét v1 thực sự xảy ra lúc 09:18 lại là tình huống khác: người thao tác đang dùng nhãn đã hết hiệu lực. Cả hai phải được lưu, nhưng quyết định vận hành không giống nhau. Đồng hồ thiết bị sai hoặc thiếu bằng chứng thời gian cũng cần được xử lý như dữ kiện chưa chắc chắn, không lấy thứ tự nhận làm sự thật duy nhất.

## 7. Sản phẩm mẫu: hai kiện, một nhãn hỏng và một nhãn thay thế

### Dữ kiện và chính sách minh họa

Đơn `DH-0842` có hai kiện đã đóng gói, liên kết với vận đơn nhiều kiện `VD-8107`. Hai kiện có nhận diện riêng `K-0842-A` và `K-0842-B`. Doanh nghiệp cho phép giao từng kiện, đã thỏa thuận phân bổ COD: A thu **480.000 đồng**, B thu **240.000 đồng**, tổng **720.000 đồng**. Nhãn chỉ thể hiện chỉ dẫn được duyệt; bằng chứng thu tiền vẫn là giao dịch thu và bảng kê COD.

| Mốc | Diễn biến | Kết quả nghiệp vụ đúng |
|---|---|---|
| 08:45 | Tạo `N-A/v1` và `N-B/v1` từ thông tin đã chốt | Hai phiên bản gắn với hai kiện khác nhau |
| 08:48 | Nhãn A bị rách, yêu cầu in lại v1 | Giữ mã kiện, vận đơn và nội dung v1; lưu lệnh in lại, kiểm soát giấy hỏng |
| 08:49 | Trạm A mất phản hồi, gửi lại cùng mã yêu cầu | Không phát sinh thêm kiện hoặc tự cấp thêm số bản; kiểm tra kết quả lệnh cũ |
| 09:00 | A được đối chiếu nhãn và bàn giao cho hãng theo bảng kê | Có bằng chứng nhận giữ; không phải chỉ có trạng thái máy in |
| 09:05 | Khách đề nghị đổi địa chỉ nhận riêng kiện B còn tại kho | Giữ B; kiểm tra và phê duyệt phạm vi thay đổi, không sửa lịch sử của A |
| 09:12 | Điều chỉnh B được duyệt và đối tác xác nhận cần thiết | `N-B/v1` bị thay; `N-B/v2` hiện hành; lưu quan hệ và dữ liệu hai phiên bản |
| 09:15 | Nhân viên thay giấy B, quét kiểm tra bản mới, cập nhật bảng kê | B chỉ được giải phóng khi đủ các xác nhận bắt buộc |
| 09:18 | Một tờ `N-B/v1` còn sót được đưa tới cửa xuất | Chặn dùng bản cũ, xác minh kiện và giấy thừa; không tạo kiện thứ ba |
| 09:20 | Nhật ký quét B/v1 từ 09:08 được gửi lên sau mất mạng | Lưu lịch sử trước thay nhãn, không đổi hiện hành trở lại v1 |

Khi A giao thành công, lần giao `LG-A-01` có bằng chứng giao hàng (POD) cho A và giao dịch thu **480.000 đồng**. B chưa giao nên đơn chỉ đạt kết quả giao một phần; chưa thể đóng toàn bộ COD là đã thu đủ 720.000 đồng. Nhãn B/v2 không tạo thêm khoản phải thu, không xóa khoản đã thu của A và không chứng minh B đã giao.

Nếu bảng kê người giao A ghi **500.000 đồng**, chênh lệch so với khoản phải thu của A là **20.000 đồng**. Phải giữ giao dịch thực tế và mở đối soát, không sửa nhãn A hoặc giảm COD của B xuống 220.000 đồng để làm tổng khớp. Truy vết về mã kiện ổn định giúp không đếm v1 và bản in lại như hai khoản thu.

Nếu sau đó B bị chuyển hoàn, phải liên kết sự kiện hoàn về đúng B cùng lịch sử nhãn. Thay nhãn dùng cho chặng hoàn, nếu cần theo dịch vụ, là một ngữ cảnh vận chuyển phải được xác định rõ; không tự biến B thành hàng chưa từng xuất hoặc xóa lần giao đã thất bại.

### Phiếu quyết định đầu-cuối và đầu ra nghiệm thu

Phiếu dưới đây là sản phẩm BA giao cho kho và đội nghiệm thu, áp dụng đúng dữ kiện trên. Với nhánh chuẩn, bổ sung kết quả xác minh: tờ v1 lúc 09:18 là giấy thừa, không phải một kiện khác; giấy đó đã được xử lý theo quy trình và B vẫn ở kho. Nhánh bảng kê A ghi 500.000 đồng là **ca ngoại lệ độc lập**, không cộng vào ca chuẩn A thu 480.000 đồng.

| Mã quyết định | Điều kiện đầu vào và hành động | Đầu ra phải lưu và quan sát được |
|---|---|---|
| Q01 — Phát hành | Hai kiện A/B đã chốt dữ liệu; phát hành lúc 08:45 | Có hai hồ sơ phiên bản riêng; tổng số kiện là 2; khoản phải thu A/B lần lượt 480.000/240.000 đồng |
| Q02 — In lại | A/v1 rách; gửi lại cùng yêu cầu khi mất phản hồi | Lệnh gốc và lần gửi lại liên kết cùng yêu cầu; số kiện vẫn 2; nội dung A/v1 không đổi; giấy hỏng được kiểm soát |
| Q03 — Bàn giao A | A được quét đối chiếu và hãng nhận lúc 09:00 | Lưu người nhận giữ, bảng kê và sự kiện bàn giao A; không cho kho tự thay giấy A như khi còn ở bàn đóng gói |
| Q04 — Thay B | B còn ở kho; đổi địa chỉ được duyệt và có phản hồi đối tác lúc 09:12 | Giữ B trong lúc thay; lưu B/v2 thay B/v1; B/v1 thành `SUPERSEDED`, B/v2 thành `ACTIVE`; lịch sử A không đổi |
| Q05 — Kiểm tra cửa xuất | B/v2 đã đối chiếu lúc 09:15; phát hiện giấy B/v1 lúc 09:18 | Từ chối dùng B/v1; tạm giữ B để xác minh giấy thừa. Chỉ giải phóng khi đã xác nhận đúng B/v2, xử lý giấy cũ, cập nhật bảng kê và hết các lệnh giữ |
| Q06 — Đồng bộ muộn | Nhận quét kiểm tra B/v1 xảy ra 09:08 lúc 09:20 | Lưu cả hai mốc thời gian, không khôi phục v1 và không tạo lần bàn giao. Sau khi hoàn tất Q05, B chỉ ở trạng thái chờ xuất, chưa được ghi là đã giao |
| Q07 — Kết thúc ca chuẩn | A có POD và thực thu 480.000 đồng; B chưa giao | Đơn giao một phần; thực thu 480.000 đồng, khoản B chưa thu 240.000 đồng; truy vết A/v1 và B/v1→v2 còn đầy đủ |
| Q08 — Lệch tiền | Trong ca ngoại lệ, bảng kê A ghi 500.000 đồng | Ghi riêng chênh 20.000 đồng để đối soát; không giảm COD B, không sửa nhãn để hợp thức hóa số thu; chưa tự kết luận tiền đã nộp đủ |

Ba điểm thiết kế quyết định chất lượng sản phẩm:

1. **Giữ mã kiện ổn định, tách phiên bản và lệnh in:** Q01–Q02 cho phép nối lịch sử giấy rách với cùng A, đồng thời ngăn một lần gửi lại làm tăng số kiện, phí hoặc khoản phải thu.
2. **Tách hiệu lực dữ liệu khỏi giấy và quyền xuất:** Q04–Q05 không coi việc tạo v2 là đã thay xong ngoài hiện trường. Nhờ đó cửa xuất còn chặn được giấy cũ trước khi B rời kho, kể cả khi hồ sơ đã hiện v2.
3. **Tách sự kiện lịch sử khỏi trạng thái hiện hành và tiền thu:** Q06–Q08 bảo toàn bằng chứng đến muộn, POD và bảng kê COD. Người đối soát giải thích được chênh lệch mà không phải sửa ngược dữ liệu nhãn.

Trường hợp biên cần nghiệm thu thêm: nếu quét 09:08 thực ra chứng minh hãng đã nhận B, giả định “B còn ở kho” không còn đúng. Q04 phải chuyển sang ngoại lệ quyền nhận giữ, liên hệ bên đang giữ theo quy trình đã được phê duyệt và chờ xác nhận; không hoàn tất thay giấy tại kho chỉ vì v2 đã tạo thành công.

## 8. Đặc tả quy tắc và nghiệm thu theo bằng chứng

Một quy tắc có ích phải nêu đối tượng, điều kiện, hành động được phép và bằng chứng kết quả. Ví dụ, “không in trùng” quá mơ hồ: hệ thống cần cho phép in lại giấy hỏng nhưng không cho phép tạo hai kiện từ một yêu cầu bị gửi lại.

### Bộ quy tắc minh họa

- **N01 — Liên kết:** mỗi phiên bản nhãn thuộc đúng một kiện trong phạm vi áp dụng; không chuyển phiên bản đã phát hành sang kiện khác.
- **N02 — Nội dung:** in lại cùng phiên bản phải tái hiện đúng dữ liệu đã chốt. Thay dữ liệu có tác động vận hành đi qua quy trình phiên bản mới.
- **N03 — Hiệu lực:** mỗi kiện chỉ có một phiên bản định tuyến hiện hành trong cùng phạm vi dịch vụ; nhãn chuẩn bị không tạo quyền xuất.
- **N04 — Giữ kiện:** đang thay nhãn hoặc chưa thống nhất với đối tác thì không tự giải phóng qua cửa xuất.
- **N05 — Lịch sử:** vô hiệu nhãn không xóa nhật ký, POD, giao dịch COD hay bằng chứng bàn giao trước đó.
- **N06 — Gửi lại:** gửi lại cùng yêu cầu không tạo thêm tác động cấp mã, số bản được duyệt, phí hoặc khoản thu ngoài dự kiến.
- **N07 — Mã cũ:** mã cũ được tra cứu về lịch sử và bản thay thế; tra cứu được không đồng nghĩa được dùng để xuất.

### Tiêu chí nghiệm thu gắn với công việc tại kho

| Tiền đề và hành động | Kết quả phải quan sát được | Chứng cứ nghiệm thu |
|---|---|---|
| Kiện A có nhãn hiện hành, giấy hỏng; nhân viên được phép yêu cầu in lại | Giữ nguyên kiện và nội dung phiên bản; có lệnh in lại với lý do | So sánh dữ liệu phiên bản, lệnh in và số kiện trước/sau |
| Lệnh đã được tiếp nhận nhưng mất phản hồi; gửi lại cùng mã yêu cầu | Trả hoặc truy được kết quả lệnh gốc, không tự cấp nhãn nghiệp vụ mới | Nhật ký yêu cầu và kết quả, số mã được cấp |
| Nhãn v1 đang hiện hành; thay địa chỉ được duyệt | Có v2 và liên kết thay thế; v1 không còn tạo quyền xuất; lịch sử v1 còn nguyên | Hồ sơ duyệt, mốc hiệu lực, lần quét v1/v2 |
| Nhãn đúng mã đơn nhưng thuộc kiện B được quét khi bàn đang xử lý A | Từ chối xác nhận gắn nhãn cho A, yêu cầu kiểm tra hai kiện | Nhật ký đối chiếu và bằng chứng xử lý sai nhãn |
| Một bản in thừa được dán lên kiện khác | Không tự bỏ qua mọi lần quét như trùng mạng; mở ngoại lệ sai nhận diện | Kết quả kiểm tra vật lý, số kiện theo bảng kê |
| B đang chờ đối tác xác nhận hủy mã cũ, nhân viên thử xuất | Không cho hoàn tất xuất và nêu rõ điều đang chờ | Lệnh giữ kiện, phản hồi đối tác, kết quả quét cửa xuất |
| Sự kiện trước thay nhãn tới sau sự kiện thay | Giữ lịch sử theo bằng chứng, không khôi phục v1; nếu mâu thuẫn nhận giữ thì mở ngoại lệ | Hai mốc thời gian và lịch sử quyết định |
| A đã có POD và thu tiền; chỉ in lại nhãn của A | Không tăng số lần giao, số kiện giao hoặc tiền COD | Đối chiếu POD, lần giao, giao dịch thu và bảng kê |

Ngoài phản hồi trên màn hình, cần thử bằng giấy thật, máy quét thật và một kịch bản mất phản hồi. Một tệp nhãn hiển thị đúng trên máy tính chưa chứng minh mã đọc được sau khi dán hoặc các điểm quét đang kiểm tra cùng nguồn hiệu lực.

### Câu hỏi cần chốt với người vận hành và đối tác

1. Điểm nào cho phép đổi địa chỉ, dịch vụ hoặc đối tác? Khi đã có bảng kê nhưng chưa nhận giữ thực tế thì ai được sửa?
2. Mã quét có phân biệt phiên bản hay chỉ nhận diện vận đơn/kiện? Cách xử lý tờ giấy cũ trong từng trường hợp là gì?
3. Ai được in lại, ai được duyệt thay, ai có quyền xác nhận thu hồi giấy và giải phóng giữ kiện?
4. Trong mất mạng, thao tác nào chỉ ghi nhận chờ đồng bộ, thao tác nào được phép tạo hiệu lực, thao tác nào phải dừng?
5. Đối tác xác nhận hủy mã qua bằng chứng nào? Nếu hủy thành công nội bộ nhưng đối tác chưa xác nhận thì kiện ở đâu và ai theo dõi?
6. Nhãn dùng cho chặng đi và chặng hoàn có phải hai phạm vi riêng không? Mã nào nối được toàn bộ lịch sử của cùng kiện?

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Máy in báo thành công là tự chuyển kiện sang đã xuất | Gộp lệnh in với nhận giữ thực tế; kho mất kiểm soát kiện chưa được hãng nhận | Tách kết quả in, quét đối chiếu gắn nhãn và bàn giao theo bảng kê; chỉ sự kiện bàn giao đủ chứng cứ mới xác nhận xuất |
| In lại v1 nhưng lấy địa chỉ mới nhất từ hồ sơ đang sửa | Không lưu dữ liệu đã chốt; cùng tên v1 có hai chỉ dẫn giao khác nhau | Tái hiện đúng dữ liệu v1 khi in lại. Địa chỉ mới có tác động vận hành phải được duyệt thành v2 và vô hiệu v1 |
| Hết thời gian chờ thì tạo mã vận chuyển và yêu cầu in mới ngay | Nhầm thiếu phản hồi với chưa xử lý; có thể phát sinh phí và giấy thừa | Tra mã yêu cầu gốc, kiểm tra giấy thực tế, ghi kết quả chưa xác định; gửi lại có liên kết và không tạo thêm tác động nghiệp vụ |
| Chỉ gỡ giấy cũ nhưng vẫn cho mã cũ qua cửa xuất | Thiếu kiểm tra hiệu lực tại điểm quét; bản giấy còn sót vẫn có thể định tuyến sai | Vừa xử lý giấy lỗi thời vừa chặn phiên bản bị thay trong nguồn hiệu lực; thử quét v1 sau khi v2 được kích hoạt |
| Mọi lần quét cùng mã đều bị bỏ qua như trùng mạng | Dùng giá trị mã quét thay mã sự kiện; không phát hiện hai kiện dán trùng | Khử trùng theo danh tính sự kiện và nguồn phù hợp; với hai lần quét vật lý khác nhau, kiểm tra kiện, vị trí và số lượng bảng kê |
| Quét v1 đến sau thì ghi đè v2, hoặc đổi COD B để bù tiền A | Không tách thời gian sự kiện, hiệu lực nhãn và sổ thu; làm sai cả truy vết lẫn đối soát | Giữ thời điểm xảy ra/nhận, không khôi phục nhãn cũ; ghi chênh COD theo đúng kiện và giao dịch, không sửa nhãn để cân tiền |

## Bài thực hành

### Bài 1 — Phân loại đúng thao tác

Xét độc lập bốn trường hợp tại bàn đóng gói trước bàn giao: (a) giấy rách nhưng dữ liệu không đổi; (b) sửa địa chỉ đã được duyệt; (c) mở một kiện để chia thành hai; (d) máy in chưa phản hồi nhưng đã có giấy trên khay. Trong cả bốn ca, kiện còn tại kho và chưa có lệnh giữ nào khác.

**Đầu ra:** Lập bảng bốn dòng, xác định giữ hay thay danh tính kiện, có cần phiên bản nhãn mới không, điều kiện phải kiểm tra trước khi cho đi. Với ca (b), ghi rõ trạng thái bản cũ sau thay thành công.

### Bài 2 — Cũ trong lịch sử hay cũ đang bị sử dụng?

Kiện C chuyển từ v1 sang v2 lúc 14:10. Sự kiện E1 quét v1 xảy ra 14:05 nhưng nhận lúc 14:18. E2 quét v1 xảy ra 14:15 và nhận ngay. E3 là lần gửi lại đúng E1 với cùng mã sự kiện. Giả sử thời gian thiết bị đã được xác thực và cả E1, E2 đều là quét kiểm tra nội bộ, chưa phải bàn giao.

**Đầu ra:** Phân loại E1–E3 thành lịch sử trước thay, dùng nhãn hết hiệu lực hoặc gửi lại; ghi tác động được phép của từng sự kiện. Thêm một quyết định ngoại lệ nếu E1 thực ra là bằng chứng hãng đã nhận kiện, kèm hai loại bằng chứng cần đối chiếu.

### Bài 3 — Không dùng nhãn để cân bằng tiền

Một đơn có hai kiện A/B, được phép giao riêng. Khoản phải thu đã duyệt là A 480.000 đồng, B 240.000 đồng. A có POD và giao dịch thực thu 500.000 đồng. B chưa giao, chưa thu tiền và vừa thay nhãn từ v1 sang v2; không có thay đổi giá hay phân bổ COD được duyệt.

**Đầu ra:** Tính chênh lệch của A và khoản B còn phải thu. Viết ba tiêu chí Given–When–Then chứng minh thay nhãn B không xóa chênh tiền A, không sinh khoản thu mới và không làm đơn thành giao đủ. Nêu bằng chứng dùng nghiệm thu từng tiêu chí.

### Bài 4 — Thiết kế cửa xuất khi thiết bị chưa biết nhãn mới

Theo hồ sơ kho, kiện D còn tại kho. Máy quét S đồng bộ lần cuối lúc 16:00, khi D/v1 hiện hành. Hệ thống trung tâm duyệt đổi địa chỉ và tạo D/v2 lúc 16:05; đối tác chưa xác nhận điều chỉnh mã. Lúc 16:08, S mất mạng và quét mã `K-D`, là chuỗi **giống nhau trên cả v1 và v2**, không chứa phiên bản. Chính sách kho không cho xuất khi chưa xác minh được chỉ dẫn hiện hành hoặc còn chờ đối tác. Hai ca sau là độc lập: đối tác xác nhận sau khi nối mạng; hoặc nhật ký đến muộn chứng minh hãng đã nhận D từ 15:58, mâu thuẫn với hồ sơ kho.

**Đầu ra:** Viết bảng quyết định cho ba nhánh: quét ngoại tuyến lúc 16:08; nối mạng và có xác nhận đối tác; phát hiện bằng chứng nhận giữ 15:58. Mỗi dòng phải nêu quyết định giữ/cho xuất/chuyển ngoại lệ, điều kiện hoàn tất và bằng chứng lưu. Thêm một tiêu chí nghiệm thu bác bỏ kết luận “quét mã K-D thành công chứng minh tờ giấy là v2”.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Phân loại thao tác:**

   | Ca | Danh tính và phiên bản | Kiểm tra trước khi cho đi |
   |---|---|---|
   | (a) Giấy rách | Giữ kiện và phiên bản hiện hành; tạo lệnh in lại có liên kết | Kiểm soát giấy rách, đối chiếu nội dung và quét nhãn gắn trên đúng kiện |
   | (b) Đổi địa chỉ | Giữ kiện; tạo v2 theo phê duyệt, chuyển v1 sang `SUPERSEDED` khi thay thành công | Giữ kiện trong lúc thay; hoàn tất phản hồi đối tác nếu bắt buộc, xử lý giấy cũ và cập nhật bảng kê |
   | (c) Chia kiện | Hai kiện mới có nhận diện riêng và quan hệ về kiện nguồn; phát hành nhãn tương ứng | Đối chiếu hàng, số lượng kiện và hồ sơ nguồn đã chấm dứt sử dụng cho xuất; không cho cả kiện nguồn lẫn kiện mới cùng được xuất |
   | (d) Mất phản hồi | Không đổi kiện hay tự tạo phiên bản mới | Tra lệnh gốc và giấy trên khay; xác nhận giấy đúng rồi gắn/quét, chỉ in lại khi có căn cứ và quyền cho phép |

   Điểm chung là giấy không quyết định số kiện. Ca chia kiện thay đổi đơn vị vật lý, còn ba ca kia không tự làm vậy; việc hoàn tất in vẫn không thay thế xác nhận bàn giao.

2. **Xử lý E1–E3:** E1 là bằng chứng lịch sử trước 14:10, được lưu cùng thời điểm nhận 14:18, không khôi phục v1. E2 xảy ra sau thay nên phải từ chối dùng v1 và đưa kiện về kiểm tra. E3 chỉ ghi nhận lần nhận lại E1, không áp dụng thêm tác động. Nếu E1 chứng minh hãng đã nhận C lúc 14:05, mở ngoại lệ quyền nhận giữ: đối chiếu nhật ký quét/bảng kê có bên nhận với hồ sơ duyệt thay lúc 14:10 và vị trí vật lý của kiện. Lý do là kho có thể đã duyệt thay giấy khi không còn kiểm soát kiện; phải phối hợp đối tác thay vì chỉ sắp lại nhật ký.

3. **COD và nghiệm thu:** A lệch thừa `500.000 − 480.000 = 20.000 đồng`; B vẫn phải thu 240.000 đồng, chưa có giao dịch thu. Ba tiêu chí mẫu:
   - **Given** A đã có giao dịch 500.000 đồng và khoản phải thu 480.000 đồng, **When** thay nhãn B, **Then** hai số của A giữ nguyên và chênh 20.000 đồng còn trong hồ sơ đối soát. Bằng chứng: giao dịch gốc, bảng kê COD và lịch sử xử lý chênh lệch.
   - **Given** B chưa giao và có khoản phải thu 240.000 đồng, **When** B/v2 thay B/v1, **Then** cùng B chỉ còn một khoản phải thu 240.000 đồng, tiền đã thu của B vẫn bằng 0. Bằng chứng: liên kết mã kiện với các phiên bản và danh sách khoản phải thu/giao dịch trước–sau.
   - **Given** chỉ A có POD còn B chưa có bằng chứng giao, **When** hoàn tất thay nhãn B, **Then** đơn vẫn giao một phần và chưa ghi thu đủ cho cả hai kiện. Bằng chứng: POD theo kiện, lần giao và kết quả tổng hợp đơn. Không lấy số tờ nhãn làm số kiện đã giao.

4. **Cửa xuất D:**

   | Nhánh | Quyết định và điều kiện hoàn tất | Bằng chứng lưu |
   |---|---|---|
   | 16:08 ngoại tuyến | Giữ D; S không đủ căn cứ xác thực phiên bản, trung tâm còn chờ đối tác | Lần đồng bộ 16:00, sự kiện quét có hai mốc thời gian khi gửi lại, vị trí giữ và người phụ trách |
   | Nối mạng, đối tác đã xác nhận | Chỉ cho chuyển sang đủ điều kiện xuất sau khi tra nguồn hiện hành, đối chiếu giấy v2 thực tế, xử lý giấy cũ, cập nhật bảng kê và giải phóng mọi lệnh giữ; sau đó vẫn cần bàn giao vật lý | Phản hồi đối tác, hồ sơ chuyển hiệu lực, xác nhận gắn nhãn, bảng kê và quyết định giải phóng |
   | Bằng chứng hãng nhận lúc 15:58 | Chuyển ngoại lệ quyền nhận giữ; không xác nhận kho đã thay xong nhãn D. Xác minh kiện và phối hợp bên đang giữ theo quy trình, rồi mới chốt cách điều chỉnh | Bảng kê/nhật ký nhận giữ 15:58, hồ sơ thay 16:05, phản hồi đối tác và kết quả xác minh |

   Tiêu chí bác bỏ: **Given** v1/v2 cùng mã `K-D` và S chỉ đọc mã đó, **When** quét thành công, **Then** kết quả chỉ xác định D, không được ghi “đã xác thực giấy v2” hay cho xuất chỉ dựa vào lần quét. So sánh cả hai tờ giấy bằng cùng máy cho thấy mã không phân biệt phiên bản; cần kiểm tra nội dung hiện hành và kiểm soát thay giấy. Đây là giới hạn bằng chứng, không phải lỗi được chữa bằng đổi tên trạng thái.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao mã vận đơn nhiều kiện không đủ để chứng minh hãng đã nhận đủ tất cả kiện?
2. Vì sao phiên bản nhãn ở trạng thái `ACTIVE` chưa chứng minh nhãn đã gắn đúng kiện hoặc kiện đã được bàn giao thực tế?
3. Khi nào một lệnh in lại có mã lệnh mới nhưng không cần phiên bản nhãn mới?
4. Vì sao vô hiệu trên hệ thống và xử lý giấy cũ phải là hai kiểm soát bổ sung cho nhau?
5. Khử trùng theo mã sự kiện khác gì với bỏ qua mọi lần quét cùng mã kiện?
6. Nếu nhãn cũ vẫn tra cứu được POD và COD, có phải việc vô hiệu nhãn đã thất bại không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Một mã vận đơn có thể gắn nhiều kiện. Cần nhận diện và bằng chứng bàn giao theo từng kiện hoặc cơ chế kiểm đếm tương đương; quét một mã chung không tự chứng minh đủ số đơn vị vật lý.
2. `ACTIVE` chỉ nói phiên bản đang hiện hành trong phạm vi áp dụng. Nó chưa chứng minh nhãn đã gắn đúng kiện và cũng chưa chứng minh hãng đã nhận giữ; hai việc này cần bằng chứng riêng.
3. Khi in lại giấy hỏng mà nội dung đã chốt, danh tính kiện và hiệu lực không đổi. Mã lệnh mới ghi ai in lại, ở đâu, vì sao; phiên bản dữ liệu vẫn giữ nguyên để truy vết đúng chỉ dẫn cũ.
4. Chặn hiệu lực không thu hồi được mọi tờ giấy, còn thu hồi giấy không cập nhật được mọi thiết bị. Kết hợp cả hai giúp ngăn giấy sót và máy còn chấp nhận bản lỗi thời; không được xóa dấu kiểm tra bắt buộc khi xử lý nhãn cũ.
5. Khử trùng theo mã sự kiện loại tác động lặp của cùng một thông điệp. Hai lần quét vật lý khác nhau cùng mã kiện có thể báo kiện dán trùng hoặc bàn giao lặp, nên vẫn cần lưu và đánh giá thay vì xóa dấu vết.
6. Không. Vô hiệu phải chặn việc dùng nhãn cho chỉ dẫn vận hành mới, không xóa lịch sử. POD, COD và quan hệ bản cũ–bản mới còn tra cứu được là điều kiện cần để đối soát và xác định trách nhiệm.

</details>

## Checklist nghiệm thu

- [ ] Xác nhận mã kiện, vận đơn, phiên bản nhãn, lệnh in và lần giao được phân biệt trong hồ sơ mẫu.
- [ ] In lại giấy rách tái hiện đúng dữ liệu đã chốt, không tăng số kiện hoặc khoản phải thu.
- [ ] Gửi lại cùng yêu cầu sau mất phản hồi không cấp thêm mã, phí hay số bản ngoài quyền được duyệt.
- [ ] Thay nội dung có phê duyệt, liên kết bản cũ–mới và chỉ một phiên bản định tuyến hiện hành trong cùng phạm vi.
- [ ] Thử quét bản bị thay tại cửa xuất: bị từ chối, có lý do và hướng dẫn xử lý ngoại lệ.
- [ ] Kiểm tra thực tế nhãn mới gắn đúng kiện và giấy cũ được xử lý mà vẫn giữ dấu kiểm tra, chứng từ bắt buộc.
- [ ] Chưa có phản hồi đối tác hoặc thiết bị ngoại tuyến thiếu căn cứ thì lệnh giữ kiện không bị giải phóng tự động.
- [ ] Quét trùng và quét đến muộn giữ đủ mã sự kiện, nguồn, hai mốc thời gian; không áp dụng lặp hoặc khôi phục nhãn cũ.
- [ ] Bằng chứng nhận giữ đến muộn kích hoạt xác minh quyền thay nhãn, không bị bỏ qua như một dòng nhật ký thừa.
- [ ] Thay nhãn không sửa POD, số lần giao, tiền đã thu hoặc chênh COD; giao một phần được tổng hợp theo từng kiện.

## Tổng kết

Điểm cốt lõi: **in lại thay tờ giấy; thay nhãn thay bộ chỉ dẫn có hiệu lực; cả hai đều không được làm mất danh tính kiện, bằng chứng nhận giữ hay lịch sử tiền hàng**. Một thiết kế đạt yêu cầu giúp người ở cửa xuất biết tờ nhãn nào được dùng ngay lúc đó, và giúp người đối soát giải thích được mọi tờ nhãn từng tồn tại.

## Tài liệu tham khảo

- [GS1 — SSCC và cách định danh đơn vị logistics](https://support.gs1.org/support/solutions/articles/43000734330-what-is-an-sscc-and-how-is-it-allocated-and-structured-): đọc để phân biệt khóa định danh đơn vị logistics với chứng từ vận chuyển.
- [GS1 Logistic Label Guideline 1.3.0](https://ref.gs1.org/guidelines/logistic-label/1.3.0/): tham khảo khi hệ sinh thái lựa chọn nhãn GS1; không suy ra mọi nhãn hãng phải có cùng cấu trúc.
- [GS1 EPCIS Standard](https://ref.gs1.org/standards/epcis/): tài liệu về chia sẻ dữ liệu sự kiện truy vết giữa các ứng dụng và doanh nghiệp. Các mã trạng thái nhãn, điều kiện giữ kiện và ví dụ COD của bài là mô hình nghiệp vụ minh họa, không phải bộ trạng thái EPCIS bắt buộc.

