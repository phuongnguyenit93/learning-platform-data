# Điều kiện chặn học vụ do công nợ theo chính sách trường

> **Trọng tâm:** Phân tích điều kiện công nợ cho từng hành động học vụ, từ xác định chính sách đến tính phần nghĩa vụ được xét và tái đánh giá sau thanh toán. **Nguyên tắc cốt lõi:** Dư nợ không phải một cờ chặn toàn bộ sinh viên; mỗi quyết định phải gắn với cơ sở, phiên bản chính sách, đối tượng đích và bằng chứng tại thời điểm đánh giá.

## Mục tiêu học tập

- Phân biệt dư nợ còn lại, phần quá hạn và số tiền xét chặn của từng hành động.
- Xác định đúng cơ sở quyết định, phiên bản chính sách và phạm vi áp dụng cho khóa/chương trình của sinh viên.
- Tính toán kết quả cho đăng ký học lại, lần thi cụ thể và thủ tục tài chính xét tốt nghiệp khi có gia hạn một phần.
- Đặc tả tái xét, ngoại lệ, thông báo và dấu vết quyết định mà không làm sai lịch sử tài chính hoặc học vụ.
- Kiểm chứng rằng gỡ chặn công nợ không bỏ qua tiên quyết, lịch học, suất cuối hoặc quy trình danh sách chờ.

## 1. Bài toán nghiệp vụ và phạm vi

Trong quản lý đào tạo, công nợ có thể ảnh hưởng đến quyền đăng ký học, dự thi hoặc hoàn tất thủ tục tốt nghiệp. Tuy nhiên, **có dư nợ không đồng nghĩa với bị chặn mọi hoạt động học vụ**. Một sinh viên còn khoản học phí chưa đến hạn, khoản được gia hạn hoặc khoản đang chờ đối soát có thể được xử lý khác với sinh viên có học phí quá hạn đã xác nhận.

Bài học thuộc phạm vi BUSINESS_DOMAIN_EDUCATION: phân tích quản lý đào tạo từ tuyển sinh đến tốt nghiệp. Trọng tâm là cách cơ sở đào tạo biến tình trạng nghĩa vụ tài chính thành quyết định đối với một hành động học vụ cụ thể. Đây không phải bài xây dựng hệ thống kế toán tổng quát hay ôn lại kỹ thuật phân tích nghiệp vụ cơ bản.

Một quyết định chặn cần trả lời được sáu câu hỏi:

1. Sinh viên đang yêu cầu thực hiện hành động nào?
2. Cơ sở nào có quyền quyết định và phạm vi khoản nợ nào được xét?
3. Chính sách phiên bản nào có hiệu lực tại thời điểm quyết định?
4. Khoản nào thực sự thuộc số tiền dùng để xét chặn?
5. Có gia hạn, bảo lãnh, khiếu nại hoặc ngoại lệ đã được phê duyệt không?
6. Điều kiện nào làm quyết định thay đổi và ai chịu trách nhiệm xử lý?

**Toàn bộ mã trường, số tiền, ngày và quy tắc dưới đây là dữ liệu giả định để học.** Chúng không đại diện cho quy định của trường cụ thể, không xác lập quyền chặn mặc định và không thay thế việc xác minh chính sách có thẩm quyền của từng cơ sở.

## 2. Không gộp các đối tượng học vụ

Chính sách tài chính chỉ có ý nghĩa khi xác định đúng đối tượng chịu tác động.

| Đối tượng | Ý nghĩa trong bài toán | Ví dụ về phạm vi chặn |
|---|---|---|
| Học phần | Đơn vị kiến thức trong chương trình đào tạo | Khoản học phí của học phần có thể được tính theo số tín chỉ, nhưng học phần không phải một lượt học cụ thể |
| Lớp học phần | Đợt tổ chức giảng dạy một học phần trong một kỳ, tại một cơ sở | Chặn thêm đăng ký mới vào lớp HP101-A không tự động hủy người đã được xếp lớp |
| Kỳ học | Khoảng thời gian đào tạo dùng để tổ chức học và thu phí | Chính sách có thể xét nợ kỳ trước, kỳ hiện tại hoặc toàn bộ kỳ còn nghĩa vụ |
| Lần đăng ký | Bản ghi một lần sinh viên đăng ký học phần/lớp học phần, kể cả học lại | Chặn lần đăng ký mới không đồng nghĩa xóa lần đăng ký cũ hay lịch sử học lại |
| Lần thi | Một lần dự thi hoặc dự đánh giá, có thể có khoản lệ phí riêng | Nợ lệ phí thi lại của lần thi T02 không được tự động áp cho T01 nếu chính sách không quy định |
| Hồ sơ xét tốt nghiệp | Đợt xử lý điều kiện hoàn thành chương trình | Kiểm tra công nợ là một điều kiện riêng, không thay kết luận về tín chỉ hoặc chuẩn đầu ra |

Ví dụ: sinh viên đã hoàn tất lần đăng ký R01 của học phần HP101, đang xin đăng ký học lại R02 và có lần thi bổ sung T02 thuộc R01. Quyết định đối với R02 và T02 phải được đánh giá riêng. Không dùng một cờ “nợ học phí” để đồng thời hủy R01, từ chối R02 và xóa kết quả T01.

Cũng cần phân biệt các hành động gần nhau:

- Cho tạo bản nháp đăng ký, cho gửi đăng ký và cho xác nhận đăng ký chính thức có thể là ba điểm kiểm tra khác nhau.
- Cho nộp hồ sơ xét tốt nghiệp, cho đưa vào danh sách xét và cho hoàn tất thủ tục nhận văn bằng không nhất thiết có cùng điều kiện.
- Cho xem lịch thi, cho xác nhận đủ điều kiện thi và cho xem kết quả là các quyền khác nhau.

Không suy diễn quyền chặn của hành động này sang hành động khác chỉ vì chúng dùng chung màn hình.

## 3. Từ dư nợ đến số tiền dùng để xét chặn

### 3.1. Các lớp số liệu phải tách biệt

Một khoản phải thu cần có ít nhất: mã khoản, người có nghĩa vụ, cơ sở quản lý, loại khoản, kỳ, số tiền, hạn thanh toán, trạng thái hiệu lực và liên kết học vụ nếu có. Liên kết có thể là lần đăng ký, lớp học phần hoặc lần thi; không nên chỉ lưu tên học phần dạng văn bản.

Phân biệt:

- **Nghĩa vụ phát sinh:** khoản thu đã được lập theo căn cứ nghiệp vụ.
- **Dư nợ còn lại:** phần nghĩa vụ chưa được tất toán bằng phân bổ thu tiền hoặc điều chỉnh có hiệu lực.
- **Dư nợ đến hạn/quá hạn:** phần dư nợ đạt điều kiện thời gian mà chính sách quy định.
- **Dư nợ thuộc phạm vi xét chặn:** chỉ các loại khoản, cơ sở, kỳ và đối tượng nằm trong quy tắc hành động.
- **Số tiền xét chặn sau ngoại lệ:** phần còn lại sau khi áp dụng đúng gia hạn, miễn giảm, bảo lãnh hoặc tạm dừng xử lý được chính sách chấp nhận.

Khoản được tạm hoãn xét chặn vẫn có thể là khoản phải thu. “Chưa dùng để chặn” không có nghĩa “đã thu đủ” hay “được xóa nợ”.

### 3.2. Mô hình tính theo phần nghĩa vụ

Với từng khoản hoặc từng phần của khoản phải thu:

```text
Phần còn phải trả
  = nghĩa vụ có hiệu lực
  - phân bổ thanh toán đã được công nhận
  - điều chỉnh giảm có hiệu lực

Phần xét chặn cho hành động A
  = các phần còn phải trả
    thuộc phạm vi quy tắc A
    đã qua mốc đến hạn và khoảng dung sai theo A
    không nằm trong ngoại lệ đang có hiệu lực cho A

Số tiền xét chặn A = tổng các phần xét chặn hợp lệ
Kết quả A = so sánh số tiền đó với điều kiện của phiên bản chính sách A
```

Đây là mô hình phân tích, không phải công thức kế toán áp dụng cho mọi trường. Nếu trường xét theo tuổi nợ hoặc số kỳ quá hạn thay vì số tiền, phải mô hình hóa thêm các điều kiện đó.

Các phần được loại khỏi phép tính phải xác định rõ, không trừ cùng một khoản hai lần. Chẳng hạn 800.000 đồng được gia hạn có thể được biểu diễn bằng hai phần nghĩa vụ có hạn trả khác nhau; không vừa đổi hạn của phần đó vừa trừ thêm một “số tiền gia hạn” ở cuối phép tính.

### 3.3. Những nhầm lẫn thường gặp

- **Tiền đã gửi không nhất thiết là tiền đã phân bổ:** chuyển khoản thành công ở phía người trả nhưng chưa nhận diện sinh viên không tự động làm giảm nợ của một lần đăng ký.
- **Tiền nộp thừa không tự động bù mọi khoản:** số dư có ở cơ sở B chỉ bù nợ cơ sở A khi có quy tắc và nghiệp vụ chuyển/bù trừ được chấp nhận.
- **Học bổng dự kiến khác với miễn giảm được duyệt:** chỉ quyết định đủ hiệu lực mới tác động theo chính sách; dự báo học bổng không phải chứng từ tất toán.
- **Nhà tài trợ hứa thanh toán khác với trường chấp nhận chuyển nghĩa vụ:** phải xác định người còn chịu trách nhiệm và cơ chế bảo lãnh.
- **Tranh chấp khoản thu không mặc định xóa nợ:** việc tạm ngừng chặn trong thời gian giải quyết phải có căn cứ, phạm vi và thời hạn.
- **Hủy đăng ký không mặc định hoàn toàn bộ học phí:** phải căn cứ mốc rút/hủy, phần dịch vụ đã cung cấp và phiên bản chính sách thu, hoàn tương ứng.
- **Khoản hoàn tiền đã đề nghị không phải khoản hoàn đã chi:** không được tự ý đưa cả hai trạng thái vào phép tính như cùng một giao dịch.

Với ví dụ dùng VND trong bài, số tiền được lưu và tính bằng số nguyên đồng. Nếu có nhiều loại tiền, không cộng trực tiếp các giá trị khác đơn vị; quy tắc quy đổi phải được xác định riêng.

## 4. Chính sách phải gắn với cơ sở và phiên bản

### 4.1. Hai phạm vi cơ sở cần làm rõ

Một sinh viên có thể học chương trình tại cơ sở A, đăng ký lớp tại B và có khoản phải thu do A quản lý. Vì vậy, “chính sách của cơ sở nào” cần tách thành:

1. **Cơ sở quyết định:** đơn vị có thẩm quyền xử lý hành động học vụ đang yêu cầu.
2. **Phạm vi cơ sở của khoản nợ:** những đơn vị phát sinh hoặc quản lý công nợ được đưa vào xét.

Chính sách liên cơ sở phải nói rõ có chia sẻ công nợ để xét chặn hay không. Không suy luận rằng mọi khoản nợ trong cùng hệ thống đều được phép chặn ở mọi cơ sở.

### 4.2. Thông tin cần có ở một phiên bản quy tắc

| Nhóm | Nội dung cần xác định |
|---|---|
| Định danh | Mã chính sách, phiên bản, cơ sở ban hành/quyết định, căn cứ phê duyệt |
| Hiệu lực | Từ thời điểm nào, đến thời điểm nào, múi giờ và quy tắc chuyển tiếp |
| Đối tượng | Chương trình, bậc học, khóa tuyển sinh, nhóm sinh viên nếu có |
| Hành động | Đăng ký chính thức, xác nhận dự thi, hoàn tất thủ tục tài chính để xét tốt nghiệp |
| Phạm vi nợ | Cơ sở khoản nợ, loại khoản, kỳ, liên kết lần đăng ký/lần thi |
| Điều kiện | Hạn trả, khoảng dung sai, ngưỡng tiền, toán tử lớn hơn hay lớn hơn hoặc bằng |
| Ngoại lệ | Loại ngoại lệ được chấp nhận, người duyệt, thời hạn và giới hạn áp dụng |
| Kết quả | Cho phép, cảnh báo, chặn hoặc chờ xác minh; hướng xử lý tiếp theo |
| Tái xét | Sự kiện kích hoạt, thời hạn xử lý dự kiến, cách thông báo |

Chính sách thu phí làm phát sinh nghĩa vụ và chính sách chặn học vụ có thể có phiên bản khác nhau. Một khoản nợ được lập theo bảng phí V2 có thể được xét tại thời điểm đăng ký bằng quy tắc chặn V3. Hồ sơ quyết định phải giữ được cả căn cứ phát sinh nợ và căn cứ chặn, thay vì thay mọi lịch sử bằng phiên bản mới nhất.

Nếu có quy tắc chung của trường và quy tắc riêng của cơ sở/chương trình, thứ tự ưu tiên phải được ban hành rõ. Nếu hai phiên bản cùng hiệu lực và cùng mức ưu tiên nhưng cho kết quả trái nhau, đó là lỗi cấu hình cần xác minh, không phải lý do tự chọn quy tắc nghiêm nhất.

### 4.3. Thời điểm áp dụng

Cần phân biệt bốn thời điểm:

- Ngày nghĩa vụ phát sinh.
- Hạn thanh toán hoặc hạn mới của phần được gia hạn.
- Thời điểm sự kiện tài chính có hiệu lực nghiệp vụ.
- Thời điểm hệ thống nhận được dữ liệu và ra quyết định học vụ.

Ví dụ, tại 10:00 hệ thống chặn đăng ký dựa trên dữ liệu đối soát đến 09:50. Một khoản tiền có hiệu lực từ 09:55 nhưng được nhập lúc 10:05 có thể làm thay đổi kết luận khi tái xét. Không sửa âm thầm bản quyết định 10:00; lưu quyết định kế tiếp và mối liên hệ thay thế.

Chính sách mới không tự động làm vô hiệu một đăng ký đã được xác nhận theo chính sách cũ. Muốn áp dụng lại cho giao dịch đã hoàn tất phải có quy định chuyển tiếp và quy trình riêng.

## 5. Ma trận chặn theo hành động: một ví dụ giả định

Cơ sở A sử dụng chính sách **A-CN-HV phiên bản 3**, có hiệu lực cho quyết định từ 00:00 ngày 01/02/2027 đến trước 00:00 ngày 01/07/2027, múi giờ Asia/Ho_Chi_Minh. Bài tập không có chính sách cạnh tranh hoặc quy tắc chuyển tiếp khác.

Trong ví dụ này, “quá hạn” bắt đầu từ 00:00 ngày kế tiếp sau ngày hạn trả, không có thêm ngày dung sai. Ngưỡng xét dùng số tiền còn lại sau các ngoại lệ đã được duyệt.

| Hành động tại A | Phạm vi nợ | Điều kiện và kết quả giả định |
|---|---|---|
| Lưu bản nháp đăng ký | Học phí quá hạn do A quản lý | Hiển thị cảnh báo, vẫn cho lưu |
| Xác nhận lần đăng ký mới/học lại | Học phí quá hạn do A quản lý, mọi kỳ | Chặn nếu số tiền xét chặn lớn hơn 1.000.000 đồng |
| Tiếp tục lần đăng ký đã xác nhận | Không kiểm tra để hủy tự động trong chính sách này | Không tự hủy, không xóa kết quả do thay đổi công nợ |
| Xác nhận dự một lần thi lại | Lệ phí quá hạn của đúng lần thi lại đang xin dự | Chặn nếu số tiền xét chặn lớn hơn 0 đồng |
| Hoàn tất thủ tục tài chính để xét tốt nghiệp | Học phí và phí thư viện quá hạn do A quản lý | Chặn nếu số tiền xét chặn lớn hơn 0 đồng |
| Xem thời khóa biểu và lịch sử kết quả | Không có quy tắc chặn trong phiên bản này | Không áp dụng chặn công nợ |

Cơ sở B có thể dùng ngưỡng, loại khoản và hành động khác. Không sao chép bảng của A sang B chỉ vì cùng tên chương trình.

Một số điểm cần đọc chính xác:

- Với điều kiện “lớn hơn 1.000.000”, đúng 1.000.000 không bị chặn đăng ký theo điều kiện tiền này.
- Quy tắc thi lại không bao gồm mọi học phí còn nợ. Khoản lệ phí phải liên kết với đúng lần thi được yêu cầu.
- Quy tắc hoàn tất thủ tục tài chính không phải kết luận sinh viên chưa đạt điều kiện học thuật để tốt nghiệp.
- “Không tự hủy” không đồng nghĩa được tự động đăng ký học mới. Đó là hai hành động khác nhau.
- Ví dụ không tạo thêm quyền chặn các thủ tục không có trong ma trận.

## 6. Vòng đời của một quyết định chặn

### 6.1. Đầu vào và đầu ra

Yêu cầu đánh giá cần có sinh viên, hành động, đối tượng đích, cơ sở quyết định và thời điểm yêu cầu. Với đăng ký phải biết kỳ, lớp học phần và lần đăng ký. Với dự thi phải biết lần thi và quan hệ với lần đăng ký tương ứng.

Kết quả không nên chỉ là một giá trị đúng/sai. Tối thiểu cần phân biệt:

- **ALLOW:** được thực hiện, có đủ dữ liệu để kết luận.
- **WARN:** được thực hiện nhưng có thông báo theo chính sách.
- **DENY:** điều kiện chặn đã thỏa và có căn cứ xác định.
- **PENDING_REVIEW:** chưa đủ dữ liệu hoặc đang có mâu thuẫn cần xác minh.

Mỗi kết quả kèm mã lý do, phiên bản chính sách, số liệu tại thời điểm chốt, khoản nợ liên quan, ngoại lệ đã dùng và thời điểm cần kiểm tra lại. Kết quả đánh giá là bằng chứng; bản thân nó không làm thay đổi số dư tài chính.

### 6.2. Luồng nghiệp vụ thông thường

```mermaid
flowchart TD
    A[Yêu cầu hành động học vụ] --> B[Xác định cơ sở và phiên bản chính sách]
    B --> C[Chốt dữ liệu công nợ và ngoại lệ]
    C --> D{Dữ liệu đủ và nhất quán?}
    D -- Không --> E[Chờ xác minh theo quy trình được duyệt]
    D -- Có --> F[Tính số tiền thuộc phạm vi hành động]
    F --> G{Thỏa điều kiện chặn?}
    G -- Không --> H[Cho phép hoặc cảnh báo]
    G -- Có --> I{Có ngoại lệ hành động hợp lệ?}
    I -- Có --> H
    I -- Không --> J[Chặn hành động và thông báo cách xử lý]
    J --> K[Sự kiện thanh toán hoặc quyết định ngoại lệ]
    K --> L[Tái đánh giá và lưu quyết định kế tiếp]
```

Không biến lỗi kết nối dữ liệu tài chính thành kết luận “sinh viên có nợ”. Khi thiếu dữ liệu, kết quả là chưa thể xác định; trường cần quy trình được phê duyệt để chờ xác minh hoặc xử lý tạm thời. Cũng không tự cho phép tất cả hành động nếu chưa có quy tắc cho tình huống gián đoạn.

### 6.3. Điểm kiểm tra và sự thay đổi dữ liệu

Kiểm tra trước khi sinh viên bấm xác nhận giúp tránh thao tác vô ích, nhưng không đủ làm bằng chứng duy nhất. Nếu giữa lúc xem và xác nhận có khoản thu bị đảo hoặc ngoại lệ hết hạn, cần đánh giá lại tại điểm hoàn tất theo yêu cầu của chính sách.

Ngược lại, không giữ quyết định DENY cũ sau khi đã có thông tin thanh toán hợp lệ. Các sự kiện thường làm tái xét gồm:

- Thanh toán được đối soát và phân bổ.
- Điều chỉnh hoặc đảo phân bổ thu tiền.
- Miễn giảm được phê duyệt hoặc bị hủy.
- Gia hạn được duyệt, hết hiệu lực hoặc bị thu hồi.
- Khoản phải thu bị hủy, thay đổi số tiền hoặc thay đổi hạn trả có căn cứ.
- Quyết định giải quyết khiếu nại hoặc ngoại lệ hành động được ban hành.
- Bắt đầu hiệu lực phiên bản chính sách mới theo quy tắc chuyển tiếp.

Một sự kiện được nhận lặp không được tạo nhiều lần giảm nợ hoặc nhiều đăng ký. Tái đánh giá có thể lặp, nhưng không được lặp tác động học vụ đã hoàn tất.

### 6.4. Gỡ chặn không đồng nghĩa hoàn tất hành động

Khi tiền đã đủ để gỡ chặn:

- Lần đăng ký trước đó bị từ chối có thể cần gửi lại.
- Chỗ trong lớp có thể đã hết; gỡ chặn không tự sinh thêm chỉ tiêu.
- Thời hạn đăng ký có thể đã đóng; cần quy trình xử lý đăng ký muộn nếu có.
- Điều kiện tiên quyết, trùng lịch hoặc giới hạn tín chỉ vẫn được kiểm tra riêng.
- Đủ điều kiện tài chính cho dự thi không đảm bảo đã đáp ứng chuyên cần hay điều kiện đánh giá.
- Hoàn tất điều kiện công nợ không tự động cấp bằng.

Bởi vậy thông báo nên nói “đã gỡ chặn công nợ cho hành động X”, không nói “đã đăng ký thành công” nếu hành động X chưa thực sự hoàn tất.

## 7. Sản phẩm mẫu: một sinh viên, ba kết quả khác nhau

### 7.1. Dữ kiện tại 09:00 ngày 15/02/2027

Sinh viên SV027 thuộc cơ sở A, đang học kỳ 2 năm học giả định 2026–2027. Xét theo A-CN-HV phiên bản 3 ở mục 5. Dữ liệu đã được đối soát đến thời điểm đánh giá, trừ khoản chuyển tiền đang chờ được nêu riêng.

Để kiểm chứng luồng sau khi gỡ chặn, bổ sung ngữ cảnh giả định: SV027 thuộc khóa K2026, áp dụng chương trình CT-CNTT-K26 phiên bản 2. HP101 trong chương trình này yêu cầu HP100; quyết định CR100 đã công nhận tín chỉ HP100 và còn hiệu lực cho đúng chương trình của SV027. R01 là lần học HP101 chưa đạt, R02 là yêu cầu học lại vào lớp HP101-A của kỳ hiện tại; T02 là lần thi lại thuộc R01. Việc cho học lại được kiểm tra theo quy chế học vụ A-HV-K26 phiên bản 2, tách khỏi A-CN-HV phiên bản 3.

| Khoản | Nghĩa vụ ban đầu | Đã thanh toán và phân bổ | Còn phải trả | Hạn trả và ghi chú |
|---|---:|---:|---:|---|
| HP-01: học phí kỳ 2 | 6.000.000 | 4.000.000 | 2.000.000 | Hạn gốc 10/02; có quyết định gia hạn 800.000 đến hết 25/02 |
| TV-01: phí thư viện | 200.000 | 0 | 200.000 | Hạn 05/02; không có ngoại lệ |
| TH-02: lệ phí lần thi lại T02 | 300.000 | 0 | 300.000 | Hạn 20/02; thuộc đúng T02 |

Quyết định gia hạn 800.000 của HP-01 đã được phê duyệt và có hiệu lực trước thời điểm đánh giá. Chính sách cho loại phần này khỏi xét chặn cả đăng ký và hoàn tất thủ tục tài chính trong thời gian gia hạn. Không có học bổng, bù trừ, khoản có ở cơ sở khác hoặc miễn giảm khác.

Ngoài bảng, SV027 vừa gửi minh chứng chuyển 300.000 cho HP-01. Khoản này đang chờ đối soát, chưa ghi nhận và chưa phân bổ, nên **chưa** làm giảm dư nợ trong bảng. Không cộng số tiền đang chờ này vào cột đã thanh toán.

### 7.2. Phân tích ở thời điểm đầu

Tổng dư nợ thực tế đang ghi nhận là:

```text
2.000.000 + 200.000 + 300.000 = 2.500.000 đồng
```

Số tiền dùng để xét từng hành động lại khác:

| Hành động | Cách tính | Kết quả |
|---|---|---|
| Lưu bản nháp đăng ký R02 vào lớp HP101-A | Học phí quá hạn không được gia hạn: 2.000.000 − 800.000 = 1.200.000 | WARN, vẫn lưu được |
| Xác nhận lần đăng ký R02 | 1.200.000 > 1.000.000 | DENY |
| Xác nhận dự lần thi lại T02 | Lệ phí 300.000 chưa quá hạn tại 15/02 | ALLOW xét riêng điều kiện công nợ |
| Hoàn tất thủ tục tài chính để xét tốt nghiệp | 1.200.000 học phí + 200.000 thư viện = 1.400.000 > 0 | DENY |

T02 phải gắn với lần đăng ký phát sinh lần thi đó, không mặc định thuộc R02 vừa xin đăng ký. HP-01 là khoản học phí kỳ, không phải toàn bộ lệ phí của mọi lần thi trong kỳ.

Kết luận cần diễn đạt: sinh viên còn dư nợ 2.500.000, nhưng số tiền xét chặn đăng ký chỉ là 1.200.000. Không dùng tổng dư nợ để thay cho giá trị đã lọc theo quy tắc.

### 7.3. Sau khi 300.000 được công nhận

Lúc 10:30 cùng ngày, 300.000 được đối soát và phân bổ vào phần quá hạn không được gia hạn của HP-01. Khoản TV-01 và TH-02 không thay đổi.

```text
HP-01 còn phải trả: 2.000.000 − 300.000 = 1.700.000
Học phí xét chặn đăng ký: 1.700.000 − 800.000 = 900.000
Tổng dư nợ: 1.700.000 + 200.000 + 300.000 = 2.200.000
Số tiền xét chặn thủ tục tốt nghiệp: 900.000 + 200.000 = 1.100.000
```

- Chặn công nợ đối với R02 được gỡ vì 900.000 không lớn hơn 1.000.000.
- Thủ tục tài chính để xét tốt nghiệp vẫn bị chặn.
- T02 vẫn chưa bị chặn do khoản lệ phí của T02 chưa quá hạn.
- Không tự khôi phục R02 thành đăng ký đã xác nhận. Cần thực hiện lại hành động, đồng thời kiểm tra chỗ trống, thời hạn và các điều kiện học vụ khác.

Nếu trường phân bổ 300.000 sang khoản khác, không thể dùng kết quả trên. Phân bổ thanh toán là một dữ kiện quyết định, không phải chi tiết có thể bỏ qua.

### 7.4. Đầu ra bàn giao: bộ quyết định và điều kiện nghiệm thu

Bộ đầu ra dưới đây dùng cùng dữ kiện mục 7.1–7.3, không cộng khoản thanh toán thứ hai. Các mã quyết định và snapshot là mã minh họa của tình huống.

| Mã quyết định | Đích và thời điểm đánh giá | Căn cứ | Số tiền xét chặn | Kết quả riêng công nợ và việc tiếp theo |
|---|---|---|---:|---|
| QD-01 | Xác nhận R02, 09:00 ngày 15/02/2027 | A-CN-HV V3; snapshot TC-0900; gia hạn HP-01 còn hiệu lực | 1.200.000 | DENY; R02 chưa xác nhận, thông báo phần nợ vượt ngưỡng |
| QD-02 | Xác nhận R02, 10:30 cùng ngày | A-CN-HV V3; snapshot TC-1030; 300.000 đã phân bổ vào phần không gia hạn | 900.000 | ALLOW riêng công nợ; thay thế QD-01 cho lần tái xét, chuyển sang kiểm tra học vụ và suất lớp |
| QD-03 | Xác nhận dự T02 thuộc R01, 10:30 | A-CN-HV V3; TC-1030; TH-02 chưa quá hạn | 0 | ALLOW riêng công nợ; vẫn kiểm tra điều kiện dự thi của R01/T02 |
| QD-04 | Thủ tục tài chính xét tốt nghiệp, 10:30 | A-CN-HV V3; TC-1030; học phí không gia hạn và phí thư viện | 1.100.000 | DENY; không tự kết luận đạt hay không đạt học thuật để tốt nghiệp |

Hồ sơ mỗi dòng lưu thêm sinh viên SV027, cơ sở A, kỳ học, các khoản nguồn và phần bị loại: 800.000 của HP-01 theo gia hạn; TH-02 bị loại khỏi quy tắc đăng ký/tốt nghiệp vì khác loại khoản. QD-03 loại TH-02 vì chưa quá hạn, không vì đã thu đủ. TC-1030 giữ dư nợ 2.200.000; quyết định học vụ không ghi một giao dịch giảm nợ mới. Người xử lý truy được bản gia hạn và chứng từ phân bổ làm căn cứ.

| Mã kiểm chứng | Given — dữ kiện | When — hành động | Then — kết quả phải quan sát được |
|---|---|---|---|
| AC-01 | TC-0900, A-CN-HV V3 và gia hạn 800.000 còn hiệu lực | Xác nhận R02 | DENY với 1.200.000; giữ R01 và các kết quả đã có, không giảm nợ theo minh chứng chưa đối soát |
| AC-02 | TC-1030, không có thay đổi ngoài phân bổ 300.000 đã nêu | Tái đánh giá R02 và thủ tục tài chính | Lần lượt ALLOW công nợ với 900.000 và DENY với 1.100.000; giữ QD-01 trong lịch sử |
| AC-03 | TC-1030, CR100 hợp lệ theo CT-CNTT-K26 V2 | Kiểm tra tiên quyết cho HP101 | Công nhận HP100 theo CR100; không yêu cầu nộp lại học phí HP100 để thay thế quyết định công nhận tín chỉ |
| AC-04 | R02 đã qua công nợ, nhưng HP101-A trùng lịch lớp khác của SV027 | Xác nhận học lại | Chưa xác nhận R02 do trùng lịch theo A-HV-K26 V2; không đổi ALLOW công nợ thành DENY công nợ |
| AC-05 | R02 qua công nợ, tiên quyết và lịch; HP101-A còn một suất và có một người khác cùng xác nhận | Cả hai yêu cầu được xử lý | Chỉ một lần đăng ký nhận suất; người còn lại không được hứa có chỗ nhờ thanh toán trước |
| AC-06 | Có yêu cầu phúc khảo T02 chưa được phê duyệt thay đổi điểm | Tái kiểm tra công nợ và học lại | Không tự giảm nghĩa vụ hay đổi kết quả học R01; chỉ tái xét khi có quyết định học vụ/tài chính có hiệu lực và đúng phạm vi |

**Nhánh ngoại lệ sau gỡ chặn:** Trong AC-05, giả sử A-HV-K26 V2 cho phép sinh viên đủ điều kiện vào danh sách chờ theo thời điểm yêu cầu được chấp nhận, không ưu tiên theo thời điểm trả tiền. Nếu SV027 không nhận suất cuối, R02 vẫn chưa xác nhận; sinh viên có thể chọn vào danh sách chờ và được ghi đúng vị trí theo chính sách này. Khi được mời nhận suất, phải kiểm tra lại hiệu lực điều kiện công nợ, tiên quyết và lịch. Gỡ chặn không khôi phục một suất từng xem trên màn hình và không tự thu thêm học phí chỉ vì vào danh sách chờ.

Ba lựa chọn thiết kế cần bảo vệ khi bàn giao:

1. **Tách quyết định tài chính khỏi giao dịch đăng ký:** cùng trạng thái ALLOW công nợ vẫn có thể thất bại do lịch hoặc suất cuối; nhờ đó không hủy nhầm R01 hay đăng ký vượt chỉ tiêu.
2. **Lưu phạm vi và bằng chứng theo phiên bản:** CT-CNTT-K26 V2 xác định chương trình cho khóa, A-HV-K26 V2 xác định điều kiện học vụ và A-CN-HV V3 xác định điều kiện công nợ. Đổi một chính sách không tự thay căn cứ của hai chính sách còn lại.
3. **Tái xét có liên kết thay thế, không ghi đè:** QD-02 giải thích được vì sao QD-01 từng chặn. Phúc khảo, công nhận tín chỉ hay thanh toán chỉ ảnh hưởng phần có quyết định đủ hiệu lực; không biến một yêu cầu đang chờ thành kết quả đã duyệt.

## 8. Ngoại lệ, xử lý thủ công và khiếu nại

### 8.1. Phân biệt ba loại thay đổi

| Loại thay đổi | Tác động tài chính | Tác động học vụ |
|---|---|---|
| Gia hạn một phần nghĩa vụ | Đổi thời hạn hoặc lịch trả của phần đã duyệt, không mặc định giảm tổng nợ | Có thể giảm phần tiền xét chặn khi chính sách chấp nhận |
| Miễn/giảm khoản thu | Giảm nghĩa vụ khi quyết định đủ hiệu lực | Tái tính điều kiện chặn từ dư nợ mới |
| Cho phép ngoại lệ một hành động | Không làm giảm nợ hay đổi hạn trả | Cho phép đúng hành động, đúng đối tượng, trong giới hạn được duyệt |

Ví dụ: cán bộ có thẩm quyền cho SV027 dự T02 trong một trường hợp đặc biệt không đồng nghĩa gia hạn HP-01 hoặc cho phép hoàn tất thủ tục tốt nghiệp.

### 8.2. Hồ sơ ngoại lệ hành động

Một quyết định ngoại lệ cần ghi rõ:

- Sinh viên và cơ sở quyết định.
- Hành động, kỳ, lần đăng ký hoặc lần thi được phép.
- Quy tắc chặn được miễn áp dụng và phiên bản liên quan.
- Lý do, tài liệu chứng minh, người đề xuất và người phê duyệt.
- Thời điểm bắt đầu, hết hiệu lực, số lần được sử dụng nếu có.
- Điều kiện thu hồi, phạm vi tái xét và trạng thái đã sử dụng.

Không dùng ghi chú tự do “cho qua” hoặc quyền quản trị rộng để thay cho một ngoại lệ có dấu vết. Người phê duyệt ngoại lệ không nhất thiết được phép sửa nghĩa vụ tài chính.

### 8.3. Khiếu nại và trách nhiệm xử lý

Cần tách hai loại khiếu nại:

- **Sai số liệu tài chính:** đã nộp nhưng chưa phân bổ, thu trùng, sai hạn trả, ghi nhận nhầm sinh viên.
- **Sai áp dụng chính sách:** dùng quy tắc của cơ sở khác, sai khóa tuyển sinh, sai phiên bản hoặc bỏ qua ngoại lệ còn hiệu lực.

Bộ phận tài chính xác minh và sửa căn cứ công nợ trong phạm vi thẩm quyền. Bộ phận đào tạo chịu trách nhiệm hành động học vụ và xử lý hậu quả như lỡ hạn đăng ký. Đầu mối quản lý chính sách xử lý mâu thuẫn hoặc thiếu quy định. Không chuyển trách nhiệm qua lại bằng yêu cầu sinh viên “tự hỏi phòng khác” mà không có người tiếp nhận.

Việc sinh viên gửi khiếu nại có làm tạm dừng chặn hay không phải được quy định. Trong mọi trường hợp, không biến một hồ sơ khiếu nại chưa xác minh thành miễn giảm đã được duyệt.

## 9. Thông báo, bằng chứng và giới hạn truy cập

### 9.1. Thông báo có thể hành động được

Thông báo hữu ích phải cho biết:

- Hành động nào chưa được thực hiện và đối tượng nào chịu ảnh hưởng.
- Khoản hoặc nhóm khoản dùng để xét, số tiền, hạn trả và thời điểm chốt dữ liệu.
- Cơ sở và mã phiên bản chính sách.
- Điều kiện gỡ chặn, kênh xác minh và việc cần làm sau khi được gỡ.
- Trường hợp đã thanh toán nhưng hệ thống chưa cập nhật thì tiếp nhận ở đâu.

Ví dụ giả định:

> Chưa thể xác nhận đăng ký R02 tại cơ sở A. Tại 09:00 ngày 15/02/2027, học phí quá hạn dùng để xét đăng ký là 1.200.000 đồng, vượt ngưỡng 1.000.000 theo A-CN-HV phiên bản 3. Phần 800.000 được gia hạn đến hết 25/02 không nằm trong số tiền này. Nếu đã thanh toán, gửi yêu cầu đối soát đến đầu mối tài chính của A. Sau khi gỡ chặn, bạn cần xác nhận đăng ký lại trước hạn và theo tình trạng lớp.

Không hứa “thanh toán xong sẽ có chỗ” khi hệ thống không giữ chỗ. Nếu có cơ chế giữ chỗ trong thời gian đối soát, thời hạn và điều kiện giữ phải là một chính sách riêng được xác định rõ.

### 9.2. Dấu vết quyết định

Hồ sơ cần cho phép tái dựng kết luận đã được đưa ra, gồm:

- Mã quyết định, sinh viên, hành động và đối tượng đích.
- Cơ sở quyết định, phiên bản chính sách, thời điểm đánh giá.
- Các khoản và phần nghĩa vụ đã dùng; số tiền bị loại và lý do loại.
- Dấu mốc/snapshot dữ liệu tài chính và các quyết định ngoại lệ.
- Kết quả, mã lý do, người xử lý nếu thủ công.
- Quyết định nào bị thay thế khi tái xét và hành động đã thực hiện thực tế.

Không ghi đè lịch sử DENY thành ALLOW chỉ để màn hình trông như chưa từng chặn. Cần biết sinh viên đã bị chặn vào lúc nào, theo dữ kiện nào, và liệu sự chậm trễ có ảnh hưởng quyền đăng ký hay không.

Thông tin công nợ là thông tin cần kiểm soát truy cập. Giảng viên hoặc bộ phận vận hành lớp thường chỉ cần biết trạng thái đủ điều kiện của hành động trong phạm vi nhiệm vụ; không mặc định cần toàn bộ chi tiết tài chính, hoàn cảnh hoặc tài liệu khiếu nại của sinh viên. Nhật ký và báo cáo cũng phải giới hạn người xem.

## 10. Các tình huống biên cần xác nhận

| Tình huống | Kết quả mong đợi trong phân tích |
|---|---|
| Đúng ngưỡng 1.000.000 đồng theo V3 | Không chặn đăng ký chỉ vì số tiền này; toán tử là “lớn hơn” |
| Phần nghĩa vụ đến hạn hôm nay | Chưa quá hạn theo mốc ngày giả định của bài; không áp dụng quy ước của trường khác |
| Gia hạn chỉ cho 800.000 trong 2.000.000 | Không loại toàn bộ khoản 2.000.000 khỏi xét |
| Ngoại lệ dự T02 còn hiệu lực, sinh viên xin dự T03 | Không dùng ngoại lệ T02 cho T03 |
| Nợ do B quản lý, đăng ký tại A | Chỉ xét nếu phạm vi chính sách A bao gồm khoản của B |
| Thanh toán đã nhận nhưng chưa xác định người nộp | Đưa vào quy trình đối soát; không tự giảm nợ một sinh viên |
| Tiền đã được phân bổ rồi bị hoàn trả/đảo | Tái tính và tái xét các hành động tương lai; không xóa lịch sử đăng ký đã hoàn tất |
| Hủy một lần đăng ký được hoàn một phần | Chỉ dùng quyết định điều chỉnh hợp lệ; không suy ra số hoàn từ trạng thái hủy |
| Có nhiều điều kiện chặn độc lập | Gỡ chặn công nợ không xóa chặn tiên quyết, kỷ luật hoặc giới hạn tín chỉ |
| Chính sách không tìm thấy hoặc dữ liệu chậm quá mức cho phép | Chờ xác minh/xử lý theo phương án được duyệt, không tạo kết luận nợ giả |
| Cùng một thông báo thanh toán nhận hai lần | Không giảm dư nợ hai lần; kết quả tái xét nhất quán |
| Phiên bản mới bắt đầu giữa kỳ | Áp dụng đúng điều khoản chuyển tiếp, không sửa lịch sử theo mặc định |

Khi đặc tả, phải chốt cả cách hiển thị và hành động thực tế. Một màn hình báo “đã gỡ chặn” nhưng dịch vụ xác nhận vẫn dùng kết quả cũ là sai nghiệp vụ, không chỉ là lỗi trình bày.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Lấy 2.500.000 tổng dư nợ để chặn mọi thao tác của SV027 | Gộp loại khoản, hạn trả và hành động; chặn nhầm cả T02 chưa quá hạn | Lọc theo từng quy tắc A-CN-HV V3: đăng ký xét 1.200.000, thủ tục tài chính xét 1.400.000, T02 xét 0 tại 09:00 |
| Loại cả 2.000.000 HP-01 chỉ vì có gia hạn 800.000 | Gia hạn được gán cho toàn khoản thay vì phần nghĩa vụ; mở quyền đăng ký sai | Tách phần được gia hạn 800.000 khỏi phần quá hạn 1.200.000; không trừ 800.000 lần thứ hai sau khi đã đổi hạn phần này |
| Dùng ảnh chuyển khoản để giảm nợ ngay | Nhầm minh chứng với thu tiền đã nhận diện và phân bổ; có thể gỡ chặn cho sai người | Giữ số dư cho tới khi đối soát hợp lệ; nếu cần ngoại lệ thì dùng quyết định hành động có người duyệt, không giả lập khoản thu |
| Chặn tại đúng 1.000.000 dù chính sách ghi “lớn hơn” | Sai toán tử ở biên; sinh viên không được đăng ký dù đáp ứng chính sách | Đặc tả phép so sánh `> 1000000`; thử ba giá trị 999.999, 1.000.000 và 1.000.001 với cùng dữ kiện còn lại |
| Dùng ngoại lệ T02 cho T03 hoặc dùng nợ T02 để chặn R02 | Chỉ liên kết ở mức sinh viên/học phần, bỏ mất lần thi và lần đăng ký | Lưu đích T02 thuộc R01 và phạm vi ngoại lệ; T03/R02 phải được đánh giá bằng khoản và quy tắc của chính chúng |
| Gỡ chặn rồi tự xác nhận R02, bỏ qua lịch và suất lớp | Đồng nhất đủ điều kiện công nợ với đăng ký thành công; gây trùng lịch hoặc vượt chỉ tiêu | Chạy kiểm tra học vụ theo CT-CNTT-K26 V2/A-HV-K26 V2 và xác nhận suất tại điểm hoàn tất; hết suất thì xử lý danh sách chờ nếu được phép |
| Dùng chính sách mới nhất cho mọi cơ sở rồi ghi đè DENY cũ | Thiếu cơ sở, hiệu lực và phiên bản trong bằng chứng; không giải trình được khiếu nại | Chọn đúng bản theo cơ sở/thời điểm/quy tắc chuyển tiếp; lưu quyết định tái xét riêng và liên kết với quyết định bị thay thế |

## Bài thực hành

Dùng nguyên dữ kiện và chính sách V3 ở mục 5–7. Các câu dưới đây là **những nhánh độc lập**, không cộng dồn thay đổi giữa câu này và câu khác.

1. **Tính số tiền tại ngưỡng:** Từ trạng thái 09:00 ngày 15/02, thay khoản thanh toán đang chờ bằng 200.000 đã đối soát và phân bổ vào phần học phí quá hạn không được gia hạn. Tính dư nợ HP-01, số tiền xét R02 và tổng dư nợ; kết luận R02 có còn bị chặn công nợ không bằng đúng toán tử của V3.
2. **Giới hạn ngoại lệ:** Tại trạng thái 09:00 ngày 15/02, có quyết định ngoại lệ hợp lệ chỉ cho xác nhận R02, hiệu lực đến hết ngày 16/02. Lập ba kết luận riêng cho điều kiện công nợ của R02, thủ tục tài chính xét tốt nghiệp và tổng dư nợ; giải thích ngoại lệ có làm đổi số dư không.
3. **Gia hạn hết hiệu lực:** Từ trạng thái 10:30 ngày 15/02 ở mục 7.3, không có thu tiền hay quyết định mới. Đánh giá R02 lúc 09:00 ngày 26/02 sau khi hạn gia hạn đã qua. Lập bảng số tiền và kết quả cho R02, thủ tục tài chính xét tốt nghiệp và T02; nêu vì sao TH-02 không nhập vào hai quy tắc còn lại.
4. **Thiếu liên kết lần thi:** Cùng dữ liệu 09:00, sinh viên yêu cầu xác nhận dự T03. Không có dữ liệu khoản thu liên kết với T03, cũng chưa xác nhận dữ liệu đã đầy đủ. Viết kết luận có thể đưa ra ngay và danh sách thông tin phải xác minh trước kết luận cuối; không lấy TH-02 thay cho nghĩa vụ của T03.
5. **Mâu thuẫn chính sách:** Trường tìm thấy hai bản cùng mã V3, cùng hiệu lực và cùng mức ưu tiên nhưng một bản ghi ngưỡng “lớn hơn 1.000.000”, bản khác ghi “lớn hơn hoặc bằng 1.000.000”. Đề xuất kết quả xử lý trong lúc xác minh, đầu mối nhận việc và bằng chứng cần lưu; không tự chọn một bản làm chuẩn.
6. **Thiết kế luồng sau gỡ chặn:** Dùng TC-1030, CR100 còn hiệu lực theo CT-CNTT-K26 V2; lịch HP101-A không trùng lịch hiện có. SV027 và SV028 cùng đủ điều kiện học vụ/công nợ, cùng tranh một suất cuối. A-HV-K26 V2 quy định chỉ một người nhận suất; người không nhận có thể tự chọn vào danh sách chờ, xét theo thời điểm yêu cầu được chấp nhận, không theo lúc trả tiền. Viết ít nhất bốn tiêu chí Given–When–Then bao gồm kiểm tra chương trình, tranh suất, danh sách chờ và trường hợp TH-02 đã quá hạn khi SV027 nhận lời mời học R02 vào ngày 26/02, không có khoản thu hay ngoại lệ mới kể từ TC-1030; tách kết quả tài chính khỏi trạng thái đăng ký.

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>

1. HP-01 còn 1.800.000; học phí xét chặn là 1.800.000 − 800.000 = 1.000.000. R02 không bị chặn theo điều kiện tiền của V3. Tổng dư nợ là 1.800.000 + 200.000 + 300.000 = 2.300.000 đồng. Các điều kiện học vụ khác vẫn riêng biệt.
2. Có thể xác nhận R02 nếu ngoại lệ hợp lệ và các điều kiện khác đều đạt. Thủ tục tài chính xét tốt nghiệp vẫn bị chặn với 1.400.000. Tổng dư nợ vẫn 2.500.000; ngoại lệ hành động không phải thanh toán hay miễn giảm.
3. Không còn phần gia hạn chưa quá hạn tại 09:00 ngày 26/02. Bảng kết quả riêng công nợ:

   | Hành động | Số tiền xét chặn | Kết quả và lý do |
   |---|---:|---|
   | Xác nhận R02 | 1.700.000 | DENY vì học phí quá hạn vượt 1.000.000; 800.000 đã hết thời gian gia hạn |
   | Thủ tục tài chính xét tốt nghiệp | 1.700.000 + 200.000 = 1.900.000 | DENY vì học phí và phí thư viện quá hạn lớn hơn 0 |
   | Xác nhận dự T02 | 300.000 | DENY vì TH-02 quá hạn sau hết ngày 20/02 và thuộc đúng T02 |

   TH-02 không nhập vào hai quy tắc còn lại vì không phải học phí hay phí thư viện. Tổng dư nợ vẫn 2.200.000 do thời gian trôi qua không tự phát sinh phân bổ hoặc điều chỉnh giảm.
4. Không được dùng T02 thay cho T03. Cần xác minh liên kết lần thi, nghĩa vụ tương ứng và tính đầy đủ của dữ liệu. Nếu chưa biết dữ liệu đã đầy đủ thì chưa thể kết luận ALLOW chỉ vì không thấy khoản thu; dùng quy trình xác minh.
5. Đưa kết quả vào PENDING_REVIEW theo quy trình đã được duyệt và chuyển đầu mối quản lý chính sách xác định bản có thẩm quyền, phối hợp đào tạo nếu gần hạn đăng ký. Giữ cả hai bản, bằng chứng phê duyệt, thời điểm phát hiện, yêu cầu bị ảnh hưởng và kết quả xác minh. Không tự chọn bản nghiêm hơn hoặc sửa một bản tại chỗ vì điều này tạo quy định chưa được ban hành. Nếu chưa có cách xử lý gián đoạn đã duyệt, phải xin quyết định có thẩm quyền, không tự tạo quyền cho phép hoặc chặn.
6. Bộ tiêu chí tối thiểu có thể viết như sau; mỗi tiêu chí kiểm tra một ranh giới khác nhau:

   | Mã | Given | When | Then và lý do |
   |---|---|---|---|
   | BT6-1 | SV027 thuộc CT-CNTT-K26 V2, CR100 hợp lệ, R01 chưa đạt, lịch không trùng | Xét R02 tại TC-1030 | Qua tiên quyết/học lại theo A-HV-K26 V2 và ALLOW công nợ với 900.000; không tạo tín chỉ mới từ việc trả tiền |
   | BT6-2 | Hai người cùng đủ điều kiện, còn một suất | Xử lý hai yêu cầu xác nhận | Chỉ một đăng ký được xác nhận, yêu cầu còn lại báo hết suất; quyết định công nợ của cả hai không bị đổi thành DENY vì hết chỗ |
   | BT6-3 | Giả sử SV027 không nhận suất và chọn vào danh sách chờ | Ghi nhận lựa chọn | Lưu vị trí theo thời điểm yêu cầu được chấp nhận, R02 chưa xác nhận và chưa có suất; không dùng mốc thanh toán để chen hàng |
   | BT6-4 | SV027 nhận lời mời ngày 26/02, không có khoản thu hay ngoại lệ mới | Kiểm tra trước xác nhận R02 | Học phí xét chặn là 1.700.000 vì gia hạn hết hạn, nên DENY công nợ cho R02; TH-02 là 300.000 chỉ chặn T02 khi yêu cầu dự T02, không cộng vào R02. Không tự chuyển R02 thành đăng ký đã xác nhận |

   Nếu quy định giữ/thu hồi lời mời khi đang bị chặn chưa có trong A-HV-K26 V2, cần xác minh bổ sung; không tự xóa vị trí chờ hay hứa giữ suất vô thời hạn. Các kiểm tra học vụ và công nợ phải được làm mới khi nhận lời mời vì dữ liệu có thể thay đổi từ lúc vào hàng chờ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một sinh viên có tổng dư nợ dương vẫn có thể được cho dự một lần thi?
2. Phân biệt gia hạn một phần nghĩa vụ và ngoại lệ cho một hành động. Cả hai có làm giảm dư nợ không?
3. Chính sách thu phí V2 và chính sách chặn V3 cùng xuất hiện trong hồ sơ quyết định có phải luôn là mâu thuẫn không?
4. Nếu hệ thống tài chính không phản hồi, vì sao không thể coi sinh viên vừa là “có nợ” vừa là “không nợ” tùy tiện?
5. Vì sao một lần thi lại cần liên kết với lần đăng ký, thay vì chỉ với mã học phần?
6. Một quyết định phúc khảo hoặc công nhận tín chỉ được duyệt có tự động gỡ mọi chặn công nợ không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Quy tắc dự thi chỉ xét loại khoản, liên kết và mốc quá hạn trong phạm vi của chính lần thi. Ví dụ TH-02 chưa quá hạn ngày 15/02 nên không chặn T02, dù SV027 vẫn có học phí quá hạn dùng để xét R02.
2. Gia hạn thay thời hạn của phần nghĩa vụ đã duyệt; ngoại lệ hành động chỉ cho phép hành động được nêu. Cả hai không mặc định giảm dư nợ: gia hạn có thể loại tạm phần tiền khỏi phép xét, còn ngoại lệ bỏ áp dụng quy tắc theo đúng phạm vi và hạn hiệu lực.
3. Không. V2 có thể là căn cứ phát sinh nghĩa vụ, V3 là căn cứ xét hành động tại thời điểm hiện tại. Chỉ có mâu thuẫn nếu lựa chọn phiên bản hoặc điều khoản chuyển tiếp không đúng; vì vậy cần lưu hai căn cứ riêng.
4. Không phản hồi thể hiện thiếu bằng chứng chứ không thể hiện số dư. Cần kết quả chờ xác minh hoặc phương án tạm thời đã được duyệt, có đầu mối và dấu vết, thay vì suy đoán số nợ hoặc tự cho qua.
5. Một sinh viên có thể học lại HP101 qua nhiều lần đăng ký, mỗi lần có nhiều lần thi và khoản lệ phí riêng. Liên kết T02–R01 giúp tránh chặn R02 hoặc T03 bằng nghĩa vụ không thuộc chúng và bảo toàn lịch sử học tập.
6. Không. Quyết định học vụ làm thay đổi điểm hoặc tín chỉ theo chương trình/khóa và phạm vi đã duyệt; ảnh hưởng tài chính phải có căn cứ điều chỉnh tương ứng. Chỉ sau khi dữ kiện hiệu lực thay đổi mới tái xét các quy tắc liên quan, không xóa khoản thu hoặc nợ theo suy đoán.

</details>

## Checklist nghiệm thu

- [ ] Mỗi hành động chỉ rõ sinh viên, cơ sở quyết định, kỳ, lớp/lần đăng ký hoặc lần thi đích; không dùng cờ chặn toàn sinh viên.
- [ ] Chính sách có mã, phiên bản, bằng chứng phê duyệt, hiệu lực, múi giờ và điều khoản chuyển tiếp; xử lý được hai bản xung đột.
- [ ] Phạm vi khoản nợ chỉ rõ loại khoản, cơ sở quản lý, kỳ và liên kết học vụ; không lấy nợ T02 thay cho T03.
- [ ] Tính lại được dư nợ và số tiền xét chặn từ các phần nghĩa vụ; không trừ gia hạn, miễn giảm hoặc phân bổ hai lần.
- [ ] Các ca đúng ngưỡng, ngay ngày đến hạn và sau ngày hết gia hạn có kết quả xác định theo toán tử/mốc giờ của chính sách.
- [ ] Minh chứng chưa đối soát, tiền chưa xác định người nộp và dữ liệu không đầy đủ không bị biến thành giao dịch giảm nợ hoặc kết luận nợ giả.
- [ ] Ngoại lệ có đích, người duyệt, hiệu lực và giới hạn sử dụng; ngoại lệ R02 không mở thủ tục tài chính tốt nghiệp.
- [ ] Tái xét sau thanh toán, đảo phân bổ hoặc hết ngoại lệ lưu quyết định mới; sự kiện nhận lặp không giảm nợ hoặc tạo đăng ký hai lần.
- [ ] Gỡ chặn vẫn kiểm tra chương trình đúng khóa, tiên quyết/công nhận tín chỉ, học lại và trùng lịch; không dùng việc trả tiền thay điều kiện học thuật.
- [ ] Ca tranh suất cuối không vượt chỉ tiêu; vào danh sách chờ chưa phải đăng ký, mốc ưu tiên và tái kiểm tra lúc nhận lời mời có căn cứ chính sách.
- [ ] Thông báo nêu hành động, khoản xét, số tiền, phiên bản, thời điểm dữ liệu và đầu mối xử lý; không hứa thanh toán là có suất.
- [ ] Lịch sử quyết định được giữ và chỉ người có nhiệm vụ mới xem chi tiết công nợ/ngoại lệ; bộ phận lớp chỉ nhận thông tin đủ dùng cho công việc.

## Tổng kết

Chặn học vụ do công nợ là quyết định có phạm vi, thời điểm và căn cứ, không phải một thuộc tính vĩnh viễn của sinh viên. Mô hình đúng phải tách dư nợ thực tế khỏi số tiền xét chặn, gắn quy tắc với cơ sở và phiên bản, phân biệt học phần với lớp học phần, kỳ, lần đăng ký và lần thi.

Một thiết kế đủ rõ phải giải thích được **vì sao chặn hành động này, vì sao không chặn hành động khác, khi nào tái xét và làm gì sau khi gỡ chặn**. Chỉ như vậy công nợ mới được kiểm soát mà không làm sai lịch sử đào tạo hoặc mở rộng quyền chặn vượt quá chính sách đã ban hành.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây là đối chiếu cách từng cơ sở công bố điều kiện tài chính và xử lý chặn, **không phải căn cứ pháp lý cho A-CN-HV V3 hoặc mọi trường ở Việt Nam**. Khi đặc tả cho một cơ sở thực tế, phải lấy văn bản đã phê duyệt của chính cơ sở đó, kiểm tra thẩm quyền và lưu phiên bản/ngày hiệu lực; không sao chép quyền chặn hay ngưỡng tiền từ nguồn của trường khác. Dẫn trang gốc đơn vị để tra cứu, không giả định đường dẫn trang con ổn định.

1. **University of Washington — Student Fiscal Services.** [Trang chính thức Student Fiscal Services](https://finance.uw.edu/sfs/).
   Tra cứu hướng dẫn thanh toán, công nợ và financial holds của UW để đối chiếu việc xác định nghĩa vụ, thời điểm và đầu mối xử lý; không dùng làm quy tắc mặc định cho cơ sở A.
2. **Cornell University — Office of the Bursar.** [Trang chính thức Office of the Bursar](https://bursar.cornell.edu/).
   Tra cứu hướng dẫn billing, finance charges và holds để phân tích sự khác nhau giữa khoản phải thanh toán, trạng thái chặn và cách giải quyết với bộ phận phụ trách.
3. **The University of Texas at Austin — Texas One Stop, Financial and Administrative Bars.** [Trang chính thức Texas One Stop](https://onestop.utexas.edu/).
   Tra cứu hướng dẫn về bars và liên hệ đơn vị đặt bar để đối chiếu cách phân loại căn cứ chặn, hành động bị ảnh hưởng và trách nhiệm gỡ chặn của một cơ sở cụ thể.
