# Các hoạt động có thể lặp lại hoặc diễn ra song song theo bối cảnh

## Mục tiêu học tập

Một quy trình kiểm thử thường được mô tả bằng các hoạt động như lập kế hoạch, phân tích, thiết kế, chuẩn bị, thực thi và hoàn tất. Khi nhìn vào danh sách này, người mới có thể nghĩ rằng mọi việc phải diễn ra lần lượt: hoàn thành hẳn bước trước rồi mới được bắt đầu bước sau. Trong dự án thực tế, công việc kiểm thử thường linh hoạt hơn. Nhóm có thể phân tích yêu cầu trong khi một thành viên khác chuẩn bị dữ liệu; có thể thiết kế ca kiểm thử khi chức năng đang được phát triển; có thể thực thi, ghi nhận lỗi, cập nhật test case và chạy lại nhiều vòng.

Sau bài học, người học có thể:

- Giải thích vì sao quy trình kiểm thử là tập hợp hoạt động có thể được điều chỉnh theo sản phẩm, dự án, rủi ro và cách phát triển.
- Phân biệt hoạt động lặp lại, hoạt động diễn ra song song, vòng phản hồi và việc thực thi nhiều ca kiểm thử cùng lúc.
- Nhận diện các hoạt động kiểm thử phổ biến và hiểu mối liên hệ giữa chúng.
- Lựa chọn cách phối hợp hoạt động phù hợp trong dự án tuần tự, Agile, CI/CD và bảo trì.
- Xác định điều kiện phụ thuộc, rủi ro và cơ chế phối hợp cần có trước khi cho phép công việc kiểm thử chạy song song.
- Theo dõi thay đổi, bằng chứng và trạng thái công việc để tránh bỏ sót hoặc kết luận sai khi quy trình có nhiều vòng.

## 1. Quy trình kiểm thử không phải một đường thẳng cố định

Kiểm thử có mục tiêu tạo ra thông tin đáng tin cậy về chất lượng và rủi ro của sản phẩm. Để đạt mục tiêu đó, nhóm thực hiện nhiều hoạt động: xác định phạm vi, phân tích căn cứ, thiết kế cách kiểm tra, chuẩn bị môi trường, thực thi, đánh giá kết quả và báo cáo.

Các hoạt động có quan hệ phụ thuộc, nhưng **không nhất thiết chỉ diễn ra một lần hoặc theo một thứ tự cứng nhắc**. Khi có thông tin mới, nhóm có thể quay lại hoạt động trước đó. Khi nhiều phần việc độc lập, nhóm có thể thực hiện đồng thời. Cách tổ chức phụ thuộc vào bối cảnh: mô hình phát triển, độ ổn định của yêu cầu, kiến trúc, mức rủi ro, năng lực đội ngũ, môi trường và thời gian.

Ví dụ, trong một nhóm phát triển tính năng thanh toán:

- Một thành viên phân tích yêu cầu về thanh toán thành công và bị từ chối.
- Trong lúc đó, thành viên khác kiểm tra hợp đồng API và đề xuất các trường hợp kiểm thử.
- Kỹ sư tự động hóa có thể tạo khung kiểm thử bằng dữ liệu giả lập trước khi API hoàn thiện.
- Khi bản build đầu tiên sẵn sàng, nhóm thực thi một số ca, phát hiện lỗi và cập nhật cách kiểm tra.
- Sau khi lập trình viên sửa lỗi, nhóm chạy lại ca thất bại và các ca hồi quy liên quan.

Đây vẫn là một quy trình kiểm thử có mục tiêu và kiểm soát. Các hoạt động được phối hợp theo nhu cầu thay vì chờ một chuỗi giai đoạn đóng kín.

## 2. Các hoạt động kiểm thử phổ biến

Một cách mô tả quy trình tổng quát thường gồm các hoạt động sau. Tên gọi và mức độ chi tiết có thể khác nhau giữa tổ chức; một nhóm nhỏ có thể gộp một số hoạt động, trong khi dự án lớn cần phân chia rõ hơn.

### 2.1. Lập kế hoạch kiểm thử (test planning)

Xác định mục tiêu, phạm vi, chiến lược, nguồn lực, lịch trình, rủi ro, tiêu chí bắt đầu và kết thúc, cách báo cáo và trách nhiệm. Kế hoạch có thể được viết thành tài liệu riêng hoặc tồn tại trong backlog, ticket, checklist và cấu hình pipeline.

Kế hoạch không phải một tài liệu bất biến. Khi yêu cầu, rủi ro, lịch phát hành hoặc nguồn lực thay đổi, nhóm cần xem lại kế hoạch và điều chỉnh ưu tiên. Việc cập nhật kế hoạch là một phần bình thường của kiểm soát kiểm thử.

### 2.2. Theo dõi và điều khiển kiểm thử (test monitoring and control)

Theo dõi tiến độ và kết quả so với kế hoạch, đồng thời quyết định hành động điều chỉnh. Nhóm có thể xem số ca đã chạy, tỷ lệ pass/fail/blocked, mức bao phủ yêu cầu, lỗi theo mức độ nghiêm trọng, tình trạng môi trường và rủi ro còn lại.

Theo dõi cung cấp thông tin; điều khiển sử dụng thông tin đó để thay đổi hoạt động. Ví dụ, nếu một luồng thanh toán quan trọng liên tục bị blocked vì môi trường sandbox không ổn định, nhóm có thể chuyển sang kiểm tra hợp đồng với stub, sửa môi trường hoặc điều chỉnh lịch. Không nên chỉ nhìn tỷ lệ PASS mà bỏ qua các ca chưa chạy hoặc bị chặn.

### 2.3. Phân tích kiểm thử (test analysis)

Xem xét căn cứ kiểm thử để xác định **cần kiểm tra điều gì**. Căn cứ có thể là yêu cầu, user story, tiêu chí chấp nhận, hợp đồng API, kiến trúc, quy tắc nghiệp vụ hoặc rủi ro.

Đầu ra thường là các điều kiện kiểm thử (*test conditions*), câu hỏi cần làm rõ, rủi ro và mối liên kết với yêu cầu. Phân tích có thể phát hiện yêu cầu mơ hồ hoặc mâu thuẫn trước khi có mã chạy được.

### 2.4. Thiết kế kiểm thử (test design)

Xác định **kiểm tra như thế nào**: chọn kỹ thuật, dữ liệu, điều kiện, bước thực hiện, kết quả mong đợi, mức ưu tiên và cách quan sát. Ví dụ, với giới hạn số lần thử thanh toán, nhóm có thể dùng phân vùng tương đương, giá trị biên hoặc bảng quyết định.

Thiết kế có thể bắt đầu khi phân tích đã có đủ thông tin cho một phần yêu cầu. Nếu một quy tắc chưa rõ, nhóm có thể thiết kế phần đã xác nhận và đánh dấu phần còn cần làm rõ.

### 2.5. Triển khai kiểm thử (test implementation)

Chuẩn bị các thứ cần để thực thi: sắp xếp ca thành thủ tục hoặc bộ kiểm thử, viết script, tạo dữ liệu, cấu hình tài khoản, chuẩn bị môi trường, thiết lập stub/mock, xác định thứ tự chạy và kiểm tra điều kiện sẵn sàng.

Việc triển khai có thể diễn ra theo nhiều vòng. Một test script ban đầu có thể được tạo trước khi API hoàn thiện, sau đó được cập nhật khi hợp đồng ổn định. Dữ liệu thử nghiệm cũng có thể được bổ sung khi phát hiện thêm trường hợp biên.

### 2.6. Thực thi kiểm thử (test execution)

Chạy ca hoặc bộ kiểm thử, so sánh kết quả thực tế với kết quả mong đợi, ghi trạng thái, thu thập bằng chứng và báo cáo sai lệch. Kết quả một ca thường được phân loại theo quy ước của nhóm, chẳng hạn PASS, FAIL, BLOCKED hoặc NOT RUN.

Thực thi không kết thúc quy trình. Một ca FAIL có thể dẫn đến điều tra và sửa lỗi; một ca BLOCKED có thể dẫn đến chuẩn bị lại môi trường; một yêu cầu thay đổi có thể khiến nhóm phải phân tích và thiết kế lại.

### 2.7. Hoàn tất kiểm thử (test completion)

Đánh giá kết quả, kiểm tra tiêu chí hoàn tất, tổng hợp mức bao phủ, lỗi còn lại, rủi ro chưa giải quyết và bài học kinh nghiệm. Nhóm lưu trữ hoặc bàn giao testware phù hợp, ví dụ test case, script, dữ liệu mẫu, báo cáo và cấu hình môi trường.

Hoàn tất có thể xảy ra ở một phạm vi nhỏ như một story hoặc một build, rồi tiếp tục ở phạm vi release. Một vòng kiểm thử story hoàn tất không có nghĩa toàn bộ kiểm thử hệ thống đã hoàn tất.

## 3. Phân biệt lặp lại, song song và chạy đồng thời

Ba khái niệm thường bị dùng lẫn nhau nhưng mô tả những điều khác nhau.

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Lặp lại (iteration / repetition)** | Một hoạt động hoặc nhóm hoạt động được thực hiện lại khi có đầu vào, kết quả hoặc điều kiện mới | Phân tích lại tiêu chí sau khi PO làm rõ; chạy lại ca sau khi sửa lỗi |
| **Diễn ra song song (concurrent activities)** | Hai hoặc nhiều hoạt động khác nhau được tiến hành trong cùng khoảng thời gian | Thiết kế ca cho API trong khi môi trường tích hợp đang được chuẩn bị |
| **Thực thi song song (parallel execution)** | Nhiều ca hoặc nhóm ca được chạy cùng lúc trên nhiều tiến trình, máy hoặc worker | Chạy bộ test API trên nhiều worker CI |

Một quy trình có thể có cả ba. Ví dụ, nhóm thiết kế nhiều ca song song, chạy chúng đồng thời trên CI, rồi lặp lại một phần kiểm thử sau khi sửa lỗi.

**Lặp lại không nhất thiết là làm lại vì đã làm sai.** Một hoạt động có thể được lặp vì sản phẩm phát triển qua nhiều phiên bản, vì yêu cầu được tinh chỉnh hoặc vì nhóm muốn kiểm tra một rủi ro mới. Ngược lại, lặp lại mà không có lý do, không ghi nhận thay đổi và không dùng kết quả trước đó có thể gây lãng phí.

**Song song không có nghĩa là không cần thứ tự.** Một số hoạt động có phụ thuộc rõ ràng. Chẳng hạn, không thể xác minh kết quả thực thi nếu chưa có môi trường và dữ liệu phù hợp. Nhưng nhóm có thể phân tích yêu cầu, thiết kế dữ liệu và chuẩn bị môi trường cùng lúc khi các phần việc đủ độc lập.

## 4. Vì sao hoạt động kiểm thử phải lặp lại?

Sản phẩm thay đổi trong suốt vòng đời. Mỗi thay đổi có thể làm thay đổi yêu cầu, mã nguồn, cấu hình, dữ liệu, tích hợp hoặc rủi ro. Vì vậy, nhóm thường phải quay lại một hay nhiều hoạt động.

### 4.1. Yêu cầu được làm rõ hoặc thay đổi

Giả sử yêu cầu ban đầu chỉ nói “mã giảm giá hợp lệ được áp dụng”. Sau trao đổi, nhóm xác định thêm: mã có giới hạn lượt dùng theo tài khoản, không áp dụng cho sản phẩm giảm giá và không được cộng dồn với mã khác.

Thông tin mới có thể làm nhóm:

1. Phân tích lại căn cứ và điều kiện kiểm thử.
2. Bổ sung nhánh trong bảng quyết định.
3. Thiết kế thêm ca với mã đã hết lượt hoặc tài khoản khác nhau.
4. Chuẩn bị dữ liệu tương ứng.
5. Thực thi và cập nhật báo cáo bao phủ.

Đây là một vòng lặp có chủ đích vì hiểu biết về yêu cầu đã thay đổi.

### 4.2. Lỗi được phát hiện và sửa

Khi một ca FAIL, nhóm ghi nhận lỗi với điều kiện tái hiện và bằng chứng. Sau khi lập trình viên sửa, kiểm thử viên có thể:

- Chạy lại ca đã thất bại để xác minh lỗi đã được sửa.
- Chạy các ca liên quan để tìm tác động ngoài dự kiến.
- Cập nhật test case hoặc script nếu hành vi được xác nhận đã thay đổi theo yêu cầu.
- Chạy một phần hoặc toàn bộ bộ hồi quy tùy mức rủi ro.

Việc chạy lại chỉ ca thất bại thường chưa đủ nếu thay đổi có thể ảnh hưởng đến thành phần hoặc luồng khác. Phạm vi hồi quy nên dựa trên tác động của thay đổi và rủi ro.

### 4.3. Có bản build hoặc môi trường mới

Một bản build mới có thể chứa sửa lỗi, thay đổi thư viện hoặc cấu hình. Nhóm có thể cần chạy lại smoke test để xác nhận môi trường đủ ổn định, sau đó chạy các ca liên quan. Nếu môi trường staging được nâng cấp hoặc dữ liệu bị làm mới, một số kết quả trước đó có thể không còn đại diện cho điều kiện hiện tại.

### 4.4. Phát hiện rủi ro mới trong khi kiểm thử

Kiểm thử khám phá có thể cho thấy người dùng có thể gửi hai yêu cầu cùng lúc hoặc trạng thái đơn bị cập nhật không nhất quán. Nhóm cần quay lại phân tích để xác định rủi ro, thiết kế cách tái hiện và kiểm tra thêm. Đây là phản hồi từ thực thi quay lại phân tích và thiết kế.

### 4.5. Lặp theo chu kỳ phát triển và bảo trì

Trong Agile, một story có thể được phân tích, thiết kế, triển khai và kiểm tra trong một sprint; các hoạt động tiếp tục ở sprint sau khi có story mới. Trong bảo trì, một thay đổi nhỏ hoặc sự cố production có thể khởi động một vòng kiểm thử tập trung. Trong CI/CD, một commit mới có thể kích hoạt tự động một tập ca kiểm thử.

## 5. Vì sao hoạt động có thể diễn ra song song?

Song song giúp rút ngắn thời gian chờ và tận dụng chuyên môn của nhiều người. Điều này hữu ích khi công việc có thể tách thành phần tương đối độc lập.

Ví dụ với tính năng hoàn tiền:

- Người phân tích làm rõ điều kiện hoàn tiền toàn phần và một phần.
- Người kiểm thử API xem xét hợp đồng request/response và mã lỗi.
- Người khác chuẩn bị dữ liệu đơn hàng đã thanh toán và dữ liệu giao dịch sandbox.
- Kỹ sư tự động hóa dựng khung test cho các trường hợp đã ổn định.
- Người phụ trách môi trường cấu hình endpoint và quyền truy cập của sandbox.

Các công việc này có thể tiến hành đồng thời nếu nhóm đã thống nhất các giả định và giao diện. Khi một thông tin thay đổi, người phụ trách phải cập nhật cho các phần việc bị ảnh hưởng.

### 5.1. Hoạt động nào thường có thể chạy song song?

| Hoạt động A | Hoạt động B | Điều kiện để phối hợp |
| --- | --- | --- |
| Phân tích các yêu cầu độc lập | Phân tích các yêu cầu khác | Có căn cứ riêng và cách quản lý câu hỏi rõ ràng |
| Phân tích yêu cầu | Chuẩn bị môi trường | Biết trước nhu cầu kỹ thuật cơ bản; giả định được ghi nhận |
| Thiết kế test API | Thiết kế test UI | Hợp đồng và luồng giao tiếp đủ rõ để tránh thiết kế mâu thuẫn |
| Viết test script | Phát triển chức năng | Có API/schema hoặc giao diện dự kiến ổn định; thay đổi được trao đổi |
| Thực thi bộ test độc lập | Thực thi bộ test khác | Dữ liệu, tài khoản và tài nguyên được cô lập hoặc điều phối |
| Kiểm thử chức năng | Kiểm tra log/metric phục vụ chẩn đoán | Có mục tiêu quan sát rõ và không làm nhiễu môi trường |

### 5.2. Khi nào không nên song song hóa?

Không nên chia việc chỉ để tăng số lượng hoạt động cùng lúc. Song song có thể gây ra xung đột nếu:

- Hai bộ test cùng sửa một bản ghi hoặc dùng chung một tài khoản với trạng thái thay đổi.
- Một ca xóa dữ liệu trong khi ca khác đang xác minh dữ liệu đó.
- Các ca phụ thuộc thứ tự, ví dụ tạo đơn trước rồi mới hoàn tiền.
- Môi trường chỉ cho phép một giao dịch hoặc một thiết bị tại một thời điểm.
- Nhiều người cùng thay đổi một test script hoặc một cấu hình mà không phối hợp.
- Một phụ thuộc bên ngoài có giới hạn tốc độ, quota hoặc chi phí.

Khi đó, nhóm có thể tuần tự hóa phần phụ thuộc, tạo dữ liệu riêng, dùng môi trường tách biệt hoặc điều phối lịch chạy. Mục tiêu là kết quả có thể diễn giải và tái hiện, không phải tối đa hóa số tác vụ chạy cùng lúc.

## 6. Vòng phản hồi giữa các hoạt động

Các hoạt động kiểm thử tạo ra thông tin cho nhau. Kết quả phân tích ảnh hưởng đến thiết kế; thiết kế định hướng chuẩn bị; thực thi tạo bằng chứng và phát hiện; phát hiện có thể khiến nhóm quay lại phân tích hoặc lập kế hoạch.

```mermaid
flowchart TD
    P[Lập kế hoạch] --> A[Phân tích kiểm thử]
    A --> D[Thiết kế kiểm thử]
    D --> I[Triển khai kiểm thử]
    I --> E[Thực thi kiểm thử]
    E --> C[Đánh giá và hoàn tất phạm vi]
    E -->|FAIL / phát hiện mới| A
    E -->|Thiếu dữ liệu hoặc môi trường| I
    E -->|Rủi ro hoặc ưu tiên thay đổi| P
    C -->|Phạm vi tiếp theo / build mới| P
    M[Theo dõi và điều khiển] -.-> P
    M -.-> A
    M -.-> D
    M -.-> I
    M -.-> E
    M -.-> C
```

Sơ đồ là một mô hình tư duy, không phải lịch trình bắt buộc. Theo dõi và điều khiển diễn ra xuyên suốt để nhóm nhận biết tiến độ, rủi ro và điểm nghẽn. Các vòng phản hồi giúp cập nhật công việc theo bằng chứng mới.

### 6.1. Ví dụ một vòng lặp sau khi phát hiện lỗi

Giả sử kiểm thử viên phát hiện API hoàn tiền cho phép hoàn vượt quá số tiền đã thanh toán.

1. **Thực thi:** gửi yêu cầu hoàn tiền lớn hơn số tiền giao dịch; quan sát hệ thống chấp nhận.
2. **Ghi nhận:** lưu request, response, mã giao dịch test, phiên bản và kết quả mong đợi theo quy tắc nghiệp vụ.
3. **Phân tích:** xác định điều kiện kiểm thử còn thiếu: số tiền hoàn phải nhỏ hơn hoặc bằng số tiền còn có thể hoàn.
4. **Thiết kế:** bổ sung ca cho hoàn đúng bằng số dư có thể hoàn, vượt một đơn vị nhỏ nhất, và hoàn lặp.
5. **Triển khai:** cập nhật dữ liệu và script nếu có.
6. **Thực thi lại:** xác minh bản sửa và chạy hồi quy cho các trường hợp hoàn tiền liên quan.
7. **Theo dõi:** cập nhật trạng thái lỗi, phạm vi đã kiểm tra và rủi ro còn lại.

Một lỗi không chỉ tạo thêm một lần chạy. Nó có thể làm thay đổi hiểu biết về yêu cầu, điều kiện kiểm thử, dữ liệu và phạm vi hồi quy.

## 7. Ví dụ tổ chức hoạt động trong các bối cảnh khác nhau

### 7.1. Dự án theo giai đoạn tuần tự

Trong dự án có yêu cầu và mốc bàn giao tương đối ổn định, nhóm có thể lập kế hoạch và phân tích trước, sau đó thiết kế, triển khai, thực thi và hoàn tất theo từng giai đoạn. Cách này giúp dự báo nguồn lực và lưu vết phê duyệt.

Tuy vậy, ngay cả quy trình tuần tự vẫn có phản hồi. Khi thực thi phát hiện yêu cầu chưa rõ hoặc thiết kế có lỗ hổng, nhóm có thể quay lại làm rõ. Một số hoạt động như rà soát tài liệu, chuẩn bị môi trường và phân tích rủi ro có thể diễn ra trước khi mã hoàn thiện.

### 7.2. Agile và phát triển lặp

Trong Agile, kiểm thử thường gắn với từng story hoặc increment. Nhóm có thể cùng phân tích yêu cầu trong refinement, viết tiêu chí chấp nhận, thiết kế test trong lúc phát triển, chạy kiểm tra tự động trên mỗi thay đổi và thực hiện kiểm thử khám phá khi có bản dùng được.

Các hoạt động không chỉ xảy ra vào cuối sprint. Một story có thể có nhiều vòng: làm rõ tiêu chí, viết test, chạy test, sửa lỗi, chạy lại và cập nhật trạng thái. Cuối sprint, nhóm tổng hợp chất lượng của increment và các rủi ro chưa xử lý.

### 7.3. CI/CD

Pipeline có thể tự động chạy nhiều tầng kiểm tra sau một commit hoặc khi tạo pull request:

```mermaid
flowchart LR
    COMMIT[Commit / Pull request] --> BUILD[Build]
    BUILD --> UNIT[Component tests]
    UNIT --> API[API / Integration tests]
    API --> SMOKE[Smoke tests]
    SMOKE --> REPORT[Report and gate]
    REPORT -->|Pass theo chính sách| NEXT[Deploy bước tiếp theo]
    REPORT -->|Fail| FIX[Sửa lỗi / điều tra]
    FIX --> COMMIT
```

Các tầng có thể được chạy song song nếu không phụ thuộc đầu ra của nhau; các tầng khác cần chờ artifact hoặc môi trường từ bước trước. Pipeline cũng có thể chạy lại khi có commit mới hoặc khi một bước thất bại được khắc phục.

Một pipeline xanh chỉ cho biết các kiểm tra đã được cấu hình chạy và đạt theo tiêu chí của chúng. Nó không chứng minh mọi yêu cầu, thiết bị, cấu hình hoặc rủi ro đều đã được kiểm tra. Nhóm cần biết bộ test nào được kích hoạt, bộ nào bị bỏ qua và lý do.

### 7.4. Bảo trì và xử lý sự cố

Khi sửa lỗi production, nhóm thường phân tích sự cố, xác định điều kiện tái hiện, thiết kế kiểm tra cho bản sửa và đánh giá phạm vi hồi quy. Một số hoạt động có thể diễn ra song song: kỹ sư điều tra log, kiểm thử viên dựng dữ liệu tái hiện, nhóm vận hành chuẩn bị môi trường kiểm chứng.

Do dữ liệu production có thể nhạy cảm hoặc có tác động thật, việc chuẩn bị dữ liệu kiểm thử cần tuân thủ quyền truy cập và chính sách của tổ chức. Không nên dùng giao dịch hoặc dữ liệu thật một cách tùy tiện để tái hiện lỗi.

## 8. Điều kiện để thực thi song song đáng tin cậy

Chạy nhiều ca đồng thời có thể giảm thời gian, nhưng chỉ có ích khi mỗi ca có thể tạo và quan sát kết quả độc lập.

### 8.1. Cô lập dữ liệu

Mỗi ca nên có dữ liệu riêng hoặc cơ chế tạo dữ liệu duy nhất. Nếu nhiều ca cùng cập nhật một tài khoản, giỏ hàng hoặc đơn hàng, kết quả có thể phụ thuộc vào thứ tự chạy.

Ví dụ, ca A tạo đơn và ca B hủy tất cả đơn của tài khoản dùng chung. Nếu chạy song song, ca A có thể đọc trạng thái đã bị ca B thay đổi. Dùng tài khoản và dữ liệu tách biệt giúp tránh xung đột.

### 8.2. Cô lập môi trường và tài nguyên

Kiểm tra xem các ca có dùng chung cổng mạng, thư mục tạm, hàng đợi, bucket, thiết bị, tài khoản dịch vụ hoặc quota hay không. Nếu có, cần khóa, phân vùng, cấp phát tài nguyên riêng hoặc xếp lịch.

### 8.3. Kiểm soát phụ thuộc và thứ tự

Nếu ca B cần dữ liệu do ca A tạo, có thể gộp chúng thành một workflow tuần tự hoặc tạo fixture ổn định trước khi chạy. Không nên dựa vào thứ tự ngẫu nhiên của test runner để tạo quan hệ phụ thuộc ngầm.

### 8.4. Thu thập bằng chứng tách biệt

Log, ảnh chụp, báo cáo và mã tương quan cần gắn với test ID, worker hoặc lần chạy cụ thể. Nếu log của nhiều ca trộn lẫn mà không có correlation ID, việc điều tra lỗi sẽ khó khăn.

### 8.5. Phân biệt lỗi sản phẩm với lỗi môi trường

Khi một ca thất bại, cần xác định liệu SUT trả kết quả sai hay phụ thuộc bị lỗi. Nếu không thể xác định, ghi trạng thái phù hợp như BLOCKED hoặc NEEDS INVESTIGATION theo quy ước nhóm. Không tự động chuyển mọi lỗi hạ tầng thành FAIL của tính năng hoặc đánh dấu PASS vì không có kết quả.

### 8.6. Theo dõi tính ổn định

Một ca lúc pass lúc fail trong cùng điều kiện có thể là flaky test, race condition, dữ liệu dùng chung hoặc môi trường không ổn định. Không nên che giấu bằng cách retry vô hạn. Hãy ghi nhận số lần chạy, điều kiện, tần suất và bằng chứng để tìm nguyên nhân.

## 9. Theo dõi công việc và các sản phẩm kiểm thử

Khi hoạt động lặp lại và song song, nhóm cần biết trạng thái của từng phần việc và mối liên hệ giữa chúng.

| Sản phẩm / thông tin | Dùng để làm gì | Có thể thay đổi khi nào? |
| --- | --- | --- |
| Kế hoạch hoặc backlog kiểm thử | Mục tiêu, phạm vi, ưu tiên, người phụ trách | Khi yêu cầu, rủi ro, lịch hoặc nguồn lực thay đổi |
| Điều kiện kiểm thử | Xác định hành vi/rủi ro cần đánh giá | Khi phân tích phát hiện yêu cầu mới hoặc mơ hồ |
| Test case / checklist | Mô tả điều kiện, bước và kỳ vọng | Khi thiết kế được cải tiến hoặc lỗi cho thấy thiếu trường hợp |
| Test script / pipeline | Tự động hóa một phần thực thi | Khi giao diện, dữ liệu hoặc cấu hình thay đổi |
| Dữ liệu và cấu hình môi trường | Tạo điều kiện tái hiện | Khi schema, trạng thái hoặc phiên bản môi trường đổi |
| Kết quả và bằng chứng | Hỗ trợ kết luận và điều tra | Sau mỗi lần chạy hoặc khi có kết quả mới |
| Báo cáo và rủi ro còn lại | Hỗ trợ quyết định phát hành | Khi phạm vi, kết quả hoặc tiêu chí hoàn tất thay đổi |

Nên liên kết test case với yêu cầu hoặc điều kiện kiểm thử bằng ID ổn định. Khi yêu cầu đổi, nhóm có thể xác định ca nào cần xem lại. Khi một ca FAIL, nhóm có thể lần ngược về căn cứ và xác định các ca hồi quy liên quan.

### 9.1. Trạng thái công việc cần rõ ràng

Nhóm có thể sử dụng các trạng thái như:

- **Not started:** chưa bắt đầu.
- **In progress:** đang phân tích, thiết kế, chuẩn bị hoặc thực thi.
- **Ready:** đã đủ điều kiện để chuyển sang hoạt động tiếp theo.
- **Passed / Failed:** đã thực thi và có kết luận theo tiêu chí.
- **Blocked:** chưa thể tiếp tục do phụ thuộc hoặc môi trường.
- **Done:** hoàn tất theo phạm vi và tiêu chí đã thống nhất.

Đây là ví dụ về từ vựng trạng thái; nhóm cần quy định ý nghĩa thống nhất. Không dùng `Done` để thay cho `Passed`: một hoạt động có thể hoàn tất nhưng kết quả kiểm thử vẫn là FAIL.

### 9.2. Theo dõi tiến độ không chỉ bằng số lượng ca

Số ca đã chạy là một chỉ số hữu ích nhưng chưa đủ. Nhóm cũng nên theo dõi:

- Bao phủ yêu cầu và rủi ro quan trọng.
- Số ca bị chặn và thời gian chờ môi trường.
- Lỗi mở theo mức độ ảnh hưởng và khả năng tái hiện.
- Phần kiểm thử chưa thực hiện hoặc bị loại trừ.
- Mức ổn định của bộ test tự động.
- Thay đổi yêu cầu chưa được phản ánh vào testware.

Một nhóm có thể chạy 95% số ca nhưng vẫn chưa có bằng chứng cho một rủi ro nghiêm trọng. Báo cáo cần thể hiện cả phạm vi và ý nghĩa của phần chưa được kiểm tra.

## 10. Ví dụ lập lịch hoạt động song song cho một story

Giả sử story là “người dùng có thể hủy đơn trước khi đơn được bàn giao cho đơn vị vận chuyển”. Một cách phối hợp có thể như sau:

| Thời điểm / nhịp | Phân tích | Thiết kế và chuẩn bị | Phát triển / thực thi |
| --- | --- | --- | --- |
| Nhịp 1 | Làm rõ trạng thái nào được phép hủy | Liệt kê dữ liệu đơn ở từng trạng thái | Lập trình viên phác thảo API và state transition |
| Nhịp 2 | Xác nhận quy tắc hoàn tiền và giải phóng tồn kho | Thiết kế ca cho hủy hợp lệ, hủy quá muộn, đơn đã hủy | Chuẩn bị test data và stub dịch vụ vận chuyển |
| Nhịp 3 | Rà soát rủi ro thao tác lặp | Viết test API và kiểm tra dữ liệu | Phát triển API; chạy kiểm tra thành phần khi có build |
| Nhịp 4 | Cập nhật nếu phát hiện mơ hồ | Hoàn thiện script và dữ liệu | Chạy tích hợp; ghi nhận lỗi và trao đổi bản sửa |
| Nhịp 5 | Xem xét rủi ro còn lại | Bổ sung hồi quy theo tác động | Chạy lại ca lỗi và ca liên quan; tổng hợp kết quả |

Bảng không phải lịch trình bắt buộc. Nó cho thấy phân tích, thiết kế, chuẩn bị và phát triển có thể chồng lấn; thực thi cần một phần đầu vào và môi trường đủ sẵn sàng. Khi một quy tắc thay đổi, các hoạt động bị ảnh hưởng được cập nhật.

## 11. Cách quyết định hoạt động nào lặp lại hoặc song song

Trước khi tổ chức công việc, hãy tự hỏi:

1. **Đầu vào đã đủ rõ chưa?** Nếu chưa, có thể tiếp tục phần độc lập nào và phần nào phải chờ xác nhận?
2. **Có phụ thuộc bắt buộc không?** Hoạt động nào cần kết quả hoặc artifact từ hoạt động khác?
3. **Phần việc có độc lập không?** Hai người có thể làm mà không sửa cùng dữ liệu, file hoặc môi trường?
4. **Rủi ro khi làm đồng thời là gì?** Có thể xung đột dữ liệu, thứ tự giao dịch, quota hay tài nguyên không?
5. **Điều gì kích hoạt vòng lặp tiếp theo?** Build mới, yêu cầu thay đổi, lỗi được sửa, môi trường mới hay phát hiện rủi ro?
6. **Kết quả được ghi nhận ở đâu?** Có test ID, phiên bản, dữ liệu, người phụ trách và bằng chứng không?
7. **Khi nào dừng?** Có tiêu chí hoàn tất và cách diễn đạt rủi ro còn lại không?

Một quy tắc hữu ích là song song hóa những phần việc độc lập, tuần tự hóa những phần có phụ thuộc thực sự và lặp lại khi có bằng chứng mới làm thay đổi quyết định. Cách tổ chức cần được điều chỉnh theo bối cảnh thay vì áp dụng một công thức cho mọi dự án.

## 12. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu chính xác |
| --- | --- |
| “Phải hoàn tất phân tích toàn bộ rồi mới được thiết kế” | Có thể thiết kế phần đã đủ căn cứ trong khi tiếp tục làm rõ phần khác |
| “Thiết kế test trước khi code hoàn tất là lãng phí” | Thiết kế sớm giúp phát hiện yêu cầu mơ hồ và chuẩn bị kiểm tra; cần cập nhật khi giao diện thay đổi |
| “Chạy lại test là lặp công việc vô ích” | Chạy lại sau thay đổi có mục tiêu xác minh bản sửa hoặc rủi ro hồi quy |
| “Càng nhiều test chạy song song càng tốt” | Song song chỉ hữu ích khi dữ liệu, môi trường và bằng chứng được cô lập phù hợp |
| “Pipeline pass là sản phẩm đã được kiểm thử đầy đủ” | Chỉ các kiểm tra được cấu hình và thực sự chạy mới có bằng chứng; vẫn có rủi ro ngoài phạm vi |
| “Hoàn tất kiểm thử chỉ xảy ra một lần ở cuối dự án” | Có thể hoàn tất theo story, build, sprint, release hoặc phạm vi bảo trì |
| “Một ca FAIL luôn chứng minh sản phẩm có lỗi” | Cần kiểm tra căn cứ, dữ liệu, môi trường và script; nếu chưa đủ bằng chứng có thể cần điều tra hoặc đánh dấu blocked |
| “Song song nghĩa là mọi hoạt động không cần phụ thuộc” | Vẫn phải tôn trọng thứ tự và điều kiện sẵn sàng của từng hoạt động |

## 13. Bài tập tự kiểm tra

Một nhóm đang phát triển tính năng hoàn tiền. Yêu cầu đã xác định hoàn tiền toàn phần và một phần, không được hoàn vượt số tiền còn có thể hoàn. Nhóm đang chuẩn bị kiểm thử trên môi trường sandbox.

Hãy xác định hoạt động nào đang được lặp lại, hoạt động nào có thể diễn ra song song và điều kiện nào cần kiểm soát.

**Tình huống A.** Trong khi người phân tích làm rõ quy tắc hoàn tiền một phần, kiểm thử viên đọc hợp đồng API và liệt kê các trường hợp request có thể có.

**Tình huống B.** Sau khi lập trình viên sửa lỗi hoàn vượt số tiền đã thanh toán, nhóm chạy lại ca thất bại và các ca liên quan đến số tiền còn có thể hoàn.

**Tình huống C.** Hai worker CI cùng dùng một mã giao dịch sandbox. Worker thứ nhất hoàn tiền, worker thứ hai cũng hoàn tiền cho cùng mã.

**Tình huống D.** Một test script được viết trước khi endpoint hoàn tiền hoàn thiện. Sau khi schema request thay đổi, script được cập nhật và chạy lại.

**Tình huống E.** Một pipeline chỉ chạy unit test nhưng báo cáo “đã kiểm thử tích hợp với nhà cung cấp thanh toán”.

<details>
<summary>Gợi ý đáp án</summary>

- **A — Có thể song song.** Phân tích quy tắc và xem xét hợp đồng API là các phần việc có thể chồng lấn nếu nhóm ghi rõ giả định và cập nhật khi quy tắc được xác nhận.
- **B — Lặp lại có mục tiêu.** Nhóm xác minh bản sửa và kiểm tra hồi quy theo tác động của thay đổi.
- **C — Không an toàn để chạy song song với dữ liệu dùng chung.** Hai worker có thể xung đột hoặc tạo tác động trùng. Cần giao dịch test riêng, cô lập dữ liệu hoặc điều phối thứ tự.
- **D — Lặp lại do đầu vào thay đổi.** Script được điều chỉnh theo schema mới và chạy lại để xác minh.
- **E — Kết luận vượt quá bằng chứng.** Unit test không xác minh tích hợp với nhà cung cấp; báo cáo phải nêu đúng phạm vi thực tế.

</details>

## Ghi nhớ

Các hoạt động kiểm thử có quan hệ với nhau nhưng không bắt buộc diễn ra một lần theo một chuỗi cố định. Nhóm có thể **lặp lại** phân tích, thiết kế, chuẩn bị hoặc thực thi khi yêu cầu, sản phẩm và rủi ro thay đổi; có thể **phối hợp song song** các phần việc độc lập để giảm thời gian chờ. Muốn quy trình đáng tin cậy, hãy làm rõ phụ thuộc, cô lập dữ liệu và môi trường, theo dõi trạng thái, lưu bằng chứng và xác định tiêu chí hoàn tất cho từng phạm vi. Điều quan trọng là mọi vòng lặp và hoạt động đồng thời đều phục vụ một mục tiêu kiểm thử có thể giải thích.
