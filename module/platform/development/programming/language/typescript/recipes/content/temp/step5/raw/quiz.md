1. Một bảng mã trạng thái khai báo bằng object literal và cần tạo kiểu chỉ gồm các tên khóa thật của bảng, để khi thêm khóa mới kiểu tự cập nhật. Cách nào phù hợp?
A. Dùng keyof Record<string, string> cho mọi khóa có thể.
B. Dùng typeof Object.keys trên kết quả trả về khi chạy.
C. Dùng ReturnType<typeof Object.keys> cho union khóa.
D. Dùng keyof typeof trên hằng object để suy ra union khóa.
Đáp án đúng: D

2. Một cấu hình endpoint cần được kiểm tra phù hợp interface nhưng vẫn giữ kiểu suy luận cụ thể của từng thuộc tính để dùng ở bước sau. Cách khai báo nào?
A. Dùng biểu thức satisfies Config ngay sau object literal.
B. Dùng chú thích biến : Config trước object literal.
C. Dùng ép kiểu as Config sau biểu thức object literal.
D. Dùng ép kiểu as unknown as Config khi khởi tạo biến.
Đáp án đúng: A

3. Một hàm cập nhật người dùng nhận Partial<User>, nhưng patch chỉ truyền address.city bị từ chối vì address yêu cầu cả street. Cách thiết kế nào?
A. Dùng Required<User> để biến address thành kiểu tùy chọn.
B. Tạo kiểu patch lồng riêng cho address thay vì Partial nông.
C. Dùng Readonly<User> để cho phép cập nhật một field con.
D. Dùng Pick<User, 'address'> để tự biến field con thành tùy chọn.
Đáp án đúng: B

4. Một thư viện dùng Pick<User, 'id' | 'name'> để giới hạn trường trong API nhưng tưởng nó tự xóa password khỏi object nhận lúc chạy. Nhận định nào đúng?
A. Pick chỉ thay đổi kiểu khi biên dịch, không lọc dữ liệu thật.
B. Pick loại bỏ các thuộc tính ngoài danh sách khi JSON hóa.
C. Pick tạo object mới chứa những khóa chọn tại runtime.
D. Pick buộc JavaScript xóa các khóa không thuộc kiểu đã chọn.
Đáp án đúng: A

5. Một loại quyền Role là union ba giá trị và bảng quyền phải đủ cả ba khóa, không chấp nhận thiếu một vai trò. Kiểu khai báo nào thích hợp?
A. Dùng Record<Role, Permission[]> cho bảng theo role.
B. Dùng Partial<Record<Role, Permission[]>> cho bảng role.
C. Dùng Record<string, Permission[]> cho mọi tên role.
D. Dùng Pick<Partial<Record<Role, Permission[]>>, Role> cho bảng.
Đáp án đúng: A

6. Một module chỉ cần kiểu User từ thư viện dùng chung, nhưng code nhập kiểu như giá trị rồi kỳ vọng kiểm tra instanceof User ở runtime. Cách làm nào đúng?
A. Dùng import type và gọi instanceof User ngay khi nhận.
B. Dùng type User = unknown và tin compiler kiểm tra dữ liệu.
C. Dùng import type và kiểm tra cấu trúc dữ liệu lúc chạy.
D. Dùng khai báo interface User để runtime có constructor.
Đáp án đúng: C

7. Một object hằng chứa tên tác vụ cần suy ra các giá trị literal và không cho gán lại property, nhưng không cần đóng băng dữ liệu ở runtime. Cách khai báo nào?
A. Sử dụng as const để giữ literal type và readonly tĩnh.
B. Sử dụng Object.freeze để tạo union literal tĩnh tự động.
C. Sử dụng as string để giữ mọi giá trị literal chính xác.
D. Sử dụng Partial<typeof object> để khóa property gán lại.
Đáp án đúng: A

8. Một hàm identity trong bộ recipes phải trả đúng kiểu T của đối số, chẳng hạn truyền User thì trả User mà không cần ép kiểu. Chữ ký nào đúng?
A. Dùng identity(value: unknown): unknown rồi ép ở caller.
B. Dùng identity(value: object): object để giữ mọi thuộc tính.
C. Dùng generic identity<T>(value: T): T để giữ suy luận.
D. Dùng identity(value: any): any để bảo vệ thông tin kiểu.
Đáp án đúng: C

9. Một client nhận JSON.parse từ API nhưng định gán thẳng vào User vì TypeScript đã biên dịch thành công, dù dữ liệu có thể sai. Cách tiếp cận nào?
A. Ép JSON.parse(...) as User để runtime tự kiểm tra field.
B. Định nghĩa interface User để JSON.parse trả đúng User.
C. Xác thực cấu trúc runtime trước khi coi dữ liệu là User.
D. Đổi User thành Required<User> để dữ liệu tự hợp lệ.
Đáp án đúng: C

10. Một hàm nhận input unknown và chỉ muốn xử lý như chuỗi sau khi kiểm tra tại runtime, thay vì sử dụng ép kiểu mù. Điều kiện nào phù hợp?
A. Kiểm tra input as string rồi dùng các phương thức chuỗi.
B. Kiểm tra typeof input === 'string' trước khi dùng.
C. Kiểm tra input !== undefined rồi coi đó là string.
D. Kiểm tra Boolean(input) rồi coi đó là chuỗi hợp lệ.
Đáp án đúng: B

11. Một máy trạng thái có union theo trường kind và switch phải báo lỗi biên dịch nếu thêm một loại trạng thái chưa được xử lý. Cách nào đúng?
A. Ở nhánh còn lại, ép giá trị về any để không báo lỗi.
B. Ở nhánh còn lại, trả undefined cho tất cả trạng thái mới.
C. Ở nhánh còn lại, dùng switch không có default là đủ.
D. Ở nhánh còn lại, gán giá trị đã narrow vào kiểu never.
Đáp án đúng: D

12. Một hệ thống có union Event gồm các biến thể với trường kind, cần lấy duy nhất thành viên có kind là 'login' để định nghĩa handler. Utility nào?
A. Dùng Extract<Event, { kind: 'login' }> cho kiểu đích.
B. Dùng Exclude<Event, { kind: 'login' }> cho kiểu đích.
C. Dùng Pick<Event, 'login'> để giữ biến thể sự kiện.
D. Dùng Partial<Event> để loại các biến thể không dùng.
Đáp án đúng: A

13. Một quy trình lưu trạng thái dùng union 'idle' | 'loading' | 'done' và cần kiểu loại riêng 'idle' khỏi bộ trạng thái hoạt động. Utility nào?
A. Dùng Extract<Status, 'idle'> để chỉ giữ trạng thái đó.
B. Dùng Omit<Status, 'idle'> để bỏ thành viên union.
C. Dùng NonNullable<Status> để bỏ thành viên 'idle'.
D. Dùng Exclude<Status, 'idle'> để bỏ trạng thái đó.
Đáp án đúng: D

14. Một hàm có thể trả User, null hoặc undefined, còn adapter đã xác minh tồn tại và cần kiểu chỉ còn User. Utility nào phù hợp?
A. Dùng Partial<ReturnType<typeof getUser>> cho kiểu.
B. Dùng NonNullable<ReturnType<typeof getUser>> cho kiểu.
C. Dùng Readonly<ReturnType<typeof getUser>> cho kiểu.
D. Dùng Required<ReturnType<typeof getUser>> cho kiểu.
Đáp án đúng: B

15. Một wrapper phải phản ánh kiểu trả về hiện tại của hàm buildReport mà không sao chép thủ công khai báo Report khi hàm thay đổi. Cách làm nào?
A. Dùng Parameters<typeof buildReport> để lấy kiểu trả về.
B. Dùng InstanceType<typeof buildReport> để lấy kiểu trả về.
C. Dùng keyof typeof buildReport để lấy kiểu trả về.
D. Dùng ReturnType<typeof buildReport> để lấy kiểu trả về.
Đáp án đúng: D

16. Một hàm logArgs cần lưu chính xác tuple tham số của hàm sendEmail để tái phát lời gọi mà vẫn phát hiện thiếu tham số. Utility nào?
A. Dùng Parameters<typeof sendEmail> làm tuple tham số.
B. Dùng ReturnType<typeof sendEmail> làm tuple tham số.
C. Dùng ConstructorParameters<typeof sendEmail> cho mọi hàm.
D. Dùng Required<typeof sendEmail> làm tuple tham số.
Đáp án đúng: A

17. Một service trả Promise<Promise<User>> trong đường xử lý generic, cần suy ra kiểu dữ liệu cuối cùng sau khi await nhiều tầng. Utility nào?
A. Dùng Partial<ReturnType<typeof loadUser>> để lấy User.
B. Dùng Awaited<ReturnType<typeof loadUser>> để lấy User.
C. Dùng Pick<ReturnType<typeof loadUser>, 'then'> cho User.
D. Dùng Parameters<typeof loadUser> để lấy kiểu User.
Đáp án đúng: B

18. Một ứng dụng muốn tạo union tên callback từ các tên sự kiện 'save' và 'cancel', theo quy tắc tiền tố on và viết hoa chữ đầu. Công cụ kiểu nào?
A. Dùng Record<EventName, string> để đổi tên các khóa runtime.
B. Dùng template literal type kết hợp Capitalize<EventName>.
C. Dùng keyof EventName để tự sinh chuỗi callback có tiền tố.
D. Dùng typeof EventName để biến union thành callback thực.
Đáp án đúng: B

19. Một bản dữ liệu cấu hình có thuộc tính readonly nhưng hàm nội bộ cần kiểu mutable riêng trước khi làm bản sao, không muốn sửa nguồn gốc. Cách nào đúng?
A. Dùng mapped type với -readonly cho các thuộc tính.
B. Dùng mapped type với +readonly cho các thuộc tính.
C. Dùng Readonly<T> để bỏ tất cả modifier bất biến.
D. Dùng NonNullable<T> để bỏ modifier readonly.
Đáp án đúng: A

20. Một bảng Record<string, User> đọc bằng khóa được lấy từ URL, nhưng compiler vẫn cho rằng luôn có User dù khóa có thể không tồn tại. Cấu hình nào hỗ trợ?
A. Bật skipLibCheck để kiểu đọc bổ sung undefined.
B. Bật noUncheckedIndexedAccess để kiểu đọc gồm undefined.
C. Bật noImplicitReturns để kiểu đọc bổ sung undefined.
D. Bật isolatedModules để kiểu đọc bổ sung undefined.
Đáp án đúng: B

21. Một cấu hình khai báo timeout?: number và yêu cầu phân biệt thuộc tính vắng mặt với thuộc tính được gán undefined. Thiết lập nào cần cân nhắc?
A. Bật allowJs và xét trường hợp thuộc tính không có.
B. Bật strictBindCallApply để xử lý giá trị undefined.
C. Bật useDefineForClassFields để kiểm tra object literal.
D. Bật exactOptionalPropertyTypes và xét trường hợp gán.
Đáp án đúng: D

22. Một thư viện có hai ID cùng biểu diễn bằng string là UserId và OrderId, nhưng muốn compiler ngăn gọi hàm với nhầm ID. Giải pháp nào phù hợp?
A. Dùng hai type aliases string nhưng không thêm dấu nhận diện.
B. Dùng Readonly<string> cho UserId và string cho OrderId.
C. Dùng cả hai ID là unknown và ép thành string khi gọi.
D. Dùng branded types riêng và tạo ID qua hàm kiểm tra.
Đáp án đúng: D

23. Một helper getField đọc thuộc tính từ object bất kỳ và phải trả đúng kiểu tương ứng với khóa được truyền, không chỉ union mọi giá trị. Thiết kế nào?
A. Dùng generic K extends string và trả về T[keyof T].
B. Dùng tham số key: string và kết quả kiểu unknown.
C. Dùng generic K extends keyof T và trả về T[K].
D. Dùng tham số key: keyof T và kết quả kiểu object.
Đáp án đúng: C

24. Một phản hồi API là unknown và nhóm định viết hàm isUser trả boolean rồi hy vọng if tự narrow thành User, nhưng không được. Chữ ký nào?
A. Khai báo type predicate value is User và kiểm tra field.
B. Khai báo hàm trả boolean rồi ép biến sau mỗi if.
C. Khai báo hàm trả User dù thực tế chỉ trả true/false.
D. Khai báo hàm trả any để compiler tự narrow theo kết quả.
Đáp án đúng: A

25. Một hàm validate phải ném lỗi khi payload thiếu trường, và sau khi chạy xong compiler có thể xem biến như User. Chữ ký nào?
A. Dùng type predicate value is User trong hàm void.
B. Dùng ReturnType<typeof User> để xác nhận payload.
C. Dùng Promise<User> dù hàm không trả giá trị nào.
D. Dùng assertion signature asserts value is User.
Đáp án đúng: D

26. Một API parse nhận chuỗi và tùy chọn dạng 'number' hoặc 'text', muốn compiler biết chính xác kiểu trả về theo từng dạng chứ không luôn là union. Cách nào?
A. Chỉ khai báo một signature trả string | number chung.
B. Viết overload signatures tương ứng từng dạng đầu vào.
C. Chỉ dùng as number bên trong mọi nhánh kết quả.
D. Đổi parameter mode thành unknown để tránh union kiểu.
Đáp án đúng: B

27. Một hàm parseJson<T> dùng JSON.parse và ép kết quả thành T, khiến dữ liệu thiếu field vẫn lọt qua test. Nhận định nào chính xác?
A. Generic T khiến JSON.parse tự xác minh từng field của T.
B. Ép kiểu as T khiến JavaScript ném lỗi khi thiếu field.
C. Generic T không xác thực runtime, cần validator riêng.
D. Bật strict mode làm JSON.parse kiểm tra schema của T.
Đáp án đúng: C

28. Một bộ tổng hợp dùng reduce xây Record theo mã khách, nhưng accumulator bắt đầu bằng object rỗng nên suy luận kiểu gây lỗi khi gán key. Cách nào phù hợp?
A. Ép mọi record thành any để kết quả luôn có kiểu đúng.
B. Bỏ giá trị đầu và dùng record đầu tiên làm bảng gom.
C. Đổi reduce thành map để tự suy luận thành Record.
D. Khai báo kiểu accumulator rõ ràng và giá trị đầu đúng.
Đáp án đúng: D

29. Một mảng gồm User | null cần lọc bỏ null rồi dùng thuộc tính User mà không ép kiểu ở mỗi lần truy cập. Mẫu nào phù hợp?
A. Dùng callback type guard có kết quả value is User.
B. Dùng callback trả value as User mà không kiểm tra.
C. Dùng filter(Boolean) rồi coi kiểu lúc chạy tự thay đổi.
D. Dùng callback chỉ kiểm tra Boolean(value.id) trực tiếp.
Đáp án đúng: A

30. Một package công khai dùng Readonly<Config> nên nhóm tưởng object không thể bị thay đổi từ JavaScript hay qua alias khác. Nhận định nào đúng?
A. Readonly gọi Object.freeze trên object khi biên dịch.
B. Readonly nhân bản object thành bản bất biến hoàn toàn.
C. Readonly chặn gán ở TypeScript, không đóng băng runtime.
D. Readonly tự chặn sửa cả dữ liệu lồng và alias khác.
Đáp án đúng: C

31. Một hàm sortTodos cần trả danh sách đã sắp xếp nhưng không được thay đổi mảng gốc vì UI giữ cùng tham chiếu. Cách nào an toàn?
A. Gọi sort trực tiếp vì TypeScript mảng là bất biến.
B. Gọi reverse trước sort để bảo toàn mảng ban đầu.
C. Ép mảng sang ReadonlyArray rồi sort trực tiếp.
D. Sao chép mảng trước khi gọi sort để tránh đổi input.
Đáp án đúng: D

32. Một màn hình tổng hợp cần gom giao dịch theo khóa có thể là string hoặc number và tránh va chạm tên thuộc tính object. Cấu trúc nào?
A. Dùng Record<string, Transaction[]> cho mọi loại khóa.
B. Dùng Array<Transaction[]> và ép key thành index.
C. Dùng Map<string | number, Transaction[]> để nhóm.
D. Dùng WeakMap<string | number, Transaction[]> để nhóm.
Đáp án đúng: C

33. Một danh sách chứa nhiều object người dùng mới khởi tạo nhưng có cùng userId; Set<User> không bỏ được bản ghi trùng theo ID. Cách nào?
A. Theo dõi Set<userId> rồi giữ bản ghi đầu mỗi ID.
B. Dùng Set<User> vì nó so sánh tất cả field của object.
C. Dùng WeakSet<User> vì nó so sánh thuộc tính userId.
D. Dùng ReadonlyArray<User> để tự loại trùng khi duyệt.
Đáp án đúng: A

34. Một biểu mẫu đọc FormData.get('avatar') và giả định đó luôn là string, khiến lỗi khi người dùng chọn tệp hoặc thiếu giá trị. Cách nào?
A. Ép giá trị FormDataEntryValue thành string trực tiếp.
B. Phân nhánh null, string và File trước khi xử lý.
C. Dùng JSON.parse trên mọi giá trị đọc từ FormData.
D. Dùng NonNullable để runtime loại bỏ file và null.
Đáp án đúng: B

35. Một handler nhận Event từ DOM và cần thao tác value của ô input, nhưng event.target chỉ là EventTarget hoặc null. Cách nào?
A. Ép event.target thành HTMLInputElement mà không kiểm tra.
B. Kiểm tra instanceof HTMLInputElement rồi đọc value.
C. Đổi kiểu Event thành KeyboardEvent để luôn có value.
D. Dùng typeof event.target === 'string' rồi đọc value.
Đáp án đúng: B

36. Một ô nhập tuổi trả về chuỗi và app muốn xác minh đây là số hợp lệ, không chỉ đổi chữ ký TypeScript sang number. Cách nào?
A. Chuyển Number(value) rồi kiểm tra Number.isFinite.
B. Ép value as number rồi truyền vào phép tính số.
C. Khai báo input type='number' nên value luôn là number.
D. Dùng parseInt rồi nhận mọi kết quả mà không kiểm tra.
Đáp án đúng: A

37. Một form submit xử lý bằng async nhưng khi người dùng nhấn Enter trình duyệt vẫn tải lại trang trước khi Promise xong. Cách xử lý nào?
A. Gọi event.stopPropagation sau khi Promise hoàn thành.
B. Thay onSubmit bằng onChange để tắt submit mặc định.
C. Gọi event.preventDefault trong handler trước khi await.
D. Ép event thành CustomEvent để browser không tải lại.
Đáp án đúng: C

38. Một helper debounce phải chạy trong browser lẫn môi trường Node, nhưng kiểu ID của setTimeout không giống nhau. Khai báo nào thích hợp?
A. Dùng number cố định cho timer trên mọi môi trường.
B. Dùng NodeJS.Timeout cố định cho timer trong browser.
C. Dùng Promise<void> để lưu handle từ setTimeout.
D. Dùng ReturnType<typeof setTimeout> cho biến timer.
Đáp án đúng: D

39. Một trang cần lấy tên và số lượng đồng thời, muốn kết quả giữ đúng kiểu tuple của hai Promise và tương ứng thứ tự đầu vào. Cách nào?
A. Dùng Promise.race trên tuple các Promise và destructure.
B. Dùng Promise.all trên tuple các Promise và destructure.
C. Dùng Promise.any trên tuple các Promise và destructure.
D. Dùng Promise.resolve trên tuple rồi destructure trực tiếp.
Đáp án đúng: B

40. Một dashboard cần hiện dữ liệu của các API thành công ngay cả khi một endpoint lỗi, nhưng Promise.all khiến cả nhóm bị reject. Cách nào?
A. Dùng Promise.all rồi bỏ qua reject của từng endpoint.
B. Dùng Promise.allSettled rồi phân nhánh theo status.
C. Dùng Promise.race rồi coi giá trị đầu là toàn bộ kết quả.
D. Dùng Promise.any rồi coi giá trị đầu là mọi thành công.
Đáp án đúng: B

41. Một batch gửi 800 yêu cầu cùng lúc bằng Promise.all làm server trả 429; cần giữ kết quả mỗi phần việc nhưng giới hạn số kết nối đồng thời. Cách nào?
A. Dùng Promise.all một lần và thêm then cho từng request.
B. Dùng Promise.race toàn bộ request để giới hạn tổng số.
C. Dùng hàng đợi worker với số tác vụ đang chạy cố định.
D. Dùng setTimeout(0) cho mọi request để tránh quá tải.
Đáp án đúng: C

42. Một client chấp nhận AbortSignal để người dùng hủy tải dữ liệu, nhưng catch hiện coi hủy như lỗi server. Cách nào?
A. Chỉ kiểm tra signal.aborted sau khi đã parse response.
B. Đổi kiểu trả về thành void để ẩn lỗi hủy trên caller.
C. Dùng Promise.race với timer nhưng không hủy fetch.
D. Truyền signal cho fetch và phân biệt AbortError khi bắt lỗi.
Đáp án đúng: D

43. Một ô tìm kiếm gửi request sau mỗi lần gõ; phản hồi của từ khóa cũ về muộn và ghi đè kết quả mới dù request đều thành công. Giải pháp nào?
A. Dùng Promise.all cho toàn bộ request rồi lấy phần tử đầu.
B. Gắn request ID và chỉ áp dụng phản hồi mới nhất còn hợp lệ.
C. Chỉ ép kiểu kết quả thành readonly để giữ thứ tự thời gian.
D. Đổi fetch sang async function để callback luôn đúng thứ tự.
Đáp án đúng: B

44. Một client API dùng fetch và chỉ bắt lỗi Promise reject, nhưng vẫn thông báo lưu thành công khi backend trả 422. Cách nào?
A. Dùng catch để bắt mọi status 4xx từ Promise fetch.
B. Chỉ kiểm tra response.body có tồn tại sau khi gọi.
C. Kiểm tra response.ok và xử lý nhánh HTTP lỗi riêng.
D. Ép Response thành kiểu Success để tránh báo lỗi giả.
Đáp án đúng: C

45. Một API xóa tài nguyên trả HTTP 204, còn helper dùng chung luôn gọi response.json nên thao tác thành công lại ném SyntaxError. Cách nào?
A. Gọi response.json lần thứ hai nếu lần đầu bị SyntaxError.
B. Nhận diện response không có body trước khi parse JSON.
C. Dùng as JsonResponse để trình duyệt tự tạo body rỗng.
D. Dùng Promise.all bao response.json để bỏ lỗi parsing.
Đáp án đúng: B

46. Một helper getJson<T> trả Promise<T> sau JSON.parse, nhưng client mặc định dữ liệu mạng đã được xác minh theo interface T. Cách nào đúng?
A. Chỉ thêm <T> cho getJson để parser bảo đảm schema.
B. Dùng runtime schema hoặc type guard trước khi trả T.
C. Chỉ dùng satisfies T trên response khi đã chạy xong.
D. Đổi kiểu Promise<T> thành Readonly<T> để xác thực.
Đáp án đúng: B

47. Một API client tạo URL từ userId có thể chứa dấu gạch chéo, dấu hỏi và ký tự Unicode, nhưng dùng phép nối chuỗi trực tiếp. Cách nào đúng?
A. Mã hóa từng path segment bằng encodeURIComponent.
B. Mã hóa toàn bộ URL với encodeURI sau khi nối chuỗi.
C. Dùng JSON.stringify cho userId trước khi nối vào path.
D. Đổi userId thành branded type để tự mã hóa lúc chạy.
Đáp án đúng: A

48. Một client cần gửi nhiều tham số truy vấn có dấu cách và ký tự & mà không làm sai key hoặc value. Cách nào phù hợp?
A. Dùng các chuỗi key=value nối bằng dấu & thủ công.
B. Dùng encodeURI cho từng value rồi nối nguyên ký tự.
C. Dùng JSON.stringify toàn bộ object sau dấu hỏi.
D. Dùng URL và URLSearchParams để tạo query chuẩn.
Đáp án đúng: D

49. Một client tự retry POST tạo hóa đơn sau mất mạng, nhưng server đã tạo hóa đơn lần đầu nên xuất hiện bản ghi trùng. Thiết kế nào phù hợp?
A. Retry mọi POST với delay ngẫu nhiên là luôn an toàn.
B. Đổi Promise POST sang async generator để tránh trùng.
C. Dùng idempotency key và hợp đồng khử trùng lặp phía server.
D. Dùng TypeScript readonly cho body để server nhận một lần.
Đáp án đúng: C

50. Một event bus hỗ trợ sự kiện login với payload User và logout không có payload; cần compiler ngăn gửi nhầm payload theo tên sự kiện. Cách nào?
A. Dùng Record<string, unknown> cho tên và payload mọi sự kiện.
B. Dùng callback có tham số any cho mọi trường hợp phát sự kiện.
C. Dùng union tất cả payload nhưng không liên kết với tên sự kiện.
D. Dùng EventMap và generic key K để tra payload EventMap[K].
Đáp án đúng: D

51. Một widget subscribe vào event bus mỗi lần mount rồi mất khỏi DOM, nhưng listener cũ vẫn giữ callback và kích hoạt nhiều lần. API nào cần bổ sung?
A. Hàm subscribe trả unsubscribe để cleanup khi widget hủy.
B. Hàm subscribe trả Promise<void> và giữ listener mãi.
C. Hàm emit tự xóa toàn bộ listener sau mỗi sự kiện.
D. Hàm callback tự cast sang WeakRef để luôn được dọn.
Đáp án đúng: A

52. Một state reducer xử lý các action theo trường type, nhưng khi thêm action mới compiler không báo thiếu nhánh và UI giữ state cũ. Cách nào?
A. Dùng Record<string, any> để tránh giới hạn loại action.
B. Dùng Partial<Action> để cho phép thiếu trường phân biệt.
C. Dùng discriminated union và kiểm tra never ở nhánh còn lại.
D. Dùng switch chỉ có default trả state để báo thiếu action.
Đáp án đúng: C

53. Một bộ recipes cần chứng minh mã gọi helper sai kiểu bị TypeScript từ chối; test đã gắn comment mong lỗi nhưng compiler lại chấp nhận. Cách nào?
A. Dùng @ts-expect-error và chạy tsc để bắt directive dư.
B. Dùng @ts-ignore và chạy runtime test để xác nhận type error.
C. Dùng as any cho lời gọi rồi kiểm tra output khi chạy.
D. Dùng console.assert để buộc compiler báo sai kiểu.
Đáp án đúng: A

54. Một package recipes compile ổn nhưng hàm formatPrice trả chuỗi sai ở runtime; nhóm muốn kiểm tra cả kiểu và hành vi, không chỉ chạy tsc. Cách nào?
A. Chỉ chạy tsc --noEmit vì nó chạy mọi nhánh ở runtime.
B. Chỉ dùng type alias cho expected result để kiểm tra output.
C. Chỉ dùng satisfies trên hàm để thay thế unit test khi chạy.
D. Kết hợp tsc --noEmit với test thực thi và assertion đầu ra.
Đáp án đúng: D

55. Một thư viện muốn biểu diễn kết quả API thành công có User hoặc thất bại có ApiError và bảo đảm người gọi phải kiểm tra trước khi đọc payload. Kiểu nào?
A. Dùng object có value?: User và error?: ApiError tùy chọn.
B. Dùng Promise<User | ApiError> và đọc mọi field không kiểm tra.
C. Dùng union phân biệt ok: true với ok: false và payload riêng.
D. Dùng Record<string, User | ApiError> với khóa được suy ra.
Đáp án đúng: C

56. Một helper nhận tuple literal readonly và muốn suy ra chính xác từng giá trị mà không buộc caller viết as const mỗi lần, đồng thời không đổi runtime. Cách nào?
A. Dùng readonly parameter để mọi string thành literal tĩnh.
B. Dùng unknown return type để bảo toàn suy luận tuple.
C. Dùng const type parameter khi khai báo generic cho helper.
D. Dùng any type parameter để giữ tên literal sau khi chạy.
Đáp án đúng: C