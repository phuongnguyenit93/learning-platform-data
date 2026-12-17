Một nhóm muốn giải thích quy tắc chuyển kiểu khi toán tử cộng xử lý hai giá trị JavaScript; nguồn đặc tả nào nên tra trước?
A. Tra ECMA-262 về toán tử và phép chuyển đổi giá trị
B. Tra HTML về vòng lặp sự kiện của trình duyệt
C. Tra ECMA-402 về quy ước định dạng số theo locale
D. Tra Web IDL về cách gọi các API DOM từ JavaScript
Đáp án đúng: A

Khi kết quả Intl.NumberFormat khác nhau theo locale, tài liệu tiêu chuẩn nào trực tiếp mô tả API đó?
A. Tra ECMA-262 về cấu trúc của lệnh import module
B. Tra HTML về khả năng tạo phần tử và hiển thị DOM
C. Tra WebAssembly về tập lệnh thao tác số nhị phân
D. Tra ECMA-402 về định dạng số theo locale và options
Đáp án đúng: D

Một TC39 proposal đang ở giai đoạn xem xét nhưng tài liệu thử nghiệm đã mô tả cú pháp; nên kết luận gì về tính chuẩn của cú pháp?
A. Mọi engine phải hỗ trợ ngay khi proposal có repository
B. Proposal tự thành một phần ECMA-402 khi có ví dụ
C. Cú pháp chỉ có hiệu lực trên các trang web chứ không ở Node
D. Chưa coi proposal là yêu cầu ngôn ngữ cho mọi engine
Đáp án đúng: D

Đội phát triển tìm cách lý giải vì sao fetch có trên một runtime nhưng không có trên một runtime cũ; nên phân loại API thế nào?
A. Xem fetch là internal slot của mọi đối tượng JavaScript
B. Phân biệt API do môi trường cung cấp với lõi ECMA-262
C. Xem fetch là abstract operation bắt buộc của ECMA-262
D. Xem fetch là lexical token xuất hiện trong ECMA-402
Đáp án đúng: B

Một thư viện chạy được trên Node nhưng lỗi khi truy cập process trong trình duyệt; giải thích nào phù hợp với ranh giới tiêu chuẩn?
A. process là đối tượng môi trường Node cung cấp riêng
B. process là object quốc tế hóa thuộc phạm vi ECMA-402
C. process là một ngữ pháp chỉ áp dụng cho script
D. process là thuộc tính ngôn ngữ mà ECMA-262 bắt buộc
Đáp án đúng: A

Một người đọc ECMA-262 thấy việc xếp Promise jobs cần gọi một thao tác bắt đầu bằng Host; suy luận nào phù hợp?
A. Host đảm nhiệm phần tích hợp nhưng phải giữ yêu cầu chuẩn
B. Mọi môi trường buộc triển khai queue bằng cùng cấu trúc dữ liệu
C. Promise jobs chỉ thuộc về trình duyệt, không thuộc ngôn ngữ
D. Host operation có nghĩa engine được tự bỏ qua thứ tự chuẩn
Đáp án đúng: A

Khi đặc tả mô tả thao tác trừu tượng ToNumber, người học thử gọi ToNumber(x) trong console và thất bại; vì sao?
A. ToNumber là lệnh JavaScript chỉ có trong strict mode
B. ToNumber là API Intl chỉ chạy khi tải dữ liệu locale
C. ToNumber là abstract operation, không là global API JS
D. ToNumber là module do host phải import trước khi dùng
Đáp án đúng: C

Một reviewer cho rằng các bước thuật toán trong ECMA-262 phải được engine thực thi từng dòng nguyên văn; phản biện nào đúng?
A. Một thuật toán trừu tượng chỉ là ghi chú không ràng buộc
B. Engine buộc chạy một trình thông dịch thuật toán đặc tả
C. Mỗi bước Let phải tạo biến JavaScript có thể truy cập
D. Được tối ưu triển khai miễn vẫn giữ đúng ngữ nghĩa đặc tả
Đáp án đúng: D

Một production ngữ pháp có cụm one of rồi liệt kê nhiều terminal; người đọc nên hiểu phần bên phải ra sao?
A. Mỗi terminal được liệt kê là một lựa chọn riêng
B. Chỉ terminal đầu là hợp lệ, các mục sau là chú giải
C. Đây là danh sách API để engine triển khai ở runtime
D. Tất cả terminal phải xuất hiện liên tiếp theo thứ tự
Đáp án đúng: A

Trong ký pháp grammar, một ký hiệu theo sau bằng hậu tố opt được dùng trong production; vai trò của nó là gì?
A. Ký hiệu đó chỉ hợp lệ trong một runtime đã tối ưu
B. Ký hiệu có thể có hoặc vắng mặt trong production
C. Ký hiệu đó bắt buộc lặp ít nhất hai lần trong chuỗi
D. Ký hiệu đó thay thế toàn bộ phần còn lại của production
Đáp án đúng: B

Một tài liệu có production dùng dấu ::, một production dùng dấu : và một production dùng dấu :::; cách đọc nào đúng?
A. Coi ::: là ký hiệu để định nghĩa internal method của object
B. Phân biệt lexical, syntactic và runtime grammar theo dấu
C. Coi số dấu hai chấm là độ ưu tiên phép toán số học
D. Coi cả ba chỉ là dấu phân cách tên hàm của cùng API
Đáp án đúng: B

Một production có điều kiện [no LineTerminator here], trong khi code có xuống dòng tại vị trí đó; kết luận nào hợp lý?
A. Phải chạy chương trình mới biết điều kiện grammar có hiệu lực
B. Có thể bỏ qua điều kiện vì newline chỉ là whitespace
C. Điều kiện này chỉ thay đổi quy tắc định dạng của ECMA-402
D. Phải kiểm tra ràng buộc xuống dòng tại đúng vị trí grammar
Đáp án đúng: D

Trong grammar xuất hiện cụm but not với một nhóm từ khóa bị loại; người đọc cần áp dụng nó như thế nào?
A. Chuyển nhóm từ khóa cấm thành tên thuộc tính object
B. Thêm nhóm bị loại như một lựa chọn mới của production
C. Cho phép dạng chung ngoại trừ các chuỗi thuộc nhóm cấm
D. Bỏ qua nhóm từ khóa cấm khi chạy ở strict mode
Đáp án đúng: C

Một production kèm grammatical parameter như Yield hoặc Await, dùng để kiểm soát các nhánh cú pháp; cách hiểu nào đúng?
A. Tham số ngữ pháp là thứ tự chạy callback của Promise
B. Tham số ngữ pháp là thiết lập locale của trình thực thi
C. Tham số giới hạn các nhánh production ở lúc parse nguồn
D. Tham số ngữ pháp là biến global JavaScript tại runtime
Đáp án đúng: C

Một người nhầm lexical grammar với syntactic grammar khi tra vì sao đoạn source tạo ra các token khác nhau; cách phân tích nào đúng?
A. Syntactic grammar chỉ có tác dụng với regular expression
B. Lexical grammar xác định token, syntactic grammar ghép cấu trúc
C. Lexical grammar luôn chạy sau runtime semantics khi có lỗi
D. Lexical grammar định nghĩa host APIs, syntactic grammar định dạng locale
Đáp án đúng: B

Một đoạn chương trình parse được nhưng bị Early Error theo grammar; nhóm nên hiểu thời điểm lỗi như thế nào?
A. Lỗi tĩnh, không cần nhánh đó thực sự chạy ở runtime
B. Lỗi sẽ được chuyển thành false ở lần đánh giá đầu tiên
C. Chỉ báo lỗi nếu luồng thực thi thực sự vào nhánh đó
D. Lỗi chỉ phát sinh khi host gọi setTimeout lần đầu
Đáp án đúng: A

Một mục Static Semantics gắn với một grammar production đang tính BoundNames; nó khác hàm JS thông thường ở điểm nào?
A. Đây là API Intl dùng để chuẩn hóa tên biến theo locale
B. Đây là hook do host cung cấp cho callback Promise
C. Thao tác gắn với parse node của production cụ thể
D. Đây là hàm public của Object.prototype ở runtime
Đáp án đúng: C

Một thuật toán Runtime Semantics trong ECMA-262 mô tả Evaluation của biểu thức; câu nào mô tả đúng mục đích của nó?
A. Chỉ liệt kê token hợp lệ trong phần từ vựng
B. Chỉ mô tả cách format code theo quy tắc IDE
C. Quy định kết quả đánh giá ngữ nghĩa ở lúc thực thi
D. Quy định tên tệp mà Node phải tìm khi import module
Đáp án đúng: C

Một nguồn văn bản có thể được parse với goal Script hoặc Module, và ứng xử với một cú pháp thay đổi theo goal; nên đối chiếu thế nào?
A. Coi Module là tùy chọn riêng của hệ thống file Node
B. Dùng locale để quyết định goal symbol cho mọi tệp nguồn
C. Cho rằng mọi code luôn dùng goal Script bất kể ngữ cảnh
D. Chọn đúng goal symbol rồi mới parse và kiểm early error
Đáp án đúng: D

Khi đọc thuật toán đặc tả có nhiều bước lồng nhau, thứ tự thực thi mặc định cần hiểu thế nào?
A. Theo trình tự các bước và nhánh mà thuật toán mô tả
B. Tất cả bước cùng mức thụt dòng được chạy song song
C. Chỉ các bước có từ Return mới ảnh hưởng ngữ nghĩa
D. Engine luôn được quyền đảo mọi bước dù có side effect
Đáp án đúng: A

Một bước ghi Let key be ? ToPropertyKey(value) trong ECMA-262; dấu ? chỉ điều gì nếu thao tác chuyển đổi thất bại?
A. Chỉ định phép toán ternary của mã JavaScript gốc
B. Lan truyền abrupt completion; nếu bình thường lấy giá trị
C. Bỏ qua lỗi rồi gán undefined vào key để tiếp tục
D. Buộc engine kiểm tra kiểu tĩnh trước khi chạy chương trình
Đáp án đúng: B

Một bước ghi Let result be ! SomeOperation(...) trong thuật toán và operation được kỳ vọng không lỗi; dấu ! nghĩa gì?
A. Phủ định kết quả của operation như toán tử ! JS
B. Bắt mọi exception và đổi thành một Boolean false
C. Khẳng định Completion Record là normal rồi lấy giá trị
D. Trì hoãn operation đến khi microtask queue rỗng
Đáp án đúng: C

Một thuật toán viết Assert: giá trị đầu vào là một Record hợp lệ; người đọc nên hiểu Assert trong đặc tả ra sao?
A. Tương đương một lệnh console.assert bắt buộc ở runtime
B. Diễn đạt bất biến mà thuật toán đang giả định là đúng
C. Là chỉ thị engine phải throw TypeError cho mọi caller
D. Là phần kiểm tra có thể bỏ qua vì không thuộc ngữ nghĩa
Đáp án đúng: B

Một phép đánh giá thành công được mô hình hóa bằng NormalCompletion, còn thất bại ném lỗi bằng ThrowCompletion; khác biệt gì?
A. Cả hai là hai class JavaScript bắt buộc trên globalThis
B. Completion Record ghi kiểu hoàn tất và giá trị liên quan
C. NormalCompletion là Promise, ThrowCompletion là Event
D. ThrowCompletion là một cách thay đổi grammar goal
Đáp án đúng: B

Một bước thuật toán trả về abrupt completion khi nhận kết quả throw từ thao tác con; ý nghĩa của nó là gì?
A. Mọi chương trình phải bắt lỗi bằng try/catch cùng vị trí
B. Engine phải kết thúc toàn bộ tiến trình khi gặp lỗi đó
C. Lan truyền completion bất thường tới thao tác đang gọi
D. Một throw ở thuật toán con luôn được đổi thành normal
Đáp án đúng: C

Trong ECMA-262 có bước Throw a TypeError exception; đây là cách viết ngắn cho hành vi nào?
A. Gọi một hàm host tên TypeErrorException của runtime
B. Đưa TypeError vào hệ thống log mà vẫn trả normal
C. Trả giá trị chuỗi TypeError thay cho đối tượng lỗi
D. Tạo TypeError rồi trả về một ThrowCompletion tương ứng
Đáp án đúng: D

Trong một abstract operation, câu Return value được dùng khi không có Completion Record đặc biệt; người đọc nên hiểu gì?
A. Đó là yêu cầu khởi tạo một Promise đã được resolve
B. Đó thường là dạng rút gọn để trả normal completion
C. Đó là lệnh thoát ngay khỏi mọi host callback
D. Đó là return statement phải xuất hiện trong source JS
Đáp án đúng: B

Một đoạn đặc tả dùng [[Prototype]] để biểu diễn cấu trúc một object; người học thử truy cập object['[[Prototype]]']; nhầm lẫn là gì?
A. Internal slot khác thuộc tính chuỗi có thể truy cập được
B. Internal slot là shortcut riêng cho console của Node
C. Mọi internal slot bắt buộc tạo property cùng tên văn bản
D. Internal slot chỉ có trên đối tượng thuộc DOM của browser
Đáp án đúng: A

Khi đọc thuật toán gọi O.[[Get]](P, Receiver), người học hiểu nó là lời gọi method get của object; cách diễn giải nào đúng?
A. Đó là hàm Intl dùng để truy vấn giá trị theo locale
B. Đó là internal method với ngữ nghĩa do đặc tả quy định
C. Đó là lời gọi proxy trap get bất kể loại đối tượng
D. Đó luôn là method public tên get có trên mọi object
Đáp án đúng: B

Một bước của đặc tả tạo List bằng ký pháp « x, y » và người đọc muốn map thẳng thành Array JavaScript; cách hiểu nào đúng?
A. List luôn là Array object có length ở runtime JS
B. List là kiểu mô hình đặc tả, không tự là Array object
C. List chỉ dùng để biểu diễn các callback đang chờ chạy
D. List là một cú pháp array literal dùng trong source JS
Đáp án đúng: B

Trong thuật toán đặc tả, một Record có các field dạng [[Type]] hoặc [[Value]]; người đọc cần hiểu cấu trúc đó ra sao?
A. Record là tên khác của DOM node do trình duyệt tạo
B. Record là một instance mặc định của lớp Object toàn cục
C. Record là object được tạo bằng cú pháp record literal JS
D. Record là cấu trúc trừu tượng, không phải object JavaScript
Đáp án đúng: D

Một thuật toán dùng Property Descriptor để mô tả một thuộc tính có getter/setter; thành phần nào cần được phân biệt?
A. Accessor descriptor khác data descriptor của property
B. Cả getter và value luôn cùng xuất hiện trên một descriptor
C. Mọi property descriptor đều do ECMA-402 định nghĩa
D. Descriptor là tên một class bắt buộc trong globalThis
Đáp án đúng: A

Khi đọc quy tắc ToPropertyKey, kết quả nào phù hợp với phạm vi kiểu khóa property của ECMAScript?
A. Khóa property luôn phải là Number có thể truy cập index
B. Khóa property được định nghĩa là một Boolean hoặc BigInt
C. Khóa property là String hoặc Symbol sau chuyển đổi
D. Khóa property luôn là object riêng chứa field name
Đáp án đúng: C

Một tài liệu thấy typeof null trả 'object', rồi cho rằng đặc tả xếp null vào Object type; cách sửa suy luận nào đúng?
A. Null là language type riêng; typeof là toán tử có quy tắc riêng
B. Null là Record type chỉ tồn tại ở lúc parse nguồn JS
C. Null là Object type và typeof đang trả đúng tên kiểu nội bộ
D. Null thuộc host environment nên ECMAScript không định nghĩa
Đáp án đúng: A

Một nhóm dùng Object.is(+0, -0) để kiểm soát bộ nhớ cache; điều nào phù hợp với thuật toán SameValue mà nó phản ánh?
A. SameValue ép hai đối số thành chuỗi trước khi so sánh
B. SameValue chỉ so sánh tham chiếu object, bỏ qua số
C. SameValue luôn coi +0 với -0 bằng nhau như toán tử ==
D. SameValue phân biệt +0 và -0 trong so sánh hai giá trị
Đáp án đúng: D

Một nhóm so sánh phần tử theo ngữ nghĩa SameValueZero trong collection, điều nào là đúng với NaN và hai số không dấu đối lập?
A. Coi NaN khác NaN và coi +0 khác -0 trong phép so sánh
B. Coi NaN bằng undefined và coi +0 khác -0 khi so sánh
C. Coi NaN thành chuỗi trước rồi so sánh với mọi số
D. SameValueZero coi NaN bằng NaN, đồng thời +0 bằng -0
Đáp án đúng: D

Khi giải thích vì sao đọc một property có thể làm chạy getter, người học nên lần theo phần nào của đặc tả?
A. Lần theo Get và các internal method của object liên quan
B. Chỉ phần quy tắc compiler đổi whitespace thành token
C. Chỉ bảng phân loại timezone được ECMA-402 cung cấp
D. Chỉ phần ngữ pháp định nghĩa chính tả của identifier
Đáp án đúng: A

Một object có hành vi thao tác nội bộ khác object thông thường, chẳng hạn Array xử lý length đặc biệt; khái niệm nào giúp tra đúng mục?
A. Phân biệt locale data và canonicalization trong Intl
B. Phân biệt source map và bytecode do engine tạo ra
C. Tra ordinary object và exotic object trong ECMA-262
D. Phân biệt function hoisting và khai báo let ở runtime
Đáp án đúng: C

Khi bước thuật toán nói thao tác được host cung cấp, người học muốn quy kết mọi chi tiết scheduling cho ECMA-262; cần làm gì?
A. Bỏ qua hoàn toàn quy tắc ECMA-262 khi có tên Host
B. Tách nghĩa vụ đặc tả và quyết định của host tương ứng
C. Xem mọi timeout trong browser là số cố định từ ECMA-262
D. Cho rằng mọi môi trường phải dùng event loop HTML giống nhau
Đáp án đúng: B

Một ứng dụng so sánh đầu ra Intl.DateTimeFormat giữa hai môi trường và thấy tên tháng khác dù dùng cùng locale; cách kết luận nào hợp lý?
A. Kết luận locale là thuộc tính DOM do HTML quy định
B. Kết luận mọi bản dịch tháng được cố định từng byte
C. Kết luận một runtime chắc chắn vi phạm ECMA-262 về cú pháp
D. Kiểm tra phần ECMA-402 cho phép phụ thuộc dữ liệu locale
Đáp án đúng: D

Một developer tra setTimeout để xác định độ trễ của Promise callback nhưng không tìm thấy trong ECMA-262; bước phân loại nào đúng?
A. Tra ECMA-402 về mẫu format thời gian của timer
B. Tra timer API của host, không coi là lõi ECMA-262
C. Tra Internal Slots của Number để biết độ trễ timeout
D. Tra abstract operation ToBoolean để tìm timer callback
Đáp án đúng: B

Một kết quả chạy JavaScript trên engine A khác engine B ở thao tác được chuẩn hóa; bước kiểm chứng nào đáng tin hơn suy đoán?
A. Coi mọi khác biệt là lỗi browser, không xét host APIs
B. Lấy engine mới hơn làm nguồn chuẩn mà không cần đối chiếu
C. Tạo test tối thiểu rồi đối chiếu thuật toán và phạm vi chuẩn
D. Chọn kết quả có nhiều phiếu trên diễn đàn làm ngữ nghĩa
Đáp án đúng: C

Một nhóm tìm thấy test trong Test262 cho hành vi biên của JavaScript và cho rằng test chính là văn bản tiêu chuẩn; cách hiểu nào đúng?
A. Test262 là runtime mà mọi engine phải tích hợp vào app
B. Test262 thay thế ECMA-262 và ECMA-402 ở mọi điểm
C. Test262 chỉ dùng để đo tốc độ thực thi JavaScript
D. Test262 hỗ trợ kiểm chứng; đặc tả mới định nghĩa quy tắc
Đáp án đúng: D

Khi kiểm một đề xuất TC39 có ví dụ chạy trong engine bật flag thử nghiệm, nhóm muốn phát hành tính năng ngay; nhận định nào phù hợp?
A. TC39 bắt buộc ổn định mọi cú pháp đã từng thử nghiệm
B. Engine bật flag là bằng chứng mọi runtime đã hỗ trợ
C. Việc engine thử nghiệm không chứng minh đề xuất thành chuẩn
D. Một ví dụ có thể chạy thì không cần xem proposal stage
Đáp án đúng: C

Một người phân tích lỗi muốn biết quy tắc khi import module và cách host tìm vị trí tệp thực tế; cách phân ranh nào đúng?
A. ECMA-402 định nghĩa thuật toán tìm module theo đường dẫn file
B. Tất cả module phải resolve qua URL giống nhau trên mọi host
C. ECMA-262 quy định module, host có phần resolve riêng
D. Mọi thuật toán module đều do HTML quản lý thay vì ECMA-262
Đáp án đúng: C

Một kỹ sư đọc bảng thuật toán có liên kết từ abstract operation A sang B và kết quả phụ thuộc một completion; phương pháp nào đáng tin?
A. Lần theo các bước, nhánh và completion cho tới kết quả
B. Chỉ đọc ví dụ code dưới bảng, bỏ các nhánh thuật toán khác
C. Giả định mọi abstract operation đều không thể ném exception
D. Chỉ so khớp tên hàm với các method hiện có trên globalThis
Đáp án đúng: A

Một chú thích NOTE diễn giải ví dụ nhưng thuật toán chính của đặc tả quy định quy tắc khác với suy luận ban đầu; cần ưu tiên cách đọc nào?
A. Coi NOTE là quyền ghi đè mọi bước thuật toán được đánh số
B. Bỏ qua nội dung normative nếu ví dụ không dễ chạy thử
C. Lấy thông báo lỗi engine làm nguồn duy nhất để phân giải
D. Ưu tiên thuật toán normative, sau đó kiểm lại giả định
Đáp án đúng: D

Hai engine cùng từ chối một chương trình bằng SyntaxError nhưng phần message hiển thị không giống nhau; điều nào đáng kiểm trước?
A. Xác minh loại lỗi, không giả định wording được cố định
B. Quy lỗi cho cú pháp parse khác dù cùng bị SyntaxError
C. Giả định ECMA-402 buộc mọi engine in cùng thông điệp
D. Kết luận một engine vi phạm chuẩn chỉ vì dấu câu khác
Đáp án đúng: A
