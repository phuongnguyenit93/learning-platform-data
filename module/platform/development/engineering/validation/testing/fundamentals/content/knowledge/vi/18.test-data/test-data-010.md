# Lưu seed hoặc đầu vào gây lỗi để chạy lại

## Mục tiêu học tập

Một lỗi được phát hiện trong kiểm thử chỉ có thể được điều tra hiệu quả khi nhóm tái hiện được điều kiện đã làm lỗi xuất hiện. Nếu lần chạy thất bại dùng dữ liệu ngẫu nhiên, trạng thái cơ sở dữ liệu không được ghi lại hoặc môi trường đã thay đổi, người khác có thể chạy lại cùng test nhưng không thấy lỗi. Khi đó nhóm mất thời gian đoán dữ liệu, tranh luận về nguyên nhân và có nguy cơ đóng lỗi khi chưa đủ bằng chứng.

Lưu seed hoặc đầu vào gây lỗi là cách giữ lại thông tin cần thiết để tái lập một lần chạy. Việc này bao gồm dữ liệu khởi tạo, đầu vào, trạng thái liên quan, cấu hình, phiên bản, nguồn ngẫu nhiên và các sự kiện cần thiết theo đúng phạm vi. Mục tiêu là giúp một người khác có thể tái tạo cùng điều kiện, quan sát lại failure, xác minh bản sửa và đưa trường hợp đó vào bộ hồi quy.

Sau bài học, người học có thể:

- Phân biệt dữ liệu seed, fixture, snapshot, đầu vào gây lỗi và random seed.
- Xác định những thông tin cần lưu để tái lập một failure.
- Chọn cách lưu dữ liệu khởi tạo phù hợp: script, fixture, snapshot hoặc dữ liệu tham chiếu.
- Ghi nhận đầu vào, trạng thái, phiên bản, môi trường và nguồn ngẫu nhiên.
- Tái hiện lỗi theo quy trình có kiểm soát và giảm thiểu đầu vào để tìm điều kiện tối thiểu.
- Bảo đảm việc chạy lại có tính xác định, không phụ thuộc ngầm vào thứ tự hoặc dữ liệu dùng chung.
- Bảo vệ dữ liệu nhạy cảm, quản lý vòng đời seed và tích hợp replay vào kiểm thử hồi quy.

## 1. Vì sao cần lưu seed hoặc đầu vào gây lỗi?

Hãy tưởng tượng một test ngẫu nhiên tạo giỏ hàng với nhiều sản phẩm, áp dụng mã giảm giá, thay đổi địa chỉ và gửi yêu cầu thanh toán. Test thất bại vì tổng tiền cuối cùng sai. Nếu log chỉ ghi “expected 450.000, actual 480.000”, nhóm chưa biết:

- Giỏ hàng có những sản phẩm nào và giá tại thời điểm chạy ra sao?
- Mã giảm giá còn hiệu lực và còn lượt không?
- Địa chỉ thuộc vùng giao nào?
- Trạng thái đơn hàng trước khi gửi request là gì?
- Request đã được gửi một lần hay nhiều lần?
- Test chạy trên build, cấu hình và dữ liệu nào?
- Giá trị ngẫu nhiên nào đã tạo ra tình huống đó?

Khi không giữ lại các thông tin này, việc chạy lại có thể tạo một giỏ hàng khác, trạng thái khác hoặc một đường đi khác. Failure ban đầu có thể biến mất mà nguyên nhân vẫn còn.

Lưu seed và đầu vào giúp:

- **Tái lập:** tạo lại cùng dữ liệu và điều kiện cần thiết.
- **Điều tra:** xác định yếu tố nào dẫn đến failure.
- **Xác minh sửa lỗi:** chạy lại chính trường hợp đã phát hiện defect.
- **Hồi quy:** giữ trường hợp thành test lâu dài để phát hiện lỗi quay lại.
- **Chia sẻ:** giúp người khác trong nhóm kiểm tra mà không cần suy đoán dữ liệu.
- **Kiểm toán:** biết bằng chứng đến từ lần chạy, build và nguồn dữ liệu nào.

Một kết quả chạy lại không nhất thiết phải giống từng byte log hoặc cùng thời gian thực thi. Điều quan trọng là điều kiện có liên quan đến lỗi được tái tạo và hành vi cần kiểm tra có thể được quan sát lại.

## 2. Phân biệt các khái niệm

Từ seed có thể được dùng với nhiều nghĩa trong công việc kiểm thử. Cần ghi rõ loại seed để người khác biết phải khôi phục điều gì.

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Dữ liệu seed (data seed) | Dữ liệu khởi tạo để đưa hệ thống vào trạng thái cần kiểm tra | Tài khoản, sản phẩm, đơn hàng, tồn kho |
| Fixture | Tập dữ liệu và bước thiết lập có thể dùng lại cho test | Tạo khách hàng, giỏ hàng và mã giảm giá |
| Đầu vào gây lỗi (failing input) | Dữ liệu hoặc request cụ thể làm test thất bại | JSON request có số lượng 0 |
| Random seed | Giá trị khởi tạo bộ sinh số giả ngẫu nhiên để tái tạo chuỗi lựa chọn | Seed 481516 tạo cùng dãy dữ liệu trong cùng generator/version |
| Snapshot | Ảnh chụp trạng thái dữ liệu hoặc môi trường tại một thời điểm | Bản dump cơ sở dữ liệu test đã lọc |
| Test artifact | Tệp hoặc bằng chứng của lần chạy | Log, trace, request, response, báo cáo |
| Replay manifest | Bản mô tả các thành phần cần thiết để chạy lại | Build, môi trường, seed ID, input file và random seed |

Các khái niệm có thể kết hợp. Một replay có thể dùng data seed để tạo trạng thái, failing input để kích hoạt lỗi và random seed để tái tạo thứ tự dữ liệu được sinh.

### 2.1. Data seed và random seed không giống nhau

**Data seed** tạo ra trạng thái nghiệp vụ ban đầu, chẳng hạn một tài khoản có số dư 1.000.000 VND. **Random seed** khởi tạo bộ sinh số giả ngẫu nhiên để các giá trị hoặc lựa chọn ngẫu nhiên có thể lặp lại.

Một test có thể cần cả hai:

- Data seed tạo hai tài khoản và một giao dịch ở trạng thái chờ.
- Random seed tạo cùng chuỗi request ID hoặc thứ tự thao tác.
- Failing input là request chuyển tiền cụ thể làm lộ lỗi.

Chỉ lưu random seed không đủ nếu dữ liệu cơ sở đã thay đổi. Chỉ lưu database seed cũng chưa đủ nếu test còn dùng random generator để chọn thời điểm, dữ liệu hoặc thứ tự chạy.

### 2.2. Lưu đầu vào không đồng nghĩa lưu toàn bộ môi trường

Một request gây lỗi có thể tái hiện được ở unit test nhưng không tái hiện được ở hệ thống tích hợp vì trạng thái phụ thuộc, phiên bản dịch vụ, feature flag hoặc đồng hồ khác nhau. Hãy xác định mức tái lập cần thiết: hàm, service, API, luồng hệ thống hay tương tác nhiều dịch vụ.

Không phải lúc nào cũng cần snapshot toàn bộ hệ thống. Lưu đúng các điều kiện có liên quan thường dễ bảo trì và an toàn hơn. Tuy nhiên, nếu failure phụ thuộc trạng thái phức tạp, snapshot có kiểm soát có thể cần thiết.

## 3. Xác định những gì cần lưu

Không có một danh sách duy nhất phù hợp cho mọi lỗi. Hãy lưu thông tin đủ để trả lời câu hỏi: “Người khác cần điều gì để tạo lại điều kiện gây lỗi và biết họ đang chạy cùng trường hợp?”

### 3.1. Nhận diện lần chạy

Mỗi lần chạy nên có định danh riêng:

- Execution ID hoặc run ID.
- Test ID và defect ID nếu đã có.
- Thời điểm bắt đầu và kết thúc.
- Người, worker hoặc pipeline thực hiện.
- Trạng thái PASS, FAIL, BLOCKED hoặc NOT RUN.
- Liên kết đến log, trace, báo cáo và artifact.

Định danh này giúp nối đầu vào với bằng chứng. Tránh dùng tên tệp chung như latest.json nếu nhiều lần chạy có thể ghi đè nhau.

### 3.2. Phiên bản và môi trường

Ghi lại:

- Commit, build hoặc image digest của ứng dụng.
- Phiên bản schema và migration cơ sở dữ liệu.
- Phiên bản test code, framework và dependency quan trọng.
- Môi trường, endpoint và cấu hình liên quan.
- Feature flag, locale, múi giờ và đơn vị đo.
- Phiên bản dịch vụ phụ thuộc nếu chúng ảnh hưởng kết quả.
- Loại thiết bị, trình duyệt hoặc runtime nếu cần.

Tên nhánh hoặc nhãn staging đơn lẻ có thể không đủ. Nếu có thể, lưu commit hoặc digest bất biến để biết chính xác artifact đã chạy.

### 3.3. Dữ liệu và trạng thái ban đầu

Lưu hoặc mô tả:

- Bản ghi cần thiết và quan hệ giữa chúng.
- ID của tài khoản, sản phẩm, đơn hàng hoặc giao dịch.
- Trạng thái trước khi thao tác.
- Giá trị đầu vào và giá trị sau chuẩn hóa.
- Dữ liệu phụ thuộc như quota, số dư, tồn kho hoặc số lần thử.
- Dữ liệu cần có nhưng không được phép ghi vào artifact vì nhạy cảm; khi đó lưu tham chiếu đến nguồn an toàn hoặc hướng dẫn tạo mới.

Đối với dữ liệu có thể thay đổi theo thời gian, lưu cả giá trị và thời điểm tham chiếu. Ví dụ mã giảm giá còn hạn lúc test chạy có thể đã hết hạn khi chạy lại vài ngày sau.

### 3.4. Đầu vào và chuỗi sự kiện

Với API hoặc message, lưu:

- Method, route hoặc tên message.
- Header cần thiết nhưng đã loại bỏ thông tin bí mật.
- Payload nguyên gốc hoặc bản đã khử dữ liệu nhạy cảm mà vẫn giữ cấu trúc gây lỗi.
- Query parameter.
- Request ID, correlation ID và idempotency key giả lập.
- Thứ tự request, retry và thời gian giữa các sự kiện nếu liên quan.

Với UI, lưu các hành động, dữ liệu nhập, trạng thái màn hình và bước trước khi lỗi xuất hiện. Screenshot có thể bổ sung nhưng thường không thay thế được dữ liệu đầu vào và trạng thái hệ thống.

### 3.5. Ngẫu nhiên, thời gian và đồng thời

Nếu test dùng yếu tố không xác định, ghi lại:

- Random seed và thuật toán/generator version.
- Clock hoặc thời điểm giả lập.
- Múi giờ.
- Thứ tự sự kiện.
- Số worker hoặc luồng chạy song song.
- Các điểm đồng bộ hoặc khoảng chờ quan trọng.
- Lịch sử retry hoặc timeout.

Một random seed có thể tái tạo cùng chuỗi số trong cùng generator và phiên bản, nhưng không bảo đảm chuỗi giống nhau nếu thuật toán, thứ tự gọi hoặc phiên bản thư viện thay đổi. Vì vậy, lưu cả generator/version và tốt nhất là lưu luôn failing input đã sinh ra.

## 4. Chọn cách lưu seed

Có nhiều cách lưu dữ liệu khởi tạo. Chọn theo kích thước, tính ổn định, mức phụ thuộc và yêu cầu bảo mật.

| Cách lưu | Phù hợp khi | Điểm cần chú ý |
| --- | --- | --- |
| Script tạo dữ liệu | Dữ liệu có cấu trúc và có thể dựng lại từ đầu | Script phải idempotent hoặc có cách reset rõ |
| Fixture JSON/YAML/CSV | Dữ liệu nhỏ, dễ review và dùng lại | Không lưu bí mật hoặc dữ liệu cá nhân thật |
| SQL seed | Cần tạo quan hệ hoặc trạng thái trong database test | Phụ thuộc schema, thứ tự insert và migration |
| Snapshot database | Trạng thái phức tạp, khó dựng lại bằng script | Kích thước, phiên bản, tính nhất quán và bảo mật |
| API setup sequence | Cần tạo dữ liệu qua hợp đồng công khai của service | Thứ tự request, quyền và side effect |
| Event/message fixture | Lỗi phụ thuộc sự kiện hoặc message queue | Giữ schema version, partition key và thứ tự cần thiết |
| Random seed + failing input | Lỗi phát sinh từ dữ liệu sinh ngẫu nhiên | Cần giữ generator/version và input thực tế |

### 4.1. Script tạo dữ liệu

Script seed có thể tạo tài khoản, sản phẩm và đơn hàng theo một trạng thái đã định. Ưu điểm là có thể review, thay đổi và chạy trên nhiều môi trường test.

Script nên:

- Khai báo dữ liệu cần tạo một cách rõ ràng.
- Có định danh ổn định hoặc namespace theo run.
- Kiểm tra điều kiện trước khi tạo.
- Xử lý khi chạy lại mà không nhân đôi dữ liệu ngoài ý muốn.
- Ghi lại ID dữ liệu được tạo.
- Có bước dọn dẹp hoặc reset phù hợp.

### 4.2. Fixture tĩnh

Fixture tĩnh phù hợp với request, payload, cấu hình nhỏ hoặc tập bản ghi đơn giản. Ví dụ, một tệp JSON có thể chứa payload làm lỗi parser. Tên fixture nên thể hiện mục tiêu và liên kết đến test/defect, chẳng hạn failing-input-null-date.json.

Tránh đưa dữ liệu môi trường thật vào fixture. Dùng ID giả lập và giá trị đã khử dữ liệu.

### 4.3. Snapshot

Snapshot lưu trạng thái ở mức rộng hơn. Nó hữu ích khi failure phụ thuộc nhiều quan hệ dữ liệu hoặc trạng thái khó tái tạo bằng script.

Trước khi dùng snapshot, cần xác định:

- Snapshot được tạo từ phiên bản schema nào.
- Nó có nhất quán giữa các bảng hoặc dịch vụ không.
- Có dữ liệu cá nhân, bí mật hoặc token không.
- Có thể khôi phục trong môi trường cô lập không.
- Kích thước và thời hạn lưu giữ.
- Cách cập nhật khi schema hoặc ứng dụng thay đổi.

Không dùng snapshot production nguyên bản làm dữ liệu test. Nếu cần dữ liệu có cấu trúc giống production, tạo bản đã khử nhận dạng và được phê duyệt theo chính sách.

## 5. Lưu đầu vào gây lỗi

Đầu vào gây lỗi là dữ liệu cụ thể mà khi kết hợp với điều kiện liên quan đã làm xuất hiện failure. Mục tiêu là giữ lại đầu vào đủ để tái hiện, không nhất thiết phải giữ mọi dữ liệu không liên quan.

### 5.1. Lưu payload gốc

Với lỗi API, giữ:

- Payload gây lỗi.
- Header cần thiết đã loại bỏ token và cookie.
- Query parameter.
- Method và endpoint.
- Response thực tế.
- Expected result theo hợp đồng.
- Build và thời điểm chạy.

Nếu payload chứa dữ liệu nhạy cảm, tạo bản đã khử dữ liệu nhưng bảo toàn thuộc tính gây lỗi, ví dụ độ dài, kiểu, quan hệ hoặc mẫu ký tự. Ghi rõ bản lưu là raw hay sanitized để người đọc không nhầm.

### 5.2. Giữ ngữ cảnh xung quanh đầu vào

Một payload có thể chỉ gây lỗi khi trạng thái ban đầu thỏa điều kiện. Ví dụ số lượng 1 có thể hợp lệ nếu tồn kho còn 1, nhưng gây race condition khi hai request cùng đọc tồn kho 1. Vì vậy, cần lưu:

- Trạng thái tồn kho trước request.
- Số request đồng thời.
- Thứ tự hoặc điểm đồng bộ.
- Kết quả của từng request.
- Trạng thái tồn kho sau khi hoàn tất.

Chỉ lưu body của một request sẽ không đủ để tái hiện tình huống cạnh tranh.

### 5.3. Lưu dữ liệu sau chuẩn hóa khi cần

Một số lỗi phát sinh sau khi parser hoặc validator chuyển đổi dữ liệu. Lưu payload thô giúp tái hiện ở ranh giới đầu vào; lưu thêm giá trị sau parse/normalize giúp khoanh vùng tầng gây lỗi.

Ví dụ chuỗi ngày "2026-02-30" có thể bị parser chuyển thành ngày khác thay vì từ chối. Cần giữ chuỗi gốc và giá trị parser tạo ra nếu quan sát được.

## 6. Lưu random seed và tái tạo dữ liệu ngẫu nhiên

Kiểm thử dựa trên property-based testing, fuzzing hoặc generator thường tạo nhiều dữ liệu. Khi một trường hợp thất bại, random seed có thể giúp tái tạo chuỗi lựa chọn.

### 6.1. Ghi những gì ngoài random seed

Lưu:

- Giá trị random seed.
- Tên generator và phiên bản.
- Phiên bản thư viện property-based/fuzzing.
- Cấu hình giới hạn số lần sinh.
- Kích thước hoặc độ sâu dữ liệu.
- Bộ lọc hoặc constraint sinh dữ liệu.
- Input cuối cùng đã gây lỗi.

Input cuối cùng đặc biệt quan trọng vì thay đổi số lần gọi generator hoặc thứ tự test có thể làm chuỗi ngẫu nhiên thay đổi.

### 6.2. Ví dụ tạo dữ liệu có seed

~~~python
import random

seed_value = 481516
random.seed(seed_value)

amounts = [random.randint(0, 1_000_000) for _ in range(5)]
print(amounts)
~~~

Trong cùng môi trường và cách gọi generator, seed giúp tái tạo dãy số. Nếu test được sửa để gọi random thêm một lần trước đó, các giá trị tiếp theo có thể thay đổi. Khi một giá trị cụ thể đã làm lỗi, hãy lưu chính giá trị đó trong failing input để có thể chạy lại độc lập.

### 6.3. Shrinking và giảm thiểu đầu vào

Một framework property-based có thể tự thu nhỏ đầu vào thất bại về trường hợp đơn giản hơn. Ví dụ một danh sách 200 phần tử làm lỗi có thể được rút còn 3 phần tử. Quá trình này thường được gọi là shrinking.

Nếu framework không hỗ trợ, có thể giảm thủ công:

1. Loại bỏ phần tử hoặc trường không cần thiết.
2. Giảm số lượng, độ dài hoặc độ sâu.
3. Thay giá trị phức tạp bằng giá trị đơn giản.
4. Giữ nguyên điều kiện để failure vẫn xuất hiện.
5. Kiểm tra lại sau mỗi thay đổi.

Kết quả mong muốn là một **minimal failing input**: đầu vào nhỏ hơn, dễ hiểu hơn nhưng vẫn tái hiện được lỗi. Không phải mọi lỗi đều có một đầu vào tối thiểu duy nhất.

### 6.4. Không chỉ lưu seed rồi bỏ input

Random seed có thể không đủ khi generator thay đổi hoặc test phụ thuộc trạng thái. Hãy lưu cả seed và input cụ thể đã thất bại. Seed giúp tái tạo quá trình sinh; input giúp tái tạo trường hợp gây lỗi trực tiếp.

## 7. Quy trình tái lập một failure

Một quy trình replay rõ ràng giúp giảm khác biệt giữa người phát hiện và người điều tra.

### Bước 1: Xác nhận artifact

Kiểm tra build, commit, test code và schema. Nếu muốn tái hiện lỗi ban đầu, chạy trên phiên bản đã ghi trong báo cáo. Nếu muốn xác minh bản sửa, chạy trên build mới và ghi riêng kết quả.

### Bước 2: Chuẩn bị môi trường cô lập

Dùng môi trường test phù hợp, endpoint và cấu hình đã ghi. Kiểm tra dịch vụ phụ thuộc và quyền truy cập. Không chạy lại seed có side effect trên hệ thống production.

### Bước 3: Khôi phục dữ liệu ban đầu

Chạy script seed, nạp fixture hoặc restore snapshot. Xác minh trạng thái trước khi gửi failing input. Ghi ID của các bản ghi thực tế đã tạo.

### Bước 4: Khôi phục yếu tố thời gian và ngẫu nhiên

Đặt clock giả lập nếu lỗi phụ thuộc thời gian; thiết lập random seed và generator version nếu cần. Nếu lỗi phụ thuộc đồng thời, chuẩn bị số worker, thứ tự và barrier.

### Bước 5: Chạy đúng đầu vào

Gửi request hoặc thực hiện thao tác theo đúng thứ tự. Không tự thay dữ liệu cho “gần giống” nếu chưa đánh giá tác động. Nếu phải điều chỉnh, ghi lại khác biệt.

### Bước 6: Quan sát và so sánh

Đối chiếu actual result với expected result. Kiểm tra trạng thái dữ liệu sau thao tác, log, trace và các side effect cần thiết.

### Bước 7: Lưu kết quả replay

Ghi replay run ID, build, môi trường, seed, fixture version, input hash hoặc artifact reference và kết luận. Nếu không tái hiện được, ghi điều kiện khác biệt thay vì xóa bằng chứng ban đầu.

~~~mermaid
flowchart TD
    F[Failure được phát hiện] --> C[Thu thập input, seed và ngữ cảnh]
    C --> M[Tạo replay manifest]
    M --> E[Khôi phục build, môi trường và dữ liệu]
    E --> V{Tiền điều kiện đúng?}
    V -->|Không| R[Điều chỉnh setup và ghi sai khác]
    R --> E
    V -->|Có| X[Chạy lại failing input]
    X --> O[So sánh kết quả và trạng thái]
    O --> P{Failure tái hiện?}
    P -->|Có| S[Lưu bằng chứng và giảm thiểu input]
    P -->|Không| I[Điều tra khác biệt môi trường hoặc trạng thái]
    S --> T[Đưa trường hợp ổn định vào regression]
    I --> M
~~~

## 8. Ví dụ xuyên suốt: lỗi tạo giao dịch trùng khi retry

Giả sử API chuyển tiền nhận một request có idempotency key. Khi client gửi request, server ghi nợ tài khoản nguồn, nhưng response bị timeout. Client gửi lại cùng yêu cầu. Một defect khiến hệ thống ghi nợ lần thứ hai.

### 8.1. Failure ban đầu

Điều kiện:

- Tài khoản nguồn có số dư 2.000.000 VND.
- Tài khoản nhận có số dư 500.000 VND.
- Số tiền chuyển là 300.000 VND.
- Request ID là REQ-TRF-481.
- Response của request đầu bị trì hoãn hoặc mất sau khi giao dịch đã được ghi nhận.
- Client gửi lại request với cùng idempotency key.

Kết quả quan sát:

- Tài khoản nguồn bị trừ 600.000 VND thay vì 300.000 VND.
- Có hai giao dịch logic cho một yêu cầu.

### 8.2. Data seed

Seed phải tạo:

| Bản ghi | Trạng thái ban đầu |
| --- | --- |
| ACC-SRC-01 | Số dư 2.000.000 VND, đang hoạt động |
| ACC-DST-02 | Số dư 500.000 VND, đang hoạt động |
| Request registry | Chưa có REQ-TRF-481 |
| Ledger | Chưa có giao dịch cho request này |

### 8.3. Failing input và sự kiện

~~~json
{
  "requestId": "REQ-TRF-481",
  "sourceAccount": "ACC-SRC-01",
  "destinationAccount": "ACC-DST-02",
  "amount": 300000,
  "currency": "VND"
}
~~~

Chuỗi sự kiện cần tái tạo:

1. Gửi request lần đầu.
2. Cho phép server xử lý và ghi giao dịch.
3. Làm response timeout trước khi client nhận được.
4. Gửi lại cùng payload và cùng idempotency key.
5. Đọc ledger và số dư của hai tài khoản.

### 8.4. Expected result

- Chỉ có một giao dịch logic với request ID đó.
- Tài khoản nguồn còn 1.700.000 VND.
- Tài khoản nhận có 800.000 VND.
- Request retry trả lại kết quả giao dịch đã có hoặc phản hồi tương đương theo hợp đồng.

### 8.5. Manifest tái lập

~~~yaml
replayId: REPLAY-TRF-481
defectId: DEF-TRF-092
testId: TC-TRANSFER-IDEMPOTENCY-04
applicationBuild: 4.8.2
databaseSchema: 2026.11.3
environment: isolated-staging
fixture: transfer-retry-seed-v2
input: transfer-retry-481.json
clock: fixed-test-clock-2026-11-22T10:00:00Z
randomSeed: 481516
execution:
  workers: 1
  sequence:
    - submit-request
    - commit-transaction
    - delay-response
    - retry-same-request
expected:
  ledgerEntries: 1
  sourceBalance: 1700000
  destinationBalance: 800000
~~~

Manifest này là bản mô tả minh họa. Trong hệ thống thật, không lưu secret, token hoặc dữ liệu tài khoản thật vào tệp manifest. Các ID phải trỏ đến fixture an toàn trong môi trường kiểm thử.

### 8.6. Sau khi sửa

Chạy lại cùng seed và chuỗi sự kiện trên build có bản sửa. Nếu chỉ còn một giao dịch và số dư đúng, ca xác nhận sửa lỗi đạt. Sau đó đưa trường hợp retry vào bộ hồi quy và kiểm tra thêm:

- Cùng request ID nhưng payload khác phải được xử lý theo hợp đồng, thường là từ chối xung đột.
- Request ID mới phải tạo giao dịch mới khi hợp lệ.
- Retry sau khi response đã nhận không tạo giao dịch trùng.
- Timeout trước và sau thời điểm commit được xử lý đúng.
- Hai request đồng thời với cùng key không tạo hai giao dịch.

## 9. Giảm thiểu đầu vào gây lỗi

Một failing input phức tạp có thể chứa nhiều trường không liên quan. Giảm thiểu giúp tìm điều kiện nhỏ nhất cần thiết để failure xuất hiện.

### 9.1. Vì sao cần giảm thiểu?

- Dễ hiểu nguyên nhân hơn.
- Dễ review và chuyển cho người khác.
- Giảm thời gian chạy lại.
- Giảm phụ thuộc vào dữ liệu lớn hoặc hiếm.
- Tạo regression test gọn và ổn định.

### 9.2. Quy trình giảm thiểu

1. Lưu bản gốc trước khi chỉnh sửa.
2. Xác định điều kiện failure phải còn xuất hiện.
3. Loại bỏ từng nhóm trường hoặc phần tử.
4. Chạy lại sau mỗi thay đổi.
5. Nếu failure biến mất, khôi phục phần vừa loại.
6. Tiếp tục với các giá trị, cấu trúc và thứ tự sự kiện.
7. Lưu bản rút gọn cùng liên kết đến bản gốc.

### 9.3. Giữ điều kiện gây lỗi

Không giảm dữ liệu theo cách vô tình loại bỏ yếu tố kích hoạt. Với lỗi race condition, giảm số request từ 2 xuống 1 có thể khiến lỗi biến mất. Với lỗi phân trang, bỏ bản ghi ở đúng vị trí có thể làm thay đổi thứ tự. Với lỗi Unicode, thay chuỗi nhiều code point thành ký tự ASCII có thể loại bỏ nguyên nhân.

Một đầu vào nhỏ hơn không tự động tốt hơn nếu nó không còn tái hiện failure. Chỉ đánh dấu là minimized khi chạy lại vẫn cho cùng failure hoặc cùng điều kiện sai cần điều tra.

### 9.4. Lưu cả bản gốc và bản rút gọn

Giữ:

- Original failing input.
- Minimized failing input.
- Các bước giảm thiểu hoặc công cụ đã dùng.
- Kết quả chạy của từng phiên bản nếu cần.
- Build và môi trường.

Không ghi đè bản gốc. Bản gốc là bằng chứng lịch sử; bản rút gọn là công cụ điều tra và hồi quy.

## 10. Làm cho replay có tính xác định

Một replay tốt nên cho kết quả có thể dự đoán khi điều kiện không đổi. Tuy nhiên, một số hệ thống có yếu tố không xác định như thời gian, concurrency, thứ tự message hoặc phụ thuộc ngoài.

### 10.1. Cố định đồng hồ

Nếu lỗi phụ thuộc thời hạn, ngày hết hạn hoặc cửa sổ quota, dùng clock giả lập hoặc thời điểm kiểm thử có kiểm soát. Ghi:

- Thời điểm tuyệt đối và múi giờ.
- Đơn vị timestamp.
- Clock nguồn và cách override.
- Thời điểm trước/sau sự kiện.

Tránh dùng thời gian thực không ghi nhận khi test cần kiểm tra chính xác một ranh giới.

### 10.2. Kiểm soát ngẫu nhiên

Ghi random seed, generator version và input cuối cùng. Nếu test dùng nhiều generator, lưu seed riêng hoặc trạng thái của từng generator. Đừng giả định một seed toàn cục kiểm soát mọi thư viện hoặc dịch vụ.

### 10.3. Kiểm soát concurrency

Với lỗi đồng thời:

- Ghi số worker và số request.
- Xác định điểm đồng bộ hoặc barrier.
- Lưu thứ tự sự kiện nếu quan sát được.
- Ghi timeout, retry và độ trễ.
- Dùng công cụ mô phỏng có thể lặp lại nếu phù hợp.

Thời gian ngủ cố định không luôn bảo đảm cùng thứ tự trên mọi máy. Nếu có thể, dùng barrier hoặc hook kiểm thử để điều khiển thời điểm thay vì phụ thuộc vào may rủi của scheduler.

### 10.4. Kiểm soát phụ thuộc ngoài

Một test có thể gọi dịch vụ email, thanh toán, bản đồ hoặc hệ thống đối tác. Khi replay, dùng sandbox hoặc stub có hợp đồng phù hợp nếu mục tiêu là kiểm tra logic nội bộ. Nếu mục tiêu là tích hợp thật, ghi phiên bản sandbox, cấu hình, response mẫu và giới hạn của dịch vụ.

Không dùng response ngẫu nhiên từ bên ngoài làm oracle nếu không lưu nguồn và thời điểm. Cân nhắc ghi lại response đã khử dữ liệu để tái phát trong môi trường test.

### 10.5. Thứ tự và trạng thái dùng chung

Một test có thể pass riêng lẻ nhưng fail khi chạy sau test khác do dữ liệu dùng chung. Hãy xác định:

- Test có phụ thuộc thứ tự không?
- Dữ liệu có được reset giữa các lần chạy không?
- Có ID hoặc khóa duy nhất dùng lại không?
- Một test có để lại trạng thái cho test sau không?
- Chạy song song có xung đột không?

Nếu test cần một trạng thái đặc biệt, seed phải thiết lập trạng thái đó một cách tường minh thay vì dựa vào test chạy trước.

## 11. Quản lý phiên bản và vòng đời seed

Seed và failing input là test artifact cần được quản lý như mã nguồn hoặc tài liệu kiểm thử.

### 11.1. Định danh và phiên bản

Mỗi seed nên có:

- Seed ID ổn định.
- Phiên bản hoặc revision.
- Mục tiêu và defect/test liên quan.
- Schema hoặc ứng dụng tương thích.
- Người sở hữu hoặc nhóm phụ trách.
- Ngày tạo và ngày rà soát.
- Cách tạo, chạy và dọn dẹp.

Khi schema thay đổi, seed cũ có thể không còn hợp lệ. Không sửa âm thầm seed đã dùng cho báo cáo lịch sử; tạo revision mới và ghi mối quan hệ thay thế.

### 11.2. Idempotency của script seed

Script seed có thể được chạy nhiều lần trong pipeline. Cần định nghĩa rõ hành vi:

- Tạo dữ liệu mới với ID duy nhất mỗi lần.
- Cập nhật dữ liệu có định danh cố định về trạng thái chuẩn.
- Xóa và dựng lại trong namespace riêng.
- Từ chối chạy nếu trạng thái hiện tại không an toàn.

Không để script vô tình nhân đôi bản ghi, trừ khi việc tạo nhiều bản ghi là mục tiêu kiểm thử. Dùng transaction hoặc namespace riêng khi phù hợp.

### 11.3. Dọn dẹp

Sau replay:

- Xóa dữ liệu thử theo namespace.
- Thu hồi token hoặc thông tin xác thực tạm.
- Xóa queue/message thử nếu được phép.
- Khôi phục cấu hình và feature flag.
- Giữ artifact cần thiết theo chính sách lưu trữ.

Không xóa dữ liệu trước khi lưu bằng chứng cần cho điều tra. Với failure nghiêm trọng, có thể cần giữ snapshot hoặc fixture đã khử dữ liệu trong thời hạn xác định.

### 11.4. Duy trì tính tương thích

Ghi rõ seed tương thích với schema và build nào. Nếu cần migrate seed, giữ bản gốc và ghi script migration. Sau migration, chạy kiểm tra fixture để bảo đảm trạng thái nghiệp vụ vẫn đúng.

## 12. Bảo vệ dữ liệu khi lưu đầu vào và snapshot

Dữ liệu gây lỗi có thể chứa thông tin cá nhân, bí mật xác thực, dữ liệu tài chính hoặc nội dung người dùng. Việc lưu để tái lập không có nghĩa là được phép lưu mọi dữ liệu nguyên bản ở bất kỳ đâu.

### 12.1. Khử dữ liệu nhạy cảm

Trước khi lưu hoặc chia sẻ:

- Thay tên, email, số điện thoại và định danh thật bằng dữ liệu giả lập.
- Loại bỏ password, API key, access token, refresh token, cookie và secret.
- Không giữ thông tin thẻ hoặc dữ liệu thanh toán đầy đủ.
- Che dữ liệu trong log, screenshot và trace.
- Giữ cấu trúc, độ dài hoặc quan hệ cần thiết để lỗi vẫn tái hiện.

Nếu defect phụ thuộc chính giá trị nhạy cảm, hãy tạo giá trị giả lập có cùng đặc tính kỹ thuật hoặc dùng kho lưu trữ được kiểm soát với quyền truy cập và thời hạn phù hợp. Không đưa bí mật vào repository hoặc ticket công khai.

### 12.2. Quyền truy cập và lưu giữ

Chỉ nhóm cần thiết mới được truy cập seed hoặc snapshot. Ghi thời hạn lưu, mục đích và người chịu trách nhiệm. Xóa dữ liệu khi không còn cần theo chính sách của tổ chức.

### 12.3. Kiểm tra bản đã khử dữ liệu

Sau khi khử dữ liệu, chạy lại fixture để xác minh:

- Cấu trúc vẫn hợp lệ.
- Quan hệ và trạng thái quan trọng còn nguyên.
- Đặc tính gây lỗi vẫn được bảo toàn.
- Không còn bí mật hoặc dữ liệu cá nhân ngoài ý muốn.

Một bản sanitized có thể không còn tái hiện được lỗi nếu thay đổi sai thuộc tính kích hoạt. Khi đó cần điều chỉnh cách tạo dữ liệu giả lập, không đưa dữ liệu thật vào một kho lưu trữ thiếu kiểm soát.

## 13. Tích hợp replay vào kiểm thử tự động

Khi một failure đã được xác minh và có dữ liệu ổn định, hãy cân nhắc chuyển thành regression test.

### 13.1. Từ defect đến regression

1. Giữ failing input và seed ban đầu.
2. Tạo ca kiểm thử có mục tiêu, expected result độc lập.
3. Đưa fixture hoặc setup script vào kho test được quản lý.
4. Chạy trên build có bản sửa.
5. Xác nhận ca pass trong điều kiện tái hiện.
6. Chọn phạm vi hồi quy liên quan.
7. Thêm ca vào suite phù hợp và gắn defect ID.

Không phải mọi input gây lỗi đều nên trở thành test tự động. Một số lỗi phụ thuộc dịch vụ ngoài, môi trường đặc biệt hoặc thao tác khám phá thủ công. Có thể giữ replay manifest và hướng dẫn thủ công nếu tự động hóa không ổn định hoặc chi phí quá cao.

### 13.2. Chọn tầng kiểm thử

| Tầng | Khi nào phù hợp | Seed hoặc input |
| --- | --- | --- |
| Unit | Lỗi nằm trong hàm hoặc thuật toán | Input nhỏ, trạng thái giả lập |
| Component/service | Lỗi phụ thuộc cấu hình hoặc dữ liệu module | Fixture của service và dependency giả lập |
| API | Lỗi phụ thuộc payload, auth hoặc hợp đồng | Request, header an toàn và trạng thái dữ liệu |
| Integration | Lỗi phụ thuộc nhiều thành phần | Seed cho các thành phần và chuỗi sự kiện |
| System/end-to-end | Lỗi chỉ xuất hiện trong luồng người dùng | Tài khoản, dữ liệu, môi trường và bước UI |

Chọn tầng thấp nhất có thể tái hiện đáng tin cậy, đồng thời giữ một số kiểm thử tích hợp nếu failure phụ thuộc tương tác giữa các thành phần.

### 13.3. Replay trong CI

Pipeline có thể:

- Nạp fixture theo version.
- Dựng môi trường hoặc namespace riêng.
- Chạy test với failing input.
- Thu log, trace và trạng thái.
- Ghi kết quả theo execution ID.
- Dọn dữ liệu sau khi lưu artifact.

Không cho các pipeline dùng chung một bộ dữ liệu mutable nếu chúng có thể xung đột. Cấp namespace theo job hoặc run ID.

## 14. Khi chạy lại không tái hiện được

Không tái hiện được không đồng nghĩa failure ban đầu không có thật. Cần điều tra sự khác biệt.

### 14.1. So sánh manifest

So sánh:

- Build và commit.
- Schema và migration.
- Seed revision.
- Input hash và payload.
- Cấu hình và feature flag.
- Múi giờ, clock và locale.
- Dependency và response bên ngoài.
- Thứ tự sự kiện, concurrency và retry.

### 14.2. Kiểm tra dữ liệu đã thay đổi

Seed có thể không còn tạo cùng trạng thái vì:

- Dữ liệu tham chiếu đã bị xóa.
- Mã giảm giá hoặc tài khoản đã hết hiệu lực.
- Migration đã thay đổi default hoặc constraint.
- Script seed không reset đúng trạng thái.
- Một test khác đã sửa dữ liệu dùng chung.

Kiểm tra trạng thái sau setup trước khi chạy failing input. Đừng chỉ kiểm tra script seed có exit code thành công.

### 14.3. Kiểm tra yếu tố không xác định

Nếu lỗi chỉ xuất hiện thỉnh thoảng, xem xét race condition, timeout, thứ tự message, thời gian hệ thống và tải. Có thể cần lưu trace hoặc thêm hook để điều khiển thứ tự. Ghi tỷ lệ tái hiện và số lần thử.

### 14.4. Báo cáo kết quả trung thực

Nếu chạy lại không thấy lỗi:

- Ghi “không tái hiện trong N lần chạy trên build X”.
- Nêu khác biệt môi trường hoặc trạng thái nếu có.
- Giữ liên kết đến failure ban đầu.
- Không đổi trạng thái defect thành đã sửa nếu chưa có bằng chứng khác.

## 15. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Chỉ lưu thông báo lỗi | Không biết đầu vào và trạng thái gây lỗi | Lưu input, seed, môi trường và execution ID |
| Chỉ lưu random seed | Không tái tạo được nếu generator hoặc thứ tự gọi thay đổi | Lưu generator/version và failing input cụ thể |
| Lưu input nhưng không lưu trạng thái | Payload chạy lại trong điều kiện khác | Lưu fixture, trạng thái ban đầu và các quan hệ |
| Dùng snapshot production nguyên bản | Rủi ro lộ dữ liệu và bí mật | Khử dữ liệu, giới hạn truy cập và dùng môi trường cô lập |
| Ghi đè bản failing input gốc | Mất bằng chứng lịch sử | Giữ bản gốc, lưu bản minimized riêng |
| Script seed không idempotent | Dữ liệu trùng sau mỗi lần chạy | Định danh dữ liệu, reset hoặc namespace rõ |
| Phụ thuộc thứ tự test | Chạy riêng pass nhưng chạy suite fail | Seed trạng thái tường minh và cô lập fixture |
| Không ghi build/schema | Không biết replay có dùng đúng phiên bản | Lưu commit, build và schema version |
| Retry đến khi pass | Che giấu flaky behavior | Lưu mọi lần chạy và điều tra nguyên nhân |
| Không kiểm tra dữ liệu sau setup | Seed thành công nhưng trạng thái sai | Xác minh tiền điều kiện trước khi replay |
| Chỉ lưu ảnh màn hình | Thiếu payload và trạng thái có thể kiểm tra | Lưu log, input, ID và dữ liệu cấu trúc |
| Xóa fixture ngay sau khi chạy | Mất khả năng điều tra | Lưu artifact cần thiết trước cleanup |

## 16. Mẫu replay manifest

Mẫu dưới đây là khung tham khảo. Chỉ thêm trường phù hợp với loại test; không lưu secret hoặc dữ liệu cá nhân thật.

~~~yaml
replayId: REPLAY-<unique-id>
defectId: DEF-<id>
testId: TC-<id>
createdAt: <timestamp-with-timezone>
application:
  build: <build-or-commit>
  schemaVersion: <schema-version>
environment:
  name: <isolated-test-environment>
  locale: <locale>
  timezone: <timezone>
  featureFlags:
    <flag-name>: <value>
seed:
  id: <seed-id>
  version: <seed-version>
  method: script | fixture | snapshot | api-setup
  reference: <safe-artifact-reference>
input:
  format: json | csv | message | ui-sequence
  reference: <safe-artifact-reference>
  sha256: <content-hash>
randomness:
  generator: <generator-name-and-version>
  seed: <random-seed-if-used>
execution:
  order: <ordered-steps>
  concurrency: <worker-count-and-synchronization>
  clock: <fixed-time-or-clock-mode>
expected:
  observableBehavior: <expected-result>
  stateAfterRun: <expected-state>
evidence:
  logs: <artifact-reference>
  traces: <artifact-reference>
  actualResult: <observed-result>
  status: PASS | FAIL | BLOCKED | NOT_RUN
cleanup:
  method: <cleanup-method>
  required: true
~~~

Hash giúp kiểm tra artifact có bị thay đổi hay không; nó không thay thế nội dung đầu vào hoặc quyền truy cập đến artifact. Nếu input được mã hóa hoặc lưu trong kho riêng, manifest chỉ nên chứa tham chiếu an toàn và metadata cần thiết.

## 17. Checklist trước khi kết thúc một replay

1. **Mục tiêu:** Biết chính xác failure hoặc defect nào cần tái hiện chưa?
2. **Input:** Đã lưu payload hoặc dữ liệu gây lỗi chưa?
3. **Seed:** Đã lưu script, fixture, snapshot hoặc cách tạo trạng thái chưa?
4. **Ngẫu nhiên:** Có random seed, generator và input cuối cùng nếu cần không?
5. **Phiên bản:** Build, commit, schema và dependency đã được ghi chưa?
6. **Môi trường:** Locale, múi giờ, feature flag và cấu hình liên quan đã rõ chưa?
7. **Trạng thái:** Tiền điều kiện sau khi seed có được xác minh không?
8. **Thứ tự:** Các sự kiện, retry và concurrency có được tái tạo khi cần không?
9. **Oracle:** Expected result có độc lập và được xác nhận không?
10. **Bằng chứng:** Log, trace, response và trạng thái sau chạy có liên kết với run ID không?
11. **Bảo mật:** Secret và dữ liệu cá nhân đã được loại bỏ hoặc bảo vệ chưa?
12. **Vòng đời:** Có cách reset, cleanup và quản lý version không?
13. **Kết quả:** Failure tái hiện hay không tái hiện, và giới hạn đã được ghi chưa?
14. **Hồi quy:** Trường hợp ổn định có được đưa vào suite phù hợp không?

## 18. Bài tập tự kiểm tra

Một test tạo dữ liệu ngẫu nhiên cho API đăng ký tài khoản. Test thất bại khi tên người dùng chứa ký tự Unicode kết hợp, email có dấu cộng và thời điểm tạo tài khoản nằm sát nửa đêm UTC. Log chỉ ghi rằng API trả HTTP 500.

Hãy xác định những gì cần lưu để một người khác tái hiện lỗi và đề xuất cách giảm thiểu input.

<details>
<summary>Gợi ý đáp án</summary>

- Lưu payload request gốc, gồm username, email và timestamp; nếu có dữ liệu cá nhân, thay bằng dữ liệu giả lập nhưng giữ đặc tính Unicode, dấu cộng và vị trí thời gian.
- Lưu response, request ID, log/trace và bước test đã tạo dữ liệu.
- Lưu random seed, generator/version và input cụ thể cuối cùng đã gây lỗi.
- Lưu build, schema, locale, timezone, clock source và cấu hình parser/validator.
- Lưu trạng thái ban đầu nếu API phụ thuộc tài khoản hoặc dữ liệu đã tồn tại.
- Tái hiện trong môi trường cô lập, dùng clock cố định và cùng input.
- Giảm thiểu từng trường: trước tiên bỏ các thuộc tính không liên quan, sau đó rút gọn username nhưng giữ ký tự tổ hợp, rút gọn email nhưng giữ dấu cộng, và thay đổi timestamp trong khi giữ gần mốc nửa đêm. Sau mỗi bước phải chạy lại để xác nhận failure vẫn còn.
- Giữ cả input gốc và input rút gọn. Khi lỗi được sửa, chuyển trường hợp ổn định thành regression test.

</details>

## Ghi nhớ

Muốn chạy lại một failure, cần giữ nhiều hơn thông báo lỗi. Hãy lưu đầu vào gây lỗi, dữ liệu seed hoặc fixture, trạng thái ban đầu, phiên bản, môi trường và các yếu tố không xác định như random seed, clock, thứ tự sự kiện hoặc concurrency. Xác minh trạng thái sau setup trước khi replay, giữ bản gốc khi giảm thiểu input, bảo vệ dữ liệu nhạy cảm và quản lý seed theo phiên bản. Một replay có giá trị khi người khác có thể tái tạo điều kiện, quan sát lại failure hoặc xác minh bản sửa, rồi đưa trường hợp ổn định vào bộ hồi quy với bằng chứng truy vết được.
