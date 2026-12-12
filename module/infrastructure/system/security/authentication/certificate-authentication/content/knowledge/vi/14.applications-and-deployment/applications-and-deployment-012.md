# Lựa chọn chứng chỉ trong trình duyệt, kho hệ điều hành và công cụ dòng lệnh

Một thiết bị có thể lưu nhiều chứng chỉ cho nhiều người dùng, dịch vụ và mục đích khác nhau. Khi kết nối tới một dịch vụ TLS, ứng dụng cần xác minh chứng chỉ của máy chủ bằng các điểm tin cậy phù hợp. Trong kết nối mTLS, ứng dụng còn có thể phải chọn một chứng chỉ client để chứng minh danh tính của chính nó. Hai thao tác này sử dụng những kho chứng chỉ và quy tắc lựa chọn khác nhau.

Trình duyệt thường chọn chứng chỉ qua giao diện người dùng hoặc chính sách quản trị. Hệ điều hành cung cấp kho chứng chỉ và cơ chế bảo vệ khóa riêng cho nhiều ứng dụng. Công cụ dòng lệnh thường cần chỉ định tường minh tệp, định danh hoặc kho chứa chứng chỉ. Hiểu nơi chứng chỉ và khóa được lưu, cách ứng dụng tìm kiếm chúng và điều kiện để một chứng chỉ được chọn giúp tránh lỗi xác thực cũng như ngăn sử dụng nhầm danh tính.

Bài học này giải thích các cơ chế ở mức bảo mật hệ thống chung, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## Mục tiêu

Sau bài học, người học có thể:

- Phân biệt kho CA tin cậy với kho chứng chỉ cá nhân hoặc danh tính client.
- Giải thích cách trình duyệt nhận yêu cầu chứng chỉ client và lọc các chứng chỉ có thể sử dụng.
- Mô tả vai trò của kho chứng chỉ hệ điều hành, kho ứng dụng riêng và thiết bị bảo vệ khóa.
- Chọn chứng chỉ phù hợp cho mTLS trong trình duyệt và công cụ dòng lệnh.
- Phân biệt chứng chỉ, chuỗi trung gian, điểm tin cậy và khóa riêng.
- Chẩn đoán lỗi chứng chỉ không xuất hiện, không được chọn hoặc bị từ chối.
- Bảo vệ khóa riêng và quản lý việc cài đặt chứng chỉ theo đúng phạm vi người dùng hoặc máy.

## 1. Hai nhiệm vụ khác nhau: xác minh máy chủ và trình chứng chỉ client

Khi truy cập một website qua HTTPS, trình duyệt nhận chứng chỉ máy chủ và xác minh rằng chứng chỉ đại diện đúng tên website, có chuỗi tin cậy hợp lệ, còn hiệu lực và đáp ứng các kiểm tra cần thiết. Để thực hiện việc đó, trình duyệt cần một tập điểm tin cậy (trust anchors), thường được quản lý trong kho CA tin cậy.

Trong mTLS, máy chủ có thể yêu cầu client trình chứng chỉ. Lúc này, trình duyệt hoặc công cụ cần tìm một chứng chỉ client phù hợp, chứng minh quyền kiểm soát khóa riêng tương ứng và gửi chứng chỉ theo giao thức. Chứng chỉ client thường nằm trong kho danh tính cá nhân hoặc kho ứng dụng, có thể gắn với khóa riêng được bảo vệ bởi hệ điều hành, thẻ thông minh, TPM hoặc HSM.

| Nhiệm vụ | Dữ liệu cần tìm | Mục đích |
|---|---|---|
| Xác minh chứng chỉ máy chủ | CA gốc tin cậy và các chứng chỉ trung gian cần thiết | Xác định máy chủ có chuỗi tin cậy được chấp nhận không |
| Trình chứng chỉ client | Chứng chỉ client cùng khả năng sử dụng khóa riêng tương ứng | Chứng minh danh tính client khi máy chủ yêu cầu |
| Xác minh chứng chỉ client ở phía máy chủ | CA được phép cấp chứng chỉ client và chính sách xác minh | Quyết định client có được xác thực hay không |

Việc cài chứng chỉ client vào kho cá nhân không làm CA của nó tự động trở thành CA tin cậy để xác minh máy chủ. Ngược lại, thêm CA gốc vào kho tin cậy không tự tạo ra danh tính client hoặc khóa riêng để trình khi mTLS.

### Chứng chỉ công khai và khóa riêng

Chứng chỉ chứa khóa công khai và các thuộc tính được issuer ký. Khóa riêng tương ứng phải được bảo vệ và không được gửi cho máy chủ. Trong quá trình bắt tay, client dùng khóa riêng để tạo bằng chứng mật mã theo giao thức; máy chủ xác minh bằng khóa công khai trong chứng chỉ.

Một chứng chỉ được nhập vào kho nhưng không có khóa riêng tương ứng thường không thể dùng để hoàn tất xác thực client. Một số giao diện vẫn có thể hiển thị chứng chỉ đó, nhưng nó không phải lựa chọn có thể sử dụng cho mTLS.

## 2. Trình duyệt chọn chứng chỉ client như thế nào?

Trình duyệt không tự ý gửi chứng chỉ client tới mọi website. Máy chủ cần yêu cầu xác thực client trong quá trình bắt tay TLS, thường bằng thông điệp yêu cầu chứng chỉ. Khi nhận yêu cầu, trình duyệt xác định những chứng chỉ nào có thể đáp ứng và tùy cấu hình có thể hiển thị hộp thoại cho người dùng chọn.

Luồng tổng quát:

~~~text
Người dùng mở website HTTPS
          |
          v
Trình duyệt và máy chủ bắt đầu TLS handshake
          |
          v
Máy chủ yêu cầu chứng chỉ client?
       /             \
     Không             Có
      |                |
      v                v
Không chọn       Trình duyệt tìm chứng chỉ
chứng chỉ client phù hợp và khóa riêng
                       |
                       v
              Có một hay nhiều lựa chọn?
                  /           \
                Có             Không
                |               |
                v               v
        Tự chọn theo       Báo không có chứng chỉ
        chính sách hoặc    phù hợp / gửi phản hồi
        hỏi người dùng     rỗng theo giao thức
                |
                v
        Dùng khóa riêng tạo
        bằng chứng trong handshake
                |
                v
        Máy chủ xác minh chứng chỉ
        và quyết định xác thực
~~~

Tên hộp thoại, cách trình duyệt lọc chứng chỉ và việc có hiển thị hộp thoại hay không phụ thuộc trình duyệt, hệ điều hành, phiên bản, cấu hình và chính sách quản trị.

### Các điều kiện thường dùng để lọc chứng chỉ

Trình duyệt hoặc thành phần TLS có thể xét nhiều điều kiện trước khi đưa chứng chỉ vào danh sách lựa chọn:

- **Khóa riêng có sẵn:** ứng dụng phải có quyền sử dụng khóa riêng tương ứng, dù khóa có thể không xuất được khỏi thiết bị.
- **Thời hạn:** chứng chỉ phải còn hiệu lực tại thời điểm sử dụng.
- **Extended Key Usage:** nếu có, mục đích client authentication phải phù hợp với yêu cầu.
- **Key Usage:** khóa phải được phép thực hiện hoạt động chữ ký cần cho xác thực.
- **Thuật toán và loại khóa:** khóa, thuật toán chữ ký phải tương thích với yêu cầu và phiên bản TLS.
- **CA được chấp nhận:** nếu máy chủ gửi danh sách CA issuer có thể chấp nhận, trình duyệt có thể dùng danh sách đó để thu hẹp lựa chọn.
- **Chính sách ứng dụng:** chứng chỉ có thể bị giới hạn theo website, vùng, người dùng hoặc chính sách tổ chức.

Đây là các tiêu chí thường gặp, không phải mọi trình duyệt đều áp dụng một thuật toán lọc giống nhau. Việc một chứng chỉ không xuất hiện trong hộp thoại có thể do một trong các điều kiện trên hoặc do kho chứa không được trình duyệt sử dụng.

### Danh sách CA được máy chủ chấp nhận

Yêu cầu chứng chỉ client có thể nêu các CA mà máy chủ chấp nhận. Danh sách này giúp client chọn chứng chỉ có đường dẫn phù hợp. Nó không phải danh sách CA mà client tin cậy để xác minh máy chủ.

Nếu danh sách CA được gửi, trình duyệt có thể ẩn các chứng chỉ không phù hợp với issuer được yêu cầu. Nếu danh sách trống hoặc không được gửi, phạm vi lựa chọn có thể rộng hơn và cách xử lý tùy triển khai. Vì vậy, không nên kết luận rằng chứng chỉ không xuất hiện chắc chắn là do chứng chỉ sai; cần kiểm tra cả yêu cầu từ máy chủ và kho chứa phía client.

### Người dùng chọn đúng chứng chỉ

Nếu hộp thoại hiển thị nhiều chứng chỉ, người dùng cần chọn chứng chỉ đúng danh tính và đúng mục đích của dịch vụ. Tên hiển thị có thể không đủ để phân biệt hai chứng chỉ gần giống nhau. Nên kiểm tra chủ thể, issuer, thời hạn, mục đích, tổ chức quản lý và nhãn nhận diện được cấp theo quy trình.

Chọn sai chứng chỉ có thể dẫn đến:

- Máy chủ từ chối vì CA hoặc profile không được chấp nhận.
- Máy chủ xác thực thành công một danh tính khác với người dùng dự định.
- Ứng dụng ánh xạ chứng chỉ sang principal khác và áp dụng quyền không mong muốn.

Không nên chọn chứng chỉ chỉ vì nó có ngày hết hạn xa nhất hoặc tên hiển thị có vẻ phù hợp.

## 3. Tự động chọn chứng chỉ trong trình duyệt

Một số trình duyệt hỗ trợ chính sách tự động chọn chứng chỉ theo website, issuer, loại chứng chỉ hoặc tiêu chí quản trị. Điều này hữu ích trong môi trường doanh nghiệp có nhiều thiết bị và client được quản lý, nhưng cần giới hạn cẩn thận.

### Khi nào nên tự động chọn?

- Thiết bị chuyên dụng chỉ có một chứng chỉ client cho dịch vụ xác định.
- Nhân viên dùng một chứng chỉ tổ chức được cấp và quản lý tập trung.
- Máy trạm kiosk hoặc thiết bị vận hành không có người dùng tương tác thường xuyên.
- Tổ chức muốn tránh việc người dùng chọn nhầm chứng chỉ trong môi trường đã chuẩn hóa.

### Điều kiện của chính sách tự động

Chính sách nên giới hạn theo tên website hoặc phạm vi dịch vụ, CA được phép, profile chứng chỉ và loại chủ thể. Nếu chỉ tự động chọn theo tên issuer quá rộng, một chứng chỉ khác từ cùng CA có thể bị gửi tới website không phù hợp.

Không nên tự động gửi cùng một chứng chỉ client tới mọi website. Việc tiết lộ chứng chỉ có thể làm lộ định danh người dùng hoặc thiết bị và hỗ trợ theo dõi hoạt động giữa nhiều dịch vụ. Dù chứng chỉ không chứa khóa riêng, việc trình nó vẫn có thể tiết lộ thông tin nhận diện.

### Kiểm soát thay đổi

Chính sách tự động chọn cần có chủ sở hữu, quy trình phê duyệt và kiểm thử. Khi CA, chứng chỉ, website hoặc nhóm người dùng thay đổi, phải rà soát lại quy tắc. Chính sách lỗi thời có thể gửi nhầm chứng chỉ sau khi thiết bị được bàn giao hoặc người dùng thay đổi vai trò.

## 4. Kho chứng chỉ của hệ điều hành

Hệ điều hành thường cung cấp các kho hoặc dịch vụ để lưu chứng chỉ, điểm tin cậy và tham chiếu khóa riêng. Tên kho và giao diện quản trị khác nhau giữa các nền tảng, nhưng cần phân biệt ít nhất hai nhóm:

- **Kho tin cậy:** chứa CA gốc hoặc chứng chỉ được cấu hình để xác minh đối tác.
- **Kho danh tính cá nhân hoặc máy:** chứa chứng chỉ đại diện cho người dùng, thiết bị hoặc dịch vụ, thường liên kết với khóa riêng.

Một kho có thể có nhiều vùng lưu trữ, quyền truy cập và phạm vi. Chứng chỉ được cài cho người dùng hiện tại không nhất thiết có sẵn cho dịch vụ chạy dưới tài khoản hệ thống hoặc người dùng khác.

### Phạm vi người dùng và phạm vi máy

Kho theo người dùng thường phù hợp với chứng chỉ cá nhân, vì chỉ tài khoản đó được phép sử dụng khóa riêng. Kho theo máy có thể phù hợp với danh tính thiết bị hoặc dịch vụ cần hoạt động trước khi người dùng đăng nhập.

Việc đặt chứng chỉ vào kho máy có thể làm tăng số tiến trình có khả năng nhìn thấy hoặc sử dụng chứng chỉ nếu quyền khóa riêng được cấp rộng. Cần kiểm soát ACL hoặc cơ chế phân quyền tương đương để chỉ chủ thể cần thiết mới được sử dụng khóa.

### Các vùng kho thường gặp

| Nhóm kho | Vai trò |
|---|---|
| Personal / My | Chứng chỉ cá nhân hoặc danh tính có thể gắn với khóa riêng |
| Trusted Root Certification Authorities | Các CA gốc được tin cậy |
| Intermediate Certification Authorities | Chứng chỉ CA trung gian hỗ trợ xây dựng đường dẫn |
| Trusted People hoặc danh mục tương đương | Một số chứng chỉ cá nhân được tin cậy trực tiếp theo chính sách |
| Other People hoặc danh mục tương đương | Chứng chỉ công khai của chủ thể khác dùng cho tra cứu hoặc trao đổi |

Tên và cách sử dụng chính xác tùy hệ điều hành. Không nên cài chứng chỉ client vào kho CA gốc chỉ để làm nó xuất hiện trong hộp thoại chọn client; hai nhóm kho phục vụ mục đích khác nhau.

## 5. Ví dụ về kho chứng chỉ trên các hệ điều hành

### Windows

Windows cung cấp kho chứng chỉ với các phạm vi như Current User và Local Machine. Chứng chỉ cá nhân thường được đặt trong vùng Personal (thường hiển thị dưới tên My), còn CA gốc và CA trung gian nằm trong các vùng tin cậy tương ứng.

Một chứng chỉ client trong kho Personal chỉ có thể dùng nếu khóa riêng liên kết có sẵn và tài khoản hoặc tiến trình có quyền sử dụng. Khóa có thể được quản lý bởi nhà cung cấp mật mã phần mềm, TPM, thẻ thông minh hoặc thiết bị khác. Việc chứng chỉ hiển thị trong giao diện quản lý không bảo đảm tiến trình hiện tại có quyền mở khóa.

Quản trị viên có thể triển khai CA tin cậy và chứng chỉ client qua chính sách tổ chức. Cần xác định chứng chỉ được cài cho người dùng hay máy, tài khoản chạy trình duyệt hoặc dịch vụ và quyền truy cập khóa riêng.

### macOS

macOS dùng Keychain để quản lý chứng chỉ, khóa và thiết lập tin cậy. Các keychain như login và System có phạm vi khác nhau. Chứng chỉ có thể được liên kết với khóa riêng trong Keychain hoặc khóa được bảo vệ bởi phần cứng.

Quyền truy cập khóa có thể yêu cầu người dùng xác nhận hoặc được kiểm soát theo ứng dụng. Một chứng chỉ xuất hiện trong Keychain không đồng nghĩa mọi ứng dụng có thể dùng khóa riêng mà không cần cấp quyền.

### Linux và môi trường Unix-like

Các bản phân phối Linux thường cung cấp kho CA hệ thống và cơ chế cập nhật chứng chỉ tin cậy. Tuy nhiên, không có một kho danh tính client duy nhất được mọi ứng dụng sử dụng. Một ứng dụng có thể đọc tệp PEM, kho NSS, PKCS#11 hoặc một kho riêng được cấu hình.

Vì vậy, cài CA vào kho hệ thống có thể giúp một số ứng dụng xác minh máy chủ, nhưng không tự động làm chứng chỉ client có khóa riêng xuất hiện trong mọi trình duyệt hoặc công cụ dòng lệnh.

### Lưu ý về tính nhất quán

Không nên giả định mọi trình duyệt trên cùng một hệ điều hành đều dùng cùng một kho chứng chỉ. Một số trình duyệt tích hợp kho riêng, một số có thể sử dụng CA của hệ điều hành hoặc hỗ trợ điều đó qua cấu hình. Việc truy cập kho danh tính client cũng có thể khác với việc truy cập kho CA tin cậy. Hãy xác minh theo phiên bản, cấu hình và chính sách quản trị thực tế.

## 6. Kho chứng chỉ riêng của ứng dụng và trình duyệt

Một ứng dụng có thể duy trì kho chứng chỉ riêng để kiểm soát trust anchors, chứng chỉ client hoặc cả hai. Ví dụ, một trình duyệt có thể dùng cơ sở dữ liệu chứng chỉ riêng, hỗ trợ kho hệ điều hành hoặc kết hợp các nguồn theo cấu hình.

Điều này tạo ra một số hệ quả:

- Cài CA vào kho hệ điều hành không bảo đảm ứng dụng dùng kho đó.
- Cài chứng chỉ vào kho ứng dụng không bảo đảm công cụ khác nhìn thấy.
- Cập nhật kho riêng có thể cần thao tác khác với cập nhật kho hệ điều hành.
- Chính sách doanh nghiệp có thể đồng bộ hoặc giới hạn một số nguồn chứng chỉ.
- Một ứng dụng có thể dùng trust store riêng cho máy chủ nhưng lấy client identity từ kho hệ điều hành hoặc thiết bị mật mã.

Khi chẩn đoán, phải xác định ứng dụng thực sự đọc kho nào cho đúng nhiệm vụ. Hỏi "chứng chỉ đã cài vào máy chưa?" là chưa đủ; cần hỏi "ứng dụng này tìm chứng chỉ client ở đâu và có quyền sử dụng khóa riêng nào?".

## 7. Chứng chỉ và khóa trong các định dạng tệp

Công cụ dòng lệnh thường làm việc với chứng chỉ và khóa qua tệp hoặc kho mật mã.

### PEM

PEM là dạng văn bản mã hóa Base64 có khung bắt đầu và kết thúc. Một tệp PEM có thể chứa chứng chỉ, khóa riêng hoặc chuỗi chứng chỉ. Cần xác định chính xác nội dung tệp, không dựa vào phần mở rộng tên tệp.

### DER

DER là dạng mã hóa nhị phân của cấu trúc ASN.1. Một chứng chỉ DER thường chứa chứng chỉ công khai, không chứa khóa riêng trừ khi tệp thực sự là một cấu trúc khác được đóng gói riêng.

### PKCS#12 / PFX

PKCS#12 (thường có phần mở rộng .p12 hoặc .pfx) có thể đóng gói chứng chỉ, khóa riêng và chứng chỉ trung gian trong một container được bảo vệ bằng mật khẩu. Đây là định dạng phổ biến khi chuyển danh tính client giữa các kho hoặc thiết bị.

Mật khẩu container không thay thế bảo vệ khóa sau khi nhập. Khi nhập vào kho hệ điều hành hoặc ứng dụng, cần kiểm soát ai có thể sử dụng khóa và có cho phép xuất khóa lại hay không. Không nên gửi tệp PKCS#12 cùng mật khẩu qua cùng một kênh không được bảo vệ.

### Tách chứng chỉ và khóa riêng

Một số công cụ nhận chứng chỉ và khóa riêng qua hai tệp riêng. Cần xác nhận hai tệp thực sự thuộc cùng một cặp khóa. Nếu khóa không khớp chứng chỉ, công cụ không thể tạo bằng chứng chữ ký hợp lệ cho chứng chỉ đó.

Không nên sao chép khóa riêng vào thư mục dùng chung hoặc kho mã nguồn. Nếu khóa nằm trong TPM, HSM hoặc thẻ thông minh, ứng dụng có thể dùng tham chiếu tới khóa thay vì đọc khóa riêng ra tệp.

## 8. Chọn chứng chỉ trong công cụ dòng lệnh

Khác với trình duyệt, công cụ dòng lệnh thường không hiển thị hộp thoại chọn chứng chỉ. Người vận hành hoặc cấu hình tự động phải chỉ rõ chứng chỉ, khóa riêng, định danh kho hoặc thiết bị chứa khóa.

Có ba thông tin cần phân biệt:

1. CA hoặc bundle tin cậy dùng để xác minh chứng chỉ máy chủ.
2. Chứng chỉ client sẽ được trình khi máy chủ yêu cầu mTLS.
3. Khóa riêng hoặc tham chiếu tới khóa riêng dùng để tạo bằng chứng kiểm soát khóa.

### Ví dụ với curl

Với một bản curl hỗ trợ TLS qua backend phù hợp, có thể chỉ định CA tin cậy và chứng chỉ client riêng:

~~~bash
# Xác minh chứng chỉ máy chủ bằng CA bundle được chỉ định
curl --cacert ca-bundle.pem https://api.example.test/

# Trình chứng chỉ client và khóa riêng tương ứng khi máy chủ yêu cầu
curl --cert client-cert.pem --key client-key.pem https://api.example.test/
~~~

Tùy backend TLS và phiên bản curl, cách chỉ định container PKCS#12, kho hệ điều hành hoặc thiết bị phần cứng có thể khác. Cần kiểm tra tài liệu của bản curl đang dùng. Không đưa mật khẩu khóa hoặc container vào dòng lệnh nếu có nguy cơ chúng xuất hiện trong lịch sử shell, danh sách tiến trình hoặc nhật ký.

### Ví dụ với OpenSSL s_client

OpenSSL s_client có thể giúp kiểm tra kết nối TLS và trình chứng chỉ client:

~~~bash
openssl s_client \
  -connect api.example.test:443 \
  -servername api.example.test \
  -CAfile ca-bundle.pem \
  -cert client-cert.pem \
  -key client-key.pem \
  -verify_return_error
~~~

Trong ví dụ:

- connect chỉ định endpoint TCP.
- servername gửi SNI để máy chủ chọn cấu hình hoặc chứng chỉ phù hợp.
- CAfile chỉ định CA dùng để xác minh chứng chỉ máy chủ.
- cert và key chỉ định danh tính client cùng khóa riêng.
- verify_return_error yêu cầu xử lý lỗi xác minh theo chế độ nghiêm ngặt hơn thay vì chỉ in cảnh báo rồi tiếp tục.

Tùy phiên bản và cấu hình, cần cung cấp thêm chứng chỉ trung gian, định dạng khóa, provider hoặc thiết bị mật mã. Lệnh kiểm tra thành công cũng không thay thế việc kiểm tra danh tính, phân quyền và chính sách ứng dụng ở phía dịch vụ.

### Không nhầm tham số CA với tham số client

Một lỗi phổ biến là dùng tệp chứng chỉ client làm CAfile hoặc dùng CA bundle làm chứng chỉ client. Hai loại dữ liệu có mục đích khác nhau:

| Tham số hoặc dữ liệu | Vai trò |
|---|---|
| CA bundle / trust store | Xác minh chuỗi chứng chỉ máy chủ |
| Client certificate | Danh tính công khai được trình cho máy chủ |
| Client private key | Tạo bằng chứng kiểm soát khóa trong bắt tay |
| Intermediate certificate | Giúp bên nhận xây dựng đường dẫn chứng nhận |

Không nên đặt root CA vào danh sách chứng chỉ client để cố làm cho mTLS hoạt động. Máy chủ phải có CA tin cậy phù hợp ở phía xác minh client, còn client phải có chứng chỉ cá nhân và khóa riêng của mình.

## 9. Chọn khóa từ thẻ thông minh, TPM hoặc HSM

Không phải khóa riêng nào cũng nằm trong tệp có thể đọc. Tổ chức có thể giữ khóa trong thiết bị bảo vệ phần cứng:

- **Thẻ thông minh hoặc token mật mã:** người dùng có thể cần cắm thiết bị và nhập PIN để cho phép sử dụng khóa.
- **TPM:** khóa có thể được tạo và giữ trong phần cứng của thiết bị, gắn với chính sách bảo vệ.
- **HSM:** khóa được quản lý trong mô-đun bảo mật phần cứng, thường dùng cho dịch vụ hoặc môi trường có yêu cầu bảo vệ cao.
- **Thiết bị PKCS#11 hoặc provider tương đương:** ứng dụng truy cập khóa qua giao diện chuẩn hoặc nhà cung cấp mật mã.

Trong các trường hợp này, chứng chỉ có thể được lưu trong kho hệ điều hành hoặc ứng dụng, còn khóa riêng vẫn nằm trong thiết bị. Trình duyệt hoặc công cụ cần hỗ trợ giao diện thiết bị và có quyền gọi thao tác ký.

Nếu thiết bị chưa được kết nối, PIN sai, provider không được nạp hoặc tài khoản không có quyền, chứng chỉ có thể không dùng được dù vẫn xuất hiện trong kho. Không nên giải quyết bằng cách xuất khóa riêng ra tệp nếu chính sách yêu cầu khóa không thể xuất.

## 10. Chuỗi chứng chỉ và điểm tin cậy khi sử dụng ứng dụng

Chứng chỉ client thường được phát hành bởi CA trung gian. Khi trình chứng chỉ, client có thể cần gửi chứng chỉ leaf và các chứng chỉ trung gian cần thiết để máy chủ xây dựng đường dẫn. Điểm tin cậy gốc thường được cấu hình ở phía máy chủ xác minh client; không nên mặc định gửi root CA trong mọi trường hợp.

Ở chiều ngược lại, client cần có CA bundle hoặc trust store để xác minh chứng chỉ máy chủ. Việc client gửi chứng chỉ của chính nó không giúp client xác minh máy chủ. Hai chiều xác minh cần được cấu hình độc lập.

### Trường hợp thiếu chứng chỉ trung gian

Nếu client chỉ gửi chứng chỉ leaf nhưng máy chủ không có chứng chỉ trung gian cần thiết, máy chủ có thể không xây dựng được đường dẫn tới CA tin cậy. Một số máy chủ đã lưu intermediate có thể vẫn xác minh được, khiến lỗi chỉ xuất hiện ở một số môi trường.

Khi triển khai, cần kiểm tra chuỗi mà client trình và cách máy chủ xây dựng đường dẫn. Không thêm một CA gốc bất kỳ vào trust store chỉ để vượt qua lỗi thiếu intermediate.

### Trust store của ứng dụng

Ứng dụng có thể dùng CA bundle đi kèm, kho CA của hệ điều hành hoặc kho riêng. Vì vậy, trình duyệt xác minh website thành công không chứng minh công cụ dòng lệnh cũng tin cùng CA. Mỗi ứng dụng có thể có nguồn tin cậy và chính sách khác nhau.

## 11. Quy trình chọn chứng chỉ an toàn

Trước khi cấu hình một trình duyệt hoặc công cụ để dùng chứng chỉ client, hãy thực hiện theo thứ tự:

1. **Xác định dịch vụ và mục đích:** xác nhận endpoint yêu cầu mTLS và loại danh tính client cần trình.
2. **Xác định trust domain:** biết CA nào được máy chủ chấp nhận và profile nào được phép dùng.
3. **Chọn chứng chỉ client:** kiểm tra Subject/SAN, issuer, serial, thời hạn, KU, EKU và mục đích.
4. **Xác nhận khóa riêng:** kiểm tra chứng chỉ có khóa riêng liên kết hoặc tham chiếu thiết bị có thể thực hiện ký.
5. **Xác định kho ứng dụng sử dụng:** trình duyệt, hệ điều hành hoặc công cụ có thể đọc kho khác nhau.
6. **Cài đặt theo phạm vi tối thiểu:** đặt chứng chỉ vào kho phù hợp với người dùng hoặc máy; giới hạn quyền dùng khóa.
7. **Cấu hình lựa chọn:** dùng hộp thoại, chính sách tự động, alias hoặc đường dẫn tệp theo khả năng công cụ.
8. **Kiểm tra chuỗi và CA:** bảo đảm client có intermediate cần gửi và máy chủ có trust anchor đúng.
9. **Thử nghiệm:** xác nhận đúng chứng chỉ được trình và máy chủ ánh xạ đúng principal.
10. **Ghi nhận và quản lý vòng đời:** theo dõi hết hạn, gia hạn, thay khóa, thu hồi và bàn giao thiết bị.

Không nên chọn chứng chỉ theo tên hiển thị duy nhất nếu có nhiều chứng chỉ tương tự. Dùng mã chủ thể hoặc nhãn được quản lý cùng với issuer và mục đích để phân biệt.

## 12. Chẩn đoán khi chứng chỉ không xuất hiện hoặc không dùng được

### Trình duyệt không hiển thị hộp thoại

Kiểm tra:

- Máy chủ có thực sự yêu cầu chứng chỉ client không?
- Kết nối có đi qua proxy hoặc gateway kết thúc TLS khác không?
- Trình duyệt có chính sách tự động chọn hoặc ẩn hộp thoại không?
- Website có được cấu hình yêu cầu chứng chỉ ở đúng điểm kết thúc TLS không?
- Trình duyệt có hỗ trợ cơ chế được máy chủ yêu cầu trong phiên bản TLS đang dùng không?

Không có hộp thoại không nhất thiết là lỗi kho chứng chỉ; có thể máy chủ không yêu cầu client certificate hoặc chính sách trình duyệt đã quyết định thay người dùng.

### Chứng chỉ không xuất hiện trong danh sách

Kiểm tra:

- Chứng chỉ có nằm trong kho mà trình duyệt thực sự đọc không?
- Chứng chỉ có khóa riêng liên kết và tài khoản hiện tại có quyền sử dụng không?
- Chứng chỉ còn hạn và có mục đích clientAuth phù hợp không?
- Key Usage có cho phép ký không?
- Loại khóa và thuật toán có tương thích yêu cầu của máy chủ không?
- Danh sách CA được chấp nhận có loại trừ issuer hoặc đường dẫn của chứng chỉ không?
- Chứng chỉ có bị chính sách doanh nghiệp giới hạn không?

### Chứng chỉ xuất hiện nhưng máy chủ từ chối

Kiểm tra:

- Người dùng đã chọn đúng chứng chỉ chưa?
- Client có chứng minh được quyền kiểm soát khóa riêng không?
- Chuỗi intermediate có đầy đủ và dẫn tới CA mà máy chủ tin cậy không?
- EKU, KU, thời hạn, trạng thái thu hồi và các ràng buộc có đạt không?
- Máy chủ có ánh xạ đúng định danh sang principal không?
- Principal có đang hoạt động và được phép truy cập dịch vụ không?

### Công cụ dòng lệnh không gửi chứng chỉ

Kiểm tra tham số chứng chỉ và khóa, định dạng tệp, quyền đọc khóa, backend TLS của công cụ và endpoint thực sự kết thúc TLS. Một số công cụ chỉ gửi chứng chỉ khi máy chủ yêu cầu; một số cấu hình có thể chọn chứng chỉ theo alias hoặc kho riêng.

### Công cụ tin CA nhưng trình duyệt không tin, hoặc ngược lại

Xác định trust store mà từng ứng dụng sử dụng. Kiểm tra CA gốc, intermediate, chính sách tin cậy, thời hạn và cập nhật kho. Không nên cài một CA gốc mới trên toàn máy chỉ để khắc phục một ứng dụng nếu chưa xác minh nguồn và phạm vi tin cậy.

## 13. Bảo vệ và quản lý chứng chỉ trong môi trường dùng chung

Chứng chỉ client thường đại diện cho một người dùng, thiết bị hoặc dịch vụ. Việc cài đặt và phân phối cần bảo đảm đúng chủ thể và phạm vi.

### Không chia sẻ khóa riêng

Không gửi khóa riêng qua email, chat hoặc thư mục dùng chung. Không sao chép một khóa cá nhân cho nhiều nhân viên để tiện sử dụng. Nếu nhiều thiết bị cần danh tính riêng, nên cấp khóa và chứng chỉ riêng theo thiết bị hoặc chủ thể.

### Phân quyền truy cập khóa

Chỉ người dùng hoặc tiến trình được phép mới có thể sử dụng khóa. Với kho máy, cần kiểm soát tài khoản dịch vụ và ACL. Với khóa phần cứng, quản lý PIN, quyền quản trị thiết bị và quy trình khôi phục.

### Gỡ chứng chỉ khi thay đổi chủ thể

Khi nhân viên rời tổ chức, thiết bị được chuyển chủ hoặc dịch vụ ngừng hoạt động, cần thu hồi chứng chỉ khi phù hợp, vô hiệu hóa khóa hoặc quyền sử dụng, gỡ chứng chỉ khỏi kho và xử lý phiên/token liên quan. Chỉ xóa chứng chỉ khỏi giao diện không bảo đảm khóa riêng hoặc bản sao lưu đã được xử lý.

### Không cài CA tùy tiện

Thêm CA gốc vào kho tin cậy có thể khiến ứng dụng chấp nhận các chứng chỉ do CA đó phát hành. Nếu CA không đáng tin hoặc có phạm vi quá rộng, kẻ tấn công có thể lợi dụng nó để giả mạo máy chủ. Chỉ cài CA từ nguồn được xác minh, theo phê duyệt và trong đúng phạm vi người dùng/máy.

### Kiểm soát việc tự động gửi chứng chỉ

Giới hạn chính sách tự động theo website và trust domain. Tránh gửi chứng chỉ định danh cá nhân tới website không liên quan vì có thể tiết lộ định danh và tạo khả năng theo dõi người dùng.

## 14. Bảng phân biệt vị trí lưu và vai trò

| Vị trí hoặc cơ chế | Thường lưu gì? | Ai có thể sử dụng? | Cần chú ý |
|---|---|---|---|
| Kho CA tin cậy hệ điều hành | CA gốc và chứng chỉ tin cậy | Ứng dụng được cấu hình dùng kho đó | Thêm CA mở rộng phạm vi tin cậy |
| Kho Personal/My của người dùng | Chứng chỉ cá nhân và liên kết khóa riêng | Người dùng hoặc ứng dụng có quyền | Kiểm tra quyền khóa và mục đích |
| Kho chứng chỉ máy | Danh tính thiết bị/dịch vụ và khóa liên quan | Tài khoản máy hoặc tiến trình được cấp quyền | Giới hạn ACL, tránh chia sẻ rộng |
| Kho riêng của trình duyệt | CA hoặc client identity tùy triển khai | Trình duyệt và hồ sơ tương ứng | Có thể khác kho hệ điều hành |
| Tệp PEM/DER | Chứng chỉ hoặc chuỗi; PEM cũng có thể chứa khóa riêng | Công cụ có quyền đọc tệp | Bảo vệ khóa, kiểm tra định dạng |
| Container PKCS#12/PFX | Chứng chỉ, khóa riêng và có thể có intermediate | Người có container và thông tin mở | Bảo vệ tệp, mật khẩu và quyền xuất |
| Thẻ thông minh/TPM/HSM | Khóa riêng được giữ trong thiết bị, chứng chỉ hoặc tham chiếu | Ứng dụng có provider và quyền | PIN, provider, quyền ký và khả năng tương thích |

## 15. Những lỗi thường gặp

- **Nhầm kho CA với kho chứng chỉ client:** thêm CA gốc không tạo danh tính client và cài chứng chỉ client không làm CA trở thành điểm tin cậy.
- **Cho rằng mọi ứng dụng dùng chung kho hệ điều hành:** trình duyệt và công cụ có thể dùng kho riêng hoặc cấu hình riêng.
- **Chứng chỉ có mặt nhưng không có khóa riêng:** client không thể chứng minh quyền kiểm soát khóa.
- **Chọn chứng chỉ theo CN hoặc tên hiển thị:** nhiều chứng chỉ có thể trùng tên; cần kiểm tra issuer, mục đích và định danh.
- **Dùng chứng chỉ sai EKU hoặc Key Usage:** chứng chỉ có thể bị loại hoặc bị máy chủ từ chối.
- **Thiếu intermediate:** máy chủ không xây dựng được đường dẫn dù client có chứng chỉ leaf.
- **Cài chứng chỉ vào sai phạm vi:** chứng chỉ người dùng không có sẵn cho dịch vụ chạy dưới tài khoản máy.
- **Tự động gửi chứng chỉ tới mọi website:** làm lộ định danh và mở rộng khả năng theo dõi.
- **Đưa mật khẩu khóa vào lịch sử shell:** bí mật có thể bị lộ qua lịch sử hoặc nhật ký tiến trình.
- **Cài CA gốc không rõ nguồn:** mở rộng tin cậy cho chứng chỉ do một CA không được phê duyệt phát hành.
- **Xóa chứng chỉ nhưng để khóa và quyền tồn tại:** danh tính cũ có thể vẫn sử dụng được từ bản sao hoặc phiên khác.

## 16. Bài tập tự kiểm tra

1. Phân biệt kho CA tin cậy và kho Personal/My. Vì sao cài chứng chỉ client vào kho CA gốc là sai mục đích?
2. Một trình duyệt không hiển thị chứng chỉ client dù chứng chỉ đã được nhập. Hãy liệt kê các nguyên nhân có thể liên quan tới kho, khóa riêng, EKU, Key Usage và danh sách CA của máy chủ.
3. Máy chủ yêu cầu mTLS và gửi danh sách CA được chấp nhận. Giải thích danh sách này ảnh hưởng thế nào tới việc trình duyệt lọc chứng chỉ.
4. Một công cụ dòng lệnh xác minh được chứng chỉ máy chủ nhưng máy chủ báo không nhận chứng chỉ client. Hãy phân biệt các cấu hình CA bundle, client certificate và private key cần kiểm tra.
5. Một chứng chỉ được lưu trong kho người dùng nhưng dịch vụ chạy dưới tài khoản máy. Vì sao dịch vụ có thể không sử dụng được khóa?
6. Một tổ chức muốn tự động chọn chứng chỉ client cho một nhóm website. Hãy xác định các điều kiện giới hạn chính sách để tránh gửi chứng chỉ tới website không liên quan.
7. Một khóa riêng được giữ trong thẻ thông minh. Nêu các thành phần và quyền cần có để trình duyệt hoặc công cụ dòng lệnh sử dụng khóa mà không xuất nó ra tệp.
8. Một nhân viên rời tổ chức nhưng chứng chỉ vẫn còn trong kho và có session ticket đang hoạt động. Hãy lập các bước thu hồi, vô hiệu hóa khóa, gỡ chứng chỉ và xử lý phiên liên quan.

## Kết luận

Lựa chọn chứng chỉ phụ thuộc vào nhiệm vụ, kho chứa và quyền sử dụng khóa riêng. Kho CA tin cậy hỗ trợ xác minh đối tác; kho danh tính cá nhân hoặc máy cung cấp chứng chỉ client và khóa để xác thực. Trình duyệt thường lọc chứng chỉ theo yêu cầu TLS, issuer, mục đích, thời hạn và khả năng sử dụng khóa; công cụ dòng lệnh thường cần chỉ định tường minh chứng chỉ, khóa và CA bundle. Kho ứng dụng có thể khác kho hệ điều hành, còn khóa phần cứng có thể chỉ được sử dụng qua provider hoặc giao diện được cấp quyền. Xác định đúng nguồn chứng chỉ, đúng danh tính và đúng phạm vi tin cậy giúp tránh chọn nhầm, lộ định danh và cấu hình mTLS sai.
