1. Trong tệp go.mod của một module Go hiện đại, chỉ thị go 1.23 thể hiện cam kết chính nào đối với toolchain sử dụng?
A. Phiên bản Go tối thiểu để dùng module này
B. Phiên bản compiler phải cố định đúng 1.23
C. Hệ điều hành được phép chạy binary của module
D. Phiên bản mới nhất của mọi thư viện phụ thuộc
Đáp án đúng: A

2. Khi go.mod có cả chỉ thị go và chỉ thị toolchain, vai trò riêng của toolchain là gì?
A. Khóa phiên bản của từng dependency trực tiếp
B. Cấu hình kiến trúc máy đích khi cross-compile
C. Ấn định phiên bản ngôn ngữ tối thiểu của module
D. Gợi ý toolchain dùng khi làm việc với module
Đáp án đúng: D

3. Sau khi xóa một import và bổ sung package mới trong module Go, lệnh go mod tidy thường giúp cập nhật điều gì?
A. Đóng băng mọi dependency ở phiên bản mới nhất
B. Chạy toàn bộ unit test trước khi biên dịch
C. Sao chép dependency vào thư mục vendor cục bộ
D. Đồng bộ yêu cầu module và checksum cần dùng
Đáp án đúng: D

4. Một kho mã có hai Go module độc lập được phát triển cùng lúc; go.work phù hợp nhất cho nhu cầu nào?
A. Dùng nhiều module cục bộ trong một workspace
B. Ghép hai go.mod thành một module mới duy nhất
C. Đưa toàn bộ package vào một thư mục vendor
D. Thay đổi GOPATH dùng chung cho mọi dự án
Đáp án đúng: A

5. Nhóm muốn chạy unit test Go viết trong các tệp _test.go; khai báo nào được trình chạy test nhận diện như một test chuẩn?
A. Hàm ExampleXxx nhận tham số con trỏ testing.T
B. Hàm BenchmarkXxx nhận tham số testing.T
C. Hàm testXxx nhận tham số là testing.T giá trị
D. Hàm TestXxx có tham số con trỏ testing.T
Đáp án đúng: D

6. Khi dùng go vet trong quy trình CI, nhóm nên hiểu công cụ này chủ yếu hỗ trợ công việc gì?
A. Tạo binary đã bật race detector khi chạy
B. Phân tích tĩnh tìm mã có dấu hiệu lỗi
C. Định dạng file nguồn theo quy tắc gofmt
D. Chạy tất cả test và đo tỷ lệ bao phủ
Đáp án đúng: B

7. Một chương trình Go cần cross-compile từ máy Linux sang Windows với kiến trúc khác; cặp biến nào thường chọn nền tảng đích?
A. GOOS và GOARCH chọn OS và CPU đích
B. GOMOD và GOWORK xác định hệ điều hành, CPU
C. GOPROXY và GOSUMDB xác định hệ điều hành, CPU
D. GOBIN và GOPATH xác định hệ điều hành, CPU
Đáp án đúng: A

8. Trong dự án cần biên dịch một file chỉ trên Linux, điều kiện //go:build có vai trò phù hợp nhất là gì?
A. Cấp quyền hệ điều hành cho file sau build
B. Chọn phiên bản dependency theo từng request
C. Kiểm tra hệ điều hành lúc chương trình chạy
D. Lọc file nguồn theo điều kiện của bản build
Đáp án đúng: D

9. Để một package Go thông thường làm điểm vào của ứng dụng thực thi, cấu trúc nào cần có?
A. Package main có hàm main không đối số
B. Package lib với hàm main trả về int
C. Package main với hàm init trả về error
D. Package app với hàm Main được export
Đáp án đúng: A

10. Một package khác cần sử dụng kiểu và hàm do package Go cung cấp, quy tắc xuất tên nào quyết định khả năng truy cập?
A. Tên định danh có hậu tố Public được export
B. Tên khai báo cấp package tự động được export
C. Tên file chứa định danh viết hoa sẽ được export
D. Tên định danh bắt đầu bằng chữ hoa được export
Đáp án đúng: D

11. Hai package Go import trực tiếp lẫn nhau và quá trình build báo import cycle; đặc điểm nào của Go giải thích lỗi này?
A. Chu trình import được xử lý bằng late binding runtime
B. Chu trình import hợp lệ khi cả hai cùng một module
C. Chu trình import giữa các package bị cấm khi build
D. Chu trình import hợp lệ nếu compiler chọn đúng thứ tự
Đáp án đúng: C

12. Trong lúc thử một chương trình Go một file, khác biệt chính giữa go run và go build là gì?
A. go run biên dịch rồi chạy; go build chỉ tạo binary
B. go run chỉ chạy test, go build chỉ kiểm tra cú pháp
C. go run chỉ thông dịch, go build mới biên dịch mã
D. go run luôn sinh binary để phát hành, go build chạy
Đáp án đúng: A

13. Nhóm muốn thống nhất cách thụt lề và bố trí mã nguồn Go mà không đổi hành vi, công cụ nào trực tiếp phục vụ việc này?
A. go vet tự động định dạng mọi file trong module
B. go test chuyển biểu thức sang dạng thống nhất
C. go mod tidy sắp xếp tất cả khai báo trong hàm
D. gofmt chuẩn hóa bố cục mã nguồn của Go
Đáp án đúng: D

14. Khi một module đã có go.sum và nhóm muốn tải module trong build list vào cache, lệnh nào đúng với mục đích này?
A. go vet tải module và chạy chương trình thử
B. go list tự cài các binary vào thư mục GOBIN
C. go mod download tải module phụ thuộc vào cache
D. go fmt tải mọi module để định dạng nguồn
Đáp án đúng: C

15. Một bug do hai goroutine đọc ghi chung biến không đồng bộ chỉ xuất hiện khi chạy test; tùy chọn nào có thể hỗ trợ phát hiện data race?
A. go test -run chỉ kiểm tra tuần tự các luồng
B. go test -count=1 tự đồng bộ mọi goroutine
C. go test -race phát hiện race lúc chạy test
D. go test -bench tự loại bỏ mọi data race
Đáp án đúng: C

16. Khi dùng go install để cài một chương trình Go dạng package main, đầu ra thường được đặt ở đâu?
A. Thư mục go.mod của package phụ thuộc trực tiếp
B. Thư mục GOBIN, nếu thiếu thì dùng GOPATH/bin
C. Thư mục vendor của module đang được build
D. Thư mục go.sum để theo dõi checksum binary
Đáp án đúng: B

17. Một biến int trong Go được khai báo bằng var mà không có biểu thức khởi tạo sẽ có giá trị ban đầu nào?
A. Nil vì tất cả biến chưa gán đều là nil
B. Số không tương ứng với zero value của int
C. Giá trị một để đánh dấu đã khai báo
D. Một giá trị ngẫu nhiên trong vùng nhớ stack
Đáp án đúng: B

18. Nhóm khai báo hai mảng [3]int và [4]int chứa các số giống nhau rồi muốn gán trực tiếp; yếu tố nào khiến hai kiểu khác nhau?
A. Độ dài là thành phần của kiểu mảng trong Go
B. Thứ tự các phần tử trong lần gán gần nhất
C. Dung lượng runtime của hai vùng nhớ đang cấp
D. Số phần tử khác không bên trong từng mảng
Đáp án đúng: A

19. Với biểu thức make([]int, 2, 5), trạng thái độ dài và dung lượng của slice được tạo là gì?
A. Slice dài 5, có dung lượng 2 phần tử
B. Slice dài 5, có dung lượng 5 phần tử
C. Slice dài 2, có dung lượng 5 phần tử
D. Slice dài 2, có dung lượng 2 phần tử
Đáp án đúng: C

20. Một slice được append vượt quá capacity hiện tại; điều gì có thể xảy ra với vùng nhớ chứa phần tử?
A. Slice mới có thể dùng backing array khác
B. Append luôn sửa chính backing array ban đầu
C. Append bị lỗi nếu capacity hiện tại đã đầy
D. Các slice cũ cũng trỏ sang backing array mới
Đáp án đúng: A

21. Hai slice được cắt từ các khoảng giao nhau của cùng một mảng, khi một slice sửa phần tử chung thì điều gì thường xảy ra?
A. Slice kia thấy thay đổi vì dùng chung backing array
B. Hai slice sẽ tách riêng ngay khi được tạo
C. Slice kia không đổi vì slicing sao chép mọi phần tử
D. Mảng gốc bị khóa và không cho sửa dữ liệu
Đáp án đúng: A

22. Một biến slice có giá trị nil nhưng chưa dùng make, thao tác nào vẫn hợp lệ nếu kiểu phần tử phù hợp?
A. Gán trực tiếp tại chỉ số 0 của nil slice
B. Đọc phần tử tại chỉ số 0 của nil slice
C. Append được vào nil slice để tạo slice mới
D. Tăng capacity của nil slice bằng phép gán len
Đáp án đúng: C

23. Với kiểu []int, khác biệt quan trọng giữa new([]int) và make([]int, 3) là gì?
A. Cả hai đều tạo cùng một slice có ba phần tử
B. Cả hai chỉ đặt metadata mà không có phần tử
C. new trả slice len 3, make trả con trỏ nil slice
D. new trả con trỏ tới nil slice; make tạo slice len 3
Đáp án đúng: D

24. Một biến map được khai báo nhưng vẫn nil; điều gì đúng về truy cập và cập nhật map đó?
A. Cả đọc và ghi đều bị compiler từ chối
B. Đọc khóa gây panic, ghi khóa sẽ tự cấp phát
C. Đọc trả zero value, ghi vào map gây panic
D. Đọc và ghi đều hợp lệ như map đã được make
Đáp án đúng: C

25. Một lập trình viên muốn dùng []byte làm key của map để lưu nội dung nhận từ mạng; trở ngại trực tiếp là gì?
A. Slice chỉ làm key được khi có độ dài cố định
B. Slice cần tạo bằng new để làm key hợp lệ
C. Slice làm key được nếu mọi byte đều khác nhau
D. Slice không phải kiểu comparable làm map key
Đáp án đúng: D

26. Một báo cáo duyệt map bằng range rồi xuất các khóa ra file; yêu cầu nghiệp vụ cần thứ tự ổn định qua mỗi lần chạy, cần lưu ý gì?
A. Slice không comparable nên không làm map key
B. Map luôn duyệt theo thứ tự sắp xếp khóa
C. Map luôn duyệt theo mã hash từ nhỏ đến lớn
D. Map luôn duyệt theo thứ tự thêm phần tử
Đáp án đúng: A

27. Một struct chứa số lượng và con trỏ tới danh sách được gán cho biến struct khác; hành vi sao chép nào cần lưu ý?
A. Struct luôn dùng tham chiếu như class của Java
B. Các giá trị struct trỏ tới cũng được sao chép sâu
C. Struct sao chép field, phần được con trỏ trỏ tới vẫn chung
D. Field số nguyên không được sao chép khi gán struct
Đáp án đúng: C

28. Một method Go muốn thay đổi field trên struct gốc được gọi qua biến của caller; loại receiver nào biểu đạt quyền thay đổi đó rõ nhất?
A. Value receiver luôn sửa trực tiếp struct gốc
B. Receiver dạng interface luôn sửa dữ liệu gốc
C. Receiver kiểu string sẽ tự chuyển thành con trỏ
D. Pointer receiver có thể sửa field của struct gốc
Đáp án đúng: D

29. Một chuỗi UTF-8 chứa ký tự tiếng Việt có dấu, biểu thức len(s) trên string trong Go đo đại lượng nào?
A. Số grapheme hiển thị trên màn hình thực tế
B. Số rune sau khi loại bỏ dấu tiếng Việt
C. Pointer receiver sửa field của struct gốc
D. Số ký tự Unicode sau khi chuẩn hóa văn bản
Đáp án đúng: C

30. Khi range trên string UTF-8 với hai biến chỉ số và giá trị, cặp dữ liệu thường nhận được là gì?
A. Chỉ số mảng và con trỏ tới phần tử byte
B. Chỉ số rune và từng byte liền kề của chuỗi
C. Offset grapheme và string con dài một ký tự
D. Offset byte và rune được giải mã từ chuỗi
Đáp án đúng: D

31. Khi phân tích UTF-8, trong Go hai tên kiểu rune và byte là alias của những kiểu số nguyên cơ sở nào?
A. rune là uint16 và byte là int8
B. rune là string và byte là int32
C. rune là int32 và byte là uint8
D. rune là uint64 và byte là uint16
Đáp án đúng: C

32. Một hằng số số học chưa định kiểu được dùng trong phép gán cho biến int8; trường hợp nào được compiler chấp nhận?
A. Hằng số phải khai báo kiểu int8 ngay từ đầu
B. Hằng phải có giá trị hợp lệ cho int8
C. Compiler luôn tự chuyển hằng thành float64
D. Hằng vượt miền sẽ bị cắt bit trước khi gán int8
Đáp án đúng: B

33. Khi dùng toán tử khai báo ngắn := trong cùng block, điều kiện nào phải thỏa nếu bên trái có nhiều tên biến?
A. Có ít nhất một biến mang kiểu interface{}
B. Có ít nhất một biến mới được tạo trong block
C. Các tên bên trái đều phải khai báo từ trước
D. Tên biến đã dùng ở function không thể khai báo lại
Đáp án đúng: B

34. Với switch expression thông thường trong Go, điều gì xảy ra sau khi một case được chọn nếu không có fallthrough?
A. Luồng tiếp tục chạy mọi case đứng phía dưới
B. Compiler tự chèn break chỉ khi case có return
C. Case dừng, không tự chạy sang case tiếp theo
D. Luồng tiếp tục chạy default bất kể match trước
Đáp án đúng: C

35. Một hàm đăng ký ba lời gọi defer theo thứ tự A, B, C rồi kết thúc bình thường; thứ tự các lời gọi được thực hiện là gì?
A. B rồi C rồi A do scheduler chọn công việc
B. A rồi C rồi B theo thứ tự ưu tiên tham số
C. A rồi B rồi C theo thứ tự đã khai báo
D. C, B, A theo nguyên tắc ngăn xếp LIFO
Đáp án đúng: D

36. Một hàm gọi defer với đối số là giá trị của biến x rồi đổi x trước khi return; đối số thường được xác định ở thời điểm nào?
A. Khi deferred function bắt đầu chạy sau return
B. Khi câu lệnh defer được thực thi và đăng ký
C. Khi hàm bao ngoài thực hiện return cuối cùng
D. Khi bộ gom rác xử lý stack của goroutine
Đáp án đúng: B

37. Một hàm Go có tham số variadic kiểu ...int và caller đang có một slice []int; cách truyền nào mở rộng phần tử slice thành đối số?
A. Truyền slice kèm toán tử ba chấm (...)
B. Gọi hàm bằng địa chỉ của slice và dấu sao
C. Gọi hàm bằng slice không cần ký hiệu nào
D. Gọi hàm bằng toán tử range trước slice
Đáp án đúng: A

38. Một hàm thao tác tệp trong Go cần trả giá trị và cho caller biết thất bại có thể phục hồi; hợp đồng phổ biến nào phù hợp?
A. Trả chuỗi thông báo rồi bỏ giá trị kết quả
B. Trả cả kết quả và error để caller kiểm tra
C. Trả interface rỗng và luôn cho là thành công
D. Trả một giá trị và tự panic khi gặp mọi lỗi I/O
Đáp án đúng: B

39. Khi một error gốc được bọc qua fmt.Errorf với %w và caller muốn so với sentinel error, cách kiểm tra nào phù hợp?
A. errors.New tạo lại lỗi có cùng câu thông báo
B. errors.Is dò error gốc qua nhiều lớp bọc
C. Toán tử == trực tiếp so mọi error đã bọc
D. fmt.Sprint so chuỗi thông báo của các error
Đáp án đúng: B

40. Khi một API trả error có thể được bọc nhiều tầng và cần tìm lỗi kiểu cụ thể, công cụ nào phù hợp?
A. errors.Is tự ép mọi error sang kiểu mong muốn
B. fmt.Errorf chỉ trả chuỗi văn bản của lỗi
C. panic chuyển error thành cấu trúc lỗi cụ thể
D. errors.As tìm lỗi đúng kiểu trong chuỗi bọc
Đáp án đúng: D

41. Một thư viện dùng fmt.Errorf để thêm ngữ cảnh nhưng muốn giữ khả năng errors.Is truy tìm lỗi gốc; verb định dạng nào quan trọng?
A. %w dùng để bọc error và hỗ trợ unwrap
B. %s tự bảo toàn mọi loại sentinel error
C. %q lưu nguyên error type trong chuỗi trả về
D. %v luôn tự tạo chuỗi lỗi có thể unwrap
Đáp án đúng: A

42. Một thao tác có thể thất bại với nhiều error độc lập và cần caller kiểm tra từng nguyên nhân; errors.Join cung cấp điều gì?
A. Một panic tự chứa stack trace của từng task
B. Gộp error và cho phép kiểm tra từng lỗi thành phần
C. Một error chỉ giữ duy nhất lỗi được thêm cuối
D. Một chuỗi đã loại bỏ hoàn toàn kiểu error
Đáp án đúng: B

43. Một goroutine gây panic và code muốn recover tại ranh giới tác vụ; điều kiện nào cần thiết để recover có tác dụng?
A. Recover có thể gọi từ goroutine giám sát ở ngoài
B. Recover gọi trực tiếp từ deferred function cùng goroutine
C. Recover tự bắt mọi panic tại hàm main của chương trình
D. Recover xử lý panic bất kỳ sau khi goroutine kết thúc
Đáp án đúng: B

44. Một kiểu struct Go có đủ các method đúng chữ ký của một interface nhưng không khai báo implements; hệ quả nào đúng?
A. Kiểu chỉ thỏa interface sau khi ép kiểu tường minh
B. Interface chỉ nhận các kiểu trong cùng package
C. Kiểu phải khai báo implements mới dùng được interface
D. Kiểu thỏa interface nhờ có method set phù hợp
Đáp án đúng: D

45. Một method khai báo với receiver *T, còn biến kiểu T muốn thỏa interface yêu cầu method đó; nhận định nào đúng về method set?
A. *T có method này, method set của T không có
B. Method set chỉ xét tên, không xét kiểu receiver
C. T và *T luôn có cùng toàn bộ method set
D. Method set của T bao gồm method receiver *T
Đáp án đúng: A

46. Một biến interface chứa con trỏ có kiểu *User nhưng giá trị con trỏ là nil, kiểm tra interface đó với nil thường cho kết quả nào?
A. Interface bằng nil vì con trỏ bên trong nil
B. Interface khác nil vì vẫn có kiểu động *User
C. So sánh nil luôn panic khi interface có con trỏ
D. Compiler từ chối gán mọi typed nil cho interface
Đáp án đúng: B

47. Khi cần thử chuyển một interface sang kiểu cụ thể mà không muốn panic nếu sai, dạng type assertion nào nên dùng?
A. Dạng reflect tự đổi sang mọi kiểu được yêu cầu
B. Dạng ép số học bằng phép chuyển kiểu trực tiếp
C. Dạng assertion chỉ trả giá trị, không kiểm tra
D. Dạng assertion kèm ok để biết kiểu có khớp
Đáp án đúng: D

48. Một hàm nhận interface{} và cần xử lý riêng string, int cùng các kiểu khác, cơ chế nào giúp phân nhánh theo kiểu động?
A. Embedding cho promotion nhưng không tạo subclass
B. Method call tự chọn theo tên biến được truyền
C. Value switch chỉ xét địa chỉ vùng nhớ của đối tượng
D. Numeric conversion tự suy ra tất cả kiểu động
Đáp án đúng: A

49. Một struct Go nhúng một kiểu khác và sử dụng các method được promote; cần hiểu quan hệ hai kiểu đó như thế nào?
A. Embedding tạo quan hệ subclass như ngôn ngữ Java
B. Embedding sao chép method thành hàm độc lập mới
C. Khóa K dùng constraint comparable để so sánh
D. Embedding buộc hai kiểu có chung layout bộ nhớ
Đáp án đúng: C

50. Một hàm generic dùng type parameter K làm khóa cho map[K]V; constraint nào thường cần để khóa có thể so sánh?
A. K dùng error vì map key phải có method Error
B. any không đủ để dùng toán tử cộng trên T
C. K dùng fmt.Stringer vì map key cần hiển thị
D. K dùng any vì mọi kiểu Go đều làm map key
Đáp án đúng: B

51. Một hàm generic khai báo type parameter T với constraint any; phép toán nào không thể tự suy ra hợp lệ cho mọi T?
A. Gồm cả kiểu có underlying type là int
B. Chuyển giá trị T tới tham số cũng kiểu T
C. Gán một giá trị T vào biến có cùng kiểu T
D. Trả lại giá trị tham số kiểu T từ một hàm
Đáp án đúng: A

52. Một constraint type set trong Go viết ~int thay vì int cho type parameter; dấu ~ mở rộng tập kiểu ra sao?
A. Bao gồm mọi kiểu có thể tự ép kiểu sang số nguyên
B. Tập kiểu bị giới hạn ở int của cùng package
C. Cho phép type argument thuộc int hoặc string
D. Ràng buộc int có độ rộng thống nhất trên mọi CPU
Đáp án đúng: C

53. Một generic constraint dùng hợp kiểu int hoặc string mà không có dấu ~; nhóm type argument nào được phép trực tiếp?
A. Kiểu int hoặc string theo các phần tử của type set
B. Bao gồm các kiểu định nghĩa có underlying int/string
C. Bao gồm kiểu có phép chuyển đổi sang string
D. Cho phép các kiểu số lẫn fmt.Stringer
Đáp án đúng: A

54. Khi gọi hàm generic Go mà compiler suy luận được type argument từ tham số đầu vào, caller có thể làm gì?
A. Khai báo biến nhận kết quả trước mới được gọi
B. Bỏ luôn mọi đối số giá trị trong lời gọi hàm
C. Bỏ type argument tường minh khi suy luận đủ
D. Thay type argument bằng interface{} ngầm định
Đáp án đúng: C

55. Trong Go hiện đại, constraint cmp.Ordered phù hợp cho hàm generic cần toán tử nhỏ hơn vì bảo đảm điều gì?
A. Struct với field so sánh được sẽ có toán tử <
B. Các kiểu trong tập hỗ trợ phép so sánh thứ tự
C. Interface có method String tự hỗ trợ so sánh <
D. Các kiểu trong tập chỉ hỗ trợ toán tử bằng
Đáp án đúng: B

56. Một generic constraint comparable cho phép phép == và !=; phép nào không được constraint này tự bảo đảm?
A. Kiểm tra hai giá trị khác nhau bằng !=
B. So sánh thứ tự bằng toán tử nhỏ hơn <
C. Dùng giá trị phù hợp làm khóa của map
D. Kiểm tra hai giá trị có bằng nhau qua ==
Đáp án đúng: B

57. Một thư viện muốn dùng type parameter và constraints trong mã Go; mốc phiên bản ngôn ngữ nào đầu tiên bổ sung generics?
A. Go 1.23 mới bổ sung mọi tính năng generic
B. Go 1.16 giới thiệu type parameters và constraints
C. Go 1.20 mới lần đầu hỗ trợ kiểu generic
D. Go 1.18 hỗ trợ type parameters lần đầu
Đáp án đúng: D

58. Với module khai báo phiên bản ngôn ngữ Go 1.22, range trên một số nguyên dương n trả về chuỗi chỉ số nào?
A. Các giá trị nguyên từ 1 đến n theo thứ tự
B. Một lần lặp duy nhất với giá trị bằng n
C. Giá trị nguyên 0 đến n-1 theo chiều tăng
D. Các giá trị nguyên từ n xuống 0 theo thứ tự
Đáp án đúng: C

59. Trong module sử dụng ngữ nghĩa vòng lặp Go 1.22, biến lặp khai báo bằng := bên trong for có điểm khác quan trọng nào?
A. Biến lặp tự được chuyển thành kiểu interface{}
B. Biến lặp bị cấp phát mới chỉ khi có goroutine
C. Mỗi lượt lặp có biến riêng theo ngữ nghĩa mới
D. Vòng lặp tái sử dụng một biến cho mọi lượt
Đáp án đúng: C

60. Trong Go 1.23, một hàm iterator kiểu iter.Seq[T] có thể tham gia for range nhờ cơ chế nào?
A. Range over function gọi hàm iterator với yield
B. Loop tự gọi Next trên interface Iterator có sẵn
C. Runtime tự chuyển iterator thành slice bằng make
D. Compiler bắt buộc chuyển Seq thành channel đệm
Đáp án đúng: A

61. Một hàm có kiểu iter.Seq[T] trong Go 1.23 theo định nghĩa thư viện iter có hình dạng tổng quát nào?
A. Hàm nhận channel T rồi trả slice phần tử
B. Hàm nhận callback yield(T) trả về bool
C. Interface có method Next() trả T và error
D. Hàm không tham số trả một phần tử kiểu T
Đáp án đúng: B

62. Khi cần iterator hai thành phần tương ứng khóa và giá trị trong Go 1.23, iter.Seq2[K,V] truyền dữ liệu qua đâu?
A. Một channel phát struct không có tham số khác
B. Callback yield chỉ nhận một giá trị kiểu K
C. Callback yield gửi ra hai giá trị K và V
D. Hàm Next trả ra một map[K]V mỗi lần gọi
Đáp án đúng: C

63. Trong vòng lặp for range một iterator dạng hàm của Go 1.23, khi callback yield trả false thì producer nên hiểu ra sao?
A. Producer cần chuyển sang một goroutine khác
B. Consumer yêu cầu phát lại giá trị vừa được gửi
C. Producer phải bỏ giá trị hiện tại và tiếp tục
D. Consumer muốn dừng, producer phải ngừng yield
Đáp án đúng: D

64. Một thư viện Go 1.23 chuyển iter.Seq[T] từ push iterator sang cách lấy từng phần tử với iter.Pull; khi consumer dừng sớm cần chú ý điều gì?
A. Gọi next mãi tới khi hết dữ liệu dù đã dừng sớm
B. Gọi stop để dừng iterator và dọn tài nguyên
C. Đóng channel do iter.Pull trả về trực tiếp
D. Dùng runtime.GC để bảo đảm iterator kết thúc
Đáp án đúng: B
