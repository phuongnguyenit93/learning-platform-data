Trong template cha có thẻ app-user; Angular xác định component tương ứng theo đâu?
A. Khớp phần tử app-user với selector của component.
B. Khớp tên class UserComponent với phần tử trong DOM.
C. Khớp tên file user.ts với đường dẫn trong browser.
D. Khớp token UserComponent với injector của root.
Đáp án đúng: A

Một standalone component dùng pipe riêng trong template; phụ thuộc đó khai báo ở đâu?
A. Trong providers của component sử dụng pipe tùy biến.
B. Trong viewProviders của component sử dụng pipe đó.
C. Trong host binding của component sử dụng pipe đó.
D. Trong imports của component sử dụng pipe tùy biến.
Đáp án đúng: D

Hai vị trí dùng cùng loại CounterComponent; trạng thái cục bộ được phân chia thế nào?
A. Cả hai dùng một instance component qua root injector.
B. Mỗi vị trí dùng một selector độc lập với class khác.
C. Cả hai dùng chung một state của template cha.
D. Mỗi vị trí tạo một instance component với state riêng.
Đáp án đúng: D

Component vừa render bảng vừa gọi API; cách tách trách nhiệm nào phù hợp?
A. Đưa toàn bộ xử lý click vào một root service chung.
B. Đưa HTTP call vào pipe được gọi lúc template render.
C. Đưa truy cập API vào service, giữ UI tại component.
D. Đưa các yêu cầu API vào lớp directive của bảng.
Đáp án đúng: C

Một component dùng templateUrl trỏ tới tệp HTML; cấu hình đó xác định điều gì?
A. Nguồn route được kích hoạt khi component được render.
B. Nguồn template được biên dịch để tạo view của component.
C. Nguồn provider để tạo những service theo nhu cầu.
D. Nguồn input mặc định được cập nhật khi view thay đổi.
Đáp án đúng: B

Một element cần đổi màu khi hover nhưng không cần template riêng; lựa chọn nào phù hợp?
A. Dùng attribute directive để bổ sung hành vi cho element.
B. Dùng component để thay phần tử bằng một host mới.
C. Dùng structural directive để tạo view cho element.
D. Dùng pipe để thay giá trị hiển thị của element.
Đáp án đúng: A

Hai component có class CSS trùng tên và dùng Emulated encapsulation; cơ chế nào thường áp dụng?
A. Angular giới hạn selector CSS theo phạm vi của component.
B. Angular đưa style của cả hai vào scope global chung.
C. Angular bắt buộc tạo Shadow DOM thật cho cả hai.
D. Angular loại các style kế thừa từ cây DOM cha.
Đáp án đúng: A

Component UserCard được dùng ở nhiều trang để hiển thị user khác nhau; luồng dữ liệu nào phù hợp?
A. Đọc private field user trong mọi component cha bằng tên.
B. Nhận user qua input của UserCard từ component cha.
C. Tạo một selector mới cho từng user được sử dụng.
D. Ghi dữ liệu user vào service root trong mọi lần render.
Đáp án đúng: B

Biểu thức {{ user.name }} trong template thường có tác dụng gì?
A. Đăng ký event để sửa thuộc tính name khi người dùng gõ.
B. Khởi tạo một provider tên name trong root injector.
C. Phát một output tên name của component con lên cha.
D. Hiển thị giá trị name dưới dạng nội dung văn bản.
Đáp án đúng: D

Nút Lưu cần vô hiệu khi pending là true; binding nào thể hiện trực tiếp?
A. Dùng (disabled) với biểu thức pending trên button.
B. Dùng [(disabled)] với biểu thức pending trên button.
C. Dùng {{ disabled }} với biểu thức pending trên button.
D. Dùng [disabled] với biểu thức pending trên button.
Đáp án đúng: D

Nút cần gọi submit() khi người dùng nhấp chuột; cơ chế binding nào đúng?
A. Dùng [click] gọi submit() trên phần tử button.
B. Dùng [(click)] gọi submit() trên phần tử button.
C. Dùng (click) gọi submit() trên phần tử button.
D. Dùng [attr.click] gọi submit() trên phần tử button.
Đáp án đúng: C

Một input dùng ngModel và cần đồng bộ cả đọc lẫn ghi với name; cấu hình nào đúng?
A. Dùng [ngModel] và có FormsModule trong phạm vi template.
B. Dùng [(ngModel)] và có FormsModule trong phạm vi template.
C. Dùng (ngModel) và có FormsModule trong phạm vi template.
D. Dùng {{ ngModel }} và có FormsModule trong phạm vi template.
Đáp án đúng: B

Một nút chỉ có icon cần aria-label thay đổi theo trạng thái; mẫu binding nào đúng?
A. Dùng (attr.aria-label) để đặt nhãn truy cập động.
B. Dùng [style.aria-label] để đặt nhãn truy cập động.
C. Dùng [class.aria-label] để đặt nhãn truy cập động.
D. Dùng [attr.aria-label] để đặt nhãn truy cập động.
Đáp án đúng: D

Muốn thêm class selected cho một item khi isSelected là true; cách nào thích hợp?
A. Dùng (class.selected) với biểu thức isSelected.
B. Dùng [class.selected] với biểu thức isSelected.
C. Dùng [style.selected] với biểu thức isSelected.
D. Dùng [(class.selected)] với biểu thức isSelected.
Đáp án đúng: B

Trong template có <input #filterInput>; filterInput thường biểu thị gì?
A. Input signal bắt buộc trên class component đang dùng.
B. Service token được tự tạo trong root injector ứng dụng.
C. Output event được tự đăng ký khi người dùng nhập.
D. Biến tham chiếu cục bộ tới phần tử input trong template.
Đáp án đúng: D

Một panel chỉ xuất hiện khi loggedIn đúng; control flow nào phù hợp?
A. Dùng khối @for với biểu thức điều kiện loggedIn.
B. Dùng khối @empty với biểu thức điều kiện loggedIn.
C. Dùng khối @if với biểu thức điều kiện loggedIn.
D. Dùng khối @let với biểu thức điều kiện loggedIn.
Đáp án đúng: C

Danh sách @for có thể đổi thứ tự item sau khi tìm kiếm; track nên dùng gì?
A. Chỉ số mảng hiện tại vì nó giữ nguyên khi đảo vị trí.
B. Một giá trị ngẫu nhiên mới sinh khi danh sách render.
C. Định danh item ổn định, như item.id, khi danh sách đổi.
D. Thời gian render của từng vòng lặp làm khóa định danh.
Đáp án đúng: C

Một danh sách @for rỗng cần hiện thông báo không có kết quả; nhánh nào dùng được?
A. Dùng @empty bên trong cấu trúc @for của danh sách.
B. Dùng @default bên trong cấu trúc @for của danh sách.
C. Dùng @case bên trong cấu trúc @for của danh sách.
D. Dùng @else bên trong cấu trúc @for của danh sách.
Đáp án đúng: A

Trong template cũ, *ngIf được Angular xử lý theo mô hình nào?
A. Attribute directive chỉnh thuộc tính DOM theo điều kiện.
B. Pure pipe tính lại nội dung string theo điều kiện.
C. Event listener phát output khi điều kiện thay đổi.
D. Structural directive kiểm soát embedded view theo điều kiện.
Đáp án đúng: D

Một pure pipe nhận array nhưng phần tử bị sửa mà reference không đổi; rủi ro nào?
A. Pipe tự lắng nghe mọi phần tử và gọi transform lại.
B. Pipe có thể không chạy lại vì input giữ tham chiếu cũ.
C. Pipe tự clone array mới cho mọi lần change detection.
D. Pipe luôn chuyển mảng thành Observable có subscription.
Đáp án đúng: B

AsyncPipe được dùng với Observable trong template; đặc điểm nào là lợi ích chính?
A. Ghi dữ liệu mới vào localStorage khi có phát giá trị.
B. Quản lý subscription và cập nhật view khi nhận giá trị mới.
C. Chuyển Observable thành Promise và chặn các phát sau.
D. Gửi thay đổi từ template ngược lại service qua output.
Đáp án đúng: B

Một custom pipe formatCurrency cần cài đặt hợp đồng nào để hiển thị dữ liệu?
A. Hàm ngOnInit nhận dữ liệu rồi tạo component mới để hiển thị.
B. Hàm emit nhận dữ liệu rồi phát sự kiện lên component cha.
C. Hàm inject nhận dữ liệu rồi thêm token vào cây provider.
D. Hàm transform nhận dữ liệu rồi trả kết quả được định dạng.
Đáp án đúng: D

Một impure pipe thực hiện lọc dữ liệu nặng trong template; vấn đề nào cần xem xét?
A. Transform chỉ được gọi tại thời điểm component được khởi tạo.
B. Transform được cache mặc định với toàn bộ thay đổi của input.
C. Transform có thể bị gọi thường xuyên khi Angular kiểm tra view.
D. Transform tự chuyển sang worker thread để tránh chặn UI.
Đáp án đúng: C

Component cha muốn chuyển product vào component con; cơ chế nào phù hợp?
A. Dùng input của con với property binding từ template cha.
B. Dùng output của con với property binding từ template cha.
C. Dùng provider của con để đọc field private của cha.
D. Dùng pipe của cha để tạo instance của component con.
Đáp án đúng: A

Một component khai báo price = input<number>(); cách đọc price trong code là gì?
A. Dùng price.value để lấy giá trị của input signal.
B. Dùng price.emit() để lấy giá trị của input signal.
C. Dùng price() để lấy giá trị của input signal hiện tại.
D. Dùng price.subscribe() để lấy giá trị input signal.
Đáp án đúng: C

Một input của component phải được cung cấp khi sử dụng; API nào mô tả điều đó?
A. Dùng output.required<T>() để khai báo input bắt buộc.
B. Dùng input.required<T>() để khai báo input bắt buộc.
C. Dùng computed.required<T>() để khai báo input bắt buộc.
D. Dùng inject.required<T>() để khai báo input bắt buộc.
Đáp án đúng: B

Component con cần báo itemSelected cho cha; cơ chế nào phù hợp với hợp đồng component?
A. Phát output từ con để cha đăng ký và xử lý sự kiện.
B. Sửa trường private trong cha bằng cách truy cập trực tiếp.
C. Đăng ký một root service mới sau mỗi lần click item.
D. Dùng pipe ở cha để bắt một event nội bộ của con.
Đáp án đúng: A

Component con có <ng-content>; nội dung truyền giữa thẻ component của cha đi đâu?
A. Được project vào vị trí ng-content tương ứng trong view con.
B. Được đăng ký thành provider ở injector của component con.
C. Được chép thành trường dữ liệu trên class của component con.
D. Được chuyển thành event output của component con khi render.
Đáp án đúng: A

Một <ng-template> không được dùng bởi cấu trúc tạo view; kết quả thông thường là gì?
A. Nội dung tự hiển thị như element div khi trang mở.
B. Nội dung tự ghi đè view chính của component hiện tại.
C. Nội dung được tự động chuyển thành một service root.
D. Nội dung được giữ dưới dạng template và chưa hiển thị.
Đáp án đúng: D

Muốn nhóm nhiều element mà không tạo wrapper element thật trong DOM; dùng gì?
A. Dùng ng-template vì nó luôn tạo wrapper div khi hiển thị.
B. Dùng ng-content vì nó luôn tạo wrapper div cho nội dung.
C. Dùng ng-container để gom các node theo cấu trúc template.
D. Dùng component vì host element của nó không nằm trong DOM.
Đáp án đúng: C

Một component cần truy cập child được khai báo trực tiếp trong view của nó; query nào phù hợp?
A. Dùng ContentChild để truy vấn child trong view của component.
B. Dùng InjectionToken để truy vấn child trong view của component.
C. Dùng ChangeDetectorRef để truy vấn child trong view component.
D. Dùng ViewChild để truy vấn child trong view của component.
Đáp án đúng: D

Component có ng-content cần tìm directive được project từ component cha; query nào phù hợp?
A. Dùng ViewChild để truy vấn directive trong projected content.
B. Dùng ElementRef để truy vấn directive trong projected content.
C. Dùng Injector để truy vấn directive trong projected content.
D. Dùng ContentChild để truy vấn directive trong projected content.
Đáp án đúng: D

Một input định nghĩa @Input('displayName') trên field name; parent nên binding theo tên nào?
A. Dùng name vì alias chỉ áp dụng trong code TypeScript.
B. Dùng displayName vì đó là alias công khai của input.
C. Dùng componentName vì Angular ánh xạ theo selector.
D. Dùng nameChange vì mọi input đều tạo output cùng tên.
Đáp án đúng: B

Service được khai báo providedIn:'root'; nhiều component inject service nhận gì?
A. Mỗi component có instance mới trên mỗi lần cập nhật view.
B. Mỗi template có root injector độc lập riêng của nó.
C. Một instance dùng chung theo root injector của ứng dụng.
D. Mỗi event được phát làm service tạo một instance mới.
Đáp án đúng: C

Component có providers:[CartService] dù root đã cung cấp nó; kết quả thường là gì?
A. Component có provider cục bộ cho nó và cây bên dưới.
B. Root luôn được ưu tiên và bỏ qua provider trên component.
C. Service tự tạo một instance cho mỗi input binding.
D. Service tạo một instance mới cho mỗi lần chạy method.
Đáp án đúng: A

Root và component cha cùng cung cấp token X; component con inject X sẽ thường dùng gì?
A. Provider gần nhất trong chuỗi phân giải của injector.
B. Provider khai báo sớm nhất trong toàn bộ ứng dụng.
C. Provider của root dù có provider trùng ở component cha.
D. Provider có tên lớp dài nhất trong module hiện hành.
Đáp án đúng: A

Một lớp inject(ApiService) trong field initializer, nhưng callback độc lập cũng gọi inject(); yêu cầu nào quan trọng?
A. inject() phải được gọi trong template của component.
B. inject() phải được gọi khi ngOnDestroy đã thực thi.
C. inject() phải được gọi trong injection context hợp lệ.
D. inject() phải được gọi sau khi màn hình được vẽ xong.
Đáp án đúng: C

Một service cần nhận object cấu hình base URL qua DI; token nào hợp lý?
A. TemplateRef với provider chứa object cấu hình.
B. InjectionToken với provider chứa object cấu hình.
C. ViewContainerRef với provider chứa object cấu hình.
D. ElementRef với provider chứa object cấu hình.
Đáp án đúng: B

Test cần thay ApiService bằng FakeApiService khi khởi tạo component; provider nào phù hợp?
A. Ánh xạ token ApiService với useValue: FakeApiService class.
B. Ánh xạ token ApiService với selector: FakeApiService.
C. Ánh xạ token ApiService với useClass: FakeApiService.
D. Ánh xạ token ApiService với imports: FakeApiService.
Đáp án đúng: C

Nhiều feature cùng cung cấp bộ xử lý cho một token chung; lựa chọn nào phù hợp?
A. Dùng multi provider để inject tập các bộ xử lý dạng mảng.
B. Dùng provider sau cùng để bỏ toàn bộ provider trước đó.
C. Dùng một selector mới cho mỗi feature của cùng token.
D. Dùng viewProviders để biến token thành một event output.
Đáp án đúng: A

Hai service inject lẫn nhau và ứng dụng lỗi lúc tạo DI; nguyên nhân đáng kiểm tra là gì?
A. Phụ thuộc vòng trong đồ thị dependency của service.
B. Quan hệ projection giữa component cha và component con.
C. Các property binding đang dùng tên event giống nhau.
D. Các pipe có tên giống nhau trong hai template khác.
Đáp án đúng: A

Khi một @Input thông thường thay đổi, hook nào cung cấp SimpleChanges?
A. ngAfterViewInit theo dõi thay đổi input qua SimpleChanges.
B. ngOnDestroy theo dõi thay đổi input qua SimpleChanges.
C. ngAfterContentChecked nhận thay đổi qua SimpleChanges.
D. ngOnChanges theo dõi thay đổi input qua SimpleChanges.
Đáp án đúng: D

Cần khởi tạo logic sau khi Angular gán các input ban đầu; hook nào thường phù hợp?
A. ngOnDestroy chạy sau khi các input ban đầu được thiết lập.
B. ngOnInit chạy sau khi các input ban đầu được thiết lập.
C. ngAfterViewChecked chạy trước khi các input được thiết lập.
D. constructor chạy sau khi mọi view query đều sẵn sàng.
Đáp án đúng: B

Component muốn dùng ViewChild sau khi view được khởi tạo lần đầu; hook nào phù hợp?
A. ngOnDestroy khi view đã sẵn sàng cho thao tác liên quan.
B. ngOnChanges trước khi template được Angular khởi tạo.
C. ngAfterViewInit khi view đã sẵn sàng cho thao tác liên quan.
D. ngDoCheck trước khi các phần tử view được biên dịch.
Đáp án đúng: C

Component gắn window listener thủ công và mở timer; khi bị hủy cần làm gì?
A. Giữ listener và timer để dùng lại trong component tiếp theo.
B. Chỉ xóa node DOM và để callback tiếp tục hoạt động.
C. Gỡ listener và dừng timer bằng cleanup của component.
D. Đổi tên biến timer để Angular tự dừng mọi callback.
Đáp án đúng: C

Component OnPush nhận array rồi cha sửa phần tử mà giữ reference; rủi ro nào?
A. Con luôn được kiểm tra vì mỗi phần tử đều phát output.
B. Con có thể không được kiểm tra vì tham chiếu input không đổi.
C. OnPush tự tạo array mới khi có nội dung được sửa.
D. OnPush tự chuyển array sang Observable qua injector.
Đáp án đúng: B

Writable signal count cần tăng một dựa trên giá trị cũ; API nào đúng mục tiêu?
A. Dùng count.emit(v => v + 1) để cập nhật signal.
B. Dùng count.subscribe(v => v + 1) để cập nhật.
C. Dùng count.update(v => v + 1) để cập nhật signal.
D. Dùng count.transform(v => v + 1) để cập nhật.
Đáp án đúng: C

Tổng tiền chỉ suy ra từ hai signal price và quantity; cách mô hình phù hợp?
A. Dùng output để lưu tổng như sự kiện từ template con.
B. Dùng computed để suy ra tổng từ hai signal đang có.
C. Dùng TemplateRef để tạo state tổng trong injector.
D. Dùng InjectionToken để tạo state tổng trong DOM.
Đáp án đúng: B

Một effect dùng chỉ để sao chép tổng tiền sang signal khác; cải tiến nên cân nhắc?
A. Dùng computed thay effect cho phép tính giá trị dẫn xuất.
B. Dùng output thay effect cho mọi phép tính trên signal.
C. Dùng pipe impure thay effect để luôn cập nhật giá trị.
D. Dùng ngDoCheck thay effect để ghi vào signal thứ hai.
Đáp án đúng: A

Observable được subscribe trong component nhưng chưa có cleanup; giải pháp phù hợp?
A. Gắn subscription vào DestroyRef hoặc takeUntilDestroyed.
B. Đưa subscription vào root để tránh bị hủy khi chuyển trang.
C. Gọi ngAfterViewChecked để thêm một subscription mới.
D. Dùng OnPush để tự động unsubscribe tất cả streams.
Đáp án đúng: A

Trong TestBed, sau createComponent, trước khi assert text trên DOM cần làm gì?
A. Gọi fixture.destroy() để cập nhật template ban đầu.
B. Gọi TestBed.resetTestingModule() để cập nhật template.
C. Gọi fixture.detectChanges() để cập nhật template ban đầu.
D. Gọi component.ngOnDestroy() để cập nhật template.
Đáp án đúng: C

Một bài test cần đổi input title theo cơ chế Angular và kiểm tra lifecycle; dùng gì?
A. Dùng fixture.destroy rồi thay giá trị trực tiếp trên host.
B. Dùng fixture.componentRef.setInput rồi detectChanges.
C. Gọi ngOnChanges thủ công và bỏ gán input qua Angular.
D. Đổi selector của component trong TestBed để thay title.
Đáp án đúng: B

Test cần xác nhận click trên nút thay đổi count trong view; cách nào phù hợp?
A. Gọi constructor thay cho phát click rồi đọc DOM.
B. Chỉ đổi provider gốc và coi đó là một lần click.
C. Chỉ sửa HTML tĩnh và kiểm tra text có đổi hay không.
D. Phát sự kiện click trên DOM rồi kiểm tra state và view.
Đáp án đúng: D

Component inject PriceService; muốn kiểm soát kết quả service trong unit test cần làm gì?
A. Cung cấp fake hoặc spy PriceService qua TestBed providers.
B. Dùng ng-content thay cho PriceService trong component.
C. Sửa selector PriceService để trỏ tới component hiện tại.
D. Gọi ngAfterViewInit để bỏ qua các provider của service.
Đáp án đúng: A

Component cập nhật UI sau Promise; khi assert DOM trong test cần làm gì?
A. Đọc DOM trước khi Promise được xử lý rồi xác nhận.
B. Đợi tác vụ ổn định rồi gọi detectChanges khi cần.
C. Hủy component ngay khi Promise bắt đầu được thực thi.
D. Đổi tên Promise thành input để Angular tự kết thúc.
Đáp án đúng: B
