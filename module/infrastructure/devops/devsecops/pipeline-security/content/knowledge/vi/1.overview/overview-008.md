# Phòng vệ nhiều lớp và giới hạn của một công cụ kiểm tra đơn lẻ

Pipeline CI/CD là một phần của hệ thống sản xuất phần mềm có quyền truy cập vào mã nguồn, kho gói, hệ thống xây dựng, bí mật triển khai và môi trường chạy thật. Một thay đổi trong workflow, một dependency bị chiếm quyền hoặc một runner bị kiểm soát có thể làm sai lệch kết quả xây dựng và đưa mã độc vào bản phát hành. Vì vậy, bảo vệ pipeline phải bao phủ toàn bộ đường đi từ commit đến triển khai, đồng thời kiểm soát ai được phép thực hiện từng bước và cách chứng minh artifact được tạo ra.

Phòng vệ nhiều lớp kết hợp các biện pháp ngăn chặn, phát hiện, xác minh và kiểm toán. Mỗi lớp xử lý một nhóm rủi ro riêng; các lớp tạo thành những điểm kiểm tra độc lập để một lỗi hoặc một công cụ bỏ sót không tự động trở thành sự cố phát hành. Công cụ quét mã là một thành phần hữu ích, nhưng không thể thay thế việc quản lý quyền, bảo vệ runner, xác minh nguồn gốc artifact hay kiểm soát triển khai.

## 1. Vì sao pipeline cần được bảo vệ như một tài sản quan trọng

Một pipeline thường thực hiện nhiều thao tác có độ tin cậy khác nhau: lấy mã nguồn, chạy mã do người đóng góp gửi, tải dependency, biên dịch, đóng gói, đẩy artifact lên registry và triển khai bằng danh tính có quyền trên môi trường. Pipeline có thể giữ token, khóa ký, thông tin truy cập registry hoặc quyền yêu cầu danh tính tạm thời từ nhà cung cấp đám mây. Điều này khiến pipeline trở thành mục tiêu hấp dẫn: chiếm được pipeline có thể giúp kẻ tấn công vượt qua một số kiểm soát vốn được áp dụng cho ứng dụng.

Các tình huống cần tính đến gồm:

- Một pull request không đáng tin sửa workflow hoặc đưa dữ liệu đầu vào có thể khiến lệnh shell thực thi ngoài dự kiến.
- Một dependency trực tiếp hoặc bắc cầu bị thay thế, bị chiếm tài khoản phát hành hay chứa mã độc.
- Runner dùng chung còn sót dữ liệu, token hoặc tiến trình từ job trước; mã trong job sau có thể lấy được chúng.
- Một job có quyền ghi registry hoặc triển khai rộng hơn mức cần thiết, khiến việc chiếm job trở thành việc chiếm luôn môi trường.
- Artifact bị thay thế sau khi kiểm tra, hoặc bản được triển khai không phải bản đã qua các security gate.
- Secret xuất hiện trong log, biến môi trường, cache, artifact trung gian hoặc đầu ra của một lệnh chẩn đoán.
- Một lần triển khai được thực hiện bằng tài khoản dùng chung nên không xác định được người yêu cầu, artifact và quyết định phê duyệt.

Mục tiêu bảo vệ bao gồm tính bí mật của secret, tính toàn vẹn của mã và artifact, tính sẵn sàng của dịch vụ xây dựng, cùng khả năng truy nguyên một bản phát hành về đúng nguồn và quy trình đã tạo ra nó. Cần xem cả rủi ro cố ý tấn công lẫn lỗi cấu hình, vì một quyền cấp quá rộng hoặc một bước xác minh bị bỏ qua có thể tạo ra hậu quả tương tự.

## 2. Xác định ranh giới tin cậy

Ranh giới tin cậy là nơi dữ liệu, danh tính hoặc quyền được chuyển từ một miền kiểm soát sang miền khác. Trên pipeline, các ranh giới thường xuất hiện khi mã từ người đóng góp đi vào hệ thống CI, khi runner lấy dependency từ bên ngoài, khi job ghi artifact vào registry và khi hệ thống CI yêu cầu quyền triển khai.

```mermaid
flowchart LR
    A[Commit và pull request] --> B[Workflow CI/CD]
    B --> C[Runner và môi trường job]
    C --> D[Dependency và công cụ xây dựng]
    D --> E[Artifact và SBOM]
    E --> F[Registry phát hành]
    F --> G[Kiểm tra và phê duyệt triển khai]
    G --> H[Môi trường đích]
    B -. quyền và chính sách .-> C
    C -. secret có phạm vi .-> D
    E -. chữ ký và provenance .-> F
    F -. xác minh digest .-> G
```

Sơ đồ là mô hình khái quát; một nền tảng có thể gộp hoặc tách các bước. Điều quan trọng là xác định được điểm nào nhận đầu vào chưa tin cậy, điểm nào có thể truy cập secret, điểm nào được ghi artifact và điểm nào có quyền thay đổi môi trường. Không nên mặc định mọi job trong cùng một workflow có cùng mức tin cậy. Ví dụ, job kiểm tra pull request từ fork thường cần quyền đọc mã và chạy kiểm thử, trong khi job phát hành cần quyền ghi registry. Hai job này có yêu cầu quyền và mức độ cô lập khác nhau.

Với mỗi ranh giới, hãy trả lời bốn câu hỏi: dữ liệu nào đi qua; danh tính nào thực hiện thao tác; quyền nào được mang theo; và bằng chứng nào cho biết dữ liệu hoặc thao tác đã được xác minh. Nếu không trả lời được, ranh giới đó chưa được kiểm soát đầy đủ.

## 3. Các lớp phòng vệ trong toàn bộ vòng đời CI/CD

| Lớp | Rủi ro chính | Biện pháp kiểm soát | Bằng chứng nên lưu |
|---|---|---|---|
| Mã nguồn và nhánh | Thay đổi độc hại hoặc chưa được xem xét | Bảo vệ nhánh, review bắt buộc, kiểm soát người có quyền hợp nhất, kiểm tra thay đổi workflow | Commit, người review, trạng thái kiểm tra, lịch sử hợp nhất |
| Định nghĩa workflow | Workflow bị sửa để lấy secret hoặc cấp quyền quá mức | Review workflow, giới hạn quyền mặc định, ghim phiên bản action/plugin, kiểm soát workflow dùng chung | Phiên bản workflow, thay đổi cấu hình, danh tính thực thi |
| Runner | Mã trong job chiếm quyền hoặc đọc dữ liệu job khác | Runner tạm thời, cô lập job, dọn sạch môi trường, giới hạn mạng và quyền hệ điều hành | ID runner, image runner, thời gian chạy, cấu hình cô lập |
| Dependency và công cụ | Gói bị chiếm quyền hoặc có lỗ hổng | Lockfile, pin phiên bản, SCA, kiểm tra nguồn gói, SBOM | Phiên bản, digest, nguồn tải, kết quả kiểm tra |
| Secret và danh tính | Lộ credential hoặc dùng quyền vượt phạm vi | Secret manager, token ngắn hạn, OIDC khi phù hợp, quyền theo job và môi trường | Danh tính, phạm vi quyền, thời hạn, log truy cập đã che dữ liệu nhạy cảm |
| Artifact | Artifact bị thay thế hoặc không truy được nguồn | Digest bất biến, ký artifact, provenance, xác minh trước phát hành | Digest, chữ ký, attestation, nguồn commit và thông tin builder |
| Triển khai | Triển khai sai artifact hoặc không được phép | Phê duyệt môi trường, kiểm tra chính sách, danh tính triển khai riêng, xác minh artifact | Người yêu cầu, người duyệt, artifact digest, môi trường và kết quả |
| Giám sát và kiểm toán | Không phát hiện hoặc không điều tra được sự cố | Log tập trung, cảnh báo thay đổi quyền, lưu sự kiện và quy trình ứng phó | Sự kiện, thời điểm, tương quan job, quyết định và hành động xử lý |

Các lớp phải bổ trợ cho nhau. Chẳng hạn, SCA có thể phát hiện dependency có phiên bản dễ bị tổn thương, nhưng không ngăn runner bị chiếm quyền. Chữ ký artifact có thể chứng minh artifact khớp với khóa ký, nhưng không tự chứng minh mã nguồn an toàn. Phê duyệt triển khai giúp kiểm soát quyết định phát hành, nhưng không thay thế xác minh artifact được phê duyệt.

## 4. Giới hạn của một công cụ kiểm tra đơn lẻ

Mỗi công cụ chỉ quan sát được một phần hệ thống, dựa trên dữ liệu, quy tắc và thời điểm kiểm tra cụ thể. Kết quả sạch có nghĩa là công cụ không tìm thấy vấn đề thuộc phạm vi và khả năng phát hiện của nó; điều đó không đồng nghĩa pipeline an toàn.

| Công cụ hoặc kỹ thuật | Có thể giúp phát hiện | Không thể tự bảo đảm |
|---|---|---|
| SAST (phân tích mã tĩnh) | Một số lỗi trong mã nguồn, luồng dữ liệu nguy hiểm, mẫu mã không an toàn | Runner không bị chiếm, secret không bị lộ, workflow không bị sửa hoặc artifact không bị thay thế |
| SCA (phân tích thành phần phần mềm) | Dependency đã biết có lỗ hổng, giấy phép hoặc phiên bản không phù hợp | Gói chưa có cảnh báo là vô hại, nguồn phát hành là đáng tin, hay dependency không bị thay đổi sau khi quét |
| Secret scanning | Một số credential hoặc chuỗi giống secret trong mã và lịch sử được quét | Secret không xuất hiện trong log, cache, biến môi trường hoặc hệ thống ngoài phạm vi quét |
| Quét container và IaC | Lỗ hổng trong image, cấu hình hạ tầng sai chính sách | Image được xây dựng từ đúng commit, registry không bị xâm nhập hoặc quyền triển khai được giới hạn |
| DAST (kiểm thử động) | Một số hành vi không an toàn khi ứng dụng đang chạy | Mã nguồn và pipeline không bị can thiệp, hay mọi đường đi và trạng thái ứng dụng đã được kiểm tra |
| Chữ ký artifact | Artifact khớp với khóa dùng để ký và chưa bị thay đổi kể từ khi ký | Artifact không chứa mã độc, khóa ký không bị lạm dụng hoặc quy trình tạo artifact đáng tin |
| SBOM | Danh sách thành phần được ghi nhận tại thời điểm tạo | Danh sách đầy đủ và chính xác nếu quá trình thu thập sai, hoặc các thành phần không có lỗ hổng |

Một công cụ còn có thể bỏ sót vì không quét đúng thư mục, không nhận diện ngôn ngữ, không có dữ liệu lỗ hổng mới, không phân tích được dependency bắc cầu hoặc không quan sát được hành vi lúc chạy. Công cụ cũng có thể tạo cảnh báo sai, khiến nhóm phát triển quen với việc bỏ qua kết quả. Vì vậy, cần xác định rõ phạm vi quét, phiên bản bộ quy tắc, thời điểm thực thi, chủ sở hữu kết quả và cách xử lý cảnh báo.

Không nên cộng số lượng công cụ để suy ra mức an toàn. Hai công cụ cùng kiểm tra một loại tín hiệu có thể vẫn bỏ sót cùng một rủi ro. Giá trị của phòng vệ nhiều lớp nằm ở việc mỗi biện pháp xử lý một điểm thất bại khác nhau và có thể kiểm chứng độc lập.

## 5. Bảo vệ mã nguồn và định nghĩa workflow

Mã workflow là mã có khả năng điều khiển runner, truy cập secret và phát hành phần mềm. Do đó, thay đổi trong file pipeline cần được review với mức nghiêm túc tương đương mã ứng dụng, đặc biệt khi thay đổi quyền, trigger, runner, bước tải công cụ hoặc bước triển khai.

Các thực hành cần có:

- Bảo vệ nhánh chính bằng review bắt buộc, kiểm tra tự động và giới hạn người có quyền hợp nhất hoặc bỏ qua quy tắc.
- Chỉ định người hoặc nhóm chịu trách nhiệm review các file workflow và cấu hình bảo mật; yêu cầu review bổ sung khi thay đổi quyền hoặc đường phát hành.
- Ghim action, plugin và workflow dùng lại vào phiên bản bất biến hoặc commit đã xác minh. Kiểm tra thay đổi phiên bản trước khi cập nhật.
- Khai báo quyền tối thiểu cho từng job. Job chỉ đọc mã thì không cần quyền ghi package; job triển khai không nên kế thừa toàn bộ quyền của job kiểm thử.
- Xử lý đầu vào từ pull request như dữ liệu không đáng tin. Tránh ghép trực tiếp nội dung do người dùng kiểm soát vào lệnh shell; truyền dữ liệu qua tham số an toàn và kiểm tra định dạng.
- Không chạy workflow có quyền phát hành trên nội dung chưa được tin cậy. Tách trigger kiểm tra mã từ fork khỏi trigger phát hành được kiểm soát.

Ví dụ, một pull request có thể chạy lint, unit test và SAST trên runner tạm thời với quyền chỉ đọc. Sau khi thay đổi được review và hợp nhất vào nhánh được bảo vệ, pipeline phát hành mới chạy job có quyền ghi registry. Việc tách này giới hạn tác động nếu mã kiểm thử trong pull request có hành vi độc hại.

## 6. Bảo vệ runner và môi trường thực thi

Runner là nơi thực thi mã. Một runner dùng chung, lưu workspace hoặc credential giữa nhiều job có thể biến một job bị xâm nhập thành bàn đạp cho job tiếp theo. Đối với runner tự quản lý, cần kiểm soát cả máy chủ, image hệ điều hành, tài khoản dịch vụ, mạng, bản vá và cơ chế hủy môi trường.

Ưu tiên runner tạm thời cho job nhạy cảm: tạo môi trường mới cho mỗi job, cấp đúng quyền cần thiết, thu hồi credential và hủy môi trường sau khi hoàn tất. Nếu buộc phải dùng runner lâu dài, hãy cô lập theo mức tin cậy, không chạy đồng thời job không liên quan trên cùng tài khoản hoặc workspace, làm sạch dữ liệu và tái tạo runner định kỳ. Việc xóa thư mục làm việc đơn thuần không đủ nếu tiến trình, cache, socket hoặc credential còn tồn tại ở nơi khác.

Giới hạn kết nối mạng theo nhu cầu. Job biên dịch có thể cần truy cập kho dependency được cho phép, nhưng không nhất thiết cần truy cập mạng quản trị hoặc endpoint của môi trường sản xuất. Theo dõi thay đổi image runner, quyền hệ điều hành và cấu hình mạng. Không đặt secret sản xuất lên runner chỉ để chạy kiểm thử thông thường.

## 7. Quản lý dependency và công cụ xây dựng

Dependency là một phần của chuỗi cung ứng phần mềm. Một gói trực tiếp có thể kéo theo nhiều dependency bắc cầu; một công cụ build hoặc action trong workflow cũng có thể thực thi mã với quyền của job. Vì vậy, danh sách dependency cần bao gồm thư viện ứng dụng, plugin, action, image nền, compiler và công cụ cài đặt.

Nên dùng lockfile và phiên bản được kiểm soát để các lần xây dựng có kết quả tái lập. Với dependency quan trọng, ghi nhận nguồn, phiên bản và digest; xác minh checksum hoặc chữ ký khi hệ sinh thái cung cấp. Dùng registry hoặc proxy nội bộ có chính sách lưu trữ, kiểm soát nguồn và khả năng chặn gói không được phê duyệt. Tránh tải script mới nhất từ URL không cố định rồi thực thi trực tiếp trong runner.

SCA giúp đối chiếu thành phần với dữ liệu lỗ hổng đã biết. SBOM cung cấp danh sách thành phần để điều tra và đánh giá ảnh hưởng khi một lỗ hổng mới được công bố. Cả hai phụ thuộc vào chất lượng dữ liệu đầu vào: lockfile thiếu, bước build tải thêm thành phần động hoặc công cụ không nhận diện được một định dạng sẽ làm kết quả thiếu chính xác. Cần tạo SBOM từ artifact hoặc quy trình build có thể truy nguyên, rồi lưu cùng thông tin phiên bản và digest.

## 8. Bảo vệ secret và danh tính của pipeline

Secret nên được cấp theo nguyên tắc đặc quyền tối thiểu: đúng job, đúng môi trường, đúng thao tác và trong thời gian ngắn nhất có thể. Không dùng một token dài hạn có quyền quản trị cho mọi workflow. Khi nền tảng hỗ trợ, ưu tiên danh tính liên kết và credential ngắn hạn, chẳng hạn OIDC để job yêu cầu token có điều kiện từ hệ thống đích. Ràng buộc việc cấp token theo repository, nhánh, workflow, môi trường hoặc các thuộc tính mà nền tảng có thể xác minh.

Không cấp secret phát hành cho pull request từ fork hoặc nội dung chưa được tin cậy. Tách secret kiểm thử khỏi secret sản xuất. Tránh ghi secret vào file cấu hình, tham số dòng lệnh, artifact, cache hoặc log. Cơ chế che chuỗi trong log chỉ là lớp hỗ trợ: nó có thể không nhận ra giá trị đã biến đổi, mã hóa hoặc chia nhỏ. Nếu nghi ngờ secret bị lộ, cần thu hồi hoặc xoay vòng credential, xem lại log truy cập và đánh giá những hệ thống mà credential đó có thể truy cập.

Mỗi danh tính máy cần có chủ sở hữu, mục đích, phạm vi quyền, thời hạn và quy trình thu hồi. Ghi nhận việc cấp token và thao tác nhạy cảm để có thể xác định job nào đã dùng danh tính nào. Không chia sẻ danh tính triển khai giữa nhiều ứng dụng nếu điều đó làm mất khả năng giới hạn phạm vi hoặc truy nguyên.

## 9. Bảo đảm tính toàn vẹn và nguồn gốc artifact

Artifact cần được định danh bằng digest, lưu trong registry có kiểm soát quyền ghi và tránh bị ghi đè âm thầm. Khi có thể, hãy xây dựng một lần rồi quảng bá đúng artifact đó qua các môi trường. Không biên dịch lại riêng cho production sau khi đã kiểm tra một bản khác, vì hai lần build có thể sử dụng dependency, tham số hoặc mã nguồn khác nhau.

Chữ ký và attestation bổ sung bằng chứng về artifact. Chữ ký cho phép xác minh artifact có khớp với khóa ký hay không. Attestation hoặc provenance mô tả cách artifact được tạo ra, chẳng hạn nguồn commit, workflow, builder, dependency và digest đầu ra. Hệ thống triển khai cần kiểm tra chữ ký, danh tính bên ký và các thuộc tính provenance theo chính sách trước khi chấp nhận artifact.

Các bằng chứng này chỉ có ý nghĩa khi khóa ký và quy trình tạo bằng chứng được bảo vệ. Nếu runner bị chiếm quyền và được phép ký tùy ý, chữ ký hợp lệ vẫn có thể gắn với artifact độc hại. Vì vậy, cần tách quyền build khỏi quyền ký hoặc phát hành khi phù hợp, giới hạn danh tính được phép ký, bảo vệ khóa và kiểm toán việc sử dụng khóa. Xác minh phải gắn với digest chính xác của artifact sắp triển khai.

## 10. Thiết kế security gate có thể vận hành

Security gate là điều kiện quyết định pipeline có được đi tiếp hay không. Gate hiệu quả phải có chính sách rõ ràng, dữ liệu kiểm tra đáng tin và người chịu trách nhiệm xử lý. Có thể bố trí các gate theo giai đoạn:

1. **Trước khi hợp nhất:** kiểm tra định dạng, kiểm thử, SAST, secret scanning và chính sách thay đổi workflow.
2. **Trong lúc xây dựng:** xác minh dependency, kiểm tra cấu hình build, tạo SBOM và ghi nhận nguồn gốc.
3. **Trước khi phát hành:** quét artifact hoặc image, xác minh digest, chữ ký và provenance; áp dụng ngưỡng rủi ro đã thống nhất.
4. **Trước khi triển khai:** kiểm tra môi trường đích, phê duyệt cần thiết, danh tính triển khai và việc artifact được phép phát hành.

Không phải mọi cảnh báo đều cần cùng một phản ứng. Chính sách có thể dựa trên mức độ nghiêm trọng, khả năng khai thác, mức phơi lộ, phạm vi ảnh hưởng và biện pháp giảm thiểu. Ví dụ, một lỗ hổng nghiêm trọng trong thành phần có thể truy cập từ mạng và nằm trên đường thực thi chính có thể phải chặn phát hành; cảnh báo ít rủi ro hơn có thể tạo ticket với thời hạn xử lý. Tiêu chí cần được ghi thành chính sách để các nhóm áp dụng nhất quán.

Ngoại lệ phải có lý do, người chịu trách nhiệm, phạm vi, biện pháp bù trừ và ngày hết hạn. Không nên biến việc bỏ qua cảnh báo thành thao tác mặc định hoặc cho phép người tạo thay đổi tự phê duyệt ngoại lệ của chính mình. Khi hết hạn, pipeline cần đánh giá lại thay vì tiếp tục chấp nhận ngoại lệ vô thời hạn.

Gate cũng phải có cơ chế xử lý khi dịch vụ quét không khả dụng. Với kiểm tra bắt buộc có tác động lớn, chính sách nên quy định rõ khi nào pipeline dừng, khi nào được phép tiếp tục theo quy trình khẩn cấp và bằng chứng nào phải được bổ sung. Tránh cấu hình “không có kết quả thì coi như đạt” vì trạng thái không xác định có thể bị hiểu nhầm thành an toàn.

## 11. Kiểm soát và kiểm toán bước triển khai

Triển khai là thời điểm pipeline sử dụng quyền có tác động trực tiếp đến dịch vụ. Nên tách môi trường phát triển, staging và production; đặt điều kiện truy cập riêng cho production; yêu cầu phê duyệt theo mức độ rủi ro; và dùng danh tính triển khai có phạm vi hẹp. Việc phê duyệt cần gắn với một phiên bản hoặc digest cụ thể để tránh tình trạng người duyệt một artifact nhưng pipeline lại triển khai artifact khác.

Một bản ghi triển khai hữu ích nên cho biết ai hoặc workflow nào yêu cầu triển khai, ai phê duyệt, thời điểm, môi trường đích, commit nguồn, artifact digest, phiên bản workflow, kết quả xác minh chữ ký/provenance và kết quả triển khai. Log cần được bảo vệ khỏi sửa đổi bởi chính danh tính thực hiện triển khai. Khi xảy ra sự cố, các bản ghi này giúp truy nguyên phạm vi ảnh hưởng và xác định bản artifact cần thu hồi.

Đối với triển khai khẩn cấp, vẫn cần ghi nhận người thực hiện, lý do, phạm vi thay đổi và bước rà soát sau sự kiện. Quy trình khẩn cấp không nên trở thành đường vòng thường xuyên bỏ qua kiểm tra và phê duyệt.

## 12. Ví dụ một luồng CI/CD có nhiều lớp bảo vệ

Luồng sau minh họa cách ghép các lớp kiểm soát. Đây là mô hình tham khảo; tên bước và cách cấu hình cụ thể phụ thuộc nền tảng CI/CD đang sử dụng.

```yaml
pull_request:
  runner: ephemeral-untrusted
  permissions:
    source: read
  steps:
    - validate_workflow_changes
    - lint_and_test
    - sast_scan
    - secret_scan
  secrets: none

protected_branch_build:
  runner: ephemeral-build
  permissions:
    source: read
    artifact_registry: write
  steps:
    - checkout_reviewed_commit
    - resolve_locked_dependencies
    - dependency_scan
    - build_once
    - generate_sbom_and_provenance
    - scan_artifact
    - sign_artifact_with_scoped_identity
    - publish_immutable_digest

production_deploy:
  runner: ephemeral-deploy
  permissions:
    artifact_registry: read
    production_deploy: scoped
  steps:
    - verify_artifact_digest_signature_and_provenance
    - evaluate_release_policy
    - require_environment_approval
    - deploy_the_verified_digest
    - record_deployment_evidence
```

Điểm cần chú ý trong ví dụ là ba miền quyền được tách biệt. Pull request chỉ có quyền đọc mã và không nhận secret. Job build được phép xuất bản artifact nhưng không có quyền triển khai production. Job triển khai chỉ đọc artifact đã xuất bản, xác minh bằng chứng rồi triển khai đúng digest đã được phê duyệt. Trong triển khai thực tế, quyền có thể được cấp qua token ngắn hạn và phải được ràng buộc với danh tính workflow hoặc môi trường tương ứng.

## 13. Vận hành, đo lường và cải tiến

Phòng vệ nhiều lớp cần được duy trì khi repository, dependency, runner và nền tảng thay đổi. Nhóm vận hành nên định kỳ rà soát quyền của workflow, danh tính máy, secret, runner tự quản lý, action/plugin được ghim, registry và quy tắc gate. Khi có cảnh báo về dependency hoặc công cụ, cần xác định các artifact đã phát hành có chứa thành phần bị ảnh hưởng hay không bằng SBOM và provenance.

Một số chỉ số có thể giúp đánh giá chất lượng vận hành:

- Tỷ lệ repository áp dụng review bắt buộc cho thay đổi workflow và cấu hình bảo mật.
- Tỷ lệ job nhạy cảm chạy trên runner tạm thời và có quyền được giới hạn.
- Tỷ lệ dependency được khóa phiên bản và có thông tin nguồn hoặc digest.
- Tỷ lệ artifact phát hành có SBOM, chữ ký và provenance có thể xác minh.
- Thời gian xử lý cảnh báo nghiêm trọng và số ngoại lệ đã quá hạn.
- Tỷ lệ triển khai production truy được về digest, commit, workflow và người phê duyệt.

Chỉ số cần phản ánh mức độ bao phủ và chất lượng bằng chứng, không chỉ đếm số lần chạy công cụ. Ví dụ, số lượt quét tăng không có ý nghĩa nếu job có thể bị bỏ qua hoặc kết quả không gắn với artifact được triển khai. Nên diễn tập tình huống secret bị lộ, runner bị xâm nhập hoặc artifact bị thay thế để kiểm tra khả năng thu hồi credential, dừng phát hành, xác định bản bị ảnh hưởng và khôi phục dịch vụ.

## 14. Nguyên tắc áp dụng

Khi thiết kế hoặc rà soát một pipeline, hãy lần theo luồng từ commit đến môi trường đích và xác định ranh giới tin cậy ở từng bước. Với mỗi bước, ghi rõ đầu vào, danh tính, quyền, secret, đầu ra và bằng chứng. Sau đó áp dụng các lớp kiểm soát phù hợp: bảo vệ nguồn và workflow; cô lập runner; kiểm soát dependency; giới hạn secret; tạo artifact bất biến có nguồn gốc; áp dụng security gate; và kiểm toán triển khai.

Một công cụ kiểm tra chỉ trả lời được câu hỏi nằm trong phạm vi của nó. Mức bảo vệ của pipeline phụ thuộc vào việc các kiểm soát kỹ thuật, quyền truy cập, quy trình phê duyệt và bằng chứng kiểm toán có liên kết với nhau hay không. Khi một lớp thất bại, lớp khác cần đủ độc lập để phát hiện, ngăn chặn hoặc giới hạn tác động trước khi thay đổi đi đến môi trường sản xuất.
