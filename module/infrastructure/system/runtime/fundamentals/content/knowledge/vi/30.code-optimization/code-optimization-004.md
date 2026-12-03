# Biên dịch theo tầng và chuyển giữa các phiên bản mã

## 1. Vì sao runtime cần nhiều phiên bản mã?

Một chương trình có thể chạy ngay bằng một đường thực thi đơn giản, sau đó một số phần được thực thi thường xuyên sẽ được tối ưu để chạy nhanh hơn. Runtime có thể bắt đầu bằng thông dịch hoặc mã nền (baseline code), thu thập dữ liệu về hành vi thực tế rồi biên dịch lại những đoạn được dùng nhiều bằng một tầng tối ưu cao hơn.

Quá trình đó được gọi là **tiered compilation (biên dịch theo tầng)**. Mỗi tầng tạo ra một phiên bản mã có mức chi phí biên dịch và mức tối ưu khác nhau. Runtime lựa chọn phiên bản phù hợp với trạng thái hiện tại của chương trình:

- Đường chạy ban đầu cần bắt đầu nhanh và có chi phí chuẩn bị thấp.
- Đường chạy thường xuyên cần giảm chi phí thực thi.
- Đường chạy có hành vi ổn định có thể được chuyên biệt hóa dựa trên dữ liệu quan sát.
- Khi giả định tối ưu không còn đúng, runtime cần quay về phiên bản tổng quát hoặc biên dịch lại.

Vì vậy, tối ưu không chỉ là tạo mã máy nhanh hơn. Runtime còn phải quản lý **nhiều phiên bản mã cùng tồn tại**, xác định phiên bản nào được dùng cho lần gọi tiếp theo, và chuyển các lần thực thi đang diễn ra một cách an toàn.

Trong module **RUNTIME_FUNDAMENTALS**, runtime được hiểu là runtime của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình nào. Biên dịch theo tầng có thể xuất hiện trong VM ứng dụng, emulator, bộ xử lý truy vấn, engine biểu thức, bộ dịch mã nhị phân hoặc hệ thống thực thi có khả năng tạo mã động.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao runtime dùng nhiều tầng thực thi và biên dịch.
2. Phân biệt interpreter, baseline compiler và optimizing compiler.
3. Hiểu profiling, hotness và cách runtime chọn đoạn mã cần tối ưu.
4. Phân biệt tier-up, on-stack replacement và deoptimization.
5. Giải thích speculative optimization, guard và code invalidation.
6. Mô tả cách runtime chuyển giữa các phiên bản mã đang tồn tại.
7. Hiểu vai trò của safepoint, stack map, metadata và code cache.
8. Nhận diện trade-off giữa startup latency, compilation cost và steady-state performance.

## 2. Biên dịch theo tầng là gì?

Biên dịch theo tầng là chiến lược tạo và sử dụng nhiều dạng mã thực thi cho cùng một phần chương trình. Mỗi dạng mã được tạo bởi một tầng có mục tiêu khác nhau.

Một mô hình khái niệm:

~~~text
          Chương trình / biểu diễn trung gian
                       |
                       v
                Interpreter
                       |
              Thu thập profile
                       |
                       v
               Baseline compiler
                       |
              Thu thập profile
                       |
                       v
              Optimizing compiler
                       |
                       v
              Optimized code
~~~

Đây là một ví dụ phổ biến, không phải kiến trúc bắt buộc. Một runtime có thể có hai tầng, nhiều hơn ba tầng, hoặc dùng baseline compiler ngay từ đầu. Một số hệ thống biên dịch theo khối, theo trace, theo hàm hoặc theo query thay vì theo đơn vị hàm truyền thống.

### 2.1. Vì sao không tối ưu mọi thứ ngay từ đầu?

Tối ưu sâu thường tốn thời gian CPU, bộ nhớ và công việc phân tích. Nếu một đoạn mã chỉ chạy một lần, chi phí biên dịch có thể lớn hơn phần thời gian tiết kiệm được khi chạy mã đã tối ưu.

Ngược lại, một đoạn mã được gọi hàng triệu lần có thể đáng để đầu tư phân tích và biên dịch. Runtime dùng dữ liệu thực thi để tập trung chi phí vào phần có khả năng đem lại lợi ích.

### 2.2. Mỗi tầng tối ưu một mục tiêu

- Tầng đầu ưu tiên thời gian khởi động và độ đơn giản.
- Tầng trung gian ưu tiên mã máy tương đối nhanh với chi phí biên dịch vừa phải.
- Tầng tối ưu cao ưu tiên hiệu năng dài hạn, có thể dùng profile và giả định chuyên biệt.

### 2.3. Không phải mọi phần đều cần tier-up

Đoạn mã ít được dùng có thể tiếp tục chạy ở tầng thấp. Runtime chỉ nâng tầng khi lợi ích dự kiến vượt chi phí biên dịch và quản lý phiên bản.

## 3. Các dạng thực thi ban đầu

Trước khi tối ưu, runtime cần một cách thực thi chương trình.

### 3.1. Interpreter

Interpreter đọc operation hoặc instruction của chương trình, xác định ý nghĩa rồi thực hiện routine tương ứng. Cách này có thể bắt đầu nhanh, dễ kiểm soát trạng thái và phù hợp với đường chạy ít nóng.

Chi phí có thể gồm:

- Fetch và decode instruction.
- Dispatch tới routine thực hiện.
- Kiểm tra trạng thái hoặc kiểu dữ liệu.
- Cập nhật program counter và trạng thái runtime.
- Chuyển đổi giữa biểu diễn trung gian và dữ liệu thực thi.

### 3.2. Baseline compilation

Baseline compiler tạo mã thực thi nhanh với ít phân tích tối ưu. Mục tiêu là giảm chi phí interpreter nhưng vẫn giữ chi phí biên dịch thấp.

Baseline code thường có thể giữ nhiều kiểm tra và ít chuyên biệt hóa. Nó có thể dùng register allocation đơn giản, ít inline hoặc ít phân tích luồng điều khiển hơn tầng tối ưu cao.

### 3.3. Ahead-of-time code

Một số chương trình đã có mã máy được tạo trước khi chạy. Runtime vẫn có thể dùng nhiều phiên bản khác nhau nếu hệ thống hỗ trợ profile-guided optimization, dynamic recompilation hoặc thay thế code khi chạy.

### 3.4. Không phải mọi runtime đều có interpreter

Một engine truy vấn có thể bắt đầu bằng kế hoạch thực thi đơn giản rồi biên dịch operator nóng. Emulator có thể diễn giải một số instruction rồi dịch block nóng sang mã host. Bộ xử lý biểu thức có thể đánh giá trực tiếp trước khi tạo mã chuyên biệt. Nguyên tắc chung là nhiều tầng có chi phí và mức tối ưu khác nhau.

## 4. Profiling và hotness

Runtime cần biết phần nào đáng tối ưu. **Profiling** thu thập thông tin về hành vi thực thi; **hotness** là mức độ một đơn vị mã được sử dụng hoặc tiêu tốn tài nguyên.

Thông tin có thể gồm:

- Số lần gọi một hàm hoặc operation.
- Số lần một vòng lặp chạy.
- Các nhánh thường được chọn.
- Kiểu hoặc hình dạng dữ liệu thường xuất hiện.
- Những đích gọi gián tiếp phổ biến.
- Tần suất truy cập trường hoặc cấu trúc.
- Thời gian CPU và số lần thực thi.
- Các đường thoát, exception hoặc cache miss thường gặp.

### 4.1. Invocation counter

Một bộ đếm có thể tăng mỗi lần một đơn vị mã được gọi. Khi vượt ngưỡng, runtime xem xét biên dịch tầng tiếp theo.

### 4.2. Back-edge counter

Vòng lặp có thể trở nên nóng dù hàm chứa nó chỉ được gọi một vài lần. Runtime có thể đếm số lần nhảy quay lại đầu vòng lặp để phát hiện phần lặp cần tối ưu.

### 4.3. Sampling

Thay vì đếm mọi lần thực thi, runtime có thể lấy mẫu định kỳ để ước lượng nơi CPU đang tiêu tốn thời gian. Sampling giảm overhead nhưng profile có thể không ghi nhận mọi sự kiện hiếm.

### 4.4. Profile có thể sai lệch

Profile được thu thập từ workload trước đó có thể không đại diện cho dữ liệu tương lai. Một chương trình thường nhận loại dữ liệu A lúc khởi động nhưng sau đó chuyển sang loại B; tối ưu dựa trên A có thể không còn phù hợp.

### 4.5. Profiling cũng có chi phí

Bộ đếm, instrumentation và sampling tiêu tốn CPU, bộ nhớ và có thể ảnh hưởng timing. Runtime cần cân bằng độ chi tiết với overhead và có thể giảm hoặc ngừng thu thập khi đã đủ dữ liệu.

## 5. Từ profile tới quyết định nâng tầng

Runtime thường dùng một chính sách để quyết định khi nào biên dịch lại.

Các yếu tố có thể gồm:

- Hotness đã vượt ngưỡng chưa?
- Đoạn mã có đủ profile để tối ưu không?
- Chi phí biên dịch dự kiến là bao nhiêu?
- Code cache còn đủ chỗ không?
- Workload còn thời gian chạy đủ dài để thu hồi chi phí không?
- Đơn vị mã có đang được biên dịch hoặc thay thế không?
- Profile có ổn định hay đang thay đổi nhanh?

### 5.1. Ngưỡng cố định

Một runtime đơn giản có thể biên dịch khi invocation count vượt một ngưỡng. Cách này dễ triển khai nhưng không phản ánh đầy đủ kích thước hàm, chi phí biên dịch và lợi ích dự kiến.

### 5.2. Ngưỡng thích ứng

Runtime có thể điều chỉnh ngưỡng theo thời gian khởi động, tải hệ thống, profile, kích thước code và lịch sử biên dịch. Một workload chạy ngắn có thể cần ngưỡng cao để tránh biên dịch vô ích; workload dài hạn có thể chấp nhận đầu tư nhiều hơn.

### 5.3. Tiering policy là quyết định kinh tế

Có thể xem việc nâng tầng như một khoản đầu tư: trả chi phí biên dịch bây giờ để tiết kiệm thời gian thực thi trong tương lai. Nếu dự kiến phần tiết kiệm không bù được chi phí, runtime nên giữ phiên bản hiện tại.

### 5.4. Defer hoặc từ chối biên dịch

Khi CPU hoặc code cache đang chịu áp lực, runtime có thể trì hoãn biên dịch. Không nhất thiết phải nâng tầng mọi đoạn nóng cùng lúc.

## 6. Baseline compiler và optimizing compiler

Hai tầng biên dịch thường khác nhau về lượng phân tích và mức độ chuyên biệt.

| Khía cạnh | Baseline compiler | Optimizing compiler |
| --- | --- | --- |
| Mục tiêu | Tạo mã nhanh | Làm mã chạy nhanh |
| Thời gian biên dịch | Thấp | Cao hơn |
| Phân tích | Đơn giản | Nhiều tầng và sâu hơn |
| Profile | Có thể ít dùng | Thường tận dụng profile |
| Mã sinh ra | Tổng quát, ít tối ưu | Có thể chuyên biệt hóa |
| Rủi ro | Ít giả định động | Cần guard và deoptimization khi giả định sai |

### 6.1. Baseline code

Baseline code cung cấp đường chạy ổn định để chương trình không phải chờ compiler tối ưu cao. Nó cũng là phương án quay về khi mã tối ưu bị vô hiệu hóa.

### 6.2. Optimized code

Optimized code có thể dùng inline, constant propagation, dead-code elimination, loop optimization, register allocation tốt hơn và các giả định dựa trên profile.

### 6.3. Không phải tối ưu nào cũng có lợi

Inlining quá nhiều có thể làm code phình to và tăng áp lực instruction cache. Unrolling vòng lặp có thể tăng kích thước mã. Chuyên biệt hóa quá sâu có thể gây nhiều lần deoptimization khi dữ liệu thay đổi.

### 6.4. Tầng trung gian

Một số runtime có nhiều tầng giữa baseline và optimizing code. Tầng trung gian có thể dùng compiler nhanh hơn nhưng tạo mã tốt hơn baseline, hoặc tối ưu một phần trước khi profile đủ ổn định.

## 7. Các tối ưu thường dùng ở tầng cao

Optimizing compiler có thể áp dụng nhiều kỹ thuật:

- **Inlining:** thay lời gọi hàm bằng phần thân hàm khi có lợi.
- **Constant propagation:** truyền giá trị đã biết qua các phép tính.
- **Dead-code elimination:** loại bỏ thao tác không ảnh hưởng kết quả quan sát được.
- **Common subexpression elimination:** dùng lại kết quả biểu thức lặp.
- **Loop optimization:** cải thiện vòng lặp, giảm kiểm tra hoặc đưa thao tác ra ngoài vòng.
- **Register allocation:** giữ giá trị thường dùng trong thanh ghi.
- **Devirtualization:** chuyển lời gọi gián tiếp thành lời gọi trực tiếp khi có đủ cơ sở.
- **Specialization:** tạo đường thực thi cho một dạng dữ liệu hoặc trạng thái phổ biến.

Các tối ưu phải bảo toàn hành vi quan sát được theo contract của chương trình. Nếu tối ưu dựa trên giả định có thể thay đổi, runtime phải có cách kiểm tra giả định đó khi chạy.

## 8. Speculative optimization và guard

**Speculative optimization** là tối ưu dựa trên một giả định được profile gợi ý nhưng không được bảo đảm đúng trong mọi lần chạy.

Ví dụ, profile cho thấy một vị trí gọi gián tiếp gần như luôn gọi cùng một loại đối tượng. Compiler có thể tạo đường nhanh cho loại phổ biến đó.

~~~text
if receiverMatchesExpectedShape:
    executeSpecializedFastPath()
else:
    goToFallbackOrDeoptimize()
~~~

### 8.1. Guard

Guard là kiểm tra lúc chạy để xác nhận giả định vẫn đúng. Guard có thể kiểm tra kiểu, shape, phiên bản cấu trúc, trạng thái lớp, đích gọi hoặc điều kiện khác.

### 8.2. Fast path và slow path

Nếu guard thành công, chương trình đi theo fast path đã tối ưu. Nếu guard thất bại, runtime chuyển sang slow path tổng quát hoặc yêu cầu deoptimization.

### 8.3. Giả định phải có cơ sở

Compiler không được biến quan sát profile thành sự thật tuyệt đối. Nếu giả định không được bảo vệ bằng guard hoặc cơ chế invalidation tương đương, kết quả có thể sai khi workload thay đổi.

### 8.4. Guard cũng có chi phí

Kiểm tra quá nhiều guard làm giảm lợi ích tối ưu. Compiler cần chọn giả định có lợi ích đủ lớn và đặt guard ở vị trí thích hợp.

## 9. Code version và code entry

Khi cùng một đơn vị chương trình có nhiều phiên bản, runtime cần một cách xác định phiên bản nào sẽ được gọi.

Một mô hình:

~~~text
Function identity
       |
       v
Entry point / dispatch cell
       |
       +----> Interpreter version
       |
       +----> Baseline version
       |
       +----> Optimized version
~~~

### 9.1. Function identity

Định danh logic của hàm hoặc đơn vị mã có thể tồn tại lâu hơn một phiên bản mã máy. Nó giúp runtime tìm phiên bản hiện hành và metadata liên quan.

### 9.2. Entry point

Entry point hoặc dispatch cell là điểm gián tiếp mà lời gọi đi qua. Runtime có thể cập nhật điểm này để các lần gọi tiếp theo chuyển sang phiên bản mới.

### 9.3. Code version

Mỗi phiên bản có thể có địa chỉ mã máy, profile, metadata, trạng thái hợp lệ và quan hệ với phiên bản trước. Không nên xem địa chỉ mã máy là định danh ổn định của hàm.

### 9.4. Phiên bản cũ có thể còn đang được dùng

Khi entry point chuyển sang mã mới, một stack frame đang chạy trong mã cũ có thể vẫn tồn tại. Runtime phải cho frame cũ hoàn tất, chuyển frame ở điểm an toàn hoặc vô hiệu hóa theo quy tắc; không được giải phóng mã cũ ngay khi đổi entry point nếu còn tham chiếu thực thi.

## 10. Tier-up: chuyển sang tầng tối ưu cao hơn

**Tier-up** là quá trình chuyển việc thực thi sang một phiên bản ở tầng cao hơn sau khi runtime có đủ bằng chứng về hotness hoặc lợi ích.

Các bước khái niệm:

1. Runtime phát hiện đơn vị mã nóng.
2. Profile và trạng thái hiện tại được thu thập.
3. Compiler tối ưu tạo phiên bản mới.
4. Runtime xác minh mã và metadata đã sẵn sàng.
5. Entry point được chuyển sang phiên bản mới.
6. Những lần gọi tiếp theo sử dụng phiên bản mới.
7. Frame đang chạy được xử lý theo chính sách chuyển phiên bản.

### 10.1. Biên dịch có thể diễn ra nền

Compiler có thể chạy trên worker thread để không chặn luồng ứng dụng. Khi biên dịch xong, runtime công bố phiên bản mới một cách đồng bộ và an toàn.

### 10.2. Compilation completion không đồng nghĩa publication

Compiler có thể tạo xong code nhưng runtime chưa thể dùng ngay nếu metadata, relocation, guard, stack map hoặc quyền bộ nhớ chưa sẵn sàng. Publication cần là một bước có kiểm soát.

### 10.3. Atomic publication

Điểm dispatch cần được cập nhật sao cho lời gọi mới nhìn thấy một phiên bản hoàn chỉnh. Không để thread khác nhảy vào vùng mã hoặc metadata đang được ghi dở.

### 10.4. Tier-up không nhất thiết chuyển frame đang chạy

Một số runtime chỉ đổi entry point cho lần gọi kế tiếp. Frame hiện tại tiếp tục chạy phiên bản cũ tới khi trả về. Runtime khác có thể dùng on-stack replacement để chuyển ngay tại điểm phù hợp.

## 11. On-stack replacement (OSR)

**On-stack replacement** là kỹ thuật chuyển một lần thực thi đang ở giữa hàm hoặc vòng lặp từ phiên bản mã này sang phiên bản khác mà không cần đợi toàn bộ lời gọi kết thúc.

Ví dụ, một hàm có vòng lặp dài đã chạy đủ lâu để trở nên nóng. Runtime có thể chuyển vòng lặp đang chạy sang phiên bản tối ưu ngay tại một điểm chuyển được xác định.

### 11.1. Vì sao cần OSR?

Nếu chỉ thay entry point, một hàm chạy dài có thể tiếp tục ở baseline code rất lâu. OSR giúp hưởng lợi từ mã tối ưu ngay trong lần thực thi hiện tại.

### 11.2. OSR entry

Compiler cần tạo một entry phù hợp với vị trí chuyển trong chương trình. Entry này nhận trạng thái đang sống của phiên bản cũ và chuyển thành dạng mà phiên bản mới yêu cầu.

### 11.3. State mapping

Runtime cần ánh xạ:

- Vị trí thực thi hiện tại.
- Giá trị các biến và thanh ghi đang sống.
- Stack frame và trạng thái gọi hàm.
- Các đối tượng hoặc handle đang được giữ.
- Trạng thái exception và điểm tiếp tục.

Nếu không thể biểu diễn trạng thái hiện tại trong phiên bản mới, OSR không thể diễn ra ở điểm đó và runtime phải chờ một điểm an toàn khác hoặc giữ phiên bản cũ.

### 11.4. OSR không phải deoptimization

OSR thường chuyển từ mã đơn giản sang mã tối ưu để tăng hiệu năng. Deoptimization chuyển từ mã tối ưu sang cách thực thi tổng quát khi giả định tối ưu không còn đúng. Hai hướng chuyển có mục tiêu khác nhau, dù đều cần ánh xạ trạng thái.

## 12. Deoptimization: quay về đường chạy tổng quát

**Deoptimization** là quá trình rời khỏi mã đã tối ưu và khôi phục trạng thái thực thi theo dạng tổng quát hơn, thường là interpreter hoặc baseline code.

Deoptimization có thể xảy ra khi:

- Guard kiểm tra thất bại.
- Giả định về kiểu hoặc shape không còn đúng.
- Cấu trúc hoặc phiên bản dependency thay đổi.
- Một exception cần xử lý theo semantics tổng quát.
- Runtime phát hiện code version không còn hợp lệ.

### 12.1. Deopt point

Compiler xác định những điểm mà nếu cần, runtime có thể tái tạo trạng thái tổng quát. Metadata tại các điểm đó cho biết giá trị logic nào đang nằm trong thanh ghi, stack slot, constant hoặc biểu thức có thể tái dựng.

### 12.2. Reconstruct state

Runtime dùng metadata để tạo lại interpreter frame hoặc baseline frame. Các giá trị đã được tối ưu hóa, gộp hoặc loại bỏ cần được tái dựng sao cho chương trình tiếp tục với cùng ngữ nghĩa.

### 12.3. Deoptimization không nhất thiết là lỗi chương trình

Một guard thất bại có thể là tình huống hợp lệ khi workload thay đổi. Runtime quay về đường tổng quát để giữ đúng kết quả, rồi có thể thu thập profile mới và biên dịch phiên bản khác.

### 12.4. Deoptimization có chi phí

Khôi phục frame, tái dựng đối tượng hoặc chuyển trạng thái có thể tốn CPU và tạo latency spike. Nếu deoptimization xảy ra thường xuyên, tối ưu trước đó có thể không phù hợp.

## 13. Invalidation: vô hiệu hóa phiên bản mã

Một phiên bản mã tối ưu có thể phụ thuộc vào những giả định hoặc metadata bên ngoài. Khi điều kiện đó thay đổi, runtime phải ngăn phiên bản cũ tiếp tục được dùng ở những điểm có thể làm sai kết quả.

Ví dụ:

- Một cấu trúc dữ liệu thay đổi shape.
- Một module được thay thế.
- Một phương thức được cập nhật.
- Một dependency được unload.
- Một giả định về lớp hoặc interface không còn đúng.

### 13.1. Dependency tracking

Compiler hoặc runtime ghi nhận phiên bản mã phụ thuộc vào những điều kiện nào. Khi một điều kiện thay đổi, runtime tìm các code version liên quan để invalidation.

### 13.2. Mark invalid trước khi reclaim

Một phiên bản có thể được đánh dấu không còn dùng cho lời gọi mới. Nhưng nếu frame cũ đang chạy, mã và metadata vẫn phải tồn tại cho tới khi không còn thread nào sử dụng.

### 13.3. Recompile

Sau invalidation, runtime có thể quay về baseline/interpreter, cập nhật profile rồi biên dịch lại với giả định phù hợp hơn.

### 13.4. Invalidation không phải xóa ngay

Invalidation thay đổi trạng thái hợp lệ và đường dispatch. Reclamation giải phóng bộ nhớ mã khi không còn tham chiếu. Hai bước cần được phân biệt.

## 14. Safepoint và điểm chuyển trạng thái an toàn

Runtime thường cần các điểm mà tại đó trạng thái thực thi có thể được quan sát, dừng hoặc chuyển đổi an toàn. Các điểm này thường được gọi là **safepoint** hoặc điểm kiểm tra an toàn, tùy kiến trúc.

Một safepoint có thể hỗ trợ:

- Deoptimization.
- Garbage collection hoặc quét tham chiếu.
- Debugger và profiling.
- Thread suspension.
- Code patching hoặc thay đổi trạng thái runtime.
- Snapshot hoặc kiểm tra nhất quán.

### 14.1. Vì sao không thể dừng ở bất kỳ instruction nào?

Giữa hai instruction, giá trị có thể đang ở trạng thái trung gian hoặc metadata chưa đủ để diễn giải trạng thái logic. Runtime cần biết vị trí và cách tái dựng giá trị sống trước khi chuyển đổi.

### 14.2. Safepoint poll

Mã được biên dịch có thể chứa các điểm kiểm tra để thread nhận biết yêu cầu safepoint. Khi không có yêu cầu, poll có chi phí nhỏ; khi có yêu cầu, thread chuyển sang trạng thái có thể dừng an toàn.

### 14.3. Safepoint latency

Nếu một đoạn mã chạy lâu mà không tới safepoint, runtime có thể phải chờ lâu để dừng hoặc chuyển trạng thái. Compiler cần đặt safepoint phù hợp, nhất là trong vòng lặp dài.

### 14.4. Safepoint và OSR/deoptimization

Safepoint là điểm đồng bộ trạng thái; OSR và deoptimization là các hoạt động chuyển phiên bản. Runtime có thể dùng safepoint hoặc deopt point để thực hiện chuyển đổi, nhưng hai khái niệm không đồng nhất.

## 15. Stack map và metadata của mã được biên dịch

Mã tối ưu thường biến đổi cách lưu giá trị so với biểu diễn ban đầu. Runtime cần metadata để biết cách diễn giải trạng thái tại các điểm cần kiểm tra hoặc chuyển đổi.

### 15.1. Stack map

Stack map mô tả vị trí của các giá trị hoặc tham chiếu quan trọng tại một điểm trong mã. Ví dụ, nó có thể chỉ ra thanh ghi hoặc stack slot nào đang giữ tham chiếu tới đối tượng để bộ quản lý bộ nhớ có thể theo dõi.

### 15.2. Deoptimization metadata

Metadata deoptimization mô tả cách tái dựng frame tổng quát từ trạng thái mã tối ưu. Một biến logic có thể được lưu trong thanh ghi, constant, stack slot hoặc được tính lại từ biểu thức.

### 15.3. Unwind metadata

Unwind metadata hỗ trợ lần ngược stack khi xử lý exception, profiler hoặc debugger. Mã tối ưu có thể inline nhiều hàm nên stack logic không còn tương ứng một-một với frame vật lý.

### 15.4. Metadata phải đồng bộ với code version

Không thể ghép code version mới với stack map hoặc deoptimization metadata của phiên bản cũ. Khi publish, invalidation và reclaim, runtime cần quản lý mã cùng metadata như một đơn vị nhất quán.

## 16. Inlining và nhiều frame logic

Inlining thay lời gọi hàm bằng phần thân hàm tại vị trí gọi. Điều này có thể giảm call overhead và mở thêm cơ hội tối ưu liên hàm.

### 16.1. Inlining dựa trên profile

Nếu một call site thường gọi một đích cụ thể, compiler có thể inline đích đó và đặt guard để kiểm tra đích gọi vẫn đúng.

### 16.2. Inline frame

Sau khi inline, nhiều hàm logic có thể nằm trong một frame vật lý. Khi deoptimization hoặc debugger cần hiển thị stack, runtime phải tái dựng các frame logic từ metadata.

### 16.3. Inlining quá mức

Inlining có thể làm code size tăng, instruction cache chịu áp lực và compilation time kéo dài. Compiler cần cân bằng lợi ích cục bộ với kích thước mã toàn chương trình.

### 16.4. Deoptimization qua inline frame

Nếu guard trong một hàm đã inline thất bại, runtime có thể cần tái dựng nhiều frame logic để tiếp tục ở interpreter hoặc baseline. Metadata phải giữ đủ thông tin cho từng frame.

## 17. Compilation nền và đồng bộ với thread đang chạy

Biên dịch tối ưu có thể tốn thời gian. Runtime thường thực hiện nó ở worker riêng để giảm ảnh hưởng tới luồng thực thi chính.

### 17.1. Concurrent compilation

Compiler worker đọc code/profile, tạo mã và metadata trong khi ứng dụng tiếp tục chạy phiên bản hiện tại. Khi hoàn tất, runtime kiểm tra phiên bản nguồn và dependency còn hợp lệ trước khi publish.

### 17.2. Profile có thể thay đổi trong lúc biên dịch

Trong lúc compiler đang làm việc, workload có thể đổi hành vi hoặc module dependency bị thay thế. Compiler cần xác định profile snapshot nào được dùng và kiểm tra giả định khi publish.

### 17.3. Stale compilation result

Nếu code version nguồn đã bị invalidated hoặc một bản mới hơn đã được publish, kết quả biên dịch cũ có thể không còn phù hợp. Runtime cần bỏ, hủy hoặc giữ nó cho mục đích hợp lệ khác thay vì ghi đè phiên bản mới hơn.

### 17.4. Publication và memory visibility

Thread đang chạy chỉ được nhìn thấy phiên bản đã hoàn thiện. Việc cập nhật entry point, dependency metadata và trạng thái hợp lệ cần có đồng bộ bộ nhớ phù hợp để không quan sát cấu trúc dở dang.

### 17.5. Reclaim code cũ

Sau khi đổi entry point, runtime vẫn cần xác định thread nào đang ở trong mã cũ. Có thể dùng reference count, epoch, safepoint hoặc cơ chế reclamation khác. Chỉ giải phóng code khi không còn đường thực thi có thể quay lại nó.

## 18. Code cache và quản lý bộ nhớ mã

Mã máy được biên dịch thường được lưu trong **code cache** hoặc vùng quản lý mã tương tự. Code cache có giới hạn và cần chính sách cấp phát, reclaim và thống kê.

### 18.1. Vì sao code cache có giới hạn?

- Mã máy chiếm bộ nhớ.
- Mỗi phiên bản tối ưu có thể lớn hơn baseline.
- Nhiều phiên bản có thể cùng tồn tại trong lúc chuyển đổi.
- Metadata, relocation và stub cũng tiêu thụ không gian.
- Bộ nhớ mã có thể cần quyền truy cập đặc biệt.

### 18.2. Code cache pressure

Nếu cache gần đầy, runtime có thể giảm biên dịch mới, reclaim code không còn dùng hoặc loại bỏ phiên bản ít có giá trị. Một số hệ thống có thể quay về tầng thấp khi không đủ chỗ cho mã tối ưu.

### 18.3. Eviction

Eviction loại bỏ phiên bản mã có thể tái tạo. Cần chắc chắn phiên bản không còn được thread thực thi hoặc entry point tham chiếu. Nếu cần, runtime cập nhật dispatch về phiên bản khác trước khi reclaim.

### 18.4. Fragmentation

Nhiều lần cấp phát và giải phóng vùng mã có thể tạo phân mảnh. Runtime có thể dùng vùng code cache riêng, phân vùng theo tier hoặc cơ chế compact tùy thiết kế.

## 19. Khi giả định tối ưu thay đổi

Profile chỉ mô tả những gì đã quan sát. Khi workload đổi, runtime phải giữ tính đúng đắn trước rồi mới tìm cách lấy lại hiệu năng.

Ví dụ:

1. Một call site thường gọi loại A.
2. Compiler tạo fast path cho A.
3. Dữ liệu mới làm call site gọi loại B.
4. Guard phát hiện không còn là A.
5. Runtime chuyển sang slow path hoặc deoptimize.
6. Profile mới được cập nhật.
7. Compiler có thể tạo phiên bản hỗ trợ cả A và B.

### 19.1. Polymorphism

Nếu một vị trí thường gặp nhiều loại dữ liệu hoặc nhiều đích gọi, compiler có thể tạo một số nhánh chuyên biệt rồi fallback cho trường hợp khác. Nếu số trường hợp quá nhiều, tối ưu chuyên biệt có thể không còn hiệu quả.

### 19.2. Megamorphic behavior

Một call site có quá nhiều đích gọi khác nhau có thể được xem là megamorphic trong một số runtime. Khi đó, inlining hoặc specialization theo một đích duy nhất thường kém hiệu quả.

### 19.3. Repeated deoptimization

Nếu cùng một code version liên tục deoptimize, runtime có thể hạ ngưỡng tối ưu, giảm mức chuyên biệt, thu thập profile lại hoặc giữ đường tổng quát. Việc biên dịch lặp mà không thay đổi chiến lược có thể lãng phí CPU.

### 19.4. Hysteresis

Một chính sách có hysteresis tránh liên tục nâng/hạ tầng khi hotness dao động quanh một ngưỡng. Runtime có thể yêu cầu đủ thời gian ổn định hoặc dùng ngưỡng khác nhau cho tier-up và tier-down.

## 20. Tier-down và quay về phiên bản thấp hơn

Không phải mọi chuyển đổi đều đi lên. Runtime có thể hạ tầng hoặc quay về mã tổng quát khi:

- Profile thay đổi làm tối ưu không còn lợi.
- Guard thất bại thường xuyên.
- Dependency bị invalidated.
- Code cache chịu áp lực.
- Runtime cần chế độ debug hoặc instrumentation.
- Tầng tối ưu gặp giới hạn hoặc phát hiện lỗi nội bộ.

### 20.1. Tier-down khác deoptimization

Tier-down là quyết định dùng tầng thấp hơn cho những lần thực thi tiếp theo hoặc cho một đơn vị mã. Deoptimization là thao tác khôi phục một lần thực thi cụ thể đang ở mã tối ưu về trạng thái tổng quát.

### 20.2. Giữ phiên bản cũ để fallback

Runtime có thể giữ baseline code làm fallback khi optimized code bị invalidated. Điều này tránh phải biên dịch lại ngay lập tức trước khi tiếp tục thực thi.

### 20.3. Không nên hạ tầng chỉ vì một lần guard thất bại

Một guard có thể thất bại hiếm hoi nhưng tối ưu vẫn có lợi tổng thể. Runtime cần profile lại tần suất và chi phí thay vì phản ứng quá mạnh với một sự kiện.

## 21. Correctness: phiên bản mới phải giữ nguyên ngữ nghĩa

Tối ưu chỉ có giá trị khi kết quả quan sát được vẫn phù hợp với chương trình ban đầu.

Runtime và compiler cần bảo đảm:

- Thứ tự các tác dụng phụ theo contract.
- Quy tắc exception và điểm phát sinh lỗi.
- Quyền truy cập và kiểm tra an toàn.
- Hành vi đồng bộ và atomic operation.
- Trạng thái bộ nhớ và tham chiếu.
- Quy tắc overflow, precision hoặc thứ tự tính toán nếu contract yêu cầu.
- Quan hệ giữa code version và dependency.

### 21.1. Reordering

Compiler có thể đổi thứ tự phép tính nếu điều đó không làm thay đổi hành vi quan sát được theo mô hình bộ nhớ và contract. Không được tự ý di chuyển thao tác qua ranh giới có tác dụng phụ hoặc synchronization nếu làm thay đổi semantics.

### 21.2. Speculation cần guard

Một giả định về kiểu hoặc đích gọi chỉ được dùng nếu runtime có thể xác minh hoặc bảo đảm giả định đó trong suốt thời gian code version còn hợp lệ.

### 21.3. Exception và deoptimization

Nếu mã tối ưu phát hiện lỗi, runtime cần tái dựng đúng trạng thái và vị trí để exception được quan sát như chương trình tổng quát. Không được bỏ qua hoặc phát sinh exception ở thời điểm sai theo contract.

### 21.4. Compiler bug

Nếu compiler tạo mã sai, fallback có thể giúp phục hồi tạm thời nhưng không thay thế việc điều tra. Runtime cần có cách vô hiệu hóa phiên bản lỗi, lưu thông tin chẩn đoán và tránh biên dịch lại cùng lỗi không kiểm soát.

## 22. Bảo mật của mã động

Mã được tạo trong lúc chạy là một phần bề mặt bảo mật của runtime.

Các nguyên tắc:

- Chỉ biên dịch từ đầu vào đã được kiểm tra theo contract.
- Không thực thi mã từ nguồn không tin cậy nếu thiếu sandbox hoặc kiểm soát quyền.
- Bảo vệ code cache và metadata khỏi ghi trái phép.
- Dùng chính sách quyền bộ nhớ phù hợp, ví dụ tránh vùng vừa writable vừa executable lâu dài nếu nền tảng cho phép.
- Xác minh relocation, entry point và giới hạn địa chỉ.
- Khi unload hoặc invalidation, không để con trỏ cũ trỏ tới vùng mã đã reclaim.
- Bảo vệ profile và cache nếu chúng có thể ảnh hưởng quyết định chuyên biệt hóa.

### 22.1. Code injection và code cache

Nếu thành phần không tin cậy có thể ghi vào vùng mã thực thi hoặc sửa entry point, nó có thể chiếm quyền điều khiển luồng thực thi. Code cache cần được quản lý bởi thành phần tin cậy và tuân thủ cơ chế bảo vệ bộ nhớ.

### 22.2. Speculation và dữ liệu không tin cậy

Guard và kiểm tra quyền cần được giữ đúng khi tối ưu. Không được bỏ kiểm tra chỉ vì profile cho thấy một đường chạy thường xuyên hợp lệ, nhất là tại ranh giới dữ liệu không tin cậy.

### 22.3. Giới hạn tài nguyên compiler

Một workload có thể cố tình tạo nhiều code path hoặc nhiều biểu thức duy nhất để làm code cache và compiler quá tải. Cần giới hạn compilation queue, kích thước mã và số phiên bản.

## 23. Quan sát và chẩn đoán tiered execution

Để hiểu runtime đang dùng phiên bản nào và vì sao hiệu năng thay đổi, có thể theo dõi:

| Chỉ số | Câu hỏi cần trả lời |
| --- | --- |
| **Code tier distribution** | Bao nhiêu mã đang ở interpreter, baseline hoặc optimized tier? |
| **Compilation count** | Có bao nhiêu lần biên dịch theo từng tier? |
| **Compilation time** | Compiler tiêu tốn bao nhiêu CPU và thời gian? |
| **Hotness threshold** | Đơn vị mã nào đã vượt ngưỡng nâng tầng? |
| **Tier-up count** | Bao nhiêu đơn vị mã đã được nâng tầng? |
| **OSR count** | Bao nhiêu lần thực thi đang chạy được chuyển phiên bản? |
| **Deoptimization count** | Bao nhiêu lần phải quay về đường tổng quát? |
| **Invalidation reason** | Code version bị vô hiệu hóa vì giả định hoặc dependency nào? |
| **Code cache usage** | Bộ nhớ mã còn bao nhiêu và có phân mảnh không? |
| **Queue delay** | Biên dịch nền chờ worker bao lâu? |
| **First-use latency** | Lần đầu chạy có bị ảnh hưởng bởi nạp hoặc biên dịch không? |
| **Steady-state throughput** | Sau khi warm-up, thông lượng thay đổi ra sao? |

### 23.1. Warm-up

Warm-up là giai đoạn chương trình thu thập profile và có thể nâng tầng. Hiệu năng lúc này khác với steady state. Khi đo benchmark, cần tách startup, warm-up và giai đoạn ổn định.

### 23.2. Compilation overhead

Biên dịch nền có thể cạnh tranh CPU với workload. Một hệ thống có thể có throughput thấp lúc warm-up dù mã được tạo ra sẽ nhanh hơn về sau.

### 23.3. Deoptimization storm

Nếu nhiều code version cùng deoptimize sau một thay đổi dependency hoặc profile, runtime có thể tạo latency spike. Cần ghi reason, code version và phạm vi ảnh hưởng để xác định nguyên nhân chung.

### 23.4. Không chỉ đo thời gian chạy mã

Tổng chi phí gồm startup, profiling, compilation, dispatch, deoptimization, code cache và thời gian thực thi. Chỉ đo một lần gọi ở steady state có thể bỏ qua chi phí thực tế của workload ngắn.

## 24. Benchmark và lựa chọn tầng tối ưu

Để đánh giá biên dịch theo tầng, nên đo nhiều giai đoạn:

- Startup time.
- Thời gian tới lần thực thi đầu tiên.
- Warm-up duration.
- Compilation CPU time.
- Steady-state latency và throughput.
- Tail latency khi tier-up/deoptimization.
- Bộ nhớ code cache và metadata.
- Tổng CPU và năng lượng nếu có thể đo.

### 24.1. Cold run và warm run

Cold run bao gồm chi phí khởi động và nạp. Warm run có thể tận dụng code đã biên dịch và cache. Hai phép đo trả lời câu hỏi khác nhau.

### 24.2. Workload ngắn và dài

Biên dịch sâu có thể rất có lợi cho workload chạy lâu nhưng không có lợi cho command-line tool chạy vài trăm millisecond. Cần benchmark theo vòng đời thực tế.

### 24.3. Profile đại diện

Profile từ một workload không đại diện có thể làm compiler chuyên biệt hóa sai hướng. Nên dùng nhiều tập dữ liệu và tình huống thực tế.

### 24.4. So sánh cùng điều kiện

Giữ ổn định phần cứng, tải nền, dữ liệu, cấu hình và trạng thái cache. Ghi rõ tiering policy, số lần warm-up và số lần đo.

## 25. Ví dụ tổng hợp: một hàm nóng được nâng tầng

Giả sử một hàm xử lý bản ghi được gọi liên tục:

~~~text
Initial execution:
    interpreter executes processRecord()
    invocation counter increases

When hotness threshold is reached:
    compile baseline version
    publish baseline entry

During baseline execution:
    collect type and branch profile

When profile is useful:
    optimizing compiler builds version V2
    verify guards and metadata
    publish V2 entry

Future calls:
    dispatch to V2
~~~

### 25.1. Vì sao lần gọi đang chạy có thể chưa dùng V2?

Nếu runtime chỉ đổi entry point, frame hiện tại có thể tiếp tục chạy baseline tới khi trả về. Những lần gọi tiếp theo dùng V2. Nếu cần tăng tốc vòng lặp hiện tại, runtime có thể dùng OSR.

### 25.2. Nếu dữ liệu đổi loại?

Guard trong V2 phát hiện dữ liệu không khớp giả định. Runtime có thể đi slow path hoặc deoptimize, cập nhật profile rồi tạo phiên bản khác.

### 25.3. Nếu dependency thay đổi?

Nếu V2 dựa trên một cấu trúc hoặc interface đã thay đổi, runtime invalidates V2. Lời gọi mới quay về baseline/interpreter; frame đang chạy được xử lý theo quy tắc an toàn trước khi reclaim V2.

## 26. Ví dụ tổng hợp: runtime xử lý một truy vấn

Một engine truy vấn có thể bắt đầu bằng kế hoạch thực thi tổng quát rồi tối ưu operator nóng:

~~~text
Query plan created
       |
       v
Generic operator execution
       |
       v
Collect row count, selectivity and value profile
       |
       v
Compile hot operator
       |
       v
Specialize filter / join / expression
       |
       v
Execute optimized operator
       |
       v
Fallback or recompile if assumptions change
~~~

### 26.1. Profile giúp chọn chiến lược

Nếu một filter thường loại bỏ phần lớn bản ghi, engine có thể chọn thứ tự operator hoặc cách truy cập dữ liệu phù hợp. Nếu phân bố dữ liệu đổi, kế hoạch chuyên biệt có thể không còn hiệu quả.

### 26.2. Code version và query plan version

Một query plan có thể có nhiều phiên bản vật lý hoặc mã thực thi. Khi thống kê thay đổi, engine có thể chọn plan khác cho các lần thực thi sau; các truy vấn đang chạy cần tiếp tục với plan hợp lệ hoặc chuyển đổi theo contract.

### 26.3. Nguyên tắc chung

Dù đơn vị được tối ưu là hàm, vòng lặp, trace hay operator, runtime vẫn cần profile, compiler, version dispatch, invalidation và cơ chế bảo toàn trạng thái.

## 27. Những nhầm lẫn phổ biến

**Nhầm lẫn 1 — “Biên dịch theo tầng chỉ là biên dịch nhiều lần.”**  
Đây là chính sách quản lý nhiều dạng mã với chi phí và mục tiêu khác nhau, có profiling và chuyển phiên bản.

**Nhầm lẫn 2 — “Tầng tối ưu cao luôn tốt hơn.”**  
Chi phí biên dịch, code size, profile sai lệch và deoptimization có thể khiến tầng cao không có lợi.

**Nhầm lẫn 3 — “Đoạn mã nóng chỉ là hàm được gọi nhiều.”**  
Vòng lặp, operator, trace hoặc đường thực thi có thể nóng dù hàm chứa nó ít được gọi.

**Nhầm lẫn 4 — “Profile bảo đảm hành vi tương lai giống quá khứ.”**  
Profile chỉ là quan sát. Giả định cần guard hoặc cơ chế invalidation.

**Nhầm lẫn 5 — “Tier-up luôn thay mã đang chạy ngay lập tức.”**  
Runtime có thể chỉ đổi entry point cho lần gọi tiếp theo; OSR mới chuyển frame đang chạy tại điểm phù hợp.

**Nhầm lẫn 6 — “OSR và deoptimization là cùng một việc.”**  
OSR thường chuyển lên mã tối ưu; deoptimization quay về trạng thái tổng quát khi cần.

**Nhầm lẫn 7 — “Invalidation đồng nghĩa giải phóng mã ngay.”**  
Code version có thể bị cấm dùng mới nhưng vẫn cần giữ cho frame cũ đang chạy.

**Nhầm lẫn 8 — “Compiler biên dịch xong là code dùng được.”**  
Mã và metadata phải hoàn chỉnh, được publish đồng bộ và có entry point hợp lệ.

**Nhầm lẫn 9 — “Safepoint là một lệnh tối ưu.”**  
Safepoint là điểm đồng bộ trạng thái để runtime thực hiện công việc cần quan sát hoặc chuyển đổi an toàn.

**Nhầm lẫn 10 — “Inlining luôn giảm thời gian chạy.”**  
Inlining quá mức có thể làm code phình to, tăng cache miss và chi phí biên dịch.

**Nhầm lẫn 11 — “Deoptimization có nghĩa chương trình bị lỗi.”**  
Guard thất bại có thể là tình huống hợp lệ; deoptimization giúp giữ đúng semantics.

**Nhầm lẫn 12 — “Benchmark chỉ cần đo steady state.”**  
Workload ngắn còn chịu startup, warm-up và compilation overhead; tail latency cũng có thể bị ảnh hưởng khi chuyển tier.

## 28. Tự kiểm tra kiến thức

### Tình huống A: hàm ít được gọi

Một hàm chỉ chạy một lần trong tiến trình. Có nên biên dịch nó bằng optimizing compiler ngay lập tức?

**Gợi ý:** thường không. Chi phí phân tích và biên dịch có thể lớn hơn lợi ích thực thi; interpreter hoặc baseline có thể phù hợp hơn.

### Tình huống B: vòng lặp nóng

Một hàm chỉ được gọi một lần nhưng vòng lặp bên trong chạy hàng triệu lượt. Runtime nên quan sát điều gì?

**Gợi ý:** back-edge/loop hotness. Đếm số lần lặp giúp nhận diện phần nóng mà invocation counter của hàm có thể bỏ qua.

### Tình huống C: guard thất bại

Mã tối ưu giả định receiver luôn có shape A nhưng lần chạy mới nhận shape B. Runtime nên làm gì?

**Gợi ý:** guard chuyển sang slow path hoặc deoptimization; giữ đúng kết quả, cập nhật profile và cân nhắc biên dịch phiên bản phù hợp hơn.

### Tình huống D: tier-up trong lúc hàm đang chạy

Compiler tạo phiên bản tối ưu khi một frame baseline vẫn đang hoạt động. Có thể giải phóng baseline code ngay không?

**Gợi ý:** không. Frame hiện tại có thể còn thực thi mã cũ. Chỉ reclaim khi không còn thread hoặc metadata nào tham chiếu.

### Tình huống E: invalidation

Một module được thay thế trong khi code tối ưu đã inline hàm của module cũ. Cần xử lý gì?

**Gợi ý:** dependency tracking xác định code version liên quan, invalidates đường gọi mới và xử lý frame cũ an toàn trước khi reclaim.

### Tình huống F: compilation worker hoàn tất muộn

Một compile job dùng profile cũ hoàn tất sau khi code version nguồn đã bị thay thế. Có nên publish mù quáng?

**Gợi ý:** không. Kiểm tra source version và dependency generation; bỏ hoặc đánh dấu stale nếu không còn hợp lệ.

### Tình huống G: code cache đầy

Runtime không còn chỗ cho mã tối ưu mới. Những lựa chọn nào có thể dùng?

**Gợi ý:** reclaim phiên bản không còn dùng, giảm biên dịch, evict code có thể tái tạo hoặc giữ baseline. Phải bảo đảm không reclaim mã đang chạy.

### Tình huống H: warm-up benchmark

Một chương trình chậm trong vài giây đầu nhưng nhanh hơn sau đó. Cần đo những giai đoạn nào?

**Gợi ý:** startup, first-use, warm-up, compilation overhead và steady state; xem thêm tail latency khi tier-up hoặc deoptimization.

## 29. Ghi nhớ cốt lõi

**Biên dịch theo tầng dùng nhiều phiên bản mã để cân bằng thời gian khởi động, chi phí biên dịch và hiệu năng khi chạy lâu.** Runtime quan sát hành vi, chọn phần nóng, tạo phiên bản phù hợp và chuyển giữa các phiên bản mà vẫn giữ đúng trạng thái chương trình.

- Interpreter hoặc baseline code giúp chương trình bắt đầu sớm với chi phí chuẩn bị thấp.
- Profiling và hotness giúp xác định phần đáng đầu tư tối ưu.
- Optimizing compiler có thể dùng inlining, specialization và các tối ưu sâu dựa trên profile.
- Speculative optimization cần guard để kiểm tra giả định khi chạy.
- Tier-up thay đổi phiên bản dùng cho các lần gọi mới; OSR có thể chuyển một frame đang chạy.
- Deoptimization khôi phục trạng thái tổng quát khi guard hoặc giả định không còn đúng.
- Invalidation ngăn code version cũ được dùng mới; reclamation chỉ diễn ra khi không còn frame tham chiếu.
- Safepoint, stack map và metadata giúp dừng, quan sát, tái dựng và chuyển trạng thái an toàn.
- Compilation nền cần kiểm tra phiên bản nguồn trước khi publish; code cache cần quản lý giới hạn và vòng đời.
- Benchmark phải tách startup, warm-up, compilation overhead, steady state và tail latency.

Biên dịch theo tầng là một cơ chế thích nghi của **runtime chương trình và phần mềm nói chung**. Nó giúp hệ thống đầu tư tối ưu vào đường thực thi có giá trị, đồng thời cần quản lý chặt phiên bản mã, giả định và trạng thái đang chạy để bảo toàn tính đúng đắn.
