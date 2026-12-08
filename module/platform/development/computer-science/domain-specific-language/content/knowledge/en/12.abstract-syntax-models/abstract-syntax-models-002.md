# Classes and Attributes

In Domain-Specific Language (DSL) design, an abstract model describes the concepts that a DSL program can represent and how those concepts connect to one another. Two foundational building blocks of this model are **classes** and **attributes**. A class defines a kind of concept or structure; an attribute describes the characteristic data of an element belonging to that class.

For example, a DSL for describing order-processing workflows might have a `DonHang` class with attributes `maDon`, `ngayTao`, and `tongTien`. Each concrete order is an object or model element belonging to the `DonHang` class. Another class such as `DongHang` might have attributes `soLuong` and `donGia`.

Classes and attributes turn domain concepts into a typed, named, rule-governed data structure. They also form the basis for building Abstract Syntax Trees (ASTs), semantic checking, code generation, model visualization, and DSL editor support. If classes or attributes are poorly designed, a DSL program may still parse successfully yet represent the wrong domain meaning.

## 1. Classes in the Abstract Model

A **class** is a general description for a group of elements sharing the same kinds of characteristics and structure. A class specifies which attributes an element of that type has, which elements it can link to, and which constraints it must satisfy.

In the abstract model of a DSL, a class typically represents a domain concept or a language construct. For example:

- `DonHang` represents an order in a commerce domain.
- `QuyTacGia` represents a pricing rule.
- `DieuKien` represents a condition in a DSL program.
- `PhepSoSanh` represents a comparison expression in the AST.
- `TaiNguyen` represents a resource declared in an infrastructure DSL.

A class is not a specific order. It is the blueprint describing the structure that concrete orders must follow.

### 1.1. Classes and Objects

An **object** is a concrete element created according to a class definition. If `DonHang` is a class, `DH102` can be an object belonging to that class.

| Concept | Example | Role |
|---|---|---|
| Class | `DonHang` | Defines the kind of element |
| Object | Order with code `DH102` | A concrete element of the class |
| Attribute | `tongTien` | Characteristic declared by the class |
| Attribute value | `650000 VND` | Concrete value on a specific object |

This can be visualized as:

```text
Class DonHang
  - maDon: String
  - ngayTao: DateTime
  - tongTien: Money

Object DH102 : DonHang
  - maDon = "DH102"
  - ngayTao = 2026-11-15T09:00:00
  - tongTien = 650000 VND
```

The class defines the structure; the object supplies values for that structure. A class can have many objects, and multiple objects of the same class share the same set of attributes while holding different values.

### 1.2. Classes in the Domain Model and Classes in the AST

In a DSL project, the word "class" can be used at two different layers:

| Layer | What the class represents | Example |
|---|---|---|
| Domain model | Business or technical concepts | `DonHang`, `KhachHang`, `TuyenGiao` |
| Abstract syntax model | Structure of the DSL program | `PolicyDeclaration`, `BinaryExpression`, `AttributeAccess` |

The two layers may be related, but they do not necessarily coincide. An AST class such as `PolicyDeclaration` may hold a reference to a domain object `DonHang`, or merely hold a name and expression to be linked later. Not every class in parser code should be treated as a domain class.

For example, the DSL statement:

```text
don_hang DH102 {
    tong_tien = 650000 VND
}
```

may be represented by the parser using AST classes `EntityDeclaration` and `PropertyAssignment`. After semantic checking, those elements can be mapped into a domain object `DonHang` with the value `tongTien`.

## 2. Role of Classes in a DSL

Classes help organize the abstract model into meaningful element kinds. Each class is a concept with a boundary, a name, and a responsibility.

### 2.1. Representing Domain Concepts

When domain experts talk about orders, customers, payments, and packages as distinct objects, the model can create corresponding classes. This preserves the categorization familiar to users.

Not every noun needs to become a class. A word may simply be an attribute, a value, a role, or a state. For example, `trangThai` is usually an attribute of `DonHang`, while `DaThanhToan` may be a value of the enumeration `TrangThaiDonHang`.

### 2.2. Representing Program Structure

For textual DSLs, classes also represent syntactic constructs after parsing. For example:

- `LiteralExpression` represents a constant value.
- `VariableReference` represents a variable reference.
- `BinaryExpression` represents an expression with a binary operator.
- `IfStatement` represents a conditional statement.
- `ResourceDeclaration` represents a resource declaration.

These classes form the AST. A compiler or validator can traverse the AST by class type to check or transform it.

### 2.3. Defining Boundaries and Validity

A class defines the kind of data an element can carry. If `KhoiLuong` is a quantity type, the `KienHang` class can have an attribute `khoiLuong: KhoiLuong`. A date-time value should not be assigned to this attribute.

A class can also carry constraints such as required attributes, minimum element counts, value ranges, or valid relationships with other classes.

## 3. What Is an Attribute?

An **attribute** is a named characteristic declared within a class. Each attribute can have a data type, a default value, requiredness, multiplicity limits, and other constraints.

For example, the `KienHang` class might declare:

```text
class KienHang {
    maKien: String
    khoiLuong: Weight
    chieuDai: Length
    daDongGoi: Boolean
}
```

`maKien`, `khoiLuong`, `chieuDai`, and `daDongGoi` are attributes. They indicate what code a package has, how much it weighs, how long it is, and whether it has been packed.

### 3.1. Attribute Names

Attribute names should reflect domain meaning, be concise, and be consistent. For example, `ngayTao`, `tongTien`, and `trangThai` are usually easier to understand than storage-dependent names like `col_03` or `field_x`.

A naming convention needs to answer:

- Use Vietnamese, English, or a combination?
- Use camelCase, snake_case, or another rule?
- Is it case-sensitive?
- Can names contain Vietnamese diacritics or Unicode characters?
- Can reserved keywords be used as attribute names?
- Are aliases or legacy names allowed during model migration?

Attribute names in the internal model do not have to match the exact spelling in the DSL. A parser can map `tong_tien` in source code to the internal attribute `totalAmount`. However, the mapping must be stable and traceable so errors can be reported at the exact source location.

### 3.2. Attribute Values

An attribute value is the concrete data attached to an object. For example, `tongTien` has type `Money`, while its value on a specific order is `650000 VND`.

An attribute can:

- Have a value as soon as the object is created.
- Be supplied in the DSL program.
- Be derived from other attributes or relationships.
- Be loaded from host application data.
- Have no value yet or be inapplicable in a certain state.

The specification must clearly state which attributes are allowed to be missing and how to distinguish an unknown value from a default value.

### 3.3. Data Attributes and References

In many models, it is necessary to distinguish an attribute holding a simple value from a reference to another object.

For example:

```text
class DonHang {
    maDon: String                 // data attribute
    tongTien: Money               // data attribute
    khachHang: KhachHang          // reference to another object
}
```

In some modeling technologies, `maDon` and `tongTien` are treated as data attributes (`EAttribute`), while `khachHang` is a reference (`EReference`). In UML, the third member is usually represented as an association or a property whose type is another class. Specific naming and mechanisms depend on the metamodel.

## 4. Data Types of Attributes

A data type determines the kind of values an attribute accepts and the operations that can be applied to them.

### 4.1. Primitive Data Types

Common basic types include:

| Type | Example value | Purpose |
|---|---|---|
| `String` | `"DH102"` | Codes, names, and text |
| `Integer` | `12` | Whole numbers |
| `Decimal` | `19.95` | Decimal numbers |
| `Boolean` | `true`, `false` | Truth values |
| `Date` | `2026-11-15` | Calendar date |
| `DateTime` | `2026-11-15T09:00:00Z` | Point in time |
| `Duration` | `30 min` | Time span |
| `Binary` | Byte data | Binary content |

Not every DSL needs all of these types. Include types in the model only when they are meaningful for the domain or language structure.

### 4.2. Domain-Specific Types

Domain types represent quantities or concepts with their own rules, for example:

- `Money`: monetary amount accompanied by a currency code.
- `Distance`: distance accompanied by a unit.
- `Weight`: weight/mass.
- `Percentage`: percentage rate.
- `EmailAddress`: normalized or validated email address.
- `OrderId`: order identifier.
- `GeoPoint`: geographic coordinates.

Domain types help prevent misassigning data simply because values happen to be stored as strings or numbers. For example, `OrderId` and `CustomerId` may both be textual, yet they represent two different kinds of identifiers.

### 4.3. Enumeration Types

An enumeration (`enum`) defines a finite, named set of values.

```text
enum TrangThaiDonHang {
    MOI_TAO
    DA_XAC_NHAN
    DANG_GIAO
    DA_GIAO
    DA_HUY
}

class DonHang {
    trangThai: TrangThaiDonHang
}
```

Enums are well suited for attributes with fixed choices such as status, delivery type, or priority level. If the list of values changes frequently or is user-configured, a referenced object model may be needed instead of a fixed enum.

### 4.4. Composite Types and User-Defined Data Types

A class can contain an attribute whose type is another class or a composite type. For example, `DiaChi` may consist of `soNha`, `duong`, `quan`, and `maBuuChinh`. If an address is used as a value without its own identity, the model can treat it as a value object or composite datatype.

Do not create a class for every group of fields merely to bundle data. Check whether that group has an independent identity, lifecycle, relationships, and rules.

## 5. Required, Optional, and Multi-Valued Attributes

Beyond its type, an attribute also has bounds on how many values it can hold.

### 5.1. Required Attributes

A required attribute must have a value in every valid object or during a specific stage of its lifecycle.

For example, `maDon` may be required when creating an order. `ngayGiao` might not yet be required when an order is newly created, but must be present when its status transitions to `DA_GIAO`.

This shows that requiredness can depend on state or conditions, rather than being just a simple flag on the class.

### 5.2. Optional Attributes

An optional attribute may have no value. For example, `ghiChu` may be left blank; `maVanDon` appears only after the order has been handed over to a carrier.

In a model, an optional attribute can be represented using an optional type, an allowed null value, or a lower multiplicity bound of 0. It is necessary to specify how to distinguish:

- An attribute that was not provided.
- An attribute that was provided with an empty value.
- An attribute that is not applicable.
- An attribute that cannot be determined yet.

These states can carry different business meanings.

### 5.3. Multiplicity

Multiplicity specifies the number of values or elements an attribute or reference can have.

| Multiplicity | Meaning | Example |
|---|---|---|
| `1` | Exactly one | `maDon` |
| `0..1` | Zero or one | `ghiChu` |
| `0..*` | Zero or more | `nhan` |
| `1..*` | At least one | `dongHang` |
| `2..5` | Two to five | `nguoiPheDuyet` in a specific workflow |

Example:

```text
class DonHang {
    maDon: String [1]
    ghiChu: String [0..1]
    dongHang: DongHang [1..*]
    nhan: String [0..*]
}
```

The notation in this example is illustrative. UML, Ecore, or other modeling DSLs may use their own syntax to represent multiplicity.

### 5.4. Attribute Multiplicity vs. Relationship Multiplicity

A multi-valued attribute and a one-to-many relationship may look similar, but they do not necessarily carry the same meaning.

For example, `nhan: String [0..*]` is a list of strings. `dongHang: DongHang [1..*]` consists of multiple elements of class `DongHang`, which is a relationship between objects. In a metamodel, relationships often need additional information such as containment, ordering, uniqueness, and lifecycle.

## 6. Default Values and Attribute Initialization

A default value is the value used when an attribute is not provided in a manner permitted by the model.

Example:

```text
class CauHinhGiaoHang {
    choPhepGiaoCuoiTuan: Boolean = false
    soLanThuLai: Integer = 3
    donViTien: Currency = VND
}
```

Default values keep DSL programs concise and ensure consistent behavior. However, default values must be distinguished from required values and system-derived values.

### 6.1. When Should a Default Exist?

A default value is appropriate when:

- There is a standard value accepted by the domain community.
- The value does not unexpectedly alter meaning depending on context.
- Users can predict the outcome when omitting the attribute.
- The default value can be documented and versioned.

Avoid setting defaults arbitrarily for high-impact attributes such as fee rates, access permissions, or legal deadlines if the domain has not confirmed them.

### 6.2. When Defaults Are Applied

Defaults may be applied during parsing, when creating model objects, during semantic checking, or at runtime execution. A clear point in time should be chosen so two components do not apply different values.

If a default depends on environment, tenant, or time, it should be provided through configuration or a domain service rather than embedded into a static metamodel.

## 7. Derived and Computed Attributes

Some attributes are not entered directly by users, but are computed from other attributes.

Example:

```text
class DongHang {
    soLuong: Integer
    donGia: Money
    thanhTien: Money derived = soLuong * donGia
}
```

`thanhTien` is a derived attribute computed from `soLuong` and `donGia`.

### 7.1. Stored vs. Derived Attributes

| Kind | Characteristics | Example |
|---|---|---|
| Stored attribute | Has a value entered or loaded from data | `soLuong`, `donGia` |
| Derived attribute | Computed from other attributes or relationships | `thanhTien` |
| Inferred attribute | Determined by rules or queries | `duDieuKienMienPhi` |

### 7.2. Synchronization and Consistency

If a derived attribute is persisted for optimization, a mechanism is needed to update it when source data changes. Otherwise, the value may become stale.

For purely computed attributes, they can be recalculated on access. However, computation cost and the possibility of source data changing during evaluation must be considered.

### 7.3. Circular Dependencies

Derived attributes should not depend on each other circularly without a clear resolution mechanism.

For example, `tongTien` depending on `thanhTien` while `thanhTien` depends on `tongTien` creates a calculation cycle. A validator can detect cycles in the dependency graph and report an error.

## 8. Attributes and Relationships Between Classes

Classes frequently link to other classes. It is important to distinguish a simple value stored in an attribute from a reference relationship to an object.

### 8.1. Data Attributes

A data attribute has a primitive or value type such as `String`, `Integer`, `Money`, or `DateTime`. It stores data directly on the object.

### 8.2. References to Other Classes

A reference represents a relationship between objects. For example, an order belongs to a customer:

```text
class DonHang {
    maDon: String
    khachHang: KhachHang [1]
}

class KhachHang {
    maKhachHang: String
    ten: String
}
```

`khachHang` is not merely a string containing a customer's name; it is a reference to a `KhachHang` object. This allows the model to access customer attributes and validate relationship consistency.

### 8.3. Association

In UML, an association describes a structural relationship between classes. An association can have a name, roles at each end, multiplicities, and navigability.

For example, a `DonHang` has one `KhachHang`, while a `KhachHang` can have many `DonHang` instances:

```mermaid
classDiagram
    class KhachHang {
        +String maKhachHang
        +String ten
    }
    class DonHang {
        +String maDon
        +DateTime ngayTao
    }
    KhachHang "1" --> "0..*" DonHang : dat
```

The diagram shows that each order is associated with one customer, while a customer can have zero or more orders. If the domain allows an order without a customer attached in a special state, the multiplicity must accurately reflect that rule.

### 8.4. Composition and Containment

Composition represents a whole-part relationship with dependent lifecycles. For example, `DonHang` contains `DongHang` items; when the order is deleted from the model, its line items typically cease to exist independently in that model.

In an AST, containment is commonly used to represent the syntax tree: an `IfStatement` contains a condition, a true branch block, and a false branch block. Each child node belongs to a single position in the tree.

Not every one-to-many relationship is composition. A `KhachHang` has many `DonHang` instances, yet orders have their own business lifecycle and should not be treated as data deleted together with the customer in the sense of composition.

### 8.5. Unidirectional and Bidirectional Relationships

A unidirectional relationship allows navigation from only one end, such as `DonHang.khachHang`. A bidirectional relationship allows reverse navigation from `KhachHang.donHangs`.

Bidirectional relationships are convenient for querying, but both ends must be kept synchronized. Updating one end without updating the other can leave the model inconsistent. Bidirectional relationships should only be created when domain operations genuinely require them.

## 9. Abstract Classes, Concrete Classes, and Inheritance

A model may contain general classes and specialized classes.

### 9.1. Concrete Classes

Concrete classes can be used to instantiate objects. Examples include `DonHang`, `KhachHang`, or `KienHang`.

### 9.2. Abstract Classes

An abstract class describes shared characteristics but is not instantiated directly. For example:

```text
abstract class DoiTuongCoDinhDanh {
    id: String [1]
}

class DonHang extends DoiTuongCoDinhDanh {
    tongTien: Money
}

class KhachHang extends DoiTuongCoDinhDanh {
    ten: String
}
```

`DoiTuongCoDinhDanh` gathers the shared `id` attribute. `DonHang` and `KhachHang` inherit that attribute while adding their own data.

### 9.3. Inheritance

Inheritance allows a subclass to receive attributes and relationships from a parent class. It is appropriate when the subclass is genuinely a specialized form of the parent class and adheres to a shared contract.

For example, `ChuyenKhoan` and `TienMat` can be two forms of `PhuongThucThanhToan` if they share a common set of attributes and behaviors.

Do not use inheritance just to avoid repeating a few attributes. If two concepts only happen to share fields while having different lifecycles or semantics, use a value object, composition, or an interface instead.

### 9.4. Single and Multiple Inheritance

Single inheritance allows a class to have at most one direct parent class. Multiple inheritance allows multiple parent classes. Multiple inheritance can cause conflicts if parent classes define attributes with the same name or conflicting rules.

A metamodel may restrict inheritance to single inheritance for simplicity. If capabilities need to be shared without creating a classification hierarchy, interfaces or traits may be more suitable.

### 9.5. Inheritance and Polymorphism

Polymorphism allows multiple subclasses to be handled through a common parent type or interface. For example, a list of `PhuongThucThanhToan` can contain both `TienMat` and `ChuyenKhoan`.

In a DSL, polymorphism makes it possible to define a common rule for multiple element types. However, it is necessary to specify how attributes or operations matching the concrete class are selected at runtime.

## 10. Classes and Attributes in an AST

For textual DSLs, a parser typically produces an AST. The AST is the abstract model of the program, in which classes represent node kinds and attributes hold necessary information.

### 10.1. AST Example for an Expression

Consider the expression:

```text
tong_tien >= 500000 VND
```

The AST can be modeled as follows:

```text
abstract class Expression

class BinaryExpression extends Expression {
    left: Expression
    operator: ComparisonOperator
    right: Expression
}

class VariableReference extends Expression {
    name: String
}

class MoneyLiteral extends Expression {
    amount: Decimal
    currency: CurrencyCode
}
```

The corresponding AST object could be:

```text
BinaryExpression
  left = VariableReference(name = "tong_tien")
  operator = GREATER_OR_EQUAL
  right = MoneyLiteral(amount = 500000, currency = VND)
```

`BinaryExpression` has two references `left` and `right` to expression nodes, along with an `operator` attribute. `VariableReference` stores the variable name. `MoneyLiteral` stores the monetary amount and currency code.

### 10.2. Source Location Attributes

AST nodes often need to retain source locations such as line numbers, columns, or character offsets in the DSL file. This information can be modeled via shared attributes or a `SourceSpan` object.

For example, when the type of `tong_tien` does not match the comparison, the compiler can point the error directly to the expression the user wrote.

Source location information serves development tooling rather than domain semantics. It can be separated as metadata so business data is not mixed with editing information.

### 10.3. The AST Need Not Preserve Concrete Syntax Verbatim

Two different ways of writing can produce the same AST structure if they express the same meaning. For example, if a DSL allows both `a AND b` and `AND(a, b)`, both can produce the same `LogicalExpression`.

Conversely, details needed by a formatter or refactoring tool—such as parentheses, comments, and whitespace—may need to be retained in a concrete syntax tree (CST) or token stream, and do not necessarily belong in a pure AST.

## 11. Class Models and Metamodels

A **metamodel** is a model describing the structure of another kind of model. In a DSL, the metamodel typically defines the classes, attributes, relationships, and constraints that valid DSL models must follow.

For example, the metamodel of a policy DSL might define:

```text
class Policy {
    name: String [1]
    rules: Rule [0..*]
}

abstract class Rule {
    id: String [1]
}

class ThresholdRule extends Rule {
    field: AttributeReference [1]
    operator: ComparisonOperator [1]
    threshold: Value [1]
}
```

A concrete policy model is an instance of this metamodel. It is important to distinguish:

- **Metamodel:** Defines `Policy`, `Rule`, `ThresholdRule`, and their attributes.
- **Model:** A concrete policy with a name and a list of rules.
- **Runtime data:** Order or customer data on which the policy is evaluated.

### 11.1. Meta-Level and Model-Level

The layers can be pictured as:

```text
Metamodel
  defines classes and relationships
       |
       v
Model
  creates objects conforming to the metamodel
       |
       v
Runtime data / Execution
  supplies data and executes the model
```

A `Policy` class belongs to the metamodel; an object `giao_hang_tieu_chuan` belongs to the model; an order `DH102` is data passed in when evaluating the policy. In some architectures, runtime data is also a model conforming to its own metamodel, so it is important to state clearly which layer is being discussed.

### 11.2. A Metamodel Is Not a Database Schema

A metamodel describes concepts and model structure. A database schema describes how data is stored. They can be mapped to each other, but they do not have to be identical.

For example, a `DonHang` class might be stored across multiple tables; a composite attribute `DiaChi` might be stored in the same table or in a separate table. Metamodel design should start from domain semantics and language needs, and storage mapping should be decided afterward.

## 12. Constraints on Classes and Attributes

Declaring classes and attributes only defines the structure. A valid model must also comply with constraints.

### 12.1. Type Constraints

Values assigned to an attribute must be compatible with the declared type. For example, `tongTien: Money` should not accept an arbitrary string without conversion rules.

### 12.2. Requiredness and Multiplicity Constraints

If `maDon` has multiplicity `1`, every valid `DonHang` object must have exactly one code. If `dongHang` has multiplicity `1..*`, an order must have at least one line item.

### 12.3. Value-Domain Constraints

An attribute can have value bounds:

```text
class KienHang {
    khoiLuong: Weight [1]
        where khoiLuong > 0 kg
}
```

This example illustrates that weight must be positive. The `where` syntax is not a mandatory standard; the exact representation depends on the modeling language.

### 12.4. Uniqueness Constraints

An attribute may need to be unique within a class or a set of objects. For example, `maDon` must not be duplicated across orders in the same system.

Uniqueness constraints may need to be checked across the entire model or data store, not just on a single object in isolation.

### 12.5. Cross-Attribute Constraints

A rule may involve multiple attributes:

```text
class KhoangThoiGian {
    batDau: DateTime [1]
    ketThuc: DateTime [1]

    invariant ketThuc > batDau
}
```

The constraint `ketThuc > batDau` is only valid when both attributes have values and share the same time reference.

### 12.6. State-Dependent Constraints

An attribute may be required in one state yet optional in another. For example, `maVanDon` is only required when the order is in status `DANG_GIAO` or `DA_GIAO`.

Such rules typically belong to validation or domain semantics rather than static attribute multiplicity alone.

## 13. Static Attributes, Object Attributes, and Metadata

Some models need to distinguish data belonging to individual objects from data shared across an entire class.

### 13.1. Object Attributes

Each object has its own value. For example, `maDon` or `tongTien` of each individual order.

### 13.2. Class or Static Attributes

Static attributes belong to the class and are shared among objects, such as a constant or shared configuration. In domain models, this kind of data must be used carefully because global configuration can depend on tenant or environment.

### 13.3. Metadata

Metadata describes the class, attribute, or model itself rather than business data. For example:

- Display labels in an editor.
- Help descriptions.
- Attribute display order.
- UI grouping.
- Display units.
- Hidden or read-only rules in an editing mode.

Metadata can be attached using annotations, tags, or a separate model. UI metadata should be separated from core semantics so interface changes do not alter the meaning of DSL programs.

## 14. Classes and Attributes in UML and Ecore

UML and Ecore are two common modeling approaches in the model engineering ecosystem.

### 14.1. UML Class Diagrams

A UML class diagram represents classes, attributes, methods, and relationships. A class is typically drawn as a rectangle with compartments for name, attributes, and operations.

Example:

```text
+------------------------------+
| DonHang                      |
+------------------------------+
| - maDon: String              |
| - ngayTao: DateTime          |
| - tongTien: Money            |
+------------------------------+
| + tinhTongTien(): Money      |
+------------------------------+
```

In UML, `-` usually denotes private and `+` denotes public. A DSL does not necessarily have to use object-oriented visibility levels; visibility should only be included in the metamodel if it has meaning for users or tools.

### 14.2. Ecore

Ecore is the core metamodel of the Eclipse Modeling Framework (EMF). In Ecore:

- `EClass` describes a model class.
- `EAttribute` describes a typed data attribute.
- `EReference` describes a reference between objects.
- `EDataType` describes a data type.
- `EEnum` describes an enumeration type.
- `EPackage` groups model elements under a namespace.

Conceptual example: `DonHang` is an `EClass`; `maDon: EString` and `tongTien: EDecimal` are `EAttribute`s; `khachHang: KhachHang` is an `EReference` to another class.

Ecore also supports multiplicity, containment, uniqueness, ordering, and metadata. These capabilities are useful when building model editors, validators, or code generators from a metamodel.

### 14.3. When to Use UML or Ecore?

UML is well suited for design discussions and describing structure at a conceptual level. Ecore provides a machine-readable model that can be used directly in EMF to generate Java classes, parsers, or editors with matching tools.

A DSL does not have to use UML or Ecore. A metamodel can be defined using schemas, Java classes, data types in a host language, or a custom format. What matters is that the model has a clear contract and can be validated.

## 15. Mapping Classes and Attributes from a Textual DSL

Textual DSLs usually include a mapping step from concrete syntax to the abstract model.

### 15.1. Declaration Example

Suppose a user writes:

```text
don_hang DH102 {
    ngay_tao = 2026-11-15
    tong_tien = 650000 VND
    trang_thai = DA_XAC_NHAN
}
```

The parser may produce an AST with a declaration node, an identifier name, and attribute assignments. The semantic step locates the `DonHang` class, verifies allowed attributes, and converts values to their corresponding types.

### 15.2. Name Mapping

Names in the DSL may differ from names in the metamodel:

| Name in DSL | Model attribute | Type |
|---|---|---|
| `ngay_tao` | `DonHang.createdAt` | `Date` |
| `tong_tien` | `DonHang.totalAmount` | `Money` |
| `trang_thai` | `DonHang.status` | `TrangThaiDonHang` |

The mapping must be explicitly defined so the parser, validator, serializer, and editor share a single interpretation.

### 15.3. Checking Unknown Attributes

If a user writes `tong_tienn` by mistake, the validator should report a nonexistent attribute and optionally suggest `tong_tien`. Unknown attributes should not be created implicitly unless the DSL is explicitly designed to be open-ended.

### 15.4. Values and Type Conversion

The parser may recognize `650000 VND` as a currency literal. The validator checks the `Money` attribute type, supported currency codes, and precision rules. Conversion must preserve the unit rather than storing only the number `650000`.

## 16. Classes and Attributes in Embedded and Standalone DSLs

Classes and attributes can be defined or implemented differently depending on how the DSL is realized.

### 16.1. Standalone DSLs

A standalone DSL has its own metamodel. A parser reads text and creates AST or model objects according to defined classes. The development team controls names, types, multiplicities, and relationships.

### 16.2. Embedded DSLs

An embedded DSL uses the classes and properties of a host language or library. For example, a Java DSL might use an object model consisting of `Policy`, `Rule`, `Condition`, and `AttributeReference`, constructed via a fluent API.

The host language supplies the class and type system, yet the team must still define domain semantics and how those objects represent a DSL program.

### 16.3. Source-Code Classes Are Not Automatically a Metamodel

A Java class becomes part of the metamodel only when it is used and published as part of the model contract. Utility classes, data-transfer DTOs, or service classes are not necessarily concepts in the abstract model.

Separating the metamodel from implementation classes prevents framework or storage changes from altering language structure.

## 17. Process for Designing Classes and Attributes

Classes and attributes can be designed using the following process:

1. **Identify concepts:** find the objects and structures users need to represent in the domain.
2. **Define class responsibilities:** each class needs a clear definition, boundary, and role.
3. **List attributes:** record the data characteristics users need to read, declare, or validate.
4. **Choose data types:** use primitive types, enums, datatypes, or domain-specific types.
5. **Define multiplicity:** specify requiredness, optionality, and value counts.
6. **Define defaults:** set default values only when justified by the domain.
7. **Model relationships:** distinguish data attributes, references, and composition.
8. **Review inheritance:** create parent classes only when genuine shared concepts exist.
9. **Define constraints:** add value bounds, uniqueness, and invariants.
10. **Map DSL syntax:** specify how classes and attributes appear in programs.
11. **Validate with examples:** use sample models and edge cases to verify the structure.
12. **Document:** record definitions, types, multiplicities, relationships, and versions.

This process can be iterated when a concept turns out to be too broadly combined or an attribute is actually an independent class.

## 18. Common Mistakes

### 18.1. Creating a Class for Every Noun

Not every noun is an entity or a class. Some words only indicate states, values, roles, or attributes. Check lifecycle, identity, and relationships before creating a class.

### 18.2. Packing Too Many Concepts into One Oversized Class

A `ThongTin` class containing dozens of attributes from multiple areas makes the model hard to understand and validate. Split classes by responsibility and domain concept.

### 18.3. Using String for Every Attribute

Storing money, dates, statuses, and identifiers as strings loses type checking and domain operations. Use specialized types when domain meaning requires them.

### 18.4. Confusing Attributes with Relationships

Storing a customer's name in `DonHang.tenKhachHang` may be insufficient if you need to access the customer record or enforce referential integrity. In that case, `khachHang` should be a reference to the `KhachHang` class.

### 18.5. Multiplicities That Do Not Reflect Rules

Making every attribute optional causes the model to accept objects missing required data. Making every attribute required makes incomplete states awkward. Consider lifecycle stages and business conditions.

### 18.6. Using Inheritance Just to Reuse Fields

Two classes having the same attributes do not necessarily have an "is-a" relationship. Misused inheritance makes the model rigid and creates false conceptual relationships.

### 18.7. Putting Storage Details into the Abstract Model

Column names, database types, or table layouts are not necessarily domain concepts. The metamodel should express meaning first and storage mapping afterward.

### 18.8. Failing to Manage Metadata and Versions

Renaming attributes or changing types can break existing DSL programs. Changes, aliases, and model migrations must be managed.

## 19. Testing Class and Attribute Models

Testing confirms that the metamodel can represent the scenarios the DSL must support and reject invalid structures.

### 19.1. Structural Tests

Verify that classes have all required attributes, relationships, and data types. Verify that class names and attribute names are uniquely defined within their namespaces.

### 19.2. Type and Multiplicity Tests

Create objects with valid types, invalid types, missing required attributes, too many elements, or too few elements in multi-valued relationships.

### 19.3. Constraint Tests

Test boundary and out-of-range values. For example, weight equal to 0, negative, or above the limit; end time equal to or before start time.

### 19.4. Relationship Tests

Test references to existing objects, wrong-type references, containment relationships, and lifecycle constraints.

### 19.5. DSL Mapping Tests

For each DSL example, verify that the parser and validator produce the right classes, attributes, values, and relationships. Also test error messages when a user writes a nonexistent attribute name.

### 19.6. Compatibility Tests

When renaming, removing, or changing the type of an attribute, re-run legacy DSL programs and verify migration tools. If a change affects how programs are interpreted, version the metamodel or language.

## 20. Key Terms to Remember

| Term | Meaning |
|---|---|
| Class | Description of an element kind with shared structure and characteristics |
| Object | Concrete element belonging to a class |
| Attribute | Named characteristic declared within a class |
| Attribute Value | Concrete value of an attribute on an object |
| Data Type | Type specifying the kind of values an attribute accepts |
| Enumeration / Enum | Type with a finite set of named values |
| Multiplicity | Bounds on the number of values or elements |
| Default Value | Value used when no explicit value is provided according to rules |
| Derived Attribute | Attribute computed from other data |
| Association | Structural relationship between classes |
| Composition / Containment | Whole-part relationship with ownership or dependent lifecycle |
| Inheritance | Mechanism by which a subclass receives structure from a parent class |
| Abstract Class | Class used as a shared foundation, not instantiated directly |
| AST | Tree representing the abstract structure of a DSL program |
| Metamodel | Model defining the structure and rules of models |
| Invariant | Condition that must always hold for a valid model |
| EClass / EAttribute / EReference | Concepts for class, data attribute, and reference in Ecore |

Classes and attributes form the backbone of an abstract model. Classes define the kinds of concepts a DSL can represent; attributes describe the data of each kind; types, multiplicities, relationships, and constraints determine which structures are valid. When domain concepts are modeled accurately and domain classes are kept distinct from AST nodes, development teams can build parsers, validators, editors, and runtimes on top of a consistent model.
